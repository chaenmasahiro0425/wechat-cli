import ApplicationServices
import Cocoa

private typealias Element = AXUIElement

private func attr(_ element: Element, _ name: String) -> CFTypeRef? {
  var value: CFTypeRef?
  AXUIElementCopyAttributeValue(element, name as CFString, &value)
  return value
}

private func related(_ e: Element, _ key: String) -> Element? {
  guard let result = attr(e, key), CFGetTypeID(result) == AXUIElementGetTypeID() else { return nil }
  return (result as! Element)
}

private func text(_ e: Element, _ key: String) -> String {
  attr(e, key) as? String ?? ""
}

private func id(_ e: Element) -> String { text(e, "AXIdentifier") }
private func role(_ e: Element) -> String { text(e, "AXRole") }
private func children(_ e: Element) -> [Element] { attr(e, "AXChildren") as? [Element] ?? [] }
private func enabled(_ e: Element) -> Bool { attr(e, "AXEnabled") as? Bool == true }

private func nodes(_ e: Element, _ depth: Int = 0) -> [Element] {
  if depth > 14 || ["AXSheet", "AXMenu", "AXTextArea", "AXButton"].contains(role(e))
    || ["session_list", "chat_message_list", "sns_list", "search_list"].contains(id(e))
  {
    return [e]
  }
  return [e] + children(e).flatMap { nodes($0, depth + 1) }
}

private func rect(_ e: Element) -> CGRect {
  guard let p = attr(e, "AXPosition"), CFGetTypeID(p) == AXValueGetTypeID(),
    let s = attr(e, "AXSize"), CFGetTypeID(s) == AXValueGetTypeID()
  else { return .zero }
  var point = CGPoint.zero
  var size = CGSize.zero
  guard AXValueGetValue(p as! AXValue, .cgPoint, &point),
    AXValueGetValue(s as! AXValue, .cgSize, &size)
  else { return .zero }
  return CGRect(origin: point, size: size)
}

private func one(_ items: [Element]) throws -> Element {
  guard items.count == 1, let item = items.first else { throw Stop.screen }
  return item
}

private func hit(_ point: CGPoint) -> Element? {
  var target: Element?
  guard
    AXUIElementCopyElementAtPosition(
      AXUIElementCreateSystemWide(), Float(point.x),
      Float(point.y), &target) == .success
  else { return nil }
  return target
}

struct Session: Equatable {
  let window, label, row, editor, button, messages: AXUIElement
  let original: AXUIElement?
  let count: String
  let preview: String
  let existingCopies: Int
}

final class WeChat: ChatUI {
  private let app: NSRunningApplication
  private let root: Element
  private let parentPID = getppid()
  private var actionDeadline: Date?
  private var mayAct: Bool {
    guard let end = actionDeadline else { return false }
    return Date() < end && getppid() == parentPID && parentPID > 1
  }

  init() throws {
    let apps = NSRunningApplication.runningApplications(
      withBundleIdentifier: "com.tencent.xinWeChat")
    guard AXIsProcessTrusted() else { throw Stop.permission }
    guard apps.count == 1, let app = apps.first else { throw Stop.notRunning }
    self.app = app
    root = AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(root, 1)
  }

  private func copies(_ list: Element, _ body: String) -> Int {
    children(list).filter {
      id($0) == "chat_bubble_item_view" && exact(text($0, "AXTitle"), body)
    }.count
  }

  private func mainWindow() throws -> (Element, [Element]) {
    guard !app.isTerminated, let window = related(root, "AXMainWindow"),
      role(window) == "AXWindow", attr(window, "AXMinimized") as? Bool != true
    else { throw Stop.window }
    let ui = nodes(window)
    guard
      !ui.contains(where: {
        ["AXSheet", "AXMenu"].contains(role($0)) || ["sns_list", "search_list"].contains(id($0))
          || attr($0, "AXModal") as? Bool == true
      })
    else { throw Stop.dialog }
    return (window, ui)
  }

  private func row(_ chat: String, in list: Element) throws -> Element {
    let rows = children(list).filter { exact(id($0), "session_item_" + chat) }
    guard rows.count < 2 else { throw Stop.duplicate }
    guard let row = rows.first, rect(list).intersects(rect(row)) else { throw Stop.notListed }
    return row
  }

  // Names only. Message previews in the list are never returned.
  func listed() throws -> [String] {
    let list = try one(try mainWindow().1.filter { id($0) == "session_list" })
    let prefix = "session_item_"
    return children(list).filter { id($0).hasPrefix(prefix) && rect(list).intersects(rect($0)) }
      .map { String(id($0).dropFirst(prefix.count)) }
  }

  // Select one uniquely named, already visible row. Never searches, types or sends.
  func open(_ request: Message) throws -> String {
    func current() throws -> Bool {
      let label = try one(try mainWindow().1.filter { id($0) == "current_chat_name_label" })
      return exact(text(label, "AXValue"), request.chat)
    }
    let (window, ui) = try mainWindow()
    let list = try one(ui.filter { id($0) == "session_list" })
    _ = try row(request.chat, in: list)
    if ui.contains(where: {
      id($0) == "current_chat_name_label" && exact(text($0, "AXValue"), request.chat)
    }) {
      return "already-open"
    }
    do { try activate() } catch { throw Stop.notOpened }
    usleep(700000)  // Allow a full-screen Space transition to finish.
    // Inertial scrolling can move another chat under the pointer. Require the
    // same row at the same place in three consecutive reads before clicking.
    var target = try row(request.chat, in: list)
    var place = rect(target)
    var still = 0
    for _ in 0..<12 where still < 2 {
      usleep(300000)
      let next = try row(request.chat, in: list)
      still = next == target && rect(next) == place ? still + 1 : 0
      target = next
      place = rect(next)
    }
    guard still == 2 else { throw Stop.notOpened }
    let box = place.intersection(rect(list))
    let point = CGPoint(x: box.midX, y: box.midY)
    guard !box.isNull, box.height > 8, related(root, "AXMainWindow") == window,
      try row(request.chat, in: list) == target, app.isActive,
      let move = CGEvent(
        mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: point,
        mouseButton: .left)
    else { throw Stop.notOpened }
    // The chat list follows the real pointer and ignores events posted to the process.
    move.flags = []
    move.post(tap: .cghidEventTap)
    usleep(150000)
    guard var hitElement = hit(point) else { throw Stop.notOpened }
    // The hit may be a label inside the row, but must belong to that exact row.
    for _ in 0..<6 where hitElement != target {
      guard let parent = related(hitElement, "AXParent") else { break }
      hitElement = parent
    }
    // List elements can be reused, so check the name as well as the element.
    guard hitElement == target, exact(id(hitElement), "session_item_" + request.chat),
      rect(target) == place, app.isActive, mayAct,
      let down = CGEvent(
        mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: point,
        mouseButton: .left),
      let up = CGEvent(
        mouseEventSource: nil, mouseType: .leftMouseUp, mouseCursorPosition: point,
        mouseButton: .left)
    else { throw Stop.notOpened }
    for event in [down, up] {
      event.flags = []
      event.setIntegerValueField(.mouseEventClickState, value: 1)
      event.post(tap: .cghidEventTap)
    }
    for _ in 0..<50 {
      usleep(100000)
      if (try? current()) == true { return "opened" }
    }
    throw Stop.notOpened
  }

  // Select only the already open conversation. Never search for, open or switch chats.
  private func capture(_ request: Message, quoted: Bool, filled: Bool) throws -> Session {
    let (window, ui) = try mainWindow()
    func unique(_ key: String) throws -> Element { try one(ui.filter { id($0) == key }) }
    let label = try unique("current_chat_name_label")
    let list = try unique("session_list")
    let messages = try unique("chat_message_list")
    let editor = try unique("chat_input_field")
    guard exact(text(label, "AXValue"), request.chat) else { throw Stop.otherChat }
    guard role(editor) == "AXTextArea",
      enabled(editor), let panel = related(editor, "AXParent")
    else { throw Stop.screen }
    let row = try row(request.chat, in: list)
    let preview = text(row, "AXTitle")
    let marker = preview.precomposedStringWithCompatibilityMapping.lowercased()
    guard !preview.isEmpty else { throw Stop.screen }
    if !filled
      && ["[草稿]", "[draft]", "[下書き]", "【草稿】", "【下書き】", "【draft】"]
        .contains(where: { marker.contains($0) })
    {
      throw Stop.draft
    }
    let siblings = children(panel)
    let button = try one(
      siblings.filter {
        role($0) == "AXButton" && ["发送", "發送", "送信", "Send"].contains(text($0, "AXTitle"))
      })
    var settable = DarwinBoolean(false)
    try validateEditor(
      attr(editor, "AXValue") as? String, attr(button, "AXEnabled") as? Bool,
      filledWith: filled ? request.body : nil)
    guard siblings.contains(editor), siblings.contains(messages),
      AXUIElementIsAttributeSettable(editor, kAXValueAttribute as CFString, &settable) == .success,
      settable.boolValue
    else { throw Stop.draft }
    // Additional children in this panel can be an attachment or an existing quote.
    let extra = siblings.filter {
      $0 != editor && $0 != messages && !["AXButton", "AXGrowArea"].contains(role($0))
    }
    if quoted {
      guard let original = request.quote, extra.count == 1,
        nodes(extra[0]).contains(where: { item in
          role(item) == "AXStaticText"
            && ["AXValue", "AXTitle"].contains(where: { key in
              matchesQuote(text(item, key), original)
            })
        })
      else { throw Stop.quote }
    } else if !extra.isEmpty {
      throw Stop.draft
    }
    var original: Element?
    if let body = request.quote {
      let hits = children(messages).filter {
        id($0) == "chat_bubble_item_view" && exact(text($0, "AXTitle"), body)
      }
      guard hits.count == 1, let match = hits.first, !rect(match).isEmpty,
        rect(messages).contains(rect(match))
      else { throw Stop.quote }
      original = match
    }
    let count =
      ui.first(where: { id($0) == "current_chat_count_label" }).map {
        text($0, "AXValue")
      } ?? ""
    return Session(
      window: window, label: label, row: row, editor: editor, button: button,
      messages: messages, original: original, count: count, preview: preview,
      existingCopies: copies(messages, request.body))
  }

  func inspect(_ request: Message) throws -> Session {
    try capture(request, quoted: false, filled: false)
  }

  func activate() throws {
    actionDeadline = Date(timeIntervalSinceNow: 8)
    guard mayAct else { throw Stop.changed }
    _ = AXUIElementSetAttributeValue(root, kAXFrontmostAttribute as CFString, kCFBooleanTrue)
    for _ in 0..<20 where !app.isActive { usleep(50000) }
    guard app.isActive else { throw Stop.changed }
  }

  private func focused(_ session: Session, _ request: Message) -> Bool {
    !app.isTerminated && app.isActive && getppid() == parentPID && parentPID > 1
      && related(root, "AXMainWindow") == session.window
      && related(root, "AXFocusedWindow") == session.window
      && exact(text(session.label, "AXValue"), request.chat)
      && id(session.row) == "session_item_" + request.chat
  }

  private func verify(_ request: Message, _ session: Session, filled: Bool) throws {
    let current = try capture(request, quoted: request.action == .reply, filled: filled)
    guard current == session, focused(session, request) else { throw Stop.changed }
  }

  // Never post global keyboard input. Only click a hit-tested control in WeChat.
  private func click(_ element: Element, right: Bool, _ session: Session, _ request: Message) throws
  {
    let box = rect(element)
    let point = CGPoint(x: box.midX, y: box.midY)
    let button: CGMouseButton = right ? .right : .left
    guard !box.isEmpty, rect(session.window).contains(box),
      let down = CGEvent(
        mouseEventSource: nil, mouseType: right ? .rightMouseDown : .leftMouseDown,
        mouseCursorPosition: point, mouseButton: button),
      let up = CGEvent(
        mouseEventSource: nil, mouseType: right ? .rightMouseUp : .leftMouseUp,
        mouseCursorPosition: point, mouseButton: button)
    else { throw Stop.changed }
    for event in [down, up] {
      event.flags = []
      event.setIntegerValueField(.mouseEventClickState, value: 1)
    }
    let expected = right ? "" : request.body
    guard let target = hit(point),
      target == element
        || (role(target) == "AXStaticText" && related(target, "AXParent") == element),
      rect(element) == box, focused(session, request),
      let value = attr(session.editor, "AXValue") as? String, exact(value, expected),
      right || (element == session.button && enabled(element)), mayAct
    else { throw Stop.changed }
    down.postToPid(app.processIdentifier)
    up.postToPid(app.processIdentifier)
  }

  private func openMenus(_ source: Element) -> [Element] {
    var roots = children(root).filter { ["AXMenu", "AXWindow"].contains(role($0)) }
    roots += children(source)
    if let focused = related(root, "AXFocusedUIElement") {
      if role(focused) == "AXMenu" { roots.append(focused) }
      if role(focused) == "AXMenuItem", let menu = related(focused, "AXParent") {
        roots.append(menu)
      }
    }
    var found = [Element]()
    for candidate in roots.flatMap({ nodes($0) }) where role(candidate) == "AXMenu" {
      if !found.contains(candidate) { found.append(candidate) }
    }
    return found
  }

  func quote(_ request: Message, _ session: Session) throws {
    guard let source = session.original, openMenus(source).isEmpty, try inspect(request) == session,
      focused(session, request)
    else { throw Stop.quote }
    try click(source, right: true, session, request)
    // Accept only an explicit quote/reply item in the newly opened native menu.
    usleep(300000)
    let menus = openMenus(source)
    guard menus.count == 1, let menu = menus.first else { throw Stop.quote }
    let items = children(menu).filter {
      role($0) == "AXMenuItem" && enabled($0)
        && ["引用", "返信", "引用返信", "Quote", "Reply", "回复", "回覆"].contains(text($0, "AXTitle"))
    }
    guard items.count == 1, let item = items.first, focused(session, request), mayAct,
      AXUIElementPerformAction(item, kAXPressAction as CFString) == .success
    else { throw Stop.quote }
    usleep(250000)
    try verify(request, session, filled: false)
  }

  func insert(_ request: Message, _ session: Session) throws {
    try verify(request, session, filled: false)
    guard let value = attr(session.editor, "AXValue") as? String, value.isEmpty, mayAct,
      AXUIElementSetAttributeValue(
        session.editor, kAXValueAttribute as CFString,
        request.body as CFString) == .success
    else { throw Stop.changed }
    usleep(300000)
  }

  func draft(_ request: Message, stage: String) throws -> String {
    guard request.action == .draft else { throw Stop.invalid }
    if stage == "verify" {
      _ = try capture(request, quoted: false, filled: true)
      return "verified"
    }
    let session = try inspect(request)
    guard session.existingCopies == 0 else { throw Stop.duplicateBody }
    if stage == "check" { return "checked" }
    guard stage == "draft" else { throw Stop.invalid }
    try activate()
    try insert(request, session)
    let after = try capture(request, quoted: false, filled: true)
    guard after.editor == session.editor, after.window == session.window,
      after.existingCopies == session.existingCopies else { throw Stop.changed }
    return "drafted"
  }

  func clickSend(_ request: Message, _ session: Session) throws {
    try verify(request, session, filled: true)
    try click(session.button, right: false, session, request)
  }

  func observed(_ request: Message, _ session: Session) -> Bool {
    // Read only: losing focus after the click must not hide a delivered message.
    for _ in 0..<40 {
      usleep(150000)
      guard !app.isTerminated, exact(text(session.label, "AXValue"), request.chat) else {
        return false
      }
      if let value = attr(session.editor, "AXValue") as? String, value.isEmpty,
        copies(session.messages, request.body) > session.existingCopies
      {
        return true
      }
    }
    return false
  }
}
