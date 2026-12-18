# wechat-cli

[日本語](../README.md) · [English](en.md) · [20 秒演示](wechat-cli.mp4?raw=true)

想找上次的在线活动链接、快递通知或朋友发来的聚餐地点？用 `-q` 搜索任意文字，也可以用 14 种分类筛选工作和日常消息。支持中文、日文和英文关键词，本地文件在本机处理。

## 试用示例对话

需要 Python 3.9 或更高版本和 Git。示例使用虚构对话，无需登录微信或安装第三方依赖。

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

这条消息同时包含会议信息和链接。工具会保留完整原文，不自动翻译。

## 搜索自己的消息

在 Mac 上，先把命令粘贴到终端，暂时不要按回车。在微信里选中并复制需要的消息，保留发送人和时间，然后回到终端按回车。也可以使用 UTF-8 文本文件，按[示例](../messages.txt)依次写入发送人、时间和正文，每一项另起一行。只有正文时，使用 `--lines` 逐行搜索。

```sh
./wechat-cli --clipboard --summary
./wechat-cli --clipboard --lines -q 快递
./wechat-cli --stdin --topic delivery --json < messages.txt
./wechat-cli --demo --exact-sender Kai --since '2026-04-08 10:00'
```

| 参数 | 说明 |
| --- | --- |
| `--topics` | 查看分类列表 |
| `--topic` | request 请求、question 提问、meeting 会议、deadline 截止日期、file 文件、link 链接、contact 联系方式 |
| `--topic` | money 付款、delivery 快递、social 聚餐和活动、time 时间、place 地点、ride 交通、change 变更及取消 |
| `--topic other` | 查看不属于以上分类的消息 |
| `-q` / `-s` | 按正文或发送人名称进行部分匹配。多次使用 `-q` 或 `--topic` 时，所有条件都要满足 |
| `--exact-sender` | 统一全角半角和大小写后匹配完整显示名，同名用户无法区分 |
| `--no-quotes` | 搜索时忽略另起一行的“引用 ”或“> ”及其后文。显示时保留原文 |
| `--since` | 按发送时间筛选。可指定每天的起始时间或具体日期和时间 |
| `-n` | 保留匹配结果中的最后 N 条，按输入顺序显示 |
| `--summary` | 只显示各分类的数量，一条消息可属于多个分类 |
| `--json` | 输出 JSON，`historyComplete` 始终为 `false` |

## 跨会话查找历史消息

要在终端列出匹配消息，完成下方准备后运行 `./wechat-cli --all-chats --messages --ask`。此实验功能需要 macOS 14 以上版本、辅助功能和屏幕录制权限。工具会在「搜索聊天记录」窗口中逐个查看会话的匹配结果并滚动翻页。操作期间请勿切换窗口。没有「查看全部」时，可先打开独立的历史搜索窗口，清空搜索框后再运行。

会话名和正文从辅助功能读取。发送人通过本机文字识别读取，可能有误。工具会核对时间，不保存截图。`--literal` 只保留正文包含关键词的结果，`--summary` 只显示统计，`--json` 返回 `chat`、`sender`、`time` 和 `text`。退出码 0 表示有匹配，1 表示无匹配，2 表示错误，3 表示仅获取部分结果。搜索范围仅限本机微信可搜索的历史记录。

仅打开搜索界面时，在 Mac 上运行 `make`，为终端开启辅助功能权限，然后打开微信会话列表。运行 `./wechat-cli --all-chats --ask`，在终端中隐藏输入关键词。关键词会出现在微信搜索框中，微信可能保留搜索记录。添加 `--expand` 可在出现「查看全部」时点击它。操作期间请勿移动鼠标。[Mac 实验功能](mac.md) 仅覆盖本机微信可搜索的历史记录。

`--summary --json` 只报告可读取的候选行数，无法确认时为 `null`。单独使用 `--json` 可能包含私人会话标签。退出码 0 表示已确认输入关键词，无法据此判断匹配数量或历史是否完整。

用 `./wechat-cli --history ~/WeChatHistory --ask -n 10` 跨文件搜索。请把历史文件放在 Git 仓库之外。每个会话使用一个 [UTF-8 文本](../messages.txt)，也可使用 [JSON 或 JSONL](guide.md)，字段为 `time`、`sender`、`text` 和可选的 `chat`。支持按会话名（`--chat`）、起始时间（`--since`，含）和结束时间（`--before`，不含）筛选。按时间排列所有会话的最新 N 条匹配。文件搜索退出码 0 表示有匹配，1 表示无匹配，2 表示错误。

CLI 不会将聊天记录上传到 GitHub，不会创建消息索引、发送消息或解密备份。请勿分享包含个人信息的终端输出。

原来的 `wxtrip` 命令仍可使用。本项目为非官方工具，与微信和腾讯无关联。[MIT 许可证](../LICENSE)
