"""Read user-selected local transcripts without creating an index or logging their contents."""

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from unicodedata import normalize as unicode_normalize

ROOT = Path(__file__).resolve().parent
FORMATS = {".txt", ".json", ".jsonl"}


def _files(path):
    if path.is_symlink():
        raise ValueError("履歴のリンクは読み込めません。実ファイルを指定してください")
    path = path.resolve(strict=True)
    if (
        path == ROOT
        or ROOT in path.parents
        or any((parent / ".git").exists() for parent in path.parents)
    ):
        raise ValueError("履歴はリポジトリの外に置いてください")
    if path.is_file() and path.suffix.lower() in FORMATS:
        yield path, path.stem
        return
    if not path.is_dir() or path in (Path.home(), Path(path.anchor)):
        raise ValueError("履歴専用のフォルダか対応ファイルを指定してください")

    def onerror(error):
        raise error

    for parent, folders, files in os.walk(path, onerror=onerror, followlinks=False):
        directory = Path(parent)
        if directory == ROOT or ".git" in folders or ".git" in files:
            raise ValueError("Git管理下のフォルダを履歴の保存先にしないでください")
        folders[:] = sorted(name for name in folders if not name.startswith("."))
        if any((directory / name).is_symlink() for name in folders):
            raise ValueError("履歴フォルダにはリンクを含めないでください")
        for name in sorted(files):
            item = directory / name
            if name.startswith(".") or item.suffix.lower() not in FORMATS:
                continue
            if item.is_symlink() or not item.is_file():
                raise ValueError("履歴フォルダには通常のファイルを入れてください")
            yield item, item.relative_to(path).with_suffix("").as_posix()


def _record(item, fallback=None, *, precision="seconds"):
    if not isinstance(item, dict):
        raise TypeError
    row = {key: item.get(key) for key in ("time", "sender", "text")}
    row["chat"] = item.get("chat", fallback)
    for value in row.values():
        if not isinstance(value, str) or not value.strip():
            raise ValueError
        value.encode("utf-8")
    if any(c in row["chat"] or c in row["sender"] for c in "\n\r"):
        raise ValueError
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?", row["time"]):
        raise ValueError
    row["time"] = datetime.fromisoformat(row["time"]).isoformat(" ", timespec=precision)
    return row


# Match from the *end* of the accessibility title. A time inside a message
# must not become its delivery time. Match the visible header independently.
LIVE_STAMP = re.compile(
    r" (?:(?:(?:(?P<year>[0-9]{4})年)?(?P<month>[0-9]{1,2})月(?P<day>[0-9]{1,2})日"
    r"|(?P<relative>今天|昨天|今日|昨日|Today|Yesterday)"
    r"|(?:星期|周|週)(?P<weekday>[一二三四五六日天]))\s+)?"
    r"(?P<hour>[0-9]{1,2}):(?P<minute>[0-9]{2})\Z",
    re.IGNORECASE,
)


def history_message(item, today):
    """Join one history bubble to its rendered sender and time, at minute precision."""
    if not isinstance(item, dict):
        raise TypeError
    title, stamp = item.get("title"), item.get("stamp")
    if not isinstance(title, str) or not isinstance(stamp, str):
        raise TypeError
    match = LIVE_STAMP.search(title)
    if not match or "".join(unicode_normalize("NFKC", stamp).split()) != "".join(
        unicode_normalize("NFKC", match[0]).split()
    ):
        raise ValueError
    day = today
    if match["month"]:
        day = today.replace(
            year=int(match["year"] or today.year),
            month=int(match["month"]),
            day=int(match["day"]),
        )
    elif (match["relative"] or "").lower() in ("昨天", "昨日", "yesterday"):
        day -= timedelta(days=1)
    elif match["weekday"]:
        weekday = "一二三四五六日天".index(match["weekday"])
        day -= timedelta(days=(today.weekday() - min(weekday, 6)) % 7 or 7)
    if day > today:
        raise ValueError
    time = datetime(day.year, day.month, day.day, int(match["hour"]), int(match["minute"]))
    return _record(
        {
            "time": time.isoformat(" ", timespec="minutes"),
            "sender": item.get("sender"),
            "chat": item.get("chat"),
            "text": title[: match.start()],
        },
        precision="minutes",
    )


def _read(stream, ext, chat, parse):
    if ext == ".txt":
        for row in parse(stream.read()):
            yield {**row, "chat": chat}
    elif ext == ".jsonl":
        for line in stream:
            if line.strip():
                yield _record(json.loads(line), chat)
    else:
        data = json.load(stream)
        if isinstance(data, dict):
            data = data.get("messages")
        if not isinstance(data, list):
            raise ValueError
        for item in data:
            yield _record(item, chat)


def read_history(directory, parse):
    found = False
    try:
        source = Path(directory).expanduser()
    except RuntimeError:
        raise ValueError("履歴のパスを確認してください") from None
    for index, (path, chat) in enumerate(_files(source), 1):
        found = True
        try:
            with path.open(encoding="utf-8-sig") as stream:
                yield from _read(stream, path.suffix.lower(), chat, parse)
        except (TypeError, ValueError, RecursionError, OSError):
            # An exception from a parser or the filesystem can include private text.
            raise ValueError(
                f"履歴の{index}番目のファイルを読めません。UTF-8とメッセージ形式を確認してください"
            ) from None
    if not found:
        raise ValueError("履歴ファイルがありません。対応形式は .txt / .json / .jsonl です")
