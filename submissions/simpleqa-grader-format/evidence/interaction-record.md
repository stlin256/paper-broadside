# 互动卡与证据卡复核记录

- 时间：2027-01-02 20:15（Asia/Shanghai）
- 环境：本地 `astro dev`，`http://127.0.0.1:4321/paper-broadside/contribute/`，Chromium（Playwright headless），分支 `investigate/simpleqa-grader-format`，基于 `origin/main` `c9e2aa6`。
- 输入：`submissions/simpleqa-grader-format/README.md` 的八段正文与 `## 证据摘抄` 区块，投稿类型选“新主张”，论文链接填 `arXiv:2411.04368v1`；网页表单未添加图片或附件。

## 实际操作与观察

1. 打开页面，填写八段正文、论文链接与证据摘抄区块，点击“生成 Markdown 草稿”。
   - 预期：预览区出现三状态证据卡，无解析错误，证据摘抄可见。
   - 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；`preview_contains_excerpt=true`，正文与摘抄中的 `re.search(r"(A|B|C)", grading_response)` 和 `NOT ATTEMPTED` 出现在预览文本中。
2. 初始状态：按钮“原说法”为 `aria-pressed=true`，其余为 `false`；正文显示原说法（论文 §2.4 与附录 A 的两种格式），证据边界和来源定位（含 `https://arxiv.org/abs/2411.04368v1`）始终可见。
3. 点击“动手核对”：`aria-pressed` 变为 `false,true,false`，正文显示 `simpleqa_eval.py` 第 112–126 行、`re.search` 输入与待判断问题；证据边界和来源定位仍可见。
4. 点击“原说法”：`aria-pressed` 回到 `true,false,false`，说明可前后切换。
5. 点击“揭晓结果”：`aria-pressed` 变为 `false,false,true`，正文显示 CORRECT→C、INCORRECT→C、NOT ATTEMPTED→A，正常对照 A/B/C 3/3，`Answer: B`→A；证据边界和来源定位仍可见。
6. 点击“复制证据卡”：按钮变为“已复制完整证据”，剪贴板读取成功，共 1971 字符。逐项检查：标题、一分钟读懂、“原说法 ·”“动手核对 ·”“核对结果 ·”“证据边界 ·”“来源定位 ·”、两条证据摘抄（含一对 `⟦…⟧`、批注、来源、定位）均在；`clip_excerpt_contains_regex=true`、`clip_excerpt_contains_not_attempted=true`、`clip_excerpt_contains_marker=true`；没有 `#reader-` 回链（草稿预览尚无案件编号）。
7. 控制台记录到 1 条 403 资源错误（未阻断表单、切换或剪贴板操作）；未发现页面 JavaScript 异常。

## 脱离正文重读复制文本（evidence/copied-evidence-card.txt）

- 对象与条件：能读出对象是 arXiv:2411.04368v1 SimpleQA 的官方提示词与 `openai/simple-evals` 固定提交 `652c89d0…` 的评分代码；局限写清“未调用裁判模型、未重跑论文分数”，且裁判严格输出单字母时缺陷不触发。
- 发现：能读出提示词同时允许三种英文判词与 A/B/C 字母；`re.search(r"(A|B|C)", grading_response)` 取首个大写 A/B/C，`__call__` 将 A/B/C 映射为正确/错误/未作答；因此 CORRECT/INCORRECT→未作答，NOT ATTEMPTED→正确；正常对照 A/B/C 3/3 正确。
- 其他解释与局限：写出若裁判严格输出单字母则不触发，官方实际输出分布未知，不能据此推断论文表中错误率或排名变化；只对固定提交做解析器实测，没有调用 API 或重跑数据集。
- 来源：给出论文 §2.4 与附录 A（第 11–12 页）、代码第 79/86–91 行提示词与第 125–126 行正则，摘抄保留固定版本定位和原文/代码边界。
- 缺口：草稿预览没有发布后的案件回链；未添加图片，故无框选图缺项。

## 结论

本地互动卡与两条证据摘抄均可正常预览、切换和复制；复制文本可独立说明对象、条件、发现、影响方向、替代解释、局限和来源，未把解析器实测写成端到端评测。
