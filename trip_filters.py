"""Keyword rules for Japanese and Chinese trip messages. Keep the source text intact."""

import re
import unicodedata


def normalize(value):
    return unicodedata.normalize("NFKC", value).casefold()


# Match a complete clock, not the tail of a longer number. Chinese 点 can
# also mean points/items, and Japanese 時間 is a duration after a number.
HOUR = (
    r"(?:[01]?[0-9]|2[0-3]|[零〇一二两兩三四五六七八九]|一?十[一二三四五六七八九]?|二十[一二三]?)"
)
CLOCK = re.compile(
    r"(?<![\d:])(?:[01]?[0-9]|2[0-3]):[0-5]\d(?::[0-5]\d)?(?![\d:])"
    r"|(?<![\d零〇一二三四五六七八九十.])"
    + HOUR
    + r"(?:時(?!間)|时(?!长|间)|[点點](?=$|[\s，。！？、,.!?~～〜:;「」]|"
    r"[0-5〇零一二三四五六七八九十半整钟鐘多前后後左右见見到出开開起在来來集等发發走准準接]))"
)
SCORE = re.compile(r"(?:得分|评分|評分|分数|分數|点数|スコア|評価)\s*(?:是|为|為|は|が|:)?\s*$")


def has_clock(text):
    for match in CLOCK.finditer(text):
        if match[0].endswith(("点", "點")) and SCORE.search(
            text, max(0, match.start() - 24), match.start()
        ):
            continue
        return True
    return False


TIME = re.compile(
    r"集合(?:時間|时[间刻]|時刻)|(?<![\d一二两兩三四五六七八九十半])(?:時間|时间)|時刻|几点|幾點|何時|何分|"
    r"午[前后後]|上午|下午|中午|正午|早上|晚上|今晚|今早|明[天日早晚朝]|今天|今夜|あした|明後日|后天|後天|"
    r"(?:\d{1,3}|[一二两兩三四五六七八九十]{1,3})分(?:钟|鐘)?(?:後|后|前|遅|早)|"
    r"半(?:小时|小時)|改期|推迟|推遲|延期|提前|延后|延後|遅延|遅れ|遅刻"
)
PLACE = re.compile(
    r"住所|地址(?![栏欄])|地点|地點|場所|どこで|どこに|在哪[里裡儿兒]|位置情報|"
    r"玄関|ゲート|登机口|登機口|[a-z0-9](?:号|號|番)?[口门門]|[楼樓]下|码头|碼頭|"
    r"(?:集合|待ち合わせ)(?:は|って)?どこ|入口|出口|[東东西南北]口|[東东西南北正大側侧][门門]|[门門]口|改札|大[厅廳堂]|ロビー|"
    r"酒店|宾馆|賓館|飯店|饭店|ホテル|空港|机[场場]|機場|航站[楼樓]|ターミナル|"
    r"[车車]站|[地高][铁鐵]站|駅(?!弁)|[路街]\s*\d|[上下][车車][点點]|乗り場|のりば|待ち合わせ場所|ロータリー"
)
RIDE = re.compile(
    r"地下鉄|地[铁鐵]|[车車](?:已[经經]?)?到|[车車]来[了啦]|車が(?:着|来|到着)|"
    r"司[机機]|[车車]牌|接[机機]|送[机機]|接送|接[你您我]|打[车車]|叫[车車]|"
    r"[上下][车車]|高[铁鐵]|动车|動車|航班|班机|班機|出租[车車]|"
    r"運転手|ドライバー|車の?ナンバー|ナンバープレート|タクシー|配車|送迎|お迎え|迎えに|迎えが|"
    r"新幹線|電車|飛行機|フライト|欠航|運休"
)
CHANGE = re.compile(
    r"変更|変わり|変わった|キャンセル|中止|取り消|取消|改到|改为|改為|改在|改成|改了|改啦|改至|"
    r"改[签簽]|[变變]更|改期|延期|推[迟遲]|提前|延[后後]|遅[れ延ら]|欠航|運休"
)
UNCHANGED = re.compile(
    r"変更(?:は|が)?(?:なし|無し|ない|ありません)|変更し(?:ない|ません)|"
    r"(?:没[有]?|沒有|未|无|無)(?:改[变變]?|[变變]更|取消|推[迟遲])"
)
PLAN = re.compile(
    r"集合(?!写真)|出発|出[发發]|行程|予定|日程|待ち合わせ|会う|会議|[会會][议議]|予約"
)
TOPICS = ("time", "place", "ride", "change")


def matches_topic(text, topic):
    """Input is normalized. A message can match several independent filters."""
    if topic == "time":
        return bool(has_clock(text) or TIME.search(text))
    if topic == "place":
        return bool(PLACE.search(text))
    if topic == "ride":
        return bool(RIDE.search(text))
    if topic == "change":
        return bool(
            CHANGE.search(UNCHANGED.sub("", text))
            and (
                PLAN.search(text)
                or has_clock(text)
                or TIME.search(text)
                or PLACE.search(text)
                or RIDE.search(text)
            )
        )
    raise ValueError("unknown topic")
