import json
import subprocess
import sys
import unittest
from pathlib import Path


def cli(*args, text="", code=0):
    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("wxtrip")), *args],
        input=text, capture_output=True, encoding="utf-8", timeout=10,
    )
    if result.returncode != code:
        raise AssertionError(result.stderr)
    return result.stdout


class TripTests(unittest.TestCase):
    def test_no_implicit_read(self):
        self.assertEqual(cli(code=2), "")

    def test_changed_meeting(self):
        out = cli("--demo", "--topic", "time", "-n", "1")
        self.assertIn("10:30", out)
        self.assertNotIn("08:10", out)
        self.assertIn("请不要在大堂等。", out)

    def test_place(self):
        self.assertIn("酒店东门", cli("--demo", "--topic", "place", "-q", "东门"))

    def test_ride(self):
        self.assertIn("车牌", cli("--demo", "--topic", "ride"))

    def test_sender_since(self):
        data = json.loads(cli("--demo", "-s", "小雨", "--since", "09:00", "--json"))
        self.assertEqual(len(data["messages"]), 2)
        self.assertFalse(data["historyComplete"])

    def test_crlf(self):
        out = cli("--stdin", text="A\r\n2026年2月3日 8:05:01\r\nHi\r\nOK")
        self.assertEqual(out, "2026-02-03 08:05:01 A\nHi\nOK\n")

    def test_no_matches(self):
        self.assertEqual(json.loads(cli("--demo", "-q", "missing", "--json",
                                       code=1))["messages"], [])

    def test_invalid(self):
        for data in ("", "hello", "A\n2026年2月30日 9:05\nHi"):
            self.assertEqual(cli("--stdin", text=data, code=2), "")

    def test_conflicts(self):
        for args in [("--visible", "example", "--since", "09:00"),
                     ("--demo", "--clipboard"), ("--demo", "-n", "0")]:
            self.assertEqual(cli(*args, code=2), "")
