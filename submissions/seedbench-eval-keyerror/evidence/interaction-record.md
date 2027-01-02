# 互动卡与证据卡复核记录

- 时间：2027-01-02 20:40（Asia/Shanghai）
- 环境：本地 `astro dev`，`http://127.0.0.1:4321/paper-broadside/contribute/`，Chromium（Playwright headless），分支 `investigate/seedbench-eval-keyerror`，基于 `origin/main` `c9e2aa6`。
- 输入：`submissions/seedbench-eval-keyerror/README.md` 的八段正文与 `## 证据摘抄` 区块，投稿类型选“评估挑战”（修订后按维护者建议改为“新主张”，并于 2027-01-02 23:18 复跑，见文末），论文链接填 `arXiv:2307.16125v2`；网页表单未添加图片或附件。

## 实际操作与观察

1. 打开页面，填写八段正文、论文链接与证据摘抄区块，点击“生成 Markdown 草稿”。
   - 预期：预览区出现三状态证据卡，无解析错误，证据摘抄可见。
   - 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；`preview_contains_excerpt=true`，预览文本包含 `answer_record`、`item['gt']` 与“证据摘抄”。
2. 初始状态：按钮“原说法”为 `aria-pressed=true`，其余为 `false`；正文显示论文摘要、§3.4、19,242 道题、12 个维度、18 个模型及 EVALUATION.md 的评估说明，证据边界和来源定位（含 `https://arxiv.org/abs/2307.16125v2`）始终可见。
3. 点击“动手核对”：`aria-pressed` 变为 `false,true,false`，正文显示 `eval.py` 第 116–119 行与第 129–134 行、4 道合成题设置和运行 `audit.py` 的提示；证据边界和来源定位仍可见。
4. 点击“原说法”：`aria-pressed` 回到 `true,false,false`，说明可前后切换。
5. 点击“揭晓结果”：`aria-pressed` 变为 `false,false,true`，正文显示原 `run_inference` 抛 `KeyError: 'gt'`、4 条预测写入 `results.json`、补字段后类型 1、类型 3 均为 50.00% 与总计 50.00%；证据边界和来源定位仍可见。
6. 点击“复制证据卡”：按钮变为“已复制完整证据”，剪贴板读取成功，共 2411 字符。逐项检查：标题、一分钟读懂、“原说法 ·”“动手核对 ·”“核对结果 ·”“证据边界 ·”“来源定位 ·”、两条证据摘抄（含一对 `⟦…⟧`、批注、来源、定位）均在；`clip_excerpt_contains_keyerror=true`、`clip_excerpt_contains_gt_lookup=true`、`clip_excerpt_contains_marker=true`；没有 `#reader-` 回链（草稿预览尚无案件编号）。
7. 控制台记录到 1 条 403 资源错误（未阻断表单、切换或剪贴板操作）；未发现页面 JavaScript 异常。

## 脱离正文重读复制文本（evidence/copied-evidence-card.txt）

- 对象与条件：能读出对象是 arXiv:2307.16125v2 SEED-Bench 与 `AILab-CVC/SEED-Bench` 固定提交 `991e849b…` 的 `eval.py`；明确这是固定提交 `run_inference` 的合成输入实测，不是重跑论文成绩。
- 发现：能读出第 116–119 行 `answer_record` 只写入 `question_id` 与 `prediction`，第 130 行却读取 `item['gt']` 和 `item['q_type_id']`；4 条合成输入下原函数打印“Calculating accuracy...”后抛 `KeyError: 'gt'`，预测已写入 `results.json`，补上两字段后各类型与总计 50.00%。
- 其他解释与局限：写出未加载真实模型或完整题库，未重算表 3 或排行榜；预测文件可能由外部脚本汇总，不能推断已发布分数错误；若维护者另有汇总脚本也不受影响。
- 来源：给出论文摘要、§1、§3.4、表 3，代码第 80–147 行及第 115–130 行，EVALUATION.md 第 14–22 行；摘抄保留固定提交与一对重点标记。
- 缺口：草稿预览没有发布后的案件回链；未添加图片，故无框选图缺项。

## 结论

本地互动卡与两条证据摘抄均可正常预览、切换和复制；复制文本可独立说明对象、合成条件、发现、影响边界、替代解释、局限和来源，未把最小桩上的函数实测写成论文端到端成绩重算。

## 2027-01-02 23:18 修订后复核

- 按维护者建议将投稿类型改为“新主张”，在本地 `/contribute/` 页面选择“新主张”，重新填入同一八段正文、论文链接与证据摘抄。
- 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；三步 `aria-pressed` 依次为 `true,false,false` → `false,true,false` → `true,false,false` → `false,false,true`；证据边界与来源定位始终可见；复制证据卡成功，剪贴板 2411 字符，与 `evidence/copied-evidence-card.txt` 逐字一致，含 `KeyError`、`item['gt'], item['q_type_id']` 与 `⟦…⟧`。控制台有 1 条 403 资源错误，未阻断操作，无页面 JavaScript 异常。
