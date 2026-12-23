"""Bridge for one user-reviewed WeChat message. No sending via CLI flags alone."""

import json
import subprocess
import sys
import unicodedata
from pathlib import Path

HELP = """wechat-cli send|reply [--dry-run | --check] [--text-quote]

  chats  左の会話一覧に見えている会話名を表示（本文は出しません）
  open   {"chat":"読書会"}  一覧に見えている会話を開く（入力・送信なし）

Macの選択中の会話に1件だけ送信。標準入力からUTF-8のJSONを1件読みます。
  send   {"chat":"読書会","text":"18時に着きます"}
  reply  {"chat":"読書会","quote":"何時に着く？","text":"18時に着きます"}

--dry-run     形式だけ確認（WeChatへのアクセスなし）
--check       画面・宛先・返信元を照合するだけ（入力・送信なし）
--text-quote  reply専用。WeChatの引用機能の代わりに原文を本文に含める

実行にはMacの確認画面での承認と本人認証が毎回必要です。自動再送しません。
詳細 docs/messaging.md"""


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def payload(mode, source):
    data = source.read(16385)
    if len(data) > 16384:
        raise ValueError
    item = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys)
    keys = {"open": ["chat"], "send": ["chat", "text"], "draft": ["chat", "text"]}.get(mode, ["chat", "text", "quote"])
    if not isinstance(item, dict) or set(item) != set(keys):
        raise ValueError
    for key, limit in zip(keys, (100, 500, 300)):
        value = item[key]
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError
        if key == "chat" and value != value.strip():
            raise ValueError
        for ch in value:
            if ch == "\n" and key != "chat":
                continue
            if unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp"):
                raise ValueError
    # NUL is prohibited in all fields. Neither argv nor diagnostics contain the message.
    return b"\0".join(item[key].encode("utf-8") for key in keys)


def compose(args):
    mode, *opts = args
    if opts in (["-h"], ["--help"]):
        if mode == "draft":
            print("""wechat-cli draft [--dry-run | --check | --verify]
標準入力に {"chat":"読書会","text":"ありがとうございます！"} を渡します。
選択中の会話の空欄にのみ入力し、全文を照合して未送信で終了します。
--dry-run は形式確認、--check は空欄確認、--verify は既存本文との一致確認です。""")
        else:
            print(HELP)
        return 0
    allowed = set() if mode in ("chats", "open") else {"--check", "--dry-run"}
    if mode == "draft":
        allowed.add("--verify")
        if len(opts) > 1:
            return 2
    if mode == "reply":
        allowed.add("--text-quote")
    if (
        mode not in ("send", "reply", "open", "chats", "draft")
        or len(opts) != len(set(opts))
        or set(opts) - allowed
        or {"--check", "--dry-run"} <= set(opts)
    ):
        print("オプションが不正です。各コマンドの --help を確認してください。", file=sys.stderr)
        return 2
    try:
        data = b"" if mode == "chats" else payload(mode, sys.stdin.buffer)
    except (ValueError, OSError, RecursionError):
        print("入力を確認してください。各コマンドの --help でJSON形式を表示できます。", file=sys.stderr)
        return 2
    if "--dry-run" in opts:
        print('{"status":"validated"}')
        return 0
    helper = Path(__file__).resolve().with_name("wxcompose")
    if sys.platform != "darwin" or not helper.is_file():
        print("Macで make を実行してからお使いください。", file=sys.stderr)
        return 2
    action = "text-reply" if "--text-quote" in opts else mode
    stage = "open" if mode == "open" else "check" if "--check" in opts else "review"
    if mode == "draft":
        stage = opts[0][2:] if opts else "draft"
    command = [str(helper), "chats"] if mode == "chats" else [str(helper), action, stage]
    try:
        result = subprocess.run(command, input=data, timeout=155)
    except OSError:
        print("wxcompose を起動できません。", file=sys.stderr)
        return 2
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        result = None
    if result is not None and result.returncode in (0, 2, 4, 5):
        return result.returncode
    print("中断しました。再実行せずWeChatで結果を確認してください。", file=sys.stderr)
    return 5
