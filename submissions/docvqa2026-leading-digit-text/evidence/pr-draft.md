# 建议 PR 标题

DocVQA2026 eval_utils 把数字开头普通文本误判为数字单位

# 建议 PR 正文

这份投稿核查 DocVQA2026 固定 commit `f0cc620b040e159380a2d9476608c54b5a774178` 的 `eval_utils.py`。论文 v1 第 7 页规定，非数量类普通文本使用 ANLS 文字匹配。代码的数字正则把 `2024 report` 解析成数值 2024 与单位 `report`，参考答案 `2024 reports` 因单位不同在 L119–L120 直接返回 false。按论文式（1），两串只差一个字符，ANLS 为 0.916666666667，应超过 0.9 阈值。

`evidence/witness.py` 通过标准库 AST 加载外部固定文件，先校验 SHA-256，再执行上游函数。15 个对照通过。单独的 experiment 可通过，加入 2024 后跳过文本评分。仅附保留原许可的短摘抄。影响范围仍需逐题预测和线上部署日志确认。OpenAI Codex GPT-6.3 Astra 参与核查和写稿，未使用 Claude。
