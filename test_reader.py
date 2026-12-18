"""Test the optional reader without permission prompts, clipboard or WeChat."""

import argparse
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import wechat_cli as app


class ReaderTests(unittest.TestCase):
    def setUp(self):
        for mock in (
            patch.object(sys, "platform", "darwin"),
            patch.object(Path, "is_file", return_value=True),
            patch.object(subprocess, "check_output"),
        ):
            self.check = mock.start()
            self.addCleanup(mock.stop)
        self.args = argparse.Namespace(visible="sample", clipboard=False, lines=False)

    def test_visible_only_has_text(self):
        self.check.return_value = b'["sample"]'
        self.assertEqual(app.read_input(self.args), [{"text": "sample"}])
        self.assertEqual(self.check.call_args.args[0][-1], "sample")
        self.assertGreater(self.check.call_args.kwargs["timeout"], 0)

    def test_reject_bad_reader_output(self):
        for data in (b"null", b"{}", b"[]", b'[""]', b'["abc",1]', b'"abc"', b"bad"):
            self.check.return_value = data
            with self.assertRaises(ValueError):
                app.read_input(self.args)

    def test_timeout(self):
        self.check.side_effect = subprocess.TimeoutExpired("wxread", 15)
        with (
            patch.object(sys, "argv", ["wxtrip", "--visible", "sample"]),
            patch.object(sys, "stderr", new_callable=io.StringIO) as error,
            self.assertRaises(SystemExit) as result,
        ):
            app.main()
        self.assertEqual(result.exception.code, 2)
        self.assertIn("タイムアウト", error.getvalue())

    def test_clipboard(self):
        self.check.return_value = "A\n2026年9月8日 09:00\nhi".encode()
        self.args.visible = None
        self.args.clipboard = True
        self.assertEqual(app.read_input(self.args)[0]["text"], "hi")
        self.assertEqual(self.check.call_args.args[0], ["/usr/bin/pbpaste"])

    def test_reader_diagnostic_is_not_duplicated(self):
        self.check.side_effect = subprocess.CalledProcessError(2, "wxread")
        with (
            patch.object(sys, "argv", ["wxtrip", "--visible", "sample"]),
            patch.object(sys, "stderr", new_callable=io.StringIO) as error,
        ):
            self.assertEqual(app.main(), 2)
        self.assertEqual(error.getvalue(), "")

    def test_visible_search_keeps_order_and_duplicates(self):
        self.check.return_value = '["北口", "北口", "駅前\\n到着"]'.encode()
        with (
            patch.object(
                sys, "argv", ["wxtrip", "--visible", "sample", "--topic", "place", "--json"]
            ),
            patch.object(sys, "stdout", new_callable=io.StringIO) as out,
        ):
            self.assertEqual(app.main(), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(
            data["messages"], [{"text": "北口"}, {"text": "北口"}, {"text": "駅前\n到着"}]
        )
        self.assertEqual(data["scope"], "visible")
        self.assertFalse(data["historyComplete"])
