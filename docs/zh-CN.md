# WeChat CLI · wechat-cli

[日本語](../README.md) · [English](en.md) · [20 秒演示](wechat-cli.mp4?raw=true)

想找上次的会议链接、快递通知或朋友发来的聚餐地点？用 `-q` 搜索任意文字，也可以用 14 种分类筛选工作和日常消息。支持中文、日文和英文关键词，所有处理都在本机完成。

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

搜索范围仅限提供的文字或 [Mac 屏幕读取功能](mac.md) 获取的当前会话内容。工具不会自动获取所有聊天记录，不会读取附件内容，也不会上传、保存或发送消息。终端和剪贴板可能保留内容。分类结果仅供参考，请查看原文确认。退出码 0 表示找到匹配消息，1 表示无匹配，2 表示参数、输入或读取错误。

原来的 `wxtrip` 命令仍可使用。本项目为非官方工具，与微信和腾讯无关联。[MIT 许可证](../LICENSE)
