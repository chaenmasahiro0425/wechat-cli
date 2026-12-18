# WeChat CLI · wechat-cli

**仕事の締切も、友だちとの約束も。** WeChatからコピーしたメッセージを、好きな言葉や14種類の分類で検索できます。日本語・中国語・英語のキーワードに対応した非公式の読み取り専用ツールです。

[English](docs/en.md)　·　[简体中文](docs/zh-CN.md)　·　[20秒の動画を見る](docs/wechat-cli.mp4?raw=true)　·　[コマンド一覧](docs/guide.md)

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

## 何を探せる？

| 探したい連絡 | 分類名 |
| --- | --- |
| 依頼・質問 | `request`　`question` |
| 会議・締切・予定変更 | `meeting`　`deadline`　`change` |
| 資料・URL・連絡先 | `file`　`link`　`contact` |
| 支払い・配送 | `money`　`delivery` |
| 食事や遊びの約束 | `social` |
| 日時・場所・移動 | `time`　`place`　`ride` |

分類にない話題も `-q` で自由に探せます。`--topic other` はどの分類にも一致しないメッセージを表示します。

## 自分の会話で使う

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

- 対象は指定したテキスト、またはMac版WeChatが選択中の会話で公開する範囲です。アカウントの全履歴を自動で取得する機能はありません。
- 分類はキーワードに基づく候補です。本文は原文で表示します。動画の日本語訳は説明用です。添付ファイルの中身、画像内の文字、音声は検索しません。
- 実行時の外部送信、会話のファイル保存、投稿、下書き操作は行いません。端末履歴やクリップボードには内容が残ることがあります。
- 従来の `./wxtrip` と[出張デモ](demo.txt)も使えます。テストは `make test`。不具合の報告には架空のメッセージを使ってください。

WeChat・Tencentとの提携はありません。[MIT License](LICENSE)
