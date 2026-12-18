# WeChat Trip CLI · wxtrip

[日本語](../README.md) · [简体中文](zh-CN.md) · [20-second video](wxtrip.mp4?raw=true)

**Did the meeting move from the lobby to the east entrance?** Search selected WeChat messages for changes, times, places and rides. The keyword filters recognize Japanese and Chinese. The CLI prints the original messages in input order.

## Try the fictional chat

Use Python 3.9 or later. The demo needs no WeChat account or third-party packages.

```sh
git clone https://github.com/chaenmasahiro0425/wechat-trip-cli.git
cd wechat-trip-cli
python3 wxtrip --demo --topic change -n 1
```

```text
2026-09-08 09:05:00 小雨
集合时间改到10:30，地点改到酒店东门。
请不要在大堂等。
```

The group now meets at 10:30 by the east entrance of the hotel. The second line asks everyone to avoid waiting in the lobby. The CLI preserves both lines. The translations in this guide and the video are for illustration.

## Search your messages

On macOS, copy the selected messages with senders and timestamps, then run the command. For files, follow the [UTF-8 example](../demo.txt) with a sender line, a timestamp line and one or more lines of text per message.

```sh
./wxtrip --clipboard --topic ride
./wxtrip --stdin --topic place -q 东门 --json < demo.txt
./wxtrip --demo --exact-sender 小雨 --since '2026-09-08 09:00'
```

| Option | Meaning |
| --- | --- |
| `--topic` | Choose one of `time`, `place`, `ride` or `change` |
| `-q` / `-s` | Find a substring in the body / sender name |
| `--exact-sender` | Match a full display name after case and Unicode normalization |
| `--since` | Filter by sent time from HH:MM each day or from a specific date and time |
| `-n` | Keep the last N matching messages in input order |
| `--json` | Return JSON with `historyComplete: false` |

Matches are leads. Check the full conversation for later changes and cancellations. Exit codes are 0 for matches, 1 for no matches and 2 for input or reader errors.

The CLI does not upload, save or post messages. Terminal history and your clipboard can retain text. The optional [macOS reader](mac.md) is experimental and provides text only. This unofficial project is independent of WeChat and Tencent. [MIT](../LICENSE)
