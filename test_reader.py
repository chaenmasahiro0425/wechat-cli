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

    def test_global_search_bridge(self):
        result = subprocess.CompletedProcess([], 0, stdout=b'{"view":"sidebar","visibleRows":3}')
        query = "example-query"
        with (
            patch.object(sys, "argv", ["wechat-cli", "--all-chats", "-q", query]),
            patch.object(subprocess, "run", return_value=result) as run,
            patch.object(sys, "stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(app.main(), 0)
        self.assertEqual(run.call_args.args[0][1:], ["--global-search", "--stdin"])
        self.assertEqual(run.call_args.kwargs["input"], query.encode())
        self.assertNotIn(query, output.getvalue())
        self.check.assert_not_called()

    def test_global_search_does_not_print_helper_output(self):
        for code, output in [(2, b"private"), (0, b'["private"]'), (1, b"private")]:
            with (
                patch.object(sys, "argv", ["wechat-cli", "--all-chats", "-q", "example"]),
                patch.object(
                    subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess([], code, stdout=output),
                ),
                patch.object(sys, "stdout", new_callable=io.StringIO) as out,
                patch.object(sys, "stderr", new_callable=io.StringIO) as err,
            ):
                if code == 2:
                    self.assertEqual(app.main(), 2)
                else:
                    with self.assertRaises(SystemExit):
                        app.main()
                self.assertEqual(out.getvalue(), "")
                self.assertNotIn("private", err.getvalue())

    def test_global_search_refuses_incompatible_queries_before_reading(self):
        for opts in (
            [],
            ["-q", "A", "-q", "B"],
            ["-q", "a\nb"],
            ["-q", "x" * 201],
            ["-q", "A", "--topic", "file"],
            ["-q", "A", "--chat", "A"],
            ["-q", "A", "--since", "09:00"],
            ["-q", "A", "-n", "1"],
        ):
            with (
                patch.object(sys, "argv", ["wechat-cli", "--all-chats", *opts]),
                patch.object(subprocess, "run") as run,
                patch.object(sys, "stderr", new_callable=io.StringIO),
                self.assertRaises(SystemExit) as result,
            ):
                app.main()
            self.assertEqual(result.exception.code, 2)
            run.assert_not_called()

    def test_history_window_summary_and_explicit_json(self):
        native = {
            "view": "history",
            "visibleRows": 2,
            "labels": ["Sample A", "Sample B"],
            "internal": "omit",
        }
        mock = subprocess.CompletedProcess([], 0, stdout=json.dumps(native).encode())
        for summary in (False, True):
            args = ["wechat-cli", "--all-chats", "-q", "tool-test", "--expand", "--json"]
            if summary:
                args.append("--summary")
            with (
                patch.object(sys, "argv", args),
                patch.object(subprocess, "run", return_value=mock) as run,
                patch.object(sys, "stdout", new_callable=io.StringIO) as output,
            ):
                self.assertEqual(app.main(), 0)
            cmd = run.call_args.args[0]
            self.assertIn("--expand", cmd)
            self.assertEqual("--labels" in cmd, not summary)
            data = json.loads(output.getvalue())
            self.assertEqual(data["visibleRows"], 2)
            self.assertFalse(data["historyComplete"])
            self.assertNotIn("internal", data)
            if summary:
                self.assertNotIn("Sample", output.getvalue())
            else:
                self.assertEqual(data["labels"], native["labels"])

    def test_unknown_native_count_is_not_zero(self):
        result = subprocess.CompletedProcess([], 0, stdout=b'{"view":"sidebar"}')
        with (
            patch.object(
                sys, "argv", ["wechat-cli", "--all-chats", "-q", "tool-test", "--summary", "--json"]
            ),
            patch.object(subprocess, "run", return_value=result),
            patch.object(sys, "stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(app.main(), 0)
        self.assertIsNone(json.loads(output.getvalue())["visibleRows"])

    def test_refuse_inconsistent_search_result(self):
        for native in (
            {"view": "sidebar", "visibleRows": True},
            {"view": "history", "visibleRows": 2, "labels": ["one"]},
            {"view": "draft", "visibleRows": 1},
            {"view": "sidebar", "visibleRows": -3},
        ):
            result = subprocess.CompletedProcess([], 0, stdout=json.dumps(native).encode())
            with (
                patch.object(
                    sys, "argv", ["wechat-cli", "--all-chats", "-q", "tool-test", "--json"]
                ),
                patch.object(subprocess, "run", return_value=result),
                patch.object(sys, "stdout", new_callable=io.StringIO) as out,
                patch.object(sys, "stderr", new_callable=io.StringIO),
                self.assertRaises(SystemExit) as err,
            ):
                app.main()
            self.assertEqual(err.exception.code, 2)
            self.assertEqual(out.getvalue(), "")
