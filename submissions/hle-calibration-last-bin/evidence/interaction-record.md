# 互动卡与证据卡复核记录

- 时间：2027-01-02 20:23（Asia/Shanghai）
- 环境：本地 `astro dev`，`http://127.0.0.1:4321/paper-broadside/contribute/`，Chromium（Playwright headless），分支 `investigate/hle-calibration-last-bin`，基于 `origin/main` `c9e2aa6`。
- 输入：`submissions/hle-calibration-last-bin/README.md` 的八段正文与 `## 证据摘抄` 区块，投稿类型选“评估挑战”（修订后按维护者建议改为“新主张”，并于 2027-01-02 23:17 复跑，见文末），论文链接填 `arXiv:2501.14249v1`；网页表单未添加图片或附件。

## 实际操作与观察

1. 打开页面，填写八段正文、论文链接与证据摘抄区块，点击“生成 Markdown 草稿”。
   - 预期：预览区出现三状态证据卡，无解析错误，证据摘抄可见。
   - 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；`preview_contains_excerpt=true`，预览文本包含 `calib_err` 与 `range(len(bins) - 1)`。
2. 初始状态：按钮“原说法”为 `aria-pressed=true`，其余为 `false`；正文显示论文 §4.2、Hendrycks 实现说明与表 1/表 2 的 Calibration Error，证据边界和来源定位（含 `https://arxiv.org/abs/2501.14249v1`）始终可见。
3. 点击“动手核对”：`aria-pressed` 变为 `false,true,false`，正文显示 `run_judge_results.py` 第 96–127 行、102–107 行分箱终止边界与 2,500 条合成输入问题；证据边界和来源定位仍可见。
4. 点击“原说法”：`aria-pressed` 回到 `true,false,false`，说明可前后切换。
5. 点击“揭晓结果”：`aria-pressed` 变为 `false,false,true`，正文显示原 `calib_err` 返回 0.0、补全末箱 0.18、正常对照 0 与中段箱 0.18、n=2,158 的 0 与 0.244；证据边界和来源定位仍可见。
6. 点击“复制证据卡”：按钮变为“已复制完整证据”，剪贴板读取成功，共 1952 字符。逐项检查：标题、一分钟读懂、“原说法 ·”“动手核对 ·”“核对结果 ·”“证据边界 ·”“来源定位 ·”、两条证据摘抄（含一对 `⟦…⟧`、批注、来源、定位）均在；`clip_excerpt_contains_calib_err=true`、`clip_excerpt_contains_bin_loop=true`、`clip_excerpt_contains_marker=true`；没有 `#reader-` 回链（草稿预览尚无案件编号）。
7. 控制台记录到 1 条 403 资源错误（未阻断表单、切换或剪贴板操作）；未发现页面 JavaScript 异常。

## 脱离正文重读复制文本（evidence/copied-evidence-card.txt）

- 对象与条件：能读出对象是 arXiv:2501.14249v1 Humanity's Last Exam 的 §4.2、表 1/表 2 与 `centerforaisafety/hle` 固定提交 `22ed3074…` 的 `calib_err`；明确这是纯函数合成实测，不是重跑论文分数。
- 发现：能读出 `bins` 已把最后一箱延到 `len(confidence)`，循环却写 `range(len(bins) - 1)`；2,500 条合成数据下原函数返回 0.0、补全末箱 0.18（18%），正常对照均为 0、中段箱均为 0.18，n=2,158 时末箱 158 条被漏、原 0 而补全约 0.244。
- 其他解释与局限：写出未取得论文逐题预测与置信度，不能换算表 1/表 2 的具体变化，也不能推断“高于 70%”结论是否改变；原始 Hendrycks 工具也有同样循环；最高置信度箱若校准良好，影响可能很小。
- 来源：给出论文 §4.2 第 8 页、表 1，代码第 96–127 行与第 151 行调用；摘抄保留固定版本定位与一对重点标记。
- 缺口：草稿预览没有发布后的案件回链；未添加图片，故无框选图缺项。

## 结论

本地互动卡与两条证据摘抄均可正常预览、切换和复制；复制文本可独立说明对象、合成条件、发现、影响边界、替代解释、局限和来源，未把纯函数实测写成 HLE 端到端成绩重算。

## 2027-01-02 23:17 修订后复核

- 按维护者建议将投稿类型改为“新主张”，在本地 `/contribute/` 页面选择“新主张”，重新填入同一八段正文、论文链接与证据摘抄。
- 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；三步 `aria-pressed` 依次为 `true,false,false` → `false,true,false` → `true,false,false` → `false,false,true`；证据边界与来源定位始终可见；复制证据卡成功，剪贴板 1952 字符，与 `evidence/copied-evidence-card.txt` 逐字一致，含 `calib_err`、`range(len(bins) - 1)` 与 `⟦…⟧`。控制台有 1 条 403 资源错误，未阻断操作，无页面 JavaScript 异常。

## 2027-01-03 01:28 论文版本与算式修订后复核

- 触发：维护者在 PR #666 评论中确认代码与四组合成实测通过，要求统一论文版本（改为实际引用的 `arXiv:2501.14249v12`，2026-10-19）并修正“调查记录”中 `sqrt(0.036×0.81)` 的笔误。
- 修订：`README.md` 的来源定位、调查记录、证据摘抄来源与定位统一为 `v12`（§4.2 第 8 页、表 1 第 9 页；摘要第 4 页）；“原说法”明确表 1 的 GPT-4o 89、o1 83 与表 2 纯文本子集口径；来源定位与手算权重改为 `sqrt(0.04×0.81)=0.18`；`evidence/copied-evidence-card.txt` 同步更新。
- 环境：本地 `astro dev`（127.0.0.1:4321）与 Chromium headless，论文链接 `arXiv:2501.14249v12`，投稿类型“新主张”，分支 `investigate/hle-calibration-last-bin`。
- 实际：重跑 `audit.py` 通过（四组合成断言与固定提交哈希不变）；`parseSubmission`、`parseExcerpts` 通过（2 条摘抄）；4 个投稿文件 `scanText` 均 0 命中；浏览器 `#readerError` 为空，三步 `aria-pressed` 依次为 `true,false,false` → `false,true,false` → `true,false,false` → `false,false,true`，每步证据边界与来源定位均可见；复制按钮显示“已复制完整证据”，剪贴板共 1962 字符，含 `https://arxiv.org/abs/2501.14249v12`、`calib_err`、`range(len(bins) - 1)` 与 `⟦…⟧`，无 `#reader-` 回链；控制台有 1 条 403 资源错误，未阻断操作，无页面 JavaScript 异常。
