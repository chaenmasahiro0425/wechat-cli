"""Fictional search result pages. Never start WeChat or use real screenshots."""

import io
import json
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import wechat_cli as app
from chat_history import history_message


def bubble(body="Book", stamp="2024年2月29日 14:20", sender="Mina", chat="Reading"):
    return {
        "title": f"{body} {stamp}",
        "stamp": stamp,
        "sender": sender,
        "chat": chat,
        "unused": "discard",
    }


def response(*rows, partial=False, skipped=0):
    return {"view": "messages", "messages": rows, "partial": partial, "skipped": skipped}


class HeaderTests(unittest.TestCase):
    def test_rendered_times(self):
        today = date(2025, 1, 1)
        for stamp, expected in [
            ("09:30", "2025-01-01 09:30"),
            ("昨天 19:30", "2024-12-31 19:30"),
            ("星期一 11:05", "2024-12-30 11:05"),
            ("1月1日 0:30", "2025-01-01 00:30"),
            ("2024年2月29日 14:20", "2024-02-29 14:20"),
        ]:
            with self.subTest(stamp=stamp):
                source = bubble("10:15\nSecond line 15:00", stamp)
                source["stamp"] = stamp.replace(" ", "").replace(":", "：")
                row = history_message(source, today)
                self.assertEqual(row["text"], "10:15\nSecond line 15:00")
                self.assertEqual(row["time"], expected)

    def test_reject_wrong_header_or_invalid_date(self):
        for row in (
            {**bubble(), "stamp": "14:20"},
            {**bubble(), "stamp": "2024年2月29日 14:21"},
            {**bubble(), "title": "2024年2月29日 14:20\nBook"},
            bubble(stamp="2025年2月29日 13:00"),
            bubble(stamp="2月3日 14:20"),
            bubble(stamp="25:00"),
            bubble(stamp="4/5/24 09:10"),
            bubble(sender=""),
            bubble(chat=""),
            bubble(body=""),
        ):
            with self.assertRaises(ValueError):
                history_message(row, date(2025, 1, 1))


class MessageTests(unittest.TestCase):
    def invoke(self, native, *flags, code=0, query="book"):
        argv = ["wechat-cli", "--all-chats", "--messages", "-q", query, *flags]
        mock = subprocess.CompletedProcess([], 0, stdout=json.dumps(native).encode())
        with (
            patch.object(sys, "platform", "darwin"),
            patch.object(Path, "is_file", return_value=True),
            patch.object(sys, "argv", argv),
            patch.object(sys, "stdout", new_callable=io.StringIO) as output,
            patch.object(sys, "stderr", new_callable=io.StringIO) as errors,
            patch.object(subprocess, "run", return_value=mock) as run,
        ):
            if code == 2:
                with self.assertRaises(SystemExit) as exc:
                    app.main()
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(output.getvalue(), "")
                self.assertNotIn("discard", errors.getvalue())
                return
            self.assertEqual(app.main(), code)
            self.assertEqual(
                run.call_args.args[0][1:], ["--global-search", "--stdin", "--messages"]
            )
            self.assertEqual(run.call_args.kwargs["input"], query.encode())
            self.assertNotIn("discard", output.getvalue() + errors.getvalue())
            return json.loads(output.getvalue()) if "--json" in flags else output.getvalue()

    def test_keep_repeated_text_across_chats_and_order_by_time(self):
        native = response(
            bubble(chat="A"),
            bubble(chat="B", stamp="2023年4月2日 09:15", sender="Kai"),
            bubble(chat="A"),
        )
        result = self.invoke(native, "--json")
        self.assertEqual(result["scope"], "all-chats")
        self.assertFalse(result["historyComplete"])
        self.assertFalse(result["partial"])
        self.assertEqual(result["senderSource"], "ocr")
        self.assertEqual([m["chat"] for m in result["messages"]], ["B", "A", "A"])
        self.assertEqual(
            result["messages"][0],
            {"time": "2023-04-02 09:15", "sender": "Kai", "chat": "B", "text": "Book"},
        )
        latest = self.invoke(native, "--json", "-n", "1")
        self.assertEqual(latest["messages"], result["messages"][-1:])

    def test_chat_sender_and_period(self):
        native = response(
            bubble(),
            bubble(chat="Study"),
            bubble(sender="Mina Jr"),
            bubble(stamp="2024年3月1日 00:00"),
            bubble(stamp="2024年2月29日 14:19"),
        )
        data = self.invoke(
            native,
            "--chat",
            "read",
            "--exact-sender",
            "MINA",
            "--since",
            "2024-02-29 14:20",
            "--before",
            "2024-03-01",
            "--json",
        )
        self.assertEqual(len(data["messages"]), 1)

    def test_preserve_native_variants_unless_literal_or_no_quotes(self):
        native = response(bubble("図書"), bubble("ＢＯＯＫ"), bubble("Hi\n> Book"))
        self.assertEqual(len(self.invoke(native, "--json")["messages"]), 3)
        self.assertEqual(len(self.invoke(native, "--literal", "--json")["messages"]), 2)
        rows = self.invoke(native, "--no-quotes", "--json")["messages"]
        self.assertEqual([m["text"] for m in rows], ["ＢＯＯＫ"])

    def test_summary_and_partial_do_not_leak(self):
        native = response(bubble(), bubble(sender=None), None, skipped=2)
        data = self.invoke(native, "--summary", "--json", code=3)
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["skipped"], 4)
        self.assertTrue(data["partial"])
        self.assertNotIn("messages", data)
        for private in ("Mina", "Reading", "Book", "14:20"):
            self.assertNotIn(private, json.dumps(data))
        self.assertNotIn("Mina", self.invoke(native, "--summary", code=3))

    def test_distinguish_empty_partial_and_invalid(self):
        self.assertFalse(self.invoke(response(), "--json", code=1)["partial"])
        self.assertTrue(self.invoke(response(partial=True), "--json", code=3)["partial"])
        for invalid in (
            {"view": "history", "labels": ["discard"]},
            {"view": "messages"},
            response(skipped=True),
            response(skipped=-1),
            response(partial=0),
            {**response(), "messages": "discard"},
        ):
            self.invoke(invalid, "--json", code=2)

    def test_plain_display_escapes_control_characters(self):
        text = self.invoke(response(bubble("Book\n\x1b[2J", sender="Mi\x1bna", chat="Novel")))
        self.assertIn("【Novel】", text)
        self.assertIn("2024-02-29 14:20 Mina", text)
        self.assertNotIn("\x1b", text)

    def test_reject_conflicting_inputs_before_automation(self):
        for args in (
            ["--messages", "--demo"],
            ["--all-chats", "--messages"],
            ["--all-chats", "--messages", "-q", "x", "-q", "y"],
            ["--all-chats", "--literal", "-q", "x"],
            ["--messages", "--stdin"],
        ):
            with (
                patch.object(sys, "argv", ["wechat-cli", *args]),
                patch.object(subprocess, "run") as run,
                patch.object(sys, "stderr", new_callable=io.StringIO),
                self.assertRaises(SystemExit),
            ):
                app.main()
            run.assert_not_called()
