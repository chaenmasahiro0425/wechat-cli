# WeChat Trip CLI · wxtrip

[日本語](../README.md) · [English](en.md) · [20 秒演示视频](wxtrip.mp4?raw=true)

**集合地点改到酒店东门了吗？** 用 wxtrip 在本地筛选微信聊天记录，查找时间、地点、用车和行程变更通知。支持中文和日文关键词，按输入顺序显示原文。

## 试用示例对话

需要 Python 3.9 或更高版本。示例使用虚构对话，无需登录微信或安装第三方依赖。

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

原定 10 点在酒店大堂集合，后来改为 10 点半在酒店东门集合。`change` 筛选可能涉及变更或取消的消息，`-n 1` 只显示匹配结果中的最后一条。

## 搜索自己的聊天记录

在 Mac 版微信中选中并复制需要的消息，保留发送人和时间。也可以使用 UTF-8 文本文件，按[示例](../demo.txt)依次写入发送人、时间和正文，每一项另起一行。正文可以有多行。

```sh
./wxtrip --clipboard --topic ride
./wxtrip --stdin --topic place -q 东门 --json < demo.txt
./wxtrip --demo --exact-sender 小雨 --since '2026-09-08 09:00'
```

| 参数 | 用途 |
| --- | --- |
| `--topic` | 选择 `time` 时间、`place` 地点、`ride` 用车及交通或 `change` 变更及取消 |
| `-q` / `-s` | 按正文或发送人名称进行部分匹配 |
| `--exact-sender` | 统一全角半角和大小写后匹配完整显示名，同名用户无法区分 |
| `--since` | 按发送时间筛选。可指定每天的起始时间或具体日期和时间 |
| `-n` | 保留匹配结果中的最后 N 条，按输入顺序显示 |
| `--json` | 输出 JSON，`historyComplete` 始终为 `false` |

工具只按关键词筛选，不会翻译或判断最终行程。请查看原文，确认是否有后续变更或取消。退出码 0 表示找到匹配消息，1 表示无匹配，2 表示参数、输入或读取错误。

工具不会上传、保存或发送聊天消息。终端和剪贴板可能保留内容。可选的 [Mac 屏幕读取功能](mac.md) 仍处于实验阶段，只能获取正文。本项目是非官方工具，与微信和腾讯无关联。[MIT 许可证](../LICENSE)
