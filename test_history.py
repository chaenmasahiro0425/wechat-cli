"""Use only invented transcripts in a temporary directory outside the checkout."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import wechat_cli as app
from test_search import search


def record(chat="Book club", text="LUNCH at noon", time="2024-03-01 12:00"):
    return {"chat": chat, "time": time, "sender": "Mina", "text": text}


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.args = ("--history", str(self.root))
        (self.root / "reading").mkdir()
        (self.root / "reading" / "Spring.txt").write_text(
            "\ufeffＭｉｎａ\r\n2024年3月1日 午後2:15\r\nＬｕｎｃｈ\r\nBring a book.\r\n"
            "Kai\n2024-03-02 08:30\nHello\n引用 Mina: lunch",
            encoding="utf-8",
        )
        (self.root / "archive.jsonl").write_text(
            "\n".join(json.dumps(m) for m in [record(), record(), record("Film club", "Movie")]),
            encoding="utf-8",
        )
        (self.root / "Dinner.json").write_text(
            json.dumps(
                {"messages": [{"time": "2022-08-02T20:10:30", "sender": "Noa", "text": "Lunch?"}]}
            ),
            encoding="utf-8",
        )

    def get(self, *args, status=0):
        return json.loads(search(*self.args, "--json", *args, status=status))

    def test_cross_chat_order_and_duplicates(self):
        data = self.get("-q", "lunch")
        self.assertEqual(data["scope"], "history")
        self.assertFalse(data["historyComplete"])
        rows = data["messages"]
        self.assertEqual(
            [r["chat"] for r in rows],
            ["Dinner", "Book club", "Book club", "reading/Spring", "reading/Spring"],
        )
        self.assertEqual(rows[1], rows[2])
        self.assertEqual(rows[3]["text"], "Ｌｕｎｃｈ\nBring a book.")
        self.assertEqual(self.get("-q", "lunch", "-n", "2")["messages"], rows[-2:])
        self.assertEqual(self.get("-n", "4")["messages"], self.get("-n", "99")["messages"][-4:])
        self.assertIn("【Dinner】", search(*self.args, "-q", "Lunch?"))

    def test_filters_before_limit(self):
        rows = self.get(
            "--since",
            "2024-03-01",
            "--before",
            "2024-03-02",
            "--exact-sender",
            "mina",
            "--topic",
            "social",
            "-q",
            "lunch",
            "-n",
            "1",
        )["messages"]
        self.assertEqual([m["chat"] for m in rows], ["reading/Spring"])
        self.assertEqual(
            len(self.get("--chat", "ＳＰＲＩＮＧ", "--no-quotes", "-q", "lunch")["messages"]), 1
        )
        self.assertEqual(
            len(self.get("--since", "14:15", "--before", "2024-03-01 14:15")["messages"]), 1
        )
        self.assertEqual(self.get("--chat", "unknown", status=1)["messages"], [])

    def test_summary_does_not_output_names_paths_or_body(self):
        for extra in ([], ["--json"]):
            out = search(*self.args, "--summary", *extra)
            for term in (
                "Mina",
                "Kai",
                "club",
                "Spring",
                "Dinner",
                "2024",
                "lunch",
                str(self.root),
            ):
                self.assertNotIn(term, out)
        self.assertEqual(self.get("--summary")["total"], 6)
        self.assertEqual(self.get("--summary", "-n", "2")["total"], 2)

    def test_reject_empty_or_unsafe_inputs(self):
        for opts in [
            self.args,
            (*self.args, "--lines"),
            ("--demo", "--chat", "name"),
            ("--history", "messages.txt", "--summary"),
            ("--history", str(self.root / "missing"), "-q", "x"),
            (*self.args, "--before", "13:15"),
            (*self.args, "--since", "2024-01-01", "--before", "2023-12-31"),
        ]:
            self.assertEqual(search(*opts, status=2), "")
        (self.root / "blank").mkdir()
        self.assertEqual(search("--history", str(self.root / "blank"), "--summary", status=2), "")

    def test_no_partial_or_sensitive_output_on_invalid_file(self):
        bad = self.root / "z-PrivateName.jsonl"
        for value in [
            b'{"text":"HiddenBody"}',
            b"invalid",
            b"\xff",
            json.dumps(record(time="2024-02-31 10:00")).encode(),
            json.dumps(record(text="\ud800")).encode(),
        ]:
            bad.write_bytes(value)
            result = subprocess.run(
                [sys.executable, str(app.ROOT / "wechat-cli"), *self.args, "--summary", "--json"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            for term in ("PrivateName", "HiddenBody", "Traceback", str(self.root)):
                self.assertNotIn(term, result.stderr)
            self.assertEqual(search(*self.args, "-q", "lunch", status=2), "")

    def test_no_symlinks(self):
        (self.root / "link.txt").symlink_to(self.root / "reading" / "Spring.txt")
        self.assertEqual(search(*self.args, "--summary", status=2), "")

    def test_hidden_search_prompt(self):
        with (
            patch.object(sys, "argv", ["wechat-cli", *self.args, "--ask"]),
            patch.object(sys.stdin, "isatty", return_value=True),
            patch.object(app.getpass, "getpass", return_value="coffee"),
        ):
            self.assertEqual(app.arguments()[1].contains, ["coffee"])
        self.assertEqual(search(*self.args, "--ask", status=2), "")
