# wechat-cli

**誰との会話だったか忘れても、キーワードから探せます。** Mac版WeChatの全チャットを横断検索。保存した履歴やコピーした会話は日本語・中国語・英語のキーワードや14種類の分類で絞れます。非公式のCLIです。

[English](docs/en.md) · [简体中文](docs/zh-CN.md) · [動画（20秒）](docs/wechat-cli.mp4?raw=true) · [使い方](docs/guide.md)

[![企画書の締切、荷物の受取場所、ランチの約束を架空の会話から探す20秒のデモ](docs/wechat-cli.gif)](docs/wechat-cli.mp4?raw=true)

## まずはデモで試す

Python 3.9以上とGitがあれば使えます。追加パッケージは不要です。デモは[架空の会話](messages.txt)だけを使うのでWeChatへのログインも必要ありません。

```sh
git clone https://github.com/chaenmasahiro0425/wechat-cli.git
cd wechat-cli
python3 wechat-cli --demo \
  --topic deadline \
  -q 企画書
```

**「企画書」と締切の手掛かりが両方あるメッセージが見つかります。**

```text
2026-04-08 09:10:00 Mina
金曜までに企画書の確認をお願いします。
添付：春の企画書.pdf
```

## 全チャットから過去のメッセージを一覧にする

Mac版WeChatにログインしてチャット一覧を開きます。macOS 14以降で[ターミナルの権限](docs/mac.md)を確認してから実行してください。検索語はコマンドの実行後に入力します。

```sh
make
./wechat-cli --all-chats --messages --ask
```

WeChatの履歴検索でチャットごとの詳細を読み、**会話名・日時・送信者・本文**を日時順に表示します。通常のトークは開きません。検索が終わるまでマウスやウィンドウを操作しないでください。

次は架空の表示例です。

```text
【春の読書会】
2026-04-08 09:10 Mina
来月の課題図書は金曜までに決めましょう。

【図書室】
2026-04-08 12:45 Kai
予約した本が届きました。
```

| 目的 | 追加するオプション |
| --- | --- |
| 一致した最新10件を見る | `-n 10` |
| WeChatが拾った候補のうち本文に検索語を含むものに絞る | `--literal` |
| 会話名や期間で絞る | `--chat 読書会 --since 2026-04-01 --before 2026-05-01` |
| 本文や名前を出さずに件数を知る | `--summary` |
| プログラムから読む | `--json` |

送信者名はMac内の文字認識を使うため誤読することがあります。読み切れなければ終了コード3で知らせます。検索対象はMac版WeChatが検索できる履歴です。

[権限・検索候補が少ない場合・取得範囲とJSON](docs/mac.md)

検索画面だけを使う場合は `./wechat-cli --all-chats --ask` を実行します。`--expand` を付けると「すべて表示」を開きます。

## 保存済みの履歴をまとめて検索する

複数の会話を入れた専用フォルダを指定します。次の例は全ファイルから一致した最新10件を表示します。

```sh
./wechat-cli --history ~/WeChatHistory \
  --ask -n 10
```

[履歴ファイルの形式と期間の絞り込み](docs/guide.md)

## コピーや保存済みの会話で何を探せる？

| 探したい連絡 | 分類名 |
| --- | --- |
| 依頼・質問 | `request`　`question` |
| 会議・締切・予定変更 | `meeting`　`deadline`　`change` |
| 資料・URL・連絡先 | `file`　`link`　`contact` |
| 支払い・配送 | `money`　`delivery` |
| 食事や遊びの約束 | `social` |
| 日時・場所・移動 | `time`　`place`　`ride` |

分類にない話題も `-q` で自由に探せます。`--topic other` はどの分類にも一致しないメッセージを表示します。

## コピーした会話から探す

Macでは次の例を1つターミナルに貼り付けます。まだEnterは押さず、WeChatで必要なメッセージを送信者・日時ごとコピーしてください。ターミナルに戻ってEnterを押すと検索できます。

**本文や送信者名を出さずに件数だけ確認する**

```sh
./wechat-cli --clipboard \
  --summary
```

**会議のURLを探す**

```sh
./wechat-cli --clipboard \
  --topic meeting \
  --topic link
```

**配送や受け取りの連絡を最後の3件に絞る**

```sh
./wechat-cli --clipboard \
  --topic delivery -n 3
```

**日時がないコピーからも「ランチ」を探す**

```sh
./wechat-cli --clipboard \
  --lines -q ランチ
```

Mac以外でもUTF-8のテキストを標準入力から検索できます。

```sh
python3 wechat-cli --stdin \
  --topic file --json \
  < messages.txt
```

[入力形式・送信者・引用の扱い・JSON](docs/guide.md)　/　[Macで開いている会話を読む](docs/mac.md)

## 読める範囲とプライバシー

- 全体検索の対象はMac版WeChatがその端末で検索できる履歴です。未同期・削除済みメッセージの復元やアカウント全履歴の取得はできません。
- 分類はキーワードに基づく候補です。本文は原文で表示します。動画の日本語訳は説明用です。添付ファイルの中身、画像内の文字、音声は検索しません。
- CLIは履歴ファイルや検索インデックスを作成せず、会話をGitHubへ送信しません。全体検索では検索語がWeChatに渡ります。検索履歴やターミナル出力に内容が残ることがあります。個人の履歴・検索結果はGit管理外に置いてください。
- 従来の `./wxtrip` と[出張デモ](demo.txt)も使えます。テストは `make test`。不具合の報告には架空のメッセージを使ってください。

WeChat・Tencentとの提携はありません。[MIT License](LICENSE)
