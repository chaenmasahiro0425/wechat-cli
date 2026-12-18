"""Small, public regression set. Each label describes a candidate, not a confirmed plan."""

import json
import unittest

from test_wxtrip import cli
from trip_filters import matches_topic, normalize

# Use the same messages for every topic so extra hits count as errors too.
CASES = [
    ("上午十点在酒店大堂集合。", "time place"),
    ("集合时间改到10:30，地点改到酒店东门。", "time place change"),
    ("司机到了会发车牌号。", "ride"),
    ("九時半に出発します", "time"),
    ("運転手さんが着きました", "ride"),
    ("请在东门等我", "place"),
    ("請跟司機聯絡", "ride"),
    ("集合時間は決まりましたか？", "time"),
    ("集合場所はどこですか", "place"),
    ("タクシーは西口で待っています", "place ride"),
    ("集合地点改到南门", "change place"),
    ("１０：３０に出発", "time"),
    ("二十三点半见", "time"),
    ("兩點一刻見", "time"),
    ("午後三時にロビーで", "time place"),
    ("明天早上八点半来接你", "time ride"),
    ("時間を15分遅らせます", "time change"),
    ("出发推迟半小时", "time change"),
    ("明日の便は欠航です", "time ride change"),
    ("送迎をキャンセルしました", "ride change"),
    ("高鐵改簽了", "ride change"),
    ("集合は中止です", "change"),
    ("地址是中山路１２号", "place"),
    ("浦東機場二號航站樓", "place"),
    ("東京駅の改札で待ちます", "place"),
    ("改在飯店門口見", "place change"),
    ("車のナンバーを教えて", "ride"),
    ("车牌号是沪A12345", "ride"),
    ("新幹線で移動", "ride"),
    ("打车到机场", "ride place"),
    ("ホテルの住所を送ります", "place"),
    ("集合は明後日の正午", "time"),
    ("明早七点见", "time"),
    ("下午三点一刻集合", "time"),
    ("集合時刻を11時に変更", "time change"),
    ("上车点在北门", "place ride"),
    ("改札は東側です", "place"),
    ("下车后走到地铁站", "ride place"),
    ("３０分後に着きます", "time"),
    ("原定航班已取消", "ride change"),
    ("評価は90点", ""),
    ("資料の色を変更", ""),
    ("比率 1:5", ""),
    ("動画の長さは 99:99", ""),
    ("10時間かかります", ""),
    ("写真を３点送ります", ""),
    ("今日は１００点満点！", ""),
    ("产品有2点优势", ""),
    ("得分是8点", ""),
    ("新しい駅弁を食べます", ""),
    ("请看网站上的资料", ""),
    ("集合写真を送ります", ""),
    ("明天的会议资料已发到邮箱", "time"),
    ("地址栏里的链接坏了", ""),
    ("はい、了解しました", ""),
    ("文件名已修改", ""),
    ("デザインの変更を取り消しました", ""),
    ("営業資料は30ページです", ""),
    ("ホテルのWi-Fiは無料です", "place"),
    ("A点からB点まで", ""),
]


class TopicTests(unittest.TestCase):
    def test_candidates(self):
        transcript = "\n".join(
            f"{i}\n2026年9月8日 08:10\n{text}" for i, (text, _) in enumerate(CASES)
        )
        for topic in ("time", "place", "ride", "change"):
            with self.subTest(topic=topic):
                result = cli("--stdin", "--topic", topic, "--json", text=transcript)
                found = {m["text"] for m in json.loads(result)["messages"]}
                expected = {t for t, labels in CASES if topic in labels.split()}
                self.assertEqual(found, expected)

    def test_station_and_pickup(self):
        for message, topic in (
            ("車到了", "ride"),
            ("车已经到东门了", "ride"),
            ("地下鉄に乗ります", "ride"),
            ("地铁站见", "place"),
            ("高鐵站接你", "place"),
            ("集合はAゲートです", "place"),
            ("到了请在Ａ口等候", "place"),
            ("待ち合わせはどこ？", "place"),
            ("司机在楼下等你", "place"),
            ("集合时间改了", "change"),
            ("時間は変更なし。場所は東口に変更", "change"),
        ):
            with self.subTest(message=message):
                self.assertTrue(matches_topic(normalize(message), topic))

    def test_explicit_no_change(self):
        for message in (
            "時間変更なしです",
            "集合場所は変更ありません",
            "時間沒有改變",
            "集合时间未变更",
        ):
            with self.subTest(message=message):
                self.assertFalse(matches_topic(normalize(message), "change"))
