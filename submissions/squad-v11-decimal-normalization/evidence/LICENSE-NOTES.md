# 附件清单 · 来源、用途、可公开范围与许可

> 本清单随投稿草稿一并提交，逐项列出来源、用途、可公开范围与许可（按项目 CONTRIBUTING.md 附件要求）。

| 附件 | 来源 | 用途 | 可公开范围 | 许可 |
| --- | --- | --- | --- | --- |
| `audit_squad_v11.py` | 本次原创 | 全量统计复算脚本（仅标准库） | 可公开 | MITNC-1.0（随稿授权） |
| `verify_eval_v11.py` | 本次原创 | 官方 evaluate() 四组对照与探针复跑脚本 | 可公开 | MITNC-1.0（随稿授权） |
| `stats_v11.json` | 本次原创（派生自 SQuAD dev-v1.1） | 统计结果与涉题清单（仅含 id 与答案文本） | 可公开 | 原创统计结果按 CC BY 4.0；派生自 SQuAD 数据的 id/答案文本部分遵守 SQuAD 数据集 **CC BY-SA 4.0** |
| `verify_output.txt` | 本次原创（运行输出） | 四组对照、max 逻辑、探针对照的真实输出 | 可公开 | CC BY 4.0 |
| `evaluate-v1.1.py`（引用，不随稿再分发） | allenai/bi-att-flow master `squad/evaluate-v1.1.py`，commit 49004549，SHA-256 f5a673db…9bd09 | 核查对象；正文以固定提交链接引用 | 公开仓库已有 | 原仓库许可（Apache-2.0 历史版本，以仓库 LICENSE 为准） |
| `dev-v1.1.json`（引用，不随稿再分发） | https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v1.1.json，SHA-256 95aa6a52…72c9 | 核查对象；以官方 URL + 哈希固定版本 | 官方公开下载 | CC BY-SA 4.0（SQuAD 官方数据许可） |

## 脱敏检查

- 全部附件为原创脚本与统计输出，不含个人信息、密钥、本机绝对路径（脚本内路径均为占位说明）。
- 统计数据仅含题目 id、答案文本与计数，符合 SQuAD CC BY-SA 4.0 的派生范围限制。
