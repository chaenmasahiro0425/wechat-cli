import ApplicationServices
import Cocoa
import ScreenCaptureKit
import Vision

typealias E = AXUIElement
func fail(_ s: String) -> Never {
  fputs(s + "\n", stderr)
  exit(2)
}
guard AXIsProcessTrusted() else { fail("macOSのアクセシビリティ権限が必要です") }
let wc: NSRunningApplication = {
  guard
    let app = NSRunningApplication.runningApplications(
      withBundleIdentifier: "com.tencent.xinWeChat"
    )
    .first
  else { fail("WeChat停止中。自動起動しません") }
  return app
}()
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

// MARK: - Opt-in message retrieval in the dedicated history window

func bounds(_ element: E) -> CGRect {
  guard let a = attr(element, "AXPosition"), let b = attr(element, "AXSize"),
    CFGetTypeID(a) == AXValueGetTypeID(), CFGetTypeID(b) == AXValueGetTypeID()
  else { return .zero }
  var origin = CGPoint.zero
  var size = CGSize.zero
  guard AXValueGetValue(a as! AXValue, .cgPoint, &origin),
    AXValueGetValue(b as! AXValue, .cgSize, &size)
  else { return .zero }
  return CGRect(origin: origin, size: size)
}

// WeChat virtualizes both panes. Non-visible children can remain as empty
// placeholders. Index before filtering, so overlap and repeated texts are safe.
struct HistoryRow: Equatable {
  let index: Int
  let title: String
  let rect: CGRect
}

func page(_ list: E) -> [HistoryRow] {
  let box = bounds(list)
  let messages = id(list) == "message_list"
  return kids(list).enumerated().compactMap { index, item in
    let rect = bounds(item)
    guard !rect.isEmpty, box.intersects(rect), str(item, "AXRole") == "AXStaticText",
      !messages || id(item) == "chat_bubble_item_view"
    else { return nil }
    return HistoryRow(index: index, title: str(item, "AXTitle"), rect: rect)
  }
}

func pause(_ seconds: Double) {
  RunLoop.current.run(until: Date().addingTimeInterval(seconds))
}

@available(macOS 14.0, *)
@MainActor
struct HistoryCapture {
  let filter: SCContentFilter
  let size: CGSize

  static func start(_ window: E) async throws -> HistoryCapture {
    let frame = bounds(window)
    let visible = try await SCShareableContent.excludingDesktopWindows(
      true, onScreenWindowsOnly: true)
    let matches = visible.windows.filter {
      $0.owningApplication?.processID == wc.processIdentifier
        && $0.title == str(window, "AXTitle") && $0.frame == frame
    }
    guard matches.count == 1, let target = matches.first, !frame.isEmpty
    else { fail("履歴検索ウィンドウを一意に確認できません") }
    return HistoryCapture(
      filter: SCContentFilter(desktopIndependentWindow: target), size: frame.size)
  }

  func image() async throws -> CGImage {
    let config = SCStreamConfiguration()
    config.width = Int(size.width * 2)
    config.height = Int(size.height * 2)
    config.showsCursor = false
    config.ignoreShadowsSingleWindow = true
    return try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: config)
  }

  // The accessibility title contains the body and timestamp but no sender.
  // Recognize just the header strip, never the avatar, body or other apps.
  func header(_ row: HistoryRow, in window: CGRect, image: CGImage) -> (String, String)? {
    let cell = row.rect.offsetBy(dx: -window.minX, dy: -window.minY)
    let band = CGRect(x: cell.minX + 54, y: cell.minY + 5, width: cell.width - 64, height: 27)
    guard cell.width >= 300, cell.height >= 40, window.size == size,
      image.width == Int(size.width * 2), image.height == Int(size.height * 2),
      let crop = image.cropping(to: band.applying(CGAffineTransform(scaleX: 2, y: 2)))
    else { return nil }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hans", "ja-JP", "en-US"]
    request.usesLanguageCorrection = false
    do {
      try VNImageRequestHandler(cgImage: crop, options: [:]).perform([request])
    } catch { return nil }
    let parts = (request.results ?? []).sorted { $0.boundingBox.minX < $1.boundingBox.minX }
    guard parts.count >= 2, let first = parts.first, let last = parts.last,
      first.boundingBox.minX * band.width < 25,
      (1 - last.boundingBox.maxX) * band.width < 24,
      let time = last.topCandidates(1).first?.string, time.contains(":") || time.contains("："),
      let senderEnd = parts.dropLast().last,
      (last.boundingBox.minX - senderEnd.boundingBox.maxX) * band.width > 8
    else { return nil }
    let sender = parts.dropLast().compactMap { $0.topCandidates(1).first?.string }
      .joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines)
    guard !sender.isEmpty, !sender.hasSuffix("…"), !sender.hasSuffix("...") else { return nil }
    return (sender, time)
  }
}

@available(macOS 14.0, *)
@MainActor
final class HistoryReader {
  let window: E
  let field: E
  let query: String
  let capture: HistoryCapture
  let deadline = ProcessInfo.processInfo.systemUptime + 195
  var messages = [[String: String]]()
  var skipped = 0
  var partial = false

  init(_ window: E, query: String, capture: HistoryCapture) {
    self.window = window
    self.field = verifiedField(window, expanded: true)
    self.query = query
    self.capture = capture
  }

  func check() {
    guard wc.isActive, let current = mainWindow(), CFEqual(current, window),
      historyWindow(current), bounds(window).size == capture.size,
      kids(window).contains(where: { CFEqual($0, field) && searchField($0) }),
      str(field, "AXValue") == query,
      !kids(window).contains(where: { str($0, "AXRole") == "AXSheet" })
    else { fail("履歴検索の画面が変化したため停止しました") }
  }

  func list(_ name: String) -> E? {
    let matches = kids(window).filter { id($0) == name && str($0, "AXRole") == "AXList" }
    return matches.count == 1 ? matches.first : nil
  }

  func hit(_ box: E, _ point: CGPoint) -> E {
    check()
    var hit: E?
    guard let current = list(id(box)), CFEqual(current, box), bounds(box).contains(point),
      AXUIElementCopyElementAtPosition(
        AXUIElementCreateSystemWide(), Float(point.x), Float(point.y), &hit) == .success,
      let target = hit, CFEqual(target, box) || kids(box).contains(where: { CFEqual(target, $0) })
    else { fail("履歴検索内の操作位置を確認できません") }
    return target
  }

  func scroll(_ box: E, up: Bool = false) {
    let rect = bounds(box)
    let p = CGPoint(x: rect.midX, y: rect.midY)
    let distance = up ? 8000 : -Int32(rect.height * 0.56)
    guard
      let event = CGEvent(
        scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1,
        wheel1: distance, wheel2: 0, wheel3: 0)
    else { fail("履歴のページを移動できません") }
    event.location = p
    _ = hit(box, p)
    event.post(tap: .cghidEventTap)
    pause(0.4)
    check()
  }

  func rewind(_ box: E) -> Bool {
    for _ in 0..<12 {
      if let first = page(box).first, first.index == 0, first.rect.minY >= bounds(box).minY {
        return true
      }
      scroll(box, up: true)
    }
    return false
  }

  func expected() -> Int? {
    for label in kids(window) where str(label, "AXRole") == "AXStaticText" {
      let text = str(label, "AXValue")
      guard text.contains(query),
        let range = text.range(
          of: #"^(?:共\s*[0-9]+\s*[条條]|[0-9]+\s*(?:件|results?|messages?))"#,
          options: [.regularExpression, .caseInsensitive])
      else { continue }
      return Int(text[range].filter(\.isNumber))
    }
    return nil
  }

  // Require a change in the detail pane followed by two identical reads.
  // An unchanged row after a missed click must never inherit a different chat.
  func select(_ row: HistoryRow, in chats: E, only: Bool) -> E? {
    let previous = list("message_list").map(page)
    let p = CGPoint(x: row.rect.midX, y: row.rect.midY)
    let target = hit(chats, p)
    let items = kids(chats)
    guard items.indices.contains(row.index), CFEqual(items[row.index], target),
      str(target, "AXRole") == "AXStaticText", str(target, "AXTitle") == row.title,
      bounds(target) == row.rect,
      let down = CGEvent(
        mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: p, mouseButton: .left
      ),
      let up = CGEvent(
        mouseEventSource: nil, mouseType: .leftMouseUp, mouseCursorPosition: p, mouseButton: .left)
    else { fail("履歴の候補行が変化したため停止しました") }
    down.setIntegerValueField(.mouseEventClickState, value: 1)
    up.setIntegerValueField(.mouseEventClickState, value: 1)
    down.post(tap: .cghidEventTap)
    up.post(tap: .cghidEventTap)
    var prior: [HistoryRow]?
    for _ in 0..<14 {
      pause(0.14)
      check()
      guard let detail = list("message_list") else { continue }
      let entries = page(detail)
      if !entries.isEmpty, entries == prior, only || entries != previous { return detail }
      prior = entries
    }
    return nil
  }

  func read(_ chat: String, from detail: E) async throws {
    let total = expected()
    var seen = [Int: String]()
    let start = messages.count
    var stalled = 0
    if !rewind(detail) {
      partial = true
      return
    }
    while ProcessInfo.processInfo.systemUptime < deadline {
      check()
      let rows = page(detail)
      let rect = bounds(detail)
      let frame = bounds(window)
      guard !rows.isEmpty, let current = list("message_list"), CFEqual(current, detail),
        expected() == total
      else {
        partial = true
        break
      }
      let fresh = rows.filter {
        seen[$0.index] == nil && $0.rect.minY >= rect.minY && $0.rect.minY + 33 <= rect.maxY
      }
      if !fresh.isEmpty {
        let image = try await capture.image()
        check()
        guard rows == page(detail), bounds(window) == frame else {
          partial = true
          break
        }
        for row in fresh {
          seen[row.index] = row.title
          guard let (sender, stamp) = capture.header(row, in: frame, image: image) else { continue }
          messages.append(["chat": chat, "sender": sender, "stamp": stamp, "title": row.title])
        }
        check()
        guard rows == page(detail) else { fail("読み取り中に履歴が変化しました") }
      }
      if let total = total, seen.count >= total { break }
      scroll(detail)
      let next = page(detail)
      if next.contains(where: { seen[$0.index] != nil && seen[$0.index] != $0.title }) {
        partial = true
        break
      }
      stalled = next == rows ? stalled + 1 : 0
      if stalled >= 2 { break }
    }
    skipped += max(total ?? 0, seen.count) - (messages.count - start)
    if total != seen.count { partial = true }
  }

  func run() async throws -> [String: Any] {
    check()
    // Never equate inaccessible, delayed or unrecognized results with zero.
    let empty = "暂无与\"\(query)\"相关的聊天记录"
    if list("search_list") == nil,
      kids(window).contains(where: {
        str($0, "AXRole") == "AXStaticText" && str($0, "AXValue") == empty
      })
    {
      return ["view": "messages", "messages": [], "skipped": 0, "partial": false]
    }
    guard let chats = list("search_list"), !page(chats).isEmpty, rewind(chats) else {
      fail("履歴の検索候補を確認できません。検索条件を確認してください")
    }
    var visited = [Int: String]()
    var stalled = 0
    while ProcessInfo.processInfo.systemUptime < deadline {
      check()
      let rows = page(chats)
      let visible = rows.filter {
        bounds(chats).contains(CGPoint(x: $0.rect.midX, y: $0.rect.midY))
      }
      guard !visible.isEmpty else {
        partial = true
        break
      }
      for row in visible {
        if let title = visited[row.index] {
          guard row.title == title else { fail("検索候補が変化したため停止しました") }
          continue
        }
        if ProcessInfo.processInfo.systemUptime >= deadline { break }
        if row.index != visited.count { partial = true }
        visited[row.index] = row.title
        let only = rows.count == 1 && rows[0].index == 0
        var detail = select(row, in: chats, only: only)
        if detail == nil, visited.count == 1, let other = visible.dropFirst().first {
          _ = select(other, in: chats, only: false)
          detail = select(row, in: chats, only: false)
        }
        guard let detail = detail, !row.title.isEmpty else {
          partial = true
          continue
        }
        try await read(row.title, from: detail)
      }
      if ProcessInfo.processInfo.systemUptime >= deadline { break }
      scroll(chats)
      let next = page(chats)
      stalled = next == rows ? stalled + 1 : 0
      if stalled >= 2 {
        if let last = rows.last, last.rect.maxY > bounds(chats).maxY { partial = true }
        break
      }
    }
    if ProcessInfo.processInfo.systemUptime >= deadline { partial = true }
    return [
      "view": "messages", "messages": messages, "skipped": skipped,
      "partial": partial || skipped > 0,
    ]
  }
}

@MainActor
func searchAllChats() async {
  let data = FileHandle.standardInput.readDataToEndOfFile()
  guard let query = String(data: data, encoding: .utf8),
    !query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
    query.unicodeScalars.count <= 200,
    query.rangeOfCharacter(from: .controlCharacters.union(.newlines)) == nil
  else { fail("検索語は改行や制御文字を含めず200文字以内で指定してください") }
  let messages = mode.contains("--messages")
  if messages {
    guard #available(macOS 14.0, *), CGPreflightScreenCaptureAccess() else {
      fail("送信者の読み取りにはmacOS 14以降とターミナルの画面収録権限が必要です")
    }
    _ = NSApplication.shared
  }
  if !wc.isActive, let history = mainWindow(), historyWindow(history) {
    _ = AXUIElementSetAttributeValue(root, kAXFrontmostAttribute as CFString, kCFBooleanTrue)
    _ = AXUIElementPerformAction(history, kAXRaiseAction as CFString)
    pause(0.45)
  }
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
    for _ in 0..<15 where !wc.isActive { pause(0.1) }
    usleep(200000)
  }
  guard wc.isActive, let window = mainWindow() else { fail("WeChatを前面に表示してください") }
  var expanded = historyWindow(window)
  let field = verifiedField(window, expanded: expanded)
  guard let old = attr(field, "AXValue") as? String, old.isEmpty || old == query else {
    fail("既存の検索語を保護するため停止しました。検索欄を空にしてください")
  }
  if old.isEmpty || !expanded { focusSearch(field, expanded: expanded) }
  guard wc.isActive, CFEqual(field, verifiedField(window, expanded: expanded)),
    attr(field, "AXValue") as? String == old,
    (expanded && old == query) || attr(field, "AXFocused") as? Bool == true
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
  var active = window
  if !expanded && (messages || mode.contains("--expand")) {
    guard let rows = stable else {
      fail("「すべて表示」を確認できません。候補が少ない場合は履歴検索の専用画面を開き、検索欄を空にして再実行してください")
    }
    let next = expandHistory(window, field, query, rows: rows)
    active = next
    expanded = true
    stable = stableResults(next, verifiedField(next, expanded: true), query, expanded: true)
  }
  var result: [String: Any] = ["view": expanded ? "history" : "sidebar"]
  if messages {
    guard #available(macOS 14.0, *), expanded, historyWindow(active) else { fail("履歴検索を開けません") }
    do {
      let capture = try await HistoryCapture.start(active)
      let reader = HistoryReader(active, query: query, capture: capture)
      result = try await reader.run()
      if old.isEmpty {
        reader.check()
        let entered = reader.field
        if str(entered, "AXValue") == query,
          AXUIElementSetAttributeValue(entered, kAXValueAttribute as CFString, "" as CFString)
            != .success
        {
          fputs("検索語がWeChatの検索欄に残っています\n", stderr)
        }
      }
    } catch { fail("送信者の読み取りに失敗しました。画面収録権限を確認してください") }
  } else if let rows = stable {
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
  mode == ["--global-search", "--stdin", "--messages"]
    || mode.dropFirst(2).allSatisfy({ ["--expand", "--labels"].contains($0) })
{
  await searchAllChats()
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
