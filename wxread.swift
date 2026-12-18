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
  if d > 14 || ["chat_message_list", "session_list", "chat_input_field"].contains(id(e)) {
    return [e]
  }
  return [e] + kids(e).flatMap { nodes($0, d + 1) }
}
func view() -> [E] {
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
      let ui = nodes(w)
      if ui.contains(where: { id($0) == "session_list" }) { return ui }
    }
    usleep(250000)
  }
  fail("会話一覧が取得できません。画面操作はしません")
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
  let markers = ["[草稿]", "[Draft]", "[下書き]", "【草稿】"]
  guard !preview.isEmpty, !markers.contains(where: { preview.contains($0) }) else {
    fail("下書き表示中、または表示を確認できません")
  }
  return (hits[0], unique(ui, "chat_message_list"))
}

let before = checkedView()
let rows = kids(before.messages).filter { id($0) == "chat_bubble_item_view" }
  .map { str($0, "AXTitle") }.filter { !$0.isEmpty }
let after = checkedView()
guard CFEqual(before.session, after.session), CFEqual(before.messages, after.messages) else {
  fail("読み取り中に会話画面が変化しました。もう一度実行してください")
}
guard !rows.isEmpty else { fail("読み取れるメッセージがありません") }
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: rows))
