# WeChat CLI · wechat-cli

[日本語](../README.md) · [简体中文](zh-CN.md) · [20-second demo](wechat-cli.mp4?raw=true)

Find work requests, meeting links, bills, deliveries and dinner plans in selected WeChat messages. Search any text with `-q` or use 14 keyword filters in Japanese, Chinese and English. Processing stays on your computer.

## Try the fictional chat

Use Python 3.9+ and Git. The demo needs no WeChat account or third-party packages.

```sh
git clone https://github.com/chaenmasahiro0425/wechat-cli.git
cd wechat-cli
python3 wechat-cli --demo --topic meeting --topic link
```

```text
2026-04-08 08:20:00 Kai
周五的会议改到下午三点。
https://example.org/meet
```

The message moves Friday’s meeting to 3 pm. All matching lines, including the meeting link, appear together. Translations are for illustration only.

## Search your own messages

On a Mac, paste the command into your terminal first. Copy the relevant messages from WeChat, then press Enter in the terminal. For files, follow the [UTF-8 sample](../messages.txt) with a sender line, a timestamp line and one or more lines of text. With plain text, add `--lines` to search one nonblank line at a time.

```sh
./wechat-cli --clipboard --summary
./wechat-cli --clipboard --lines -q lunch
./wechat-cli --stdin --topic delivery --json < messages.txt
./wechat-cli --demo --exact-sender Kai --since '2026-04-08 10:00'
```

| Option | Meaning |
| --- | --- |
| `--topics` | List available filters |
| `--topic` | Work and messages — request, question, meeting, deadline, file, link, contact |
| `--topic` | Everyday life — money, delivery, social, time, place, ride, change |
| `--topic other` | Find messages that match no category |
| `-q` / `-s` | Match a substring in the body / sender. Repeat `-q` and `--topic` to require every condition |
| `--exact-sender` | Match the full name after Unicode normalization and case folding |
| `--no-quotes` | Ignore quoted tails starting on a new line with “引用 ” or “> ” when matching. Output preserves the full message |
| `--since` | Filter by sent time from HH:MM each day or from a specific date and time |
| `-n` | Keep the last N matches in input order |
| `--summary` | Print counts only. Messages may match multiple topics |
| `--json` | Output JSON with `historyComplete: false` |

The CLI searches supplied text or the [experimental macOS reader’s](mac.md) current view. It does not fetch full history, inspect attachment contents, upload, save or send messages. Your terminal and clipboard may retain text. Check the originals for context. Exit codes are 0 for matches, 1 for no matches and 2 for errors.

The previous `wxtrip` command still works. This unofficial tool is independent of WeChat and Tencent. [MIT](../LICENSE)
