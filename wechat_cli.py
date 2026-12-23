"""WeChat message search and opt-in Mac messaging."""

import argparse
import getpass
import heapq
import json
import os
import re
import subprocess
import sys
import warnings
from datetime import datetime
from pathlib import Path

from chat_filters import TOPICS, matches_topic, normalize
from chat_history import history_message, read_history

ROOT = Path(__file__).resolve().parent
# Header dates are parsed separately from message bodies. Never normalize
# the original body or sender just to make a search match.
STAMP = re.compile(
    r"(?P<year>\d{4})(?:年|(?P<sep>[-/]))(?P<month>\d{1,2})"
    r"(?(sep)(?P=sep)|月)(?P<day>\d{1,2})(?(sep)\s+|日\s*)"
    r"(?:(?P<period>午前|午後|上午|下午|am|pm)\s*)?"
    r"(?P<hour>\d{1,2}):(?P<minute>\d{2})(?::(?P<second>\d{2}))?"
)
DATE_LIKE = re.compile(
    r"\d{4}(?:年\d{1,2}月\d{1,2}日|[-/]\d{1,2}[-/]\d{1,2})\s*(?:(?:午[前後]|[上下]午|am|pm)\s*)?\d{1,2}:[a-z0-9:]*"
)
QUOTE_START = re.compile(r"\r?\n[ \t]*(?:引用[ \t:：]|>[ \t])")
CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def timestamp(match):
    year, month, day, hour, minute, second = (
        int(match[name] or 0) for name in ("year", "month", "day", "hour", "minute", "second")
    )
    if match["period"]:
        if not 1 <= hour <= 12:
            raise ValueError("invalid 12-hour time")
        hour = hour % 12 + (12 if match["period"] in ("午後", "下午", "pm") else 0)
    return datetime(year, month, day, hour, minute, second)


def parse(raw):
    lines = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    start = 0
    current = None
    for i, line in enumerate(lines):
        if not line.strip() or not line.lstrip()[0].isdigit():
            continue
        value = normalize(line.strip())
        match = STAMP.fullmatch(value)
        if not match:
            # A dated sentence in the body is not a transcript header.
            if DATE_LIKE.fullmatch(value):
                raise ValueError(f"{i + 1}行目の日時を確認してください")
            continue
        if i <= start or not lines[i - 1].strip():
            raise ValueError(f"{i + 1}行目の日時の直前に送信者が必要です")
        body = "\n".join(lines[start : i - 1]).strip()
        if current:
            if not body:
                raise ValueError(f"{i}行目の前の本文が空です")
            yield dict(**current, text=body)
        elif body:
            raise ValueError("先頭に余分な行があります。送信者からコピーしてください")
        try:
            dt = timestamp(match)
        except ValueError:
            raise ValueError(f"{i + 1}行目の日付・時刻が無効です") from None
        current = {"time": dt.isoformat(" "), "sender": lines[i - 1].strip()}
        start = i + 1
    if not current:
        raise ValueError(
            "送信者・日時・本文を改行で区切ってください。本文だけなら --lines を指定してください"
        )
    body = "\n".join(lines[start:]).strip()
    if not body:
        raise ValueError("最後の本文が空です")
    yield dict(**current, text=body)


def nonempty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("空の検索条件は使えません")
    return value


def parse_since(value):
    value = normalize(value.strip())
    try:
        if re.fullmatch(r"\d{1,2}:\d{2}", value):
            return datetime.strptime(value, "%H:%M").time()
        if re.fullmatch(r"\d{4}-\d\d-\d\d(?:[ t]\d\d:\d\d)?", value):
            return datetime.fromisoformat(value)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("HH:MM または YYYY-MM-DD HH:MM で指定してください")


def parse_before(value):
    when = parse_since(value)
    if not isinstance(when, datetime):
        raise argparse.ArgumentTypeError("終了日の指定には日付が必要です")
    return when


def arguments(messaging=True):
    examples = "例  %(prog)s --demo --summary   /   %(prog)s --topics"
    if messaging:
        examples += "\n下書き %(prog)s draft --help  /  送信・引用返信（毎回本人確認） %(prog)s send --help  /  %(prog)s reply --help"
    p = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="WeChatのメッセージを手元で検索。全体検索はMac版WeChatの検索欄を使います。",
        allow_abbrev=False,
        add_help=False,
        epilog=examples,
    )
    p.add_argument("-h", "--help", action="help", help="このヘルプを表示")
    src = p.add_argument_group("入力を1つ選択").add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--all-chats", action="store_true", help="Mac版WeChatの全体検索を開く（結果はWeChatに表示）"
    )
    src.add_argument("--topics", action="store_true", help="検索できる分類を一覧表示")
    src.add_argument("--demo", action="store_true", help="架空の会話で試す")
    src.add_argument(
        "--history", metavar="PATH", type=nonempty, help="保存済みの複数チャットを横断検索"
    )
    src.add_argument("--stdin", action="store_true", help="UTF-8の標準入力")
    src.add_argument("--clipboard", action="store_true", help="Macのコピー内容")
    src.add_argument(
        "--visible", metavar="NAME", type=nonempty, help="Macの選択中の会話名（実験機能）"
    )
    p.add_argument("--lines", action="store_true", help="日時のないテキストを1行ずつ検索")
    p.add_argument(
        "--summary", action="store_true", help="本文や名前を出さずに分類ごとの件数を表示"
    )
    select = p.add_argument_group("絞り込み（すべての条件に一致）")
    select.add_argument(
        "--messages",
        action="store_true",
        help="全体検索の履歴から会話名・送信者・日時・本文を一覧取得（Mac）",
    )
    select.add_argument(
        "--literal", action="store_true", help="履歴検索結果の本文に検索語を含むものだけを残す"
    )
    select.add_argument(
        "--expand", action="store_true", help="Macの履歴候補で「すべて表示」をクリック"
    )
    select.add_argument("--chat", type=nonempty, help="履歴の会話名を部分一致で絞る")
    select.add_argument("--ask", action="store_true", help="検索語を非表示で入力（端末のみ）")
    select.add_argument(
        "--before", type=parse_before, metavar="WHEN", help="指定した日付・日時より前"
    )
    select.add_argument(
        "--topic",
        choices=TOPICS,
        action="append",
        metavar="TOPIC",
        help="分類名で検索。複数指定はすべてに一致",
    )
    select.add_argument(
        "-q",
        "--contains",
        type=nonempty,
        action="append",
        metavar="TEXT",
        help="本文の部分一致。複数指定はすべてに一致",
    )
    select.add_argument(
        "--no-quotes",
        action="store_true",
        help="改行後の引用部分を本文・トピック検索から除外（表示は原文）",
    )
    sender = select.add_mutually_exclusive_group()
    sender.add_argument("-s", "--sender", type=nonempty, metavar="NAME", help="送信者の部分一致")
    sender.add_argument(
        "--exact-sender", type=nonempty, metavar="NAME", help="送信者の完全一致（表記を正規化）"
    )
    select.add_argument(
        "--since", type=parse_since, metavar="WHEN", help="毎日の HH:MM または指定日時以降"
    )
    select.add_argument(
        "-n", "--last", type=int, metavar="N", help="一致した末尾N件（履歴は日時順、ほかは入力順）"
    )
    p.add_argument("--json", action="store_true", help="処理用のJSONを出力")
    a = p.parse_args()
    if a.topics and any(
        (
            a.lines,
            a.summary,
            a.ask,
            a.chat,
            a.before,
            a.topic,
            a.contains,
            a.no_quotes,
            a.sender,
            a.exact_sender,
            a.since,
            a.last is not None,
        )
    ):
        p.error("--topics は単独または --json と一緒に指定してください")
    if a.literal and not a.messages:
        p.error("--literal は --all-chats --messages と一緒に使ってください")
    if a.messages and not a.all_chats:
        p.error("--messages は --all-chats と一緒に使ってください")
    if a.expand and not a.all_chats:
        p.error("--expand は --all-chats 専用です")
    if (
        a.all_chats
        and not a.messages
        and (
            a.lines
            or a.topic
            or a.no_quotes
            or a.chat
            or a.before
            or a.since
            or a.sender
            or a.exact_sender
            or a.last is not None
        )
    ):
        p.error("全体検索のメッセージを絞り込む場合は --messages を指定してください")
    if a.all_chats and len(a.contains or []) + int(a.ask) != 1:
        p.error("--all-chats は -q 1つまたは --ask と一緒に指定してください")
    if a.chat and not (a.history or a.messages):
        p.error("--chat は --history または --all-chats --messages と一緒に指定してください")
    if a.before and (a.lines or a.visible):
        p.error("--before には送信日時が必要です")
    if a.before and isinstance(a.since, datetime) and a.before <= a.since:
        p.error("--before は --since より後の日時にしてください")
    if a.history and not any(
        (
            a.ask,
            a.contains,
            a.topic,
            a.summary,
            a.chat,
            a.sender,
            a.exact_sender,
            a.since,
            a.before,
            a.last is not None,
        )
    ):
        p.error("履歴の検索条件を指定してください。件数だけなら --summary を使えます")
    if a.lines and not (a.stdin or a.clipboard):
        p.error("--lines は --stdin または --clipboard と一緒に指定してください")
    if a.lines and a.no_quotes:
        p.error("--lines では複数行にまたがる引用を判定できません")
    if a.lines and (a.since is not None or a.sender or a.exact_sender):
        p.error("--lines では送信者・日時を指定できません")
    if a.topic and "other" in a.topic and len(set(a.topic)) > 1:
        p.error("other と他の分類は併用できません")
    if a.last is not None and a.last < 1:
        p.error("件数は1以上です")
    if a.visible and (a.sender or a.exact_sender or a.since is not None):
        p.error("画面からは送信者・時刻を特定できません")
    if a.ask:
        if not sys.stdin.isatty() or a.stdin:
            p.error("--ask は対話端末で使用してください。--stdin と併用できません")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                query = getpass.getpass("検索語（非表示）> ")
        except (EOFError, KeyboardInterrupt, OSError, getpass.GetPassWarning):
            p.error("検索語を読み取れませんでした")
        if not query.strip():
            p.error("空の検索条件は使えません")
        a.contains = [*(a.contains or []), query]
    if a.all_chats and (
        len(a.contains[0]) > 200 or any(not ch.isprintable() and ch != "　" for ch in a.contains[0])
    ):
        p.error("WeChatの検索語は改行・制御文字のない200文字以内にしてください")
    return p, a


def open_global_search(args):
    if sys.platform != "darwin":
        raise ValueError("全体検索はMac専用です。保存した履歴には --history を使えます")
    exe = ROOT / "wxread"
    if not exe.is_file():
        raise ValueError("先に make を実行してください")
    # Keep the query out of the helper's argument list and the system clipboard.
    command = [str(exe), "--global-search", "--stdin"]
    if args.messages:
        command.append("--messages")
    elif args.expand:
        command.append("--expand")
    labels = args.json and not args.summary and not args.messages
    if labels:
        command.append("--labels")
    started = datetime.now().date()
    result = subprocess.run(
        command,
        input=args.contains[0].encode("utf-8"),
        stdout=subprocess.PIPE,
        timeout=240 if args.messages else 15,
        check=False,
    )
    if result.returncode == 2:
        return 2
    if result.returncode:
        raise ValueError("WeChatの検索欄を確認できません。make で更新してください")
    try:
        native = json.loads(result.stdout)
    except ValueError:
        raise ValueError("読み取りツールを make で更新してください") from None
    if args.messages:
        if started != datetime.now().date():
            raise ValueError("日付が変わりました。日時を正しく読むため再実行してください")
        return display_native_messages(native, args)
    if not isinstance(native, dict) or native.get("view") not in ("sidebar", "history"):
        raise ValueError("検索画面を確認できません")
    if args.expand and native["view"] != "history":
        raise ValueError("履歴の専用画面を確認できません")
    count = native.get("visibleRows")
    if count is not None and (type(count) is not int or count < 1):
        raise ValueError("表示件数を確認できません")
    # Build an allowlisted result. A summary must never include labels, even
    # when running with an older or incompatible helper.
    data = {
        "scope": "all-chats",
        "historyComplete": False,
        "view": native["view"],
        "visibleRows": count,
    }
    if labels and count is not None:
        items = native.get("labels")
        if (
            not isinstance(items, list)
            or len(items) != count
            or not all(isinstance(x, str) and x.strip() for x in items)
        ):
            raise ValueError("検索候補を確認できません")
        data["labels"] = items
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        if not args.summary:
            print(
                "WeChatの履歴検索画面で確認できます。"
                if data["view"] == "history"
                else "WeChatの「チャット履歴」で確認できます。「すべて表示」があれば続きも見られます。"
            )
        if count is None:
            print("候補の件数を取得できません。WeChat上で確認してください。")
        else:
            print(f"表示中の履歴候補 {count}件（画面から確認できた行数のみ）")
    return 0


def read_input(a, demo_file="messages.txt"):
    if a.visible or a.clipboard:
        if sys.platform != "darwin":
            raise ValueError("Mac専用です。他の環境では --stdin または --demo を使ってください")
        if a.visible:
            exe = ROOT / "wxread"
            if not exe.is_file():
                raise ValueError("先に make を実行してください")
            result = subprocess.check_output([str(exe), a.visible], timeout=15)
            try:
                texts = json.loads(result)
            except ValueError:
                raise ValueError(
                    "画面の読み取りに失敗しました。--clipboard をお試しください"
                ) from None
            if (
                not isinstance(texts, list)
                or not texts
                or not all(isinstance(t, str) and t.strip() for t in texts)
            ):
                raise ValueError("画面の読み取り結果が不正です。--clipboard をお試しください")
            return [{"text": t} for t in texts]
        data = subprocess.check_output(["/usr/bin/pbpaste"], timeout=10)
    elif a.history:
        return read_history(a.history, parse)
    elif a.demo:
        data = (ROOT / demo_file).read_bytes()
    else:
        data = sys.stdin.buffer.read()
    raw = data.decode("utf-8-sig")
    if a.lines:
        rows = [{"text": line} for line in raw.splitlines() if line.strip()]
        if not rows:
            raise ValueError("検索する本文がありません")
        return rows
    return list(parse(raw))


def searchable_text(row, a):
    body = row["text"]
    if a.no_quotes:
        body = QUOTE_START.split(body, maxsplit=1)[0]
    return normalize(body)


def select_rows(rows, a):
    sender = normalize(a.sender or a.exact_sender or "")
    queries = [normalize(q) for q in (a.contains or [])]
    # Native search also returns orthographic variants. Keep its matches
    # unless the caller requests a literal match or excludes quoted text.
    if a.messages and not (a.no_quotes or a.literal):
        queries = []
    chat = normalize(a.chat or "")
    for row in rows:
        if chat and chat not in normalize(row["chat"]):
            continue
        if sender:
            name = normalize(row["sender"])
            if sender not in name or (a.exact_sender and name != sender):
                continue
        if a.before is not None or a.since is not None:
            dt = datetime.fromisoformat(row["time"])
            if a.before and dt >= a.before:
                continue
            if (
                a.since is not None
                and (dt if isinstance(a.since, datetime) else dt.time()) < a.since
            ):
                continue
        text = searchable_text(row, a)
        if all(q in text for q in queries) and all(
            matches_topic(text, key) for key in a.topic or []
        ):
            yield row


def topic_counts(rows, a):
    counts = dict.fromkeys(TOPICS, 0)
    total = 0
    for row in rows:
        total += 1
        text = searchable_text(row, a)
        matches = [key for key in TOPICS if key != "other" and matches_topic(text, key)]
        for key in matches or ["other"]:
            counts[key] += 1
    return total, counts


def display_native_messages(native, args):
    if not isinstance(native, dict) or native.get("view") != "messages":
        raise ValueError("履歴の本文を取得できません。make で読み取りツールを更新してください")
    if not isinstance(native.get("messages"), list) or type(native.get("partial")) is not bool:
        raise ValueError("履歴の取得状況を確認できません")
    skipped = native.get("skipped")
    if type(skipped) is not int or skipped < 0:
        raise ValueError("履歴の未取得件数を確認できません")
    rows = []
    today = datetime.now().date()
    for item in native["messages"]:
        # Neither arbitrary accessibility attributes nor search snippets belong
        # in the result. Keep only fields verified for a single message.
        try:
            rows.append(history_message(item, today))
        except (TypeError, ValueError):
            skipped += 1
    partial = native["partial"] or bool(skipped)
    subset = ordered(select_rows(rows, args), args)
    if not args.json:
        print(
            "Mac上の検索結果です。送信者名は文字認識のため読み違いがあり得ます。", file=sys.stderr
        )
        if partial:
            reason = (
                f"読み取れない行が{skipped}件ありました。"
                if skipped
                else "未確認のページがあります。"
            )
            print("取得は一部です。" + reason, file=sys.stderr)
    count = display(subset, args, {"partial": partial, "skipped": skipped, "senderSource": "ocr"})
    if partial:
        return 3
    return 0 if count else 1


def display(rows, a, coverage=None):
    scope = "history" if a.history else "visible" if a.visible else "lines" if a.lines else "input"
    result = {"scope": scope, "historyComplete": False}
    if coverage is not None:
        result.update(scope="all-chats", **coverage)
    if a.summary:
        total, counts = topic_counts(rows, a)
        if a.json:
            print(json.dumps({**result, "total": total, "topics": counts}))
        else:
            print(f"対象 {total}件  ·  分類は重複あり")
            for key, count in counts.items():
                if count:
                    print(f"{count:>4}  {key:<10} {TOPICS[key]}")
        return total
    if a.json:
        print(json.dumps({**result, "messages": rows}, ensure_ascii=False))
        return len(rows)
    tty = sys.stdout.isatty()
    color = tty and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
    if tty:
        if not rows:
            print("一致するメッセージはありません。条件を減らしてお試しください。", file=sys.stderr)
            return 0
        order = "日時順" if a.history or a.messages else "入力順"
        print(f"{Path(sys.argv[0]).name}  ·  {len(rows)}件を表示  ·  {order}")
    for row in rows:
        if tty:
            print()
        if "chat" in row:
            print("【" + CONTROLS.sub("", row["chat"]) + "】")
        if "time" in row:
            sender = CONTROLS.sub("", row["sender"])
            if color:
                print(f"\033[36m{row['time']}\033[0m  \033[1m{sender}\033[0m")
            else:
                print(row["time"], sender)
        print(CONTROLS.sub("", row["text"]))
    return len(rows)


def ordered(rows, args):
    if args.history or args.messages:
        if args.last:
            # Break timestamp ties with input order, retaining duplicate messages.
            latest = heapq.nlargest(
                args.last, enumerate(rows), key=lambda pair: (pair[1]["time"], pair[0])
            )
            return [row for _, row in reversed(latest)]
        if args.summary:
            return rows
        return sorted(rows, key=lambda row: row["time"])
    selected = list(rows)
    return selected[-args.last :] if args.last else selected


def main(demo_file="messages.txt"):
    messaging = demo_file == "messages.txt"
    if messaging and len(sys.argv) > 1 and sys.argv[1] in ("send", "reply", "open", "chats", "draft"):
        from compose import compose

        return compose(sys.argv[1:])
    parser, args = arguments(messaging)
    if args.topics:
        if args.json:
            print(json.dumps(TOPICS, ensure_ascii=False))
        else:
            for key, title in TOPICS.items():
                print(f"{key:<10} {title}")
        return 0
    try:
        if args.all_chats:
            return open_global_search(args)
        rows = select_rows(read_input(args, demo_file), args)
        return 0 if display(ordered(rows, args), args) else 1
    except subprocess.TimeoutExpired:
        if args.all_chats:
            parser.error("検索欄を確認できません。WeChatの画面を確認してください")
        parser.error("取得がタイムアウトしました。--stdin をお試しください")
    except subprocess.CalledProcessError as error:
        # wxread already writes a specific, actionable error to stderr.
        if args.visible and error.returncode == 2:
            return 2
        parser.error("取得できませんでした。--stdin をお試しください")
    except OSError:
        parser.error("入力を読み取れません。ファイルや実行権限を確認してください")
    except UnicodeError:
        parser.error("入力にはUTF-8を使ってください")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
