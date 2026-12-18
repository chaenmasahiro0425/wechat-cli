# メッセージ検索ガイド

[← WeChat CLI](../README.md)　/　[Macの画面読み取り](mac.md)

## どの形式で渡す？

- **送信者と日時がある**　[架空の会話](../messages.txt)と同じ順で、送信者、日時、本文を改行で区切ります。複数行の本文も1件として扱います。
- **本文だけコピーした**　`--lines` を付けます。空行を除いた各行が独立した検索対象になります。送信者、日時、引用の境界は判定しません。
- **画面に表示中の会話を読む**　Mac専用の実験機能 `--visible NAME` を使います。送信者と日時は利用できません。

```text
Mina
2026年4月8日 09:10
金曜までに企画書の確認をお願いします。
添付：春の企画書.pdf
Kai
2026年4月8日 10:15
快递已送达，请到前台取件。
```

UTF-8、BOM付きUTF-8、LF、CRLF、CRに対応します。日時は `2026年4月8日 09:10`、`2026-04-08 09:10:00`、`2026/4/8 下午3:05` など。時刻の前に午前・午後・上午・下午・AM・PMも使えます。本文中の日時だけの行とその直前の行は新しい見出しと解釈されることがあります。

## そのまま試せる検索例

```sh
./wechat-cli --topics
./wechat-cli --demo --summary
./wechat-cli --demo -q 企画書 -q pdf
./wechat-cli --demo --topic file --topic request
./wechat-cli --demo --exact-sender Kai --since '2026-04-08 10:00'
./wechat-cli --stdin --topic social --json < messages.txt
```

| 引数 | 動作 |
| --- | --- |
| `--topics` | 分類名を一覧表示。会話は読み取りません |
| `--demo` / `--stdin` / `--clipboard` / `--visible NAME` | 入力元を1つ選択。後ろ2つはmacOS専用 |
| `--lines` | 標準入力・クリップボードの本文を1行ずつ検索 |
| `-q TEXT` | 本文の部分一致。正規表現は使いません |
| `--topic NAME` | 分類を指定。`-q` と `--topic` を繰り返すと全条件を満たすメッセージだけを表示 |
| `--no-quotes` | 改行後の「引用 」や「引用：」「> 」以降を検索・集計から外す。表示には引用を含む原文を使用。`--lines` とは併用不可 |
| `-s NAME` / `--exact-sender NAME` | 送信者の部分一致 / 表記をそろえた後の完全一致。同じ表示名の人は区別できません |
| `--since 09:00` | 各日の9時以降に送信されたメッセージ。本文中の時刻は対象外 |
| `--since '2026-04-08 09:00'` | 指定日時以降。日付だけならその日の0時から。タイムゾーン変換なし |
| `-n 3` | 絞り込み後の末尾3件。入力順を保ちます |
| `--summary` | 絞り込み・末尾件数の適用後に総件数と分類別件数だけを表示。本文、送信者、送信日時は出力しません |
| `--json` | 結果をJSONで出力。集計との併用も可能 |

## 分類の目安

| 分類 | 手掛かりの例 |
| --- | --- |
| `request` | お願いします、麻烦、please |
| `question` | 質問符、请问、でしょうか |
| `meeting` | 会議、開會、meeting |
| `deadline` | 納期、截止、deadline |
| `file` | 資料、附件、ファイルの拡張子 |
| `link` | http、https、wwwで始まるURL |
| `money` | 請求書、付款、invoice |
| `delivery` | 発送、快递、parcel |
| `contact` | 電話番号、連絡先、メールアドレス |
| `social` | 食事、聚餐、lunch |
| `time` | 日付・曜日・時刻・遅れ |
| `place` | 住所、入口、建物番号 |
| `ride` | 移動、送迎、運転手 |
| `change` | 予定に関係する変更や中止 |
| `other` | どの分類にも一致しないメッセージ |

複数の分類に当てはまるときはそれぞれに数えます。Unicode NFKCとcasefoldで表記をそろえて照合します。文脈・否定表現の判定は限定的です。簡体字と繁体字の自動変換や翻訳は行いません。

## JSONと終了コード

```sh
./wechat-cli --demo --topic delivery --json
```

```json
{
  "scope": "input",
  "historyComplete": false,
  "messages": [
    {
      "time": "2026-04-08 10:15:00",
      "sender": "Kai",
      "text": "快递已送达，请到前台取件。"
    }
  ]
}
```

`historyComplete` は常に `false` です。`--visible` は `scope` が `visible`、`--lines` は `lines` となり、各要素は `text` のみです。`--summary --json` では `messages` の代わりに `total` と各分類の件数 `topics` を返します。

終了コードは一致ありで0、該当なしで1、入力・取得エラーで2です。端末の色は `NO_COLOR=1` で無効にできます。パイプやリダイレクト時は見出しや装飾を付けません。
