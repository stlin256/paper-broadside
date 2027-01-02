证据附件均为本次调查生成，公开范围按 MITNC-1.0 / CC BY 4.0 交付。

- witness.py：仅导入 Python 标准库。在线拉取固定提交，校验 SHA-256，用 ast.parse 提取并 exec 上游 to_bool 与 evaluate_noise_sensitivity，运行正常对照和触发反例。
- witness-output.txt：python3 evidence/witness.py 的原始 stdout。
- paper-sha256.txt：固定论文 PDF 的 SHA-256、pdftotext 页码与公式定位。临时 PDF 已删除。
- source-sha256.txt：源码提交、文件 blob/SHA-256、精确行号和差异说明。
- dedupe.txt：四路查重的结构化检索结果。
- upstream-issue-36.json：相关上游 issue 的逐字段核对，作者归属为 NONE，未当作维护者确认。
- link-checks.txt：README 全部外链的 HEAD 请求结果。
- 证据摘抄：只保留固定公开提交的链接、行号、短摘录和原文语境；上游代码不在本附件中重发，转载须遵守上游原许可并保留来源。原创说明、脚本与记录按 MITNC-1.0 / CC BY 4.0 的适用范围公开。
