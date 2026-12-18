import json
import subprocess
import sys
import unittest
from pathlib import Path


def cli(*args, text="", code=0):
    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("wxtrip")), *args],
        check=False,
        input=text,
        capture_output=True,
        encoding="utf-8",
        timeout=10,
    )
    if result.returncode != code:
        raise AssertionError((args, result.returncode, result.stdout, result.stderr))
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
        self.assertEqual(
            json.loads(cli("--demo", "-q", "missing", "--json", code=1))["messages"], []
        )

    def test_invalid(self):
        for data in ("", "hello", "A\n2026年2月30日 9:05\nHi"):
            self.assertEqual(cli("--stdin", text=data, code=2), "")

    def test_conflicts(self):
        for args in [
            ("--visible", "example", "--since", "09:00"),
            ("--demo", "--clipboard"),
            ("--demo", "-n", "0"),
        ]:
            self.assertEqual(cli(*args, code=2), "")

    def test_change_keeps_original_body(self):
        data = json.loads(cli("--demo", "--topic", "change", "--json"))
        self.assertEqual(
            data["messages"],
            [
                {
                    "time": "2026-09-08 09:05:00",
                    "sender": "小雨",
                    "text": "集合时间改到10:30，地点改到酒店东门。\n请不要在大堂等。",
                }
            ],
        )

    def test_normalization_is_for_search_only(self):
        raw = "\ufeffＡｌｉｃｅ\r２０２６年９月８日 午後３：０５\r座席はＡ１０\n次は４号車"
        row = json.loads(cli("--stdin", "-s", "al", "-q", "a10", "--json", text=raw))["messages"][0]
        self.assertEqual(
            row,
            {
                "sender": "Ａｌｉｃｅ",
                "time": "2026-09-08 15:05:00",
                "text": "座席はＡ１０\n次は４号車",
            },
        )

    def test_sender_exact_and_tail(self):
        raw = "小雨\n2026/9/7 23:05\nA\n小雨2\n2026-09-08 08:52\nB\n小雨\n2026年9月8日 上午9:00\nC"
        out = cli("--stdin", "--exact-sender", "小雨", "-n", "1", text=raw)
        self.assertEqual(out, "2026-09-08 09:00:00 小雨\nC\n")
        out = cli("--stdin", "-s", "小雨", "--since", "09:00", text=raw)
        self.assertEqual(out, "2026-09-07 23:05:00 小雨\nA\n2026-09-08 09:00:00 小雨\nC\n")
        for cutoff in ("2026-09-08", "2026-09-08 08:52", "2026-09-08T08:52"):
            out = cli("--stdin", "--since", cutoff, text=raw)
            self.assertEqual(out, "2026-09-08 08:52:00 小雨2\nB\n2026-09-08 09:00:00 小雨\nC\n")

    def test_no_resorting(self):
        raw = "A\n2026年9月8日 09:00\nfirst\nB\n2026年9月8日 08:00\nlast"
        self.assertEqual(cli("--stdin", "-n", "1", text=raw), "2026-09-08 08:00:00 B\nlast\n")

    def test_twelve_hour_boundaries(self):
        raw = "A\n2026/9/8 上午12:05\n夜\nB\n2026/9/8 下午12:05:45\n昼"
        self.assertEqual(
            cli("--stdin", text=raw), "2026-09-08 00:05:00 A\n夜\n2026-09-08 12:05:45 B\n昼\n"
        )

    def test_reject_partial_or_invalid_records(self):
        for raw in (
            " \n2026年9月8日 08:05\nhi",
            "A\n2026年9月8日 08:05\n ",
            "A\n2026年9月8日 午後13:00\nhi",
            "A\n2026年9月8日 08:05\nB\n2026年9月8日 08:30\nhi",
            "A\n2026年9月8日 08:05\nhi\nB\n2026年9月8日 11:xy\nbad",
            "A\n2026年9月8日 08:05\nhi\nB\n2026-02-29 08:05\nbad",
            "A\n2026年9月8日 08:05\nhi\nB\n2026-09-08 10:00\n",
        ):
            with self.subTest(raw=raw):
                self.assertEqual(cli("--stdin", "--json", text=raw, code=2), "")

    def test_date_inside_message(self):
        raw = "A\n2026年9月8日 08:05\n出発は\n2026年9月8日 10:30に決定、到着は11:30\n以上"
        self.assertIn(
            "出発は\n2026年9月8日 10:30に決定、到着は11:30\n以上", cli("--stdin", text=raw)
        )

    def test_invalid_options(self):
        for args in (
            ("--demo", "-q", ""),
            ("--demo", "--since", ""),
            ("--demo", "-s", "  "),
            ("--demo", "--since", "24:01"),
            ("--demo", "--since", "2025-02-29"),
            ("--demo", "--since", "8:5"),
            ("--demo", "-s", "a", "--exact-sender", "a"),
            ("--visible", "example", "--exact-sender", "a"),
            ("--visible", " "),
        ):
            with self.subTest(args=args):
                self.assertEqual(cli(*args, code=2), "")

    def test_plain_output_strips_controls(self):
        raw = "A\x1b\u202e\n2026年9月8日 08:05\nhi\x07!\nOK"
        self.assertEqual(cli("--stdin", text=raw), "2026-09-08 08:05:00 A\nhi!\nOK\n")

    def test_quote_filter_keeps_original_when_reply_matches(self):
        raw = "A\n2026年3月4日 07:00\n北口にいます\n引用 B: タクシーは予約済み"
        self.assertIn("予約済み", cli("--stdin", "--topic", "ride", text=raw))
        self.assertEqual(cli("--stdin", "--no-quotes", "--topic", "ride", text=raw, code=1), "")
        self.assertEqual(cli("--stdin", "--no-quotes", "-q", "予約済み", text=raw, code=1), "")
        self.assertIn("予約済み", cli("--stdin", "--no-quotes", "--topic", "place", text=raw))

    def test_quote_marker_must_start_a_new_line(self):
        raw = "A\n2026年3月4日 07:00\n引用資料の場所\n引用元はロビーの案内板"
        self.assertIn("案内板", cli("--stdin", "--no-quotes", "-q", "ロビー", text=raw))

    def test_legacy_filter_api(self):
        import trip_filters

        self.assertEqual(trip_filters.TOPICS, ("time", "place", "ride", "change"))
        self.assertTrue(trip_filters.has_clock(trip_filters.normalize("１５：３０")))
