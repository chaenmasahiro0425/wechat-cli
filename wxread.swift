import ApplicationServices
import Cocoa

typealias E = AXUIElement
func fail(_ s: String) -> Never {
  fputs(s + "\n", stderr)
  exit(2)
}
guard AXIsProcessTrusted() else { fail("macOSのアクセシビリティ権限が必要です") }
guard
  let wc = NSRunningApplication.runningApplications(withBundleIdentifier: "com.tencent.xinWeChat")
    .first
else { fail("WeChat停止中。自動起動しません") }
let root = AXUIElementCreateApplication(wc.processIdentifier)
func attr(_ e: E, _ name: String) -> CFTypeRef? {
  var val: CFTypeRef?
  AXUIElementCopyAttributeValue(e, name as CFString, &val)
  return val
}
func str(_ e: E, _ n: String) -> String { attr(e, n) as? String ?? "" }
func id(_ e: E) -> String { str(e, "AXIdentifier") }
func kids(_ e: E) -> [E] { attr(e, "AXChildren") as? [E] ?? [] }
func nodes(_ e: E, _ d: Int = 0) -> [E] {
  // Never traverse editors, modal sheets or unrelated feed content.
  if d > 14 || str(e, "AXRole") == "AXSheet"
    || ["chat_message_list", "session_list", "chat_input_field", "sns_list"].contains(id(e))
  {
    return [e]
  }
  return [e] + kids(e).flatMap { nodes($0, d + 1) }
}
func view() -> [E] {
  var sawWindow = false
  var sawFeed = false
  for _ in 0..<3 {
    var wins = [E]()
    for key in ["AXMainWindow", "AXFocusedWindow"] {
      if let value = attr(root, key), CFGetTypeID(value) == AXUIElementGetTypeID() {
        wins.append(value as! E)
      }
    }
    wins += attr(root, "AXWindows") as? [E] ?? []
    var seen = Set<CFHashCode>()
    for w in wins where seen.insert(CFHash(w)).inserted {
      guard str(w, "AXRole") == "AXWindow" else { continue }
      sawWindow = true
      let ui = nodes(w)
      if ui.contains(where: { str($0, "AXRole") == "AXSheet" }) {
        fail("入力画面やダイアログが開いています。作業を終えてチャットに戻ってください")
      }
      if ui.contains(where: { id($0) == "sns_list" }) { sawFeed = true }
      if ui.contains(where: { id($0) == "session_list" }) { return ui }
    }
    usleep(250000)
  }
  if !sawWindow {
    fail("WeChatのウィンドウを確認できません。チャット画面を表示してください")
  }
  if sawFeed {
    fail("モーメンツを表示中です。チャット一覧に戻ってください")
  }
  fail("会話一覧が取得できません。チャット画面を確認するか --clipboard を使ってください")
}

// Use only the app's Search menu and the global field. Never type into the
// focused editor, send Return, select a conversation, or use the clipboard.
func searchMenu(_ element: E, _ depth: Int = 0) -> [E] {
  let role = str(element, "AXRole")
  if role == "AXMenuItem" {
    return searchLabels.contains(str(element, "AXTitle"))
      && str(element, "AXMenuItemCmdChar").uppercased() == "F"
      && (attr(element, "AXEnabled") as? Bool) == true ? [element] : []
  }
  if depth > 3 { return [] }
  return kids(element).flatMap { searchMenu($0, depth + 1) }
}

let searchLabels = ["Search", "Find", "検索", "搜索", "搜尋"]
let historyTitles = ["搜索聊天记录", "搜尋聊天記錄", "搜尋聊天紀錄", "チャット履歴を検索", "Search Chat History"]

func parent(_ element: E) -> E? {
  guard let value = attr(element, "AXParent"), CFGetTypeID(value) == AXUIElementGetTypeID()
  else { return nil }
  return (value as! E)
}

func searchField(_ element: E) -> Bool {
  guard ["AXTextField", "AXTextArea"].contains(str(element, "AXRole")),
    id(element) != "chat_input_field"
  else { return false }
  return str(element, "AXSubrole") == "AXSearchField"
    || ["AXPlaceholderValue", "AXDescription", "AXTitle"].contains {
      searchLabels.contains(str(element, $0))
    }
}

// On macOS the sidebar search editor and a message draft can both be AXTextArea.
func globalField(_ element: E) -> Bool {
  guard searchField(element), let group = parent(element), let sidebar = parent(group)
  else { return false }
  return kids(sidebar).contains(where: { id($0) == "session_list" })
}

func mainWindow() -> E? {
  guard let value = attr(root, "AXMainWindow"), CFGetTypeID(value) == AXUIElementGetTypeID()
  else { return nil }
  return (value as! E)
}

func historyWindow(_ window: E) -> Bool {
  return str(window, "AXSubrole") == "AXStandardWindow"
    && historyTitles.contains(str(window, "AXTitle"))
    && kids(window).contains(where: {
      str($0, "AXRole") == "AXStaticText" && historyTitles.contains(str($0, "AXValue"))
    })
}

func verifiedField(_ window: E, expanded: Bool) -> E {
  guard let current = mainWindow(), CFEqual(window, current), historyWindow(current) == expanded
  else {
    fail("WeChatのウィンドウが切り替わりました。再実行してください")
  }
  let ui = nodes(window)
  guard
    !ui.contains(where: {
      str($0, "AXRole") == "AXSheet" || id($0) == "sns_list"
        || (attr($0, "AXModal") as? Bool) == true
    })
  else { fail("WeChatのチャット一覧か履歴検索の画面を表示してください") }
  if !expanded { _ = unique(ui, "session_list") }
  let candidates = expanded ? kids(window).filter(searchField) : ui.filter(globalField)
  guard candidates.count == 1, let field = candidates.first else {
    fail("全体検索欄を一意に確認できません。チャット一覧で ⌘F を押してください")
  }
  return field
}

func focusSearch(_ field: E, expanded: Bool) {
  if attr(field, "AXFocused") as? Bool != true {
    if !expanded, let menu = attr(root, "AXMenuBar"), CFGetTypeID(menu) == AXUIElementGetTypeID() {
      let items = searchMenu(menu as! E)
      if items.count == 1 { _ = AXUIElementPerformAction(items[0], kAXPressAction as CFString) }
    } else if expanded {
      _ = AXUIElementSetAttributeValue(field, kAXFocusedAttribute as CFString, kCFBooleanTrue)
    }
  }
  for _ in 0..<10 {
    usleep(80000)
    if attr(field, "AXFocused") as? Bool == true { return }
  }
  fail("全体検索欄をフォーカスできません。WeChatで ⌘F を押して再実行してください")
}

// Only the dedicated history window exposes unambiguous search rows. The
// sidebar popup can mix contacts, online suggestions and history results.
func snapshot(_ window: E, expanded: Bool) -> (labels: [String], more: E?)? {
  let lists: [E]
  if expanded {
    lists = kids(window).filter { id($0) == "search_list" }
  } else {
    let windows = attr(root, "AXWindows") as? [E] ?? []
    lists = windows.filter { str($0, "AXSubrole") == "AXDialog" }
      .flatMap { kids($0) }.filter { id($0) == "search_list" }
  }
  guard lists.count == 1, let list = lists.first else { return nil }
  let items = kids(list)
  guard !items.isEmpty, items.allSatisfy({ str($0, "AXRole") == "AXStaticText" }) else {
    return nil
  }
  let titles = items.map { str($0, "AXTitle") }
  if expanded { return titles.allSatisfy({ !$0.isEmpty }) ? (titles, nil) : nil }
  let headers = ["聊天记录", "聊天記錄", "聊天紀錄", "チャット履歴", "Chat History"]
  let indices = titles.indices.filter { headers.contains(titles[$0]) }
  guard indices.count == 1, let start = indices.first else { return nil }
  let tail = titles.dropFirst(start + 1)
  let more = #"^(?:查看全部|檢視全部|すべて表示|View All|See All)\s*\([0-9,+]+\)$"#
  guard tail.count == 4, let last = tail.last,
    last.precomposedStringWithCompatibilityMapping.range(
      of: more, options: [.regularExpression, .caseInsensitive]) != nil
  else { return nil }
  return (Array(tail.dropLast()), items.last)
}

// Opt-in only. WeChat 4.2 exposes "View All" as static text without AXPress.
// Never click by a stored coordinate. Recheck the row and the system hit test.
func expandHistory(_ window: E, _ field: E, _ query: String, rows: [String]) -> E {
  guard let first = snapshot(window, expanded: false), first.labels == rows, let more = first.more,
    let origin = attr(more, "AXPosition"), CFGetTypeID(origin) == AXValueGetTypeID(),
    let bounds = attr(more, "AXSize"), CFGetTypeID(bounds) == AXValueGetTypeID()
  else { fail("履歴の「すべて表示」を確認できません。WeChat上で確認してください") }
  var point = CGPoint.zero
  var size = CGSize.zero
  guard AXValueGetValue(origin as! AXValue, .cgPoint, &point),
    AXValueGetValue(bounds as! AXValue, .cgSize, &size),
    size.width > 40, size.height >= 16, size.height <= 48
  else { fail("「すべて表示」の位置を確認できません") }
  let center = CGPoint(x: point.x + size.width / 2, y: point.y + size.height / 2)
  guard
    let down = CGEvent(
      mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: center,
      mouseButton: .left),
    let up = CGEvent(
      mouseEventSource: nil, mouseType: .leftMouseUp, mouseCursorPosition: center,
      mouseButton: .left)
  else { fail("「すべて表示」を操作できません") }
  down.setIntegerValueField(.mouseEventClickState, value: 1)
  up.setIntegerValueField(.mouseEventClickState, value: 1)
  var hit: E?
  guard let second = snapshot(window, expanded: false), second.labels == rows,
    let button = second.more,
    CFEqual(more, button), let current = mainWindow(), CFEqual(current, window),
    attr(field, "AXFocused") as? Bool == true, str(field, "AXValue") == query,
    wc.isActive,
    AXUIElementCopyElementAtPosition(
      AXUIElementCreateSystemWide(), Float(center.x), Float(center.y), &hit) == .success,
    let target = hit, CFEqual(target, button)
  else { fail("画面が変化したため「すべて表示」を操作しません") }
  down.post(tap: .cghidEventTap)
  up.post(tap: .cghidEventTap)
  for _ in 0..<15 {
    usleep(100000)
    if let next = mainWindow(), historyWindow(next),
      str(verifiedField(next, expanded: true), "AXValue") == query
    {
      return next
    }
  }
  fail("履歴の専用画面を確認できません。WeChat上で確認してください")
}

func stableResults(_ window: E, _ field: E, _ query: String, expanded: Bool) -> [String]? {
  usleep(500000)
  var previous: [String]?
  var stable: [String]?
  for _ in 0..<10 {
    guard str(field, "AXValue") == query, let current = mainWindow(), CFEqual(window, current)
    else {
      fail("WeChatの検索画面が変化しました。結果を画面で確認してください")
    }
    let rows = snapshot(window, expanded: expanded)?.labels
    if let rows = rows, rows == previous {
      stable = rows
      break
    }
    previous = rows
    usleep(170000)
  }
  guard CFEqual(field, verifiedField(window, expanded: expanded)), str(field, "AXValue") == query
  else {
    fail("検索欄への入力を確認できませんでした")
  }
  return stable
}

func searchAllChats() {
  let data = FileHandle.standardInput.readDataToEndOfFile()
  guard let query = String(data: data, encoding: .utf8),
    !query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
    query.unicodeScalars.count <= 200,
    query.rangeOfCharacter(from: .controlCharacters.union(.newlines)) == nil
  else { fail("検索語は改行や制御文字を含めず200文字以内で指定してください") }
  if !wc.isActive {
    // An accessory process cannot reliably transfer focus with activate() alone.
    let open = Process()
    open.executableURL = URL(fileURLWithPath: "/usr/bin/open")
    open.arguments = ["-b", "com.tencent.xinWeChat"]
    guard !wc.isTerminated else { fail("WeChatを起動してください") }
    do {
      try open.run()
      open.waitUntilExit()
    } catch { fail("WeChatを前面に表示してください") }
    for _ in 0..<15 where !wc.isActive { usleep(100000) }
    usleep(200000)
  }
  guard wc.isActive, let window = mainWindow() else { fail("WeChatを前面に表示してください") }
  var expanded = historyWindow(window)
  let field = verifiedField(window, expanded: expanded)
  guard let old = attr(field, "AXValue") as? String, old.isEmpty || old == query else {
    fail("既存の検索語を保護するため停止しました。検索欄を空にしてください")
  }
  focusSearch(field, expanded: expanded)
  guard wc.isActive, CFEqual(field, verifiedField(window, expanded: expanded)),
    attr(field, "AXValue") as? String == old, attr(field, "AXFocused") as? Bool == true
  else { fail("検索欄の状態が変わりました。再実行してください") }
  if old.isEmpty {
    var settable = DarwinBoolean(false)
    guard
      AXUIElementIsAttributeSettable(field, kAXValueAttribute as CFString, &settable) == .success,
      settable.boolValue,
      AXUIElementSetAttributeValue(field, kAXValueAttribute as CFString, query as CFString)
        == .success
    else { fail("検索欄に入力できません。WeChatで検索してください") }
  }
  var stable = stableResults(window, field, query, expanded: expanded)
  if !expanded && mode.contains("--expand") {
    guard let rows = stable else { fail("「すべて表示」を特定できません。検索欄の結果を確認してください") }
    let next = expandHistory(window, field, query, rows: rows)
    expanded = true
    stable = stableResults(next, verifiedField(next, expanded: true), query, expanded: true)
  }
  var result: [String: Any] = ["view": expanded ? "history" : "sidebar"]
  if let rows = stable {
    result["visibleRows"] = rows.count
    if CommandLine.arguments.last == "--labels" { result["labels"] = rows }
  }
  guard let output = try? JSONSerialization.data(withJSONObject: result) else {
    fail("検索結果を読み取れません")
  }
  FileHandle.standardOutput.write(output)
}

let mode = Array(CommandLine.arguments.dropFirst())
if mode.starts(with: ["--global-search", "--stdin"]),
  mode.dropFirst(2).allSatisfy({ ["--expand", "--labels"].contains($0) })
{
  searchAllChats()
  exit(0)
}

guard CommandLine.arguments.count == 2 else { fail("会話名を指定してください") }
let name = CommandLine.arguments[1]
guard !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
  fail("会話名を指定してください")
}

func unique(_ ui: [E], _ identifier: String) -> E {
  let matches = ui.filter { id($0) == identifier }
  guard matches.count == 1 else { fail("会話画面を一意に確認できません") }
  return matches[0]
}

func checkedView() -> (session: E, messages: E) {
  let ui = view()
  let label = unique(ui, "current_chat_name_label")
  let list = unique(ui, "session_list")
  guard str(label, "AXValue") == name else {
    fail("対象の会話を選択し、会話一覧にも表示してください")
  }
  let hits = kids(list).filter { id($0) == "session_item_" + name }
  guard hits.count == 1 else { fail("会話を一意に確認できません") }
  let preview = str(hits[0], "AXTitle")
  let markers = ["[草稿]", "[draft]", "[下書き]", "【草稿】", "【下書き】", "【draft】"]
  let normalized = preview.precomposedStringWithCompatibilityMapping.lowercased()
  guard !normalized.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
    !markers.contains(where: { normalized.contains($0) })
  else {
    fail("下書き表示中、または表示を確認できません")
  }
  return (hits[0], unique(ui, "chat_message_list"))
}

func bubbleTitles(_ list: E) -> [String] {
  kids(list).filter { id($0) == "chat_bubble_item_view" }.map { str($0, "AXTitle") }
}

let before = checkedView()
let titles = bubbleTitles(before.messages)
let after = checkedView()
guard CFEqual(before.session, after.session), CFEqual(before.messages, after.messages) else {
  fail("読み取り中に会話画面が変化しました。もう一度実行してください")
}
// WeChat may reuse the list element when messages arrive or scroll.
guard titles == bubbleTitles(after.messages) else {
  fail("読み取り中にメッセージが変化しました。画面が落ち着いてから再実行してください")
}
let rows = titles.filter { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
guard !rows.isEmpty else { fail("読み取れるメッセージがありません") }
if rows.count < titles.count {
  fputs("本文を取得できない項目があります。必要な範囲をコピーして確認してください\n", stderr)
}
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: rows))
