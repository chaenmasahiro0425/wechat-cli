# WeChat Trip CLI · wxtrip

中国出張中に「結局、何時にどこで集合だっけ？」と思ったら、WeChatの会話から時間・場所・車の連絡を探せます。日本語と中国語のキーワードに対応しています。

Local, read-only trip filters for WeChat. 非官方工具，支持按时间、地点和用车关键词筛选聊天内容。

## 30秒で試す

Python 3.9以上。デモは架空の会話を使うためWeChatへのログインも追加パッケージも不要です。

```sh
git clone https://github.com/chaenmasahiro0425/wechat-trip-cli.git
cd wechat-trip-cli
python3 wxtrip --demo --topic time -n 1
```

```text
2026-09-08 09:05:00 小雨
集合时间改到10:30，地点改到酒店东门。
请不要在大堂等。
```

当初は10時にロビー集合。変更後は10時半にホテル東口です。上の例では時間に関する最後の1件を原文のまま表示しています。

## 自分の会話で使う

Mac版WeChatで必要なメッセージだけを複数選択し、送信者と日時を含めてコピーします。

| 探したいもの | コマンド |
| --- | --- |
| 集合時間・変更連絡 | `./wxtrip --clipboard --topic time -n 3` |
| 住所・集合場所 | `./wxtrip --clipboard --topic place` |
| 運転手・ナンバー・配車 | `./wxtrip --clipboard --topic ride` |
| 9時以降の小雨さんの連絡 | `./wxtrip --clipboard -s 小雨 --since 09:00` |
| 指定した言葉を含む本文 | `./wxtrip --clipboard -q 东门 --json` |

ファイルからも読めます。入力は [demo.txt](demo.txt) のように送信者、日時（YYYY年M月D日 HH:MM）、本文の順に改行したUTF-8です。本文は複数行でも使えます。別形式のコピーは認識できない場合があります。

```sh
python3 wxtrip --stdin --topic place --json < demo.txt
```

## Macで開いている会話を読む（実験機能）

Swiftコンパイラとmakeが必要です。必要に応じてmacOSのアクセシビリティ設定で使用する端末アプリへの許可を確認してください。コピー方式にはこの許可は不要です。

```sh
make
./wxtrip --visible '出張グループ' --topic ride -n 3
```

会話名を実際の表示名に置き換え、WeChatでその会話を選択したまま実行します。会話一覧で同名が複数見える場合や、選択名が異なる場合は停止します。表示名だけでは本人確認はできません。取得範囲はMac版WeChatが画面上で公開するメッセージのみです。アプリの言語やバージョンで取得できない場合はコピー方式を使ってください。画面読み取りでは送信者と日時を特定できないため、-s と --since は使えません。

## 読み方とプライバシー

- キーワードに一致した候補を入力順に返します。変更や取消の意味は判定しません。最新の予定は原文で確認してください。--since は各日の表示時刻、-n は絞り込み後の末尾件数です。
- 引数なしでは読み取りません。実行時に外部APIへの送信、会話のファイル保存、チャット切り替え、投稿、下書き操作は行いません。端末の出力履歴やクリップボードには内容が残ることがあります。
- JSONの historyComplete は常に false です。終了コードは一致あり 0、該当なし 1、入力・取得エラー 2 です。
- テストは `make test`。デモと標準入力だけを使います。

個人用の wxget をベースに作った非公式ツールです。WeChat・Tencentとの提携はありません。[agent-wechat](https://github.com/thisnick/agent-wechat) の wx とは別の実装で、同CLIに依存しません。

[MIT License](LICENSE)
