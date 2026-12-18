"""Local, read-only WeChat message search."""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from chat_filters import TOPICS, matches_topic, normalize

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


def arguments():
    p = argparse.ArgumentParser(
        description="WeChatのメッセージを手元で検索。本文を送信・保存しません。",
        allow_abbrev=False,
        add_help=False,
        epilog="例  %(prog)s --demo --summary   /   %(prog)s --topics",
    )
    p.add_argument("-h", "--help", action="help", help="このヘルプを表示")
    src = p.add_argument_group("入力を1つ選択").add_mutually_exclusive_group(required=True)
    src.add_argument("--topics", action="store_true", help="検索できる分類を一覧表示")
    src.add_argument("--demo", action="store_true", help="架空の会話で試す")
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
    select.add_argument("-n", "--last", type=int, metavar="N", help="一致した末尾N件を入力順に表示")
    p.add_argument("--json", action="store_true", help="処理用のJSONを出力")
    a = p.parse_args()
    if a.topics and any(
        (
            a.lines,
            a.summary,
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
    return p, a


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
    for row in rows:
        if sender:
            name = normalize(row["sender"])
            if sender not in name or (a.exact_sender and name != sender):
                continue
        if a.since is not None:
            dt = datetime.fromisoformat(row["time"])
            if (dt if isinstance(a.since, datetime) else dt.time()) < a.since:
                continue
        text = searchable_text(row, a)
        if all(q in text for q in queries) and all(
            matches_topic(text, key) for key in a.topic or []
        ):
            yield row


def topic_counts(rows, a):
    counts = dict.fromkeys(TOPICS, 0)
    for row in rows:
        text = searchable_text(row, a)
        matches = [key for key in TOPICS if key != "other" and matches_topic(text, key)]
        for key in matches or ["other"]:
            counts[key] += 1
    return counts


def display(rows, a):
    scope = "visible" if a.visible else "lines" if a.lines else "input"
    result = {"scope": scope, "historyComplete": False}
    if a.summary:
        counts = topic_counts(rows, a)
        if a.json:
            print(json.dumps({**result, "total": len(rows), "topics": counts}))
        else:
            print(f"対象 {len(rows)}件  ·  分類は重複あり")
            for key, count in counts.items():
                if count:
                    print(f"{count:>4}  {key:<10} {TOPICS[key]}")
        return
    if a.json:
        print(json.dumps({**result, "messages": rows}, ensure_ascii=False))
        return
    tty = sys.stdout.isatty()
    color = tty and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
    if tty:
        if not rows:
            print("一致するメッセージはありません。条件を減らしてお試しください。", file=sys.stderr)
            return
        print(f"{Path(sys.argv[0]).name}  ·  {len(rows)}件を表示  ·  入力順")
    for row in rows:
        if tty:
            print()
        if "time" in row:
            sender = CONTROLS.sub("", row["sender"])
            if color:
                print(f"\033[36m{row['time']}\033[0m  \033[1m{sender}\033[0m")
            else:
                print(row["time"], sender)
        print(CONTROLS.sub("", row["text"]))


def main(demo_file="messages.txt"):
    parser, args = arguments()
    if args.topics:
        if args.json:
            print(json.dumps(TOPICS, ensure_ascii=False))
        else:
            for key, title in TOPICS.items():
                print(f"{key:<10} {title}")
        return 0
    try:
        rows = list(select_rows(read_input(args, demo_file), args))
    except subprocess.TimeoutExpired:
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
    if args.last:
        rows = rows[-args.last :]
    display(rows, args)
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
