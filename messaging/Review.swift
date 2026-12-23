import Cocoa
import LocalAuthentication

// The agent supplies only the request. A fresh system prompt follows a separate
// review of the exact, immutable outgoing content. Neither reads stdin.
struct MacReview: Review {
  func confirm(_ request: Message) -> Bool {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let alert = NSAlert()
    alert.alertStyle = .warning
    switch request.action {
    case .open, .draft: return false
    case .send: alert.messageText = "WeChat でこの1件を送信しますか？"
    case .reply: alert.messageText = "WeChat でこのメッセージに引用返信しますか？"
    case .textReply: alert.messageText = "引用文を含むテキストを送信しますか？"
    }
    alert.informativeText = "相手とグループ名を確認してください。次のMac本人認証で送信します。"
    let cancel = alert.addButton(withTitle: "キャンセル")
    let approve = alert.addButton(withTitle: "確認して本人認証へ")
    let stack = NSStackView()
    stack.orientation = .vertical
    stack.alignment = .leading
    stack.spacing = 6
    func add(_ label: String, _ value: String) {
      let heading = NSTextField(labelWithString: label)
      heading.font = .boldSystemFont(ofSize: 13)
      stack.addArrangedSubview(heading)
      let content = NSTextField(wrappingLabelWithString: value)
      content.font = .systemFont(ofSize: 16)
      content.lineBreakMode = .byCharWrapping
      content.maximumNumberOfLines = 0
      content.preferredMaxLayoutWidth = 420
      content.widthAnchor.constraint(equalToConstant: 420).isActive = true
      content.setContentCompressionResistancePriority(.required, for: .vertical)
      stack.addArrangedSubview(content)
    }
    add("送信先（現在の会話）", request.chat)
    if request.action == .reply, let quote = request.quote { add("返信元", quote) }
    add("送信する本文", request.body)
    stack.frame.size = stack.fittingSize
    alert.accessoryView = stack
    alert.layout()
    cancel.keyEquivalent = "\r"
    approve.keyEquivalent = ""
    alert.window.defaultButtonCell = cancel.cell as? NSButtonCell
    guard let screen = NSScreen.main, stack.frame.height > 0,
      alert.window.frame.height <= screen.visibleFrame.height - 24,
      alert.window.frame.width <= screen.visibleFrame.width - 24
    else { return false }
    app.activate(ignoringOtherApps: true)
    let timer = Timer(timeInterval: 90, repeats: false) { _ in NSApp.abortModal() }
    RunLoop.main.add(timer, forMode: .modalPanel)
    defer { timer.invalidate() }
    return alert.runModal() == .alertSecondButtonReturn
  }

  func authenticate() -> Bool {
    let context = LAContext()
    context.touchIDAuthenticationAllowableReuseDuration = 0
    defer { context.invalidate() }
    guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) else { return false }
    let result = AuthResult()
    context.evaluatePolicy(
      .deviceOwnerAuthentication, localizedReason: "確認したWeChatメッセージを1件だけ送信します"
    ) { ok, _ in
      DispatchQueue.main.async { result.approved = ok }
    }
    let end = Date(timeIntervalSinceNow: 28)
    while result.approved == nil && Date() < end {
      RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.05))
    }
    return result.approved == true
  }
}

private final class AuthResult {
  var approved: Bool?
}
