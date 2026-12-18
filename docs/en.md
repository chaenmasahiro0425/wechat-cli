# wechat-cli

[日本語](../README.md) · [简体中文](zh-CN.md) · [20-second demo](wechat-cli.mp4?raw=true)

Find work requests, meeting links, bills, deliveries and dinner plans in selected WeChat messages. Search any text with `-q` or use 14 keyword filters in Japanese, Chinese and English. Local transcripts are processed on your computer.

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

## Find older messages across chats

To list matching messages in the terminal, use `./wechat-cli --all-chats --messages --ask` after setup. This experimental mode needs macOS 14+, Screen Recording and Accessibility. Leave WeChat in front while the CLI scrolls the dedicated history results. If View All is missing, start from an empty dedicated history search window. The Simplified Chinese UI is the primary target.

The CLI reads chat names and bodies via Accessibility. It uses on-device OCR on message headers for sender names and timestamp checks. Names may be misread. Images are never saved. Use `--literal` for a normalized substring match, `--summary` for counts or `--json` for `chat`, `sender`, `time` and `text`. Exit 3 indicates partial retrieval. Exit 1 means no matches, 2 means an error and 0 means matches. Results cover searchable history on this Mac only.

To open the search UI only, run `make`, allow Accessibility for your terminal and open the WeChat chat list. Run `./wechat-cli --all-chats --ask` to enter a query privately in the terminal. The query appears in WeChat. Add `--expand` to click View All when available. Leave the mouse still while searching. The [Mac integration](mac.md) is experimental. Results depend on the history available to the Mac app. WeChat may retain queries.

`--summary --json` reports the visible candidate row count or `null` if unclear. `--json` alone may include private labels. Exit 0 confirms that the query was entered. This does not confirm a match or complete history.

For local history use `./wechat-cli --history ~/WeChatHistory --ask -n 10`. Keep transcripts outside Git. Use one [UTF-8 text](../messages.txt) per chat or [JSON/JSONL](guide.md) with `time`, `sender`, `text` and optional `chat`. Filter by `--chat`, `--since` (inclusive) and `--before` (exclusive). The last N matches span all files in chronological order. Exit codes for file search are 0 for matches, 1 for no matches and 2 for errors.

The CLI does not upload chats to GitHub, create a message index, send chat messages or decrypt backups. Treat terminal output as private.

The previous `wxtrip` command still works. This unofficial tool is independent of WeChat and Tencent. [MIT](../LICENSE)
