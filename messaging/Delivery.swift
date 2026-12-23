import Foundation

enum Stop: Error {
  case invalid, screen, draft, changed, quote, cancelled, unknown
  case duplicateBody
  case permission, notRunning, window, dialog, otherChat, notListed, duplicate, notOpened
  var message: String {
    switch self {
    case .invalid: return "入力形式または起動方法を確認してください。"
    case .screen: return "チャット一覧・送信先・入力欄・権限を確認してください。同名の会話には送れません。"
    case .permission: return "macOSのアクセシビリティ権限が必要です。"
    case .notRunning: return "WeChatが起動していません。ログインしてから実行してください。"
    case .window: return "WeChatのメイン画面を開いてください。"
    case .dialog: return "WeChatの検索結果・メニュー・ダイアログを閉じてから実行してください。"
    case .otherChat: return "別の会話が開いています。先に wechat-cli open で送信先を開いてください。"
    case .notListed: return "左の会話一覧に表示されていません。一覧をスクロールして表示してください。"
    case .duplicateBody: return "同じ本文が会話内にあるため下書きを作成しません。"
    case .duplicate: return "同名の会話が複数あるため特定できません。"
    case .notOpened: return "会話が開いたか確認できません。WeChatの画面を確認してください（送信はしていません）。"
    case .draft: return "下書き・添付・引用などがない空の入力欄が必要です。"
    case .changed: return "承認期限または会話・画面・本文が変化しました。送信を中止しました。"
    case .quote: return "返信元または引用表示を一意に照合できません。送信を中止しました。"
    case .cancelled: return "送信確認または本人認証が完了しなかったため中止しました。"
    case .unknown: return "送信操作後の状態が不明です。再送せずWeChatで確認してください。"
    }
  }
}

enum Action: String {
  case send, reply, open, draft
  case textReply = "text-reply"
}

struct Message {
  let action: Action
  let chat: String
  let body: String
  let quote: String?

  init(_ action: Action, _ input: Data) throws {
    guard input.count <= 16384, let value = String(data: input, encoding: .utf8) else {
      throw Stop.invalid
    }
    let fields = value.components(separatedBy: "\0")
    guard fields.count == (action == .open ? 1 : [.send, .draft].contains(action) ? 2 : 3) else { throw Stop.invalid }
    for (i, field) in fields.enumerated() {
      let trimmed = field.trimmingCharacters(in: .whitespacesAndNewlines)
      guard !trimmed.isEmpty, i != 0 || field == trimmed,
        field.unicodeScalars.count <= [100, 500, 300][i],
        field.unicodeScalars.allSatisfy({ c in
          if i != 0 && c == "\n" { return true }
          switch c.properties.generalCategory {
          case .control, .format, .lineSeparator, .paragraphSeparator: return false
          default: return true
          }
        })
      else { throw Stop.invalid }
    }
    self.action = action
    chat = fields[0]
    quote = [.send, .open, .draft].contains(action) ? nil : fields[2]
    if action == .textReply {
      body = "> " + fields[2].replacingOccurrences(of: "\n", with: "\n> ") + "\n\n" + fields[1]
    } else {
      body = action == .open ? "" : fields[1]
    }
  }
}

// Compare the exact scalars the user reviewed. Swift's default String equality
// also accepts canonically equivalent strings.
func exact(_ a: String, _ b: String) -> Bool { a.utf8.elementsEqual(b.utf8) }

func matchesQuote(_ value: String, _ original: String) -> Bool {
  if exact(value, original) { return true }
  // Some versions prefix the preview with the author. A suffix alone would
  // also match a different message ending in “: <original>”.
  guard let colon = value.firstIndex(where: { $0 == ":" || $0 == "：" }),
    colon != value.startIndex, !value[..<colon].contains("\n")
  else { return false }
  let rest = String(value[value.index(after: colon)...])
  return exact(rest, original) || exact(rest, " " + original)
}

func validateEditor(_ value: String?, _ enabled: Bool?, filledWith body: String?) throws {
  guard let value = value, enabled == (body != nil), exact(value, body ?? "") else {
    throw body == nil ? Stop.draft : Stop.changed
  }
}

// The snapshot binds approval to one window, session, editor and original message.
// Every mutating method also rechecks its target immediately before the action.
protocol ChatUI {
  associatedtype Snapshot: Equatable
  func inspect(_ request: Message) throws -> Snapshot
  func activate() throws
  func quote(_ request: Message, _ session: Snapshot) throws
  func insert(_ request: Message, _ session: Snapshot) throws
  func clickSend(_ request: Message, _ session: Snapshot) throws
  func observed(_ request: Message, _ session: Snapshot) -> Bool
}

protocol Review {
  func confirm(_ request: Message) -> Bool
  func authenticate() -> Bool
}

func deliver<UI: ChatUI>(
  _ request: Message, checkOnly: Bool, ui: UI, review: Review,
  now: () -> TimeInterval = { ProcessInfo.processInfo.systemUptime }
) throws -> String {
  guard request.action != .draft && request.action != .open else { throw Stop.invalid }
  let session = try ui.inspect(request)
  if checkOnly { return "checked" }
  let deadline = now() + 120
  guard review.confirm(request), now() < deadline, review.authenticate(), now() < deadline
  else { throw Stop.cancelled }
  let expires = min(deadline, now() + 8)
  try ui.activate()
  guard try ui.inspect(request) == session, now() < expires else { throw Stop.changed }
  if request.action == .reply { try ui.quote(request, session) }
  guard now() < expires else { throw Stop.changed }
  try ui.insert(request, session)
  guard now() < expires else { throw Stop.changed }
  try ui.clickSend(request, session)
  // Exactly one attempt. The local echo is not proof of server delivery.
  guard ui.observed(request, session) else { throw Stop.unknown }
  return "observed"
}
