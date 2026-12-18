"""Read user-selected local transcripts without creating an index or logging their contents."""

import json
import os
import re
from datetime import datetime
from pathlib import Path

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


def _record(item, fallback):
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
    row["time"] = datetime.fromisoformat(row["time"]).isoformat(" ")
    return row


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
