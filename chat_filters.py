"""Local keyword rules for Japanese, Chinese and English messages. Keep the source text intact."""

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


# These suffixes identify a venue, not a date. Room and gate
# numbers can also be alphanumeric, e.g. an airport's B12 gate.
VENUE = r"(?:[楼樓馆館门門室房口棟栋店桌座厅廳]|出口|入口|航站[楼樓]|停车场|停車場)"
NUMBERED_PLACE = re.compile(
    r"(?:[a-z]?\d{1,5}|[一二三四五六七八九十]{1,3})\s*[号號]\s*"
    + VENUE
    + r"|[a-z0-9](?:番)?[口门門]|(?:地下)?\d{1,3}[楼樓层層階](?!段|級|级|建)"
)
DAY = r"(?:0?[1-9]|[12][0-9]|3[01])"
SLASH_DATE = re.compile(
    r"(?<![\d/])(?:(?:19|20)\d{2}/)?(?:0?[1-9]|1[0-2])/" + DAY + r"(?![\d/])"
    r"|(?<!\d)(?:19|20)\d{2}-(?:0[1-9]|1[0-2])-" + DAY + r"(?!\d)"
)
CALENDAR = re.compile(
    r"[月火水木金土日]曜|(?:星期|礼拜|禮拜|周|週)[一二三四五六日天末]|"
    r"(?:今|来|再来|下|本|这|這)[週周]|几号|幾號|"
    r"(?<![\d第路街道巷弄])(?<!あと)(?<!のぞみ)" + DAY + r"(?:日(?!間|目|分|以内|後|前|ぶり|本)|"
    r"[号號](?!\s*(?:" + VENUE + r"|[车車线線机機航站台]|地铁|地鐵)))"
)
TIME = re.compile(
    r"何日|いつ(?:ですか|に|なら)|什么时候|什麼時候|集合(?:時間|时[间刻]|時刻)|(?<![\d一二两兩三四五六七八九十半])(?:時間|时间)|時刻|几点|幾點|何時|何分|"
    r"今日(?![はも]?\s*\d+点(?:満点|です|だった|だよ|[。!]|$))|本日|昨日|昨[天晚]|週末|今月|来月|月末|上周|上週|"
    r"午[前后後]|上午|下午|中午|正午|早上|晚上|今晚|今早|明[天日早晚朝]|今天|今夜|あした|明後日|后天|後天|"
    r"(?:\d{1,3}|[一二两兩三四五六七八九十]{1,3})分(?:钟|鐘)?(?:後|后|前|遅|早)|"
    r"半(?:小时|小時)|改期|推迟|推遲|延期|提前|延后|延後|遅延|遅れ|遅刻"
)
PLACE = re.compile(
    r"住所|(?<![邮郵]箱)(?<![邮郵]件)地址(?![栏欄])|地点|地點|場所|どこで|どこに|在哪[里裡儿兒]|位置情報|"
    r"玄関|ゲート|登机口|登機口|[楼樓]下|码头|碼頭|"
    r"(?:集合|待ち合わせ)(?:は|って)?どこ|入口|出口|[東东西南北]口|[東东西南北正大側侧][门門]|[门門]口|改札|大[厅廳堂]|ロビー|"
    r"园区|園區|大厦|大廈|[办辦]公室|[广廣][场場]|[停駐][车車][场場]|駐車場|会場|受付|前台|"
    r"酒店|宾馆|賓館|飯店|饭店|ホテル|空港|机[场場]|機場|航站[楼樓]|ターミナル|"
    r"[车車]站|[地高][铁鐵]站|駅(?!弁)|[路街]\s*\d|[上下][车車][点點]|乗り場|のりば|待ち合わせ場所|ロータリー"
)
RIDE = re.compile(
    r"飛行機|班[车車]|公交[车車]|バス(?:停|に|で|が|乗|代|予約)|地下鉄|地[铁鐵]|[车車](?:已[经經]?)?到|[车車]来[了啦]|車が(?:着|来|到着)|"
    r"司[机機]|[车車]牌|接[机機]|送[机機]|接送|接[你您我]|打[车車]|叫[车車]|"
    r"[上下][车車]|高[铁鐵]|动车|動車|航班|班机|班機|出租[车車]|"
    r"運転手|ドライバー|車の?ナンバー|ナンバープレート|タクシー|配車|送迎|お迎え|迎えに|迎えが|"
    r"新幹線|電車|フライト|欠航|運休"
)
CHANGE = re.compile(
    r"変更|変わり|変わった|キャンセル|中止|取り消|取消|改到|改为|改為|改在|改成|改了|改啦|改至|"
    r"改[签簽]|[变變]更|改期|延期|推[迟遲]|提前|延[后後]|遅[れ延ら]|欠航|運休"
)
UNCHANGED = re.compile(
    r"(?:変更|キャンセル|中止|延期)(?:(?:は|が)?(?:なし|無し|ない|ありません)|し(?:ない|ません))|"
    r"(?:没[有]?|沒有|未|无|無|不[会會]?)(?:改[变變]?|[变變]更|取消|推[迟遲]|延期)|"
    r"(?a:\b(?:not|never|isn['’]t|wasn['’]t)\s+(?:rescheduled|cancelled|canceled|postponed|delayed)\b)"
)
PLAN = re.compile(
    r"集合(?!写真)|出発|出[发發]|行程|予定|日程|待ち合わせ|会う|会議|[会會][议議]|予約"
)
# Each label is a search hint. A message can legitimately have several.
KEYWORDS = {
    "request": (
        "依頼・確認",
        (
            r"お願い(?:します|できます|したい|いたします)|お願い[。! ]*$|ください|頂けます|いただけます|確認を|依頼|頼める|"
            r"[请請](?:您|你|大家|帮|幫|尽快|儘快|查收|到|看|发|發|确|確|提|回|在|于|於|把|将|將|提供|安排|联系|確認)|"
            r"麻[烦煩]|[帮幫]我|能否|[请請][问問]|(?a:\b(?:please|could you|can you|would you|kindly)\b)"
        ),
    ),
    "question": (
        "質問",
        r"\?(?=\s|$|[!?。、」』）)\u3040-\u30ff\u3400-\u9fff])|[吗嗎呢么麼][。! ]*$|[请請][问問]|是否|何ですか|でしょうか|できますか|ですか[。! ]*$",
    ),
    "meeting": (
        "会議・通話",
        (
            r"会議|打ち?合わせ|打合せ|ミーティング|面談|定例|通話|[会會][议議]|开会|開會|"
            r"[视視][频頻]通[话話]|[电電][话話][会會]|(?a:\b(?:meeting|meetings|zoom|meet|teams call|conference call|mtg)\b)"
        ),
    ),
    "deadline": (
        "締切・期限",
        (
            r"締め?切り?|〆切|期限|納期|までに|截止|截[止至]日期|[最限][晚迟遲]|交付日期|"
            r"(?:日|点|點|时|時|午|[0-9]:[0-9]{2})前(?:提交|完成|发|發|交)|(?a:\b(?:deadline|due (?:on|by|tomorrow|today)|by (?:eod|noon|\d{1,2}(?:am|pm)?|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b)"
        ),
    ),
    "file": (
        "資料・ファイル",
        (
            r"[资資]料|企画書|提案書|添付|ファイル|スライド|文[档檔件]|附件|[报報]告[书書]?|表格|"
            r"(?a:\b(?:files?|attachments?|attached|documents?|slides?|spreadsheet)\b|\.(?:pdf|docx?|xlsx?|pptx?|csv|zip|txt|png|jpe?g|mp4)\b)"
        ),
    ),
    "link": ("URL", r"(?:https?://|www\.)[^\s<>]+"),
    "money": (
        "支払い・請求",
        (
            r"請求書|見積|請求額|支払|払い込み|振り?込|入金|返金|精算|領収|割り勘|"
            r"付款|支付|收款|[转轉][账帳賬]|[发發]票|[报報][价價]|[报報][销銷]|[红紅]包|退款|"
            r"\d\s*(?:円|元(?!気|素)|人民[币幣])|[¥$]\s*\d|(?a:\b(?:invoice|payment|paid|refund|receipt|quote|usd|cny|jpy)\b)"
        ),
    ),
    "delivery": (
        "配送・受取",
        (
            r"配送|配達|宅配|再配達|発送|出荷|お届け|伝票番号|荷物|受け取り(?:場所|日時|窓口)|追跡番号|"
            r"快[递遞]|物流|[发發][货貨]|包裹|[签簽]收|取件|运单|運單|送[达達]|"
            r"(?a:\b(?:parcel|shipment|shipped|tracking|delivery|delivered|courier)\b)"
        ),
    ),
    "contact": (
        "連絡先",
        (
            r"連絡先|電話番号|メールアドレス|名刺|[联聯][系絡]方式|[电電][话話]号|手机号|手機號|"
            r"微信[号號]|[邮郵]箱|(?a:\b(?:contact details|phone number|e-?mail)\b)|"
            r"(?a:\b[\w.+-]{1,64}@[\w.-]{1,253}\.[a-z]{2,})|(?<!\d)1[3-9][0-9]{9}(?!\d)|(?<!\d)0\d{1,3}-\d{2,4}-\d{4}(?!\d)"
        ),
    ),
    "social": (
        "食事・遊びの約束",
        (
            r"ランチ|ご飯|夕食|食事|飲み会|カフェ|遊ぼう|映画|お茶し|"
            r"吃[个個]?饭|吃飯|[午晚早][饭餐飯]|聚餐|喝茶|咖啡|看[电電]影|聚[会會]|"
            r"(?a:\b(?:lunch|dinner|breakfast|coffee|brunch|party|movie)\b)"
        ),
    ),
}
PATTERNS = {name: re.compile(pattern) for name, (_, pattern) in KEYWORDS.items()}
TOPICS = {name: title for name, (title, _) in KEYWORDS.items()}
TOPICS.update(
    time="日時",
    place="場所",
    ride="移動",
    change="予定変更・取消",
    other="どの分類にも一致しない本文",
)
EN_TIME = re.compile(
    r"(?a:\b(?:today|tomorrow|tonight|noon|midnight|monday|tuesday|wednesday|thursday|friday|saturday|sunday|yesterday|weekend|(?:0?[1-9]|1[0-2])\s*[ap]m)\b)"
)
EN_PLACE = re.compile(
    r"(?a:\b(?:airport|station|lobby|hotel|(?<!email )address|entrance|gate|room|office)\b)"
)
EN_RIDE = re.compile(r"(?a:\b(?:taxi|driver|train|flight|bus|subway|pickup|pick up|car plate)\b)")
EN_CHANGE = re.compile(
    r"(?a:\b(?:rescheduled?|cancel(?:led|ed)?|postponed?|delay(?:ed)?|moved to)\b)"
)


def has_time(text):
    return bool(
        has_clock(text)
        or TIME.search(text)
        or CALENDAR.search(text)
        or SLASH_DATE.search(text)
        or EN_TIME.search(text)
    )


def has_place(text):
    return bool(PLACE.search(text) or NUMBERED_PLACE.search(text) or EN_PLACE.search(text))


def matches_topic(text, topic):
    """Input is normalized. A message can match several independent filters."""
    if topic in PATTERNS:
        return bool(PATTERNS[topic].search(text))
    if topic == "other":
        return not any(matches_topic(text, key) for key in TOPICS if key != "other")
    if topic == "time":
        return has_time(text)
    if topic == "place":
        return has_place(text)
    if topic == "ride":
        return bool(RIDE.search(text) or EN_RIDE.search(text))
    if topic == "change":
        updates = UNCHANGED.sub("", text)
        return bool(
            (CHANGE.search(updates) or EN_CHANGE.search(updates))
            and (
                PLAN.search(text)
                or has_time(text)
                or has_place(text)
                or matches_topic(text, "ride")
                or matches_topic(text, "meeting")
            )
        )
    raise ValueError("unknown topic")
