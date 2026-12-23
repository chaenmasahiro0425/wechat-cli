import Cocoa

do {
  let args = CommandLine.arguments
  if args.count == 2, args[1] == "chats" {
    for name in try WeChat().listed() { print(name) }
    exit(0)
  }
  guard args.count == 3, let action = Action(rawValue: args[1]),
    (action == .draft ? ["draft", "check", "verify"]
      : action == .open ? ["open"] : ["check", "review"]).contains(args[2])
  else { throw Stop.invalid }
  let input = FileHandle.standardInput.readDataToEndOfFile()
  let message = try Message(action, input)
  // Serialize invocations of this binary. No lock file or request is persisted.
  let fd = open(args[0], O_RDONLY)
  guard fd >= 0, flock(fd, LOCK_EX | LOCK_NB) == 0 else { throw Stop.changed }
  defer { close(fd) }
  if action == .open {
    print("{\"status\":\"" + (try WeChat().open(message)) + "\"}")
    exit(0)
  }
  if action == .draft {
    let status = try WeChat().draft(message, stage: args[2])
    print("{\"status\":\"" + status + "\"}")
    exit(0)
  }
  let result = try deliver(
    message, checkOnly: args[2] == "check", ui: try WeChat(), review: MacReview())
  print("{\"status\":\"" + result + "\"}")
} catch {
  let reason = error as? Stop ?? .changed
  fputs(reason.message + "\n", stderr)
  if reason == .changed || reason == .quote {
    fputs("下書きや引用が入力欄に残っていないか確認してください。\n", stderr)
  }
  exit(reason == .unknown ? 5 : reason == .cancelled ? 4 : 2)
}
