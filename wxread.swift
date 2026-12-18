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
    || ["chat_message_list", "session_list", "chat_input_field", "sns_list"].contains(id(e)) {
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
    fail("モーメンツを表示中です。チャット画面で対象の会話を選択してください")
  }
  fail("会話一覧が取得できません。チャット画面を確認するか --clipboard を使ってください")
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
    !markers.contains(where: { normalized.contains($0) }) else {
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
