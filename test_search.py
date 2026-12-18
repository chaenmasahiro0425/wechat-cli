"""End-to-end examples with invented messages only."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from chat_filters import TOPICS, matches_topic, normalize


def search(*args, text="", status=0):
    p = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("wechat-cli")), *args],
        input=text,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    if p.returncode != status:
        raise AssertionError((p.returncode, args, p.stderr))
    return p.stdout


class SearchTests(unittest.TestCase):
    def test_all_topics_and_languages(self):
        examples = {
            "request": ("確認をお願いします", "请您查收", "Could you take a look?"),
            "question": ("空いていますか？", "你到了吗", "How are you?"),
            "meeting": ("打ち合わせの件", "開會通知", "Team meeting"),
            "deadline": ("納期の相談", "截止日期是周三", "Due tomorrow"),
            "file": ("添付しました", "附件已发", "plan.PDF"),
            "link": (
                "詳細はhttps://example.org",
                "链接 https://example.org",
                "See www.example.org",
            ),
            "money": ("見積書です", "已付款", "Invoice enclosed"),
            "delivery": ("配達予定", "包裹已簽收", "Your parcel is here"),
            "contact": ("連絡先です", "請提供聯絡方式", "hello@example.org"),
            "social": ("カフェに行こう", "一起吃飯吧", "Dinner plans"),
            "time": ("土曜日", "星期六", "Friday at noon"),
            "place": ("ロビー", "服務台在2號樓", "Hotel lobby"),
            "ride": ("タクシー", "班车", "Taxi"),
            "change": ("会議は中止", "会议取消", "Meeting rescheduled"),
            "other": ("おはよう", "谢谢", "Hi!"),
        }
        self.assertEqual(TOPICS.keys(), examples.keys())
        for topic, messages in examples.items():
            for text in messages:
                with self.subTest(text=text, topic=topic):
                    self.assertTrue(matches_topic(normalize(text), topic))

    def test_lookalikes(self):
        for topic, text in (
            ("delivery", "請求書を受け取りました"),
            ("meeting", "meetingpoint"),
            ("question", "https://example.org/?id=2"),
            ("money", "unpaid vacation"),
            ("file", "profile"),
            ("ride", "business"),
            ("link", "リンク切れ"),
            ("place", "email address"),
            ("place", "邮箱地址"),
            ("deadline", "大丈夫です"),
        ):
            with self.subTest(topic=topic):
                self.assertFalse(matches_topic(normalize(text), topic))

    def test_topic_list_and_conflicts(self):
        self.assertEqual(json.loads(search("--topics", "--json")), TOPICS)
        for args in (
            ("--topics", "--demo"),
            ("--topics", "-q", "x"),
            ("--demo", "--lines"),
            ("--stdin", "--lines", "-s", "X"),
            ("--stdin", "--lines", "--since", "10:00"),
            ("--stdin", "--lines", "--no-quotes"),
            ("--demo", "--topic", "other", "--topic", "file"),
            ("--stdin", "--lines"),
            ("--topic", "file"),
        ):
            with self.subTest(args=args):
                self.assertEqual(search(*args, status=2), "")

    def test_repeated_criteria_and_unicode(self):
        data = json.loads(
            search(
                "--demo",
                "--topic",
                "deadline",
                "--topic",
                "file",
                "-q",
                "ＰＤＦ",
                "-q",
                "金曜",
                "--json",
            )
        )
        self.assertEqual(len(data["messages"]), 1)
        self.assertIn("企画書", data["messages"][0]["text"])
        self.assertEqual(search("--demo", "-q", "金曜", "-q", "快递", status=1), "")

    def test_plain_lines(self):
        text = "\ufeff通知\r\n\r\nKeep me!\rKeep me!\n"
        data = json.loads(search("--stdin", "--lines", "-q", "KEEP", "--json", text=text))
        self.assertEqual(
            data,
            {"scope": "lines", "historyComplete": False, "messages": [{"text": "Keep me!"}] * 2},
        )

    def test_private_counts(self):
        raw = "SampleSender\n2025年1月1日 00:00\nSampleBody\n引用 example: lunch\nB\n2025年1月1日 00:03\ninvoice.pdf"
        opts = ("--stdin", "--summary", "--no-quotes")
        for extra in ([], ["--json"]):
            result = search(*opts, *extra, text=raw)
            for term in ("SampleSender", "SampleBody", "invoice.pdf", "example", "2025"):
                self.assertNotIn(term, result)
        data = json.loads(result)
        self.assertEqual(set(data), {"total", "topics", "scope", "historyComplete"})
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["topics"]["file"], 1)
        self.assertEqual(data["topics"]["money"], 1)
        self.assertEqual(data["topics"]["social"], 0)
        self.assertEqual(data["topics"]["other"], 1)

    def test_summary_after_filters_and_no_hits(self):
        result = json.loads(search("--demo", "-n", "1", "--summary", "--json"))
        self.assertEqual(result["total"], 1)
        zero = json.loads(search("--demo", "-q", "absent123", "--json", "--summary", status=1))
        self.assertEqual(zero["total"], 0)
        self.assertFalse(any(zero["topics"].values()))

    def test_search_arbitrary_topic_by_text(self):
        self.assertEqual(
            search("--stdin", "--lines", "-q", "盆栽", text="盆栽の話\n陶芸の話"), "盆栽の話\n"
        )
        self.assertEqual(
            search("--stdin", "--lines", "--topic", "other", text="盆栽の話\n夕食は？"),
            "盆栽の話\n",
        )

    def test_short_dates_and_relative_days(self):
        for text in (
            "今日の定例",
            "本日中に",
            "週末のランチ",
            "4/8の予約",
            "2026-12-18",
            "昨天",
            "12pm",
        ):
            with self.subTest(text=text):
                self.assertTrue(matches_topic(normalize(text), "time"))
        for text in ("13pm", "2026-13-40", "4/88", "https://example.org/3/7"):
            with self.subTest(text=text):
                self.assertFalse(matches_topic(normalize(text), "time"))

    def test_negated_updates(self):
        for text in ("会議はキャンセルしません", "会议不会取消", "Meeting not cancelled"):
            with self.subTest(text=text):
                self.assertFalse(matches_topic(normalize(text), "change"))
        self.assertTrue(matches_topic(normalize("Meeting not cancelled, just delayed"), "change"))

    def test_question_mid_message(self):
        for text in ("空いてる？ランチしよう", "到哪了？我在等你"):
            with self.subTest(text=text):
                self.assertTrue(matches_topic(normalize(text), "question"))
