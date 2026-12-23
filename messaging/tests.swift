import Foundation

// This executable links only Delivery.swift. It cannot authenticate, access
// Accessibility or dispatch any event to an actual application.
private final class Fake: ChatUI, Review {
  var events = [String]()
  var cancelAt = ""
  var clock = 0.0
  var expireAt = ""
  var checked = 0
  var draft = ""
  var clicks = 0
  var block: Stop?
  var changed = false
  var echo = true

  func record(_ name: String) {
    events.append(name)
    if name == expireAt { clock = 180 }
  }

  func inspect(_ request: Message) throws -> String {
    record("inspect")
    checked += 1
    if let failure = block { throw failure }
    return checked > 1 && changed ? "other" : "selected"
  }

  func confirm(_ request: Message) -> Bool {
    record("review")
    return cancelAt != "review"
  }
  func authenticate() -> Bool {
    record("auth")
    return cancelAt != "auth"
  }
  func activate() { record("activate") }
  func quote(_ request: Message, _ session: String) throws {
    record("quote")
    if cancelAt == "quote" { throw Stop.quote }
  }
  func insert(_ request: Message, _ session: String) throws {
    record("insert")
    draft = request.body
    if cancelAt == "insert" { throw Stop.changed }
  }
  func clickSend(_ request: Message, _ session: String) throws {
    record("click")
    precondition(draft == request.body)
    clicks += 1
  }
  func observed(_ request: Message, _ session: String) -> Bool {
    record("echo")
    return echo
  }

  func run(_ request: Message, check: Bool = false, expect: Stop? = nil) {
    do {
      let result = try deliver(
        request, checkOnly: check, ui: self, review: self, now: { self.clock })
      precondition(expect == nil && result == (check ? "checked" : "observed"))
    } catch {
      precondition((error as? Stop) == expect && expect != nil)
    }
    precondition(clicks == ((!check && expect == nil) || expect == .unknown ? 1 : 0))
  }
}

@main
struct Tests {
  static func main() throws {
    let draft = try Message(.draft, Data("Book club\0OK".utf8))
    precondition(draft.body == "OK" && draft.quote == nil)
    let blocked = Fake()
    blocked.run(draft, expect: .invalid)
    precondition(blocked.events.isEmpty)
    let send = try Message(.send, Data("Book club\0OK".utf8))
    let source = Data("Book club\0OK\0Where?\nWhen?".utf8)
    let reply = try Message(.reply, source)
    let plain = try Message(.textReply, source)
    precondition(plain.body == "> Where?\n> When?\n\nOK")
    precondition(reply.body == "OK" && reply.quote == "Where?\nWhen?")
    let open = try Message(.open, Data("Book club".utf8))
    precondition(open.chat == "Book club" && open.body.isEmpty && open.quote == nil)
    precondition((try? Message(.open, source)) == nil)
    for bad in ["", "a\0", "a\0b\0c", "a\0b\u{202E}", "a\nZ\0b", "a\0\u{0}"] {
      precondition((try? Message(.send, Data(bad.utf8))) == nil)
    }
    precondition((try? Message(.reply, Data("a\0b".utf8))) == nil)
    try validateEditor("", false, filledWith: nil)
    try validateEditor("OK", true, filledWith: "OK")
    for (editor, enabled, body) in [
      (nil, false, nil), ("", nil, nil),
      ("draft", false, nil), ("", true, nil), ("OK", false, "OK"),
      ("changed", true, "OK"), ("e\u{301}", true, "é"),
    ] as [(String?, Bool?, String?)] {
      do {
        try validateEditor(editor, enabled, filledWith: body)
        fatalError("unsafe draft")
      } catch Stop.draft, Stop.changed {}
    }
    precondition(matchesQuote("OK", "OK") && matchesQuote("Kai：OK", "OK"))
    precondition(!matchesQuote("Kai: prior: OK", "OK") && !matchesQuote("OK…", "OK"))
    for message in [send, reply, plain] {
      let check = Fake()
      check.run(message, check: true)
      precondition(check.events == ["inspect"])
      let normal = Fake()
      normal.run(message)
      var expected = ["inspect", "review", "auth", "activate", "inspect"]
      if message.action == .reply { expected.append("quote") }
      precondition(normal.events == expected + ["insert", "click", "echo"])
      for point in ["review", "auth"] {
        let cancelled = Fake()
        cancelled.cancelAt = point
        cancelled.run(message, expect: .cancelled)
        precondition(cancelled.events.last == point && cancelled.draft.isEmpty)
      }
      for reason in [Stop.screen, .draft, .quote, .otherChat, .notListed, .duplicate, .dialog] {
        let blocked = Fake()
        blocked.block = reason
        blocked.run(message, expect: reason)
        precondition(blocked.events == ["inspect"])
      }
      let switched = Fake()
      switched.changed = true
      switched.run(message, expect: .changed)
      precondition(switched.draft.isEmpty)
      for point in ["review", "auth", "activate", "insert"] {
        let timeout = Fake()
        timeout.expireAt = point
        timeout.run(
          message, expect: ["activate", "insert"].contains(point) ? .changed : .cancelled)
      }
      let edited = Fake()
      edited.cancelAt = "insert"
      edited.run(message, expect: .changed)
      let missing = Fake()
      missing.echo = false
      missing.run(message, expect: .unknown)
    }
    let wrong = Fake()
    wrong.cancelAt = "quote"
    wrong.run(reply, expect: .quote)
    precondition(wrong.draft.isEmpty)
  }
}
