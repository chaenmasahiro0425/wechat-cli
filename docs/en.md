# wechat-cli

[日本語](../README.md) · **English** · [简体中文](zh-CN.md)

**Remember the message but forget who sent it?** Search past WeChat chats on your Mac. See the conversation, sender, time and original message together in your terminal. This is an unofficial, open-source CLI.

[![Watch the 39-second demo of WeChat search and approval before sending or replying](spot/preview.gif)](spot/wechat-cli.mp4?raw=true)

[Download the 39-second film (MP4)](spot/wechat-cli.mp4?raw=true) · [Still preview](spot/preview.jpg) · [English subtitles](spot/wechat-cli.en.srt?raw=true) · [20-second filter demo](wechat-cli.mp4?raw=true)

See how Codex and Claude Code help you find a last-minute entrance change, then review a message or quoted reply on your Mac. The demo stops at the authentication prompt.

The film has Japanese narration with English and Simplified Chinese subtitles. It uses AI-generated footage, fictional conversations and recreated screens.

## Try it without a WeChat account

With Git and Python 3.9 or later, run these commands in your terminal. The demo uses only the [included sample](../messages.txt). No third-party Python packages are needed.

```sh
git clone https://github.com/chaenmasahiro0425/wechat-cli.git
cd wechat-cli
python3 wechat-cli --demo --topic meeting --topic link
```

The two filters find a meeting message that contains a link.

```text
2026-04-08 08:20:00 Kai
周五的会议改到下午三点。
https://example.org/meet
```

Friday’s meeting moved to 3 pm. The CLI preserves the original language. It does not translate the message.

## Search across chats on a Mac

The experimental `--messages` mode requires macOS 14 or later, a compatible Swift compiler and macOS SDK, and a signed-in WeChat desktop app. The Simplified Chinese interface is the primary target. Other layouts and date formats may fail.

1. In System Settings → Privacy & Security, allow Accessibility and Screen Recording for the terminal app you use. Only message retrieval needs Screen Recording.
2. Open the WeChat chat list or the dedicated chat history search window. Clear the search field and any sender or date filters.
3. Run the following commands from the cloned directory. Enter one search term at the prompt. Leave the window and mouse alone until the search finishes.

```sh
make
./wechat-cli --all-chats --messages --ask
```

The CLI opens **View All** when available and scrolls through both the conversations and their matching messages in the history window. It does not open regular chat threads. If View All is missing, use a broader search to open the dedicated history window, clear the field and run the command again.

For example, the film uses `入口` (entrance). Two fictional results show that the entrance changed from south to east.

```text
【展示会チーム】
2026-04-08 08:15 Kai
会場の入口は南口です。

【会場スタッフ】
2026-04-08 09:40 Lin
入口が東口に変わりました。
```

| Add to the command | What you get |
| --- | --- |
| `-n 10` | The latest ten matches, shown oldest first |
| `--literal` | Only results with the search term in the body, ignoring case and width differences |
| `--chat NAME` | Conversation names containing the text |
| `-s NAME` or `--exact-sender NAME` | A partial or full sender name match |
| `--since 2026-04-01 --before 2026-05-01` | Messages sent in April, in local time |
| `--summary` | Counts by topic, with names and messages omitted |
| `--json` | Machine-readable results, including `partial` and `skipped` |

The filters above apply after retrieval. For the search interface only, use `./wechat-cli --all-chats --ask`. Add `--expand` to open View All. Without `--messages`, exit code 0 only confirms the query was entered. `--summary --json` gives a visible candidate count or `null` when unavailable. Plain `--json` can expose private labels.

## Search files or copied messages

Use a dedicated folder outside any Git repository. Supply one UTF-8 text file per chat in the [sample format](../messages.txt), or use JSON arrays or JSONL records like this one.

```json
{"chat":"Book club","sender":"Mina","time":"2026-04-08 09:10","text":"Lunch at noon?"}
```

Each JSON record needs `sender`, `time` and `text`. If `chat` is omitted, the relative file path without the extension supplies the conversation name. Keep seconds if available.

```sh
./wechat-cli --history ~/WeChatHistory --ask -n 10
./wechat-cli --stdin --topic delivery --json < messages.txt
./wechat-cli --demo --exact-sender Kai --since '2026-04-08 10:00'
./wechat-cli --topics
```

On macOS, copy messages including sender and timestamp and run `./wechat-cli --clipboard --summary`. For plain text, `./wechat-cli --clipboard --lines -q lunch` searches one nonblank line at a time. To read just the currently selected chat, use `./wechat-cli --visible 'Book club'`. This mode only returns visible text and needs Accessibility.

Repeat `-q` or `--topic` on local input to require every condition. Use `--no-quotes` to ignore quoted tails when matching. Original messages remain intact. The 14 categories include `request`, `question`, `meeting`, `deadline`, `file`, `link`, `money`, `delivery`, `contact`, `social`, `time`, `place`, `ride` and `change`. A message may match multiple categories. `other` covers unmatched messages.

## Send or reply on Mac (experimental)

Run `make` and grant Accessibility access to your terminal. Open the intended conversation in WeChat yourself and leave the composer empty. The chat must also appear once in the sidebar. These examples only validate fictional input.

```sh
printf '%s' '{"chat":"Book club","text":"At six."}' | ./wechat-cli send --dry-run
printf '%s' '{"chat":"Book club","quote":"What time?","text":"At six."}' | ./wechat-cli reply --dry-run
```

Use `--check` to verify the current screen without typing or clicking. For a real request, run `./wechat-cli send` or `./wechat-cli reply` and supply one JSON object via stdin. A shell-enabled agent such as Codex or Claude Code can do this too. Review the recipient and message on your Mac and authenticate for each message. Cancel is the default. The CLI never changes chats. Check the account and recipient yourself, as display names can overlap.

Replies require one visible, exact match. Native replies stop if the quote cannot be verified. Only `reply --text-quote` includes the original as plain text. UI support varies by WeChat version. An interrupted operation may leave a draft. `observed` means a matching bubble appeared locally. It does not confirm delivery. Never retry an uncertain result automatically. Keep private content out of command history, agent logs and Git. [Details in Japanese](messaging.md)

## Limits and privacy

- Search covers only history available on this Mac. Deleted or unsynced messages, audio and the contents of attachments are outside its scope.
- Conversation names and message text come from Accessibility. The CLI captures the history window in memory and uses on-device OCR on each header for sender names and time checks. Names can be misread. Images are not saved. Times are shown to the minute.
- In message mode, exit codes are 0 for matches, 1 for none, 2 for an error and 3 for partial retrieval. A missing page, unverified row or the roughly three-minute scan limit can trigger 3. `skipped` counts known missing rows only. `historyComplete` is always `false`.
- `--ask` hides input in the terminal. The query still appears in WeChat, which may keep search history. Search commands never upload conversations, create a search index, decrypt backups or send messages. Keep output and screenshots private. Use only fictional examples in issues.

Run `make test` for tests. The original `wxtrip` command is still available. This project is independent of WeChat and Tencent. [MIT license](../LICENSE)
