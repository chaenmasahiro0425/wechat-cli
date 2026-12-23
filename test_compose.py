"""Only invented messages and subprocess doubles. Never triggers a real review or send."""
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import compose
import wechat_cli


class ComposeTests(unittest.TestCase):
    item = {"chat": "読書会", "text": "18時に着きます"}
    reply = dict(item, quote="何時に着く？")

    def invoke(self, args, data, code=0, error=None):
        data = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        with (
            patch.object(sys, "argv", ["wechat-cli", *args]),
            patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(data))),
            patch.object(sys, "stdout", new_callable=io.StringIO) as out,
            patch.object(sys, "stderr", new_callable=io.StringIO) as err,
            patch.object(sys, "platform", "darwin"),
            patch.object(Path, "is_file", return_value=True),
            patch.object(subprocess, "run", side_effect=error,
                         return_value=subprocess.CompletedProcess([], code)) as run,
        ):
            result = wechat_cli.main()
        for secret in self.reply.values():
            self.assertNotIn(secret, out.getvalue() + err.getvalue())
        return result, run

    def test_draft_stages(self):
        for flags, stage in [([], "draft"), (["--verify"], "verify"), (["--check"], "check")]:
            result, run = self.invoke(["draft", *flags], self.item)
            self.assertEqual(result, 0)
            self.assertEqual(run.call_args.args[0][1:], ["draft", stage])
        for flags in [["--send"], ["--verify", "--check"], ["--text-quote"]]:
            result, run = self.invoke(["draft", *flags], self.item)
            self.assertEqual(result, 2)
            run.assert_not_called()

    def test_no_implicit_approval_flags_or_stdin(self):
        for option in ("--yes", "--force", "--confirm", "--approved", "-y", "--all-chats",
                       "--text-quote", "--json", "--check --dry-run", "--check --check"):
            result, run = self.invoke(["send", *option.split()], self.item)
            self.assertEqual(result, 2)
            run.assert_not_called()
        for data in (dict(self.item, approved=True), b'yes', self.reply, {}, b"\xff", b"",
                     b'{"chat":"a","chat":"b","text":"c"}', [self.item], self.item | {"text":1},
                     dict(self.item, text="  "), dict(self.item, text="x\0x"),
                     dict(self.item, text="\x1b[0m"), dict(self.item, text="a\u202ex"),
                     dict(self.item, chat="a\nb"), dict(self.item, chat=" x "),
                     dict(self.item, text="z" * 501), b"x"*16385):
            result, run = self.invoke(["send"], data)
            self.assertEqual(result, 2)
            run.assert_not_called()

    def test_reply_needs_exact_original(self):
        for data in (self.item, dict(self.reply, quote=""), dict(self.reply, quote=None)):
            result, run = self.invoke(["reply"], data)
            self.assertEqual(result, 2)
            run.assert_not_called()

    def test_dry_run_never_uses_helper(self):
        for mode, item in (("send", self.item), ("reply", self.reply)):
            result, run = self.invoke([mode, "--dry-run"], item)
            self.assertEqual(result, 0)
            run.assert_not_called()

    def test_action_and_arguments(self):
        for args, expected, item in (
            (["send"], ["send", "review"], self.item),
            (["reply"], ["reply", "review"], self.reply),
            (["reply", "--text-quote"], ["text-reply", "review"], self.reply),
            (["reply", "--check"], ["reply", "check"], self.reply),
            (["send", "--check"], ["send", "check"], self.item),
        ):
            result, run = self.invoke(args, item)
            self.assertEqual(result, 0)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][1:], expected)
            self.assertEqual(Path(run.call_args.args[0][0]).name, "wxcompose")
            self.assertEqual(run.call_args.kwargs["input"], "\0".join(item.values()).encode())
            self.assertNotIn("shell", run.call_args.kwargs)

    def test_open_and_chats_never_reach_delivery(self):
        result, run = self.invoke(["open"], {"chat": "読書会"})
        self.assertEqual(result, 0)
        self.assertEqual(run.call_args.args[0][1:], ["open", "open"])
        self.assertEqual(run.call_args.kwargs["input"], "読書会".encode())
        result, run = self.invoke(["chats"], b"")
        self.assertEqual(result, 0)
        self.assertEqual(run.call_args.args[0][1:], ["chats"])
        for args, data in ((["open"], self.item), (["open"], {}), (["open", "--yes"], {"chat": "a"}),
                           (["open", "--check"], {"chat": "a"}), (["chats", "--json"], b"")):
            result, run = self.invoke(args, data)
            self.assertEqual(result, 2)
            run.assert_not_called()

    def test_never_retries(self):
        for code, err, expected in ((4, None, 4), (2, None, 2), (5, None, 5), (-9, None, 5),
                                    (0, subprocess.TimeoutExpired("helper", 1), 5),
                                    (0, KeyboardInterrupt(), 5), (0, OSError(), 2)):
            result, run = self.invoke(["send"], self.item, code, err)
            self.assertEqual(result, expected)
            run.assert_called_once()

    @unittest.skipUnless(sys.platform == "darwin", "macOS native delivery tests")
    def test_native_guards_with_fake_ui(self):
        import tempfile
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as temp:
            output = str(Path(temp) / "test-delivery")
            subprocess.run(["swiftc", "messaging/Delivery.swift", "messaging/tests.swift",
                            "-o", output], cwd=root, check=True)
            subprocess.run([output], check=True)
