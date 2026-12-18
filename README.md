# WeChat Trip CLI · wxtrip

**「集合は何時？ どの入口？」** WeChatの会話から時刻・場所・移動・予定変更の連絡を探す非公式CLIです。日本語と中国語のメッセージを手元で検索し、一致したメッセージの全文を表示します。

[English](docs/en.md) · [简体中文](docs/zh-CN.md) · [20秒の動画を見る](docs/wxtrip.mp4?raw=true) · [入力形式とオプション](docs/guide.md)

[![架空の会話で変更連絡と車の手配を検索する20秒のデモ。10時のロビー集合が10時半のホテル東口に変更されます。](docs/wxtrip.gif)](docs/wxtrip.mp4?raw=true)

## 30秒で試す

Python 3.9以上とGitがあれば試せます。デモには[架空の会話](demo.txt)を使います。WeChatへのログインも追加パッケージも不要です。

```sh
git clone https://github.com/chaenmasahiro0425/wechat-trip-cli.git
cd wechat-trip-cli
python3 wxtrip --demo \
  --topic change -n 1
```

```text
2026-09-08 09:05:00 小雨
集合时间改到10:30，地点改到酒店东门。
请不要在大堂等。
```

当初は10時にロビー集合。この連絡で **10時半にホテル東口** へ変わりました。`change` で変更・取消の候補を探し、`-n 1` で最後の1件に絞っています。

> 動画の日本語訳は説明用です。CLIはキーワードに一致した原文を入力順に返します。翻訳や予定の確定は行いません。新しい連絡や取り消しがないか原文を確認してください。

## 自分の会話で使う

1. 下からコマンドを1つ選び、ターミナルに貼り付けます。まだEnterは押しません。
2. Mac版WeChatで必要なメッセージだけを複数選択し、送信者と日時を含めてコピーします。
3. ターミナルに戻ってEnterを押します。

**変更・取消を直近3件**

```sh
./wxtrip --clipboard \
  --topic change -n 3
```

**時刻や遅れ**

```sh
./wxtrip --clipboard \
  --topic time
```

**住所やホテルの入口**

```sh
./wxtrip --clipboard \
  --topic place
```

**送迎・運転手・車のナンバー**

```sh
./wxtrip --clipboard \
  --topic ride
```

**表示名が「小雨」で各日9時以降**

```sh
./wxtrip --clipboard \
  --exact-sender 小雨 \
  --since 09:00
```

## ファイルから検索する

送信者・日時・本文を改行で区切ったUTF-8のテキストを使います。本文は複数行でも構いません。

```sh
python3 wxtrip --stdin \
  -q 东门 --json \
  < demo.txt
```

全角・半角や英字の大文字・小文字をそろえて照合します。例えば `-q A10` で「Ａ１０」も見つかります。

[入力例・日付指定・JSON・エラー対処](docs/guide.md)　/　[Macで開いている会話を読む（実験機能）](docs/mac.md)

## プライバシーと開発

- 入力元を指定したときだけ読み取ります。CLIは会話の外部送信・ファイル保存・投稿・下書き操作を行いません。端末履歴やクリップボードには内容が残ることがあります。
- テストは `make test` で実行できます。[日中の60文](test_topics.py)で拾いたい連絡と誤検出を確認します。実際の会話やクリップボードは使いません。Issueにも架空の例を使ってください。
- 個人用の wxget をもとにした非公式ツールです。WeChat・Tencentとの提携はありません。[agent-wechat](https://github.com/thisnick/agent-wechat) には依存しません。

[MIT License](LICENSE)
