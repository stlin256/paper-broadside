# 互动卡与证据卡复核记录

- 时间：2027-01-03 01:02（Asia/Shanghai）
- 环境：本地 `astro dev`，`http://127.0.0.1:4321/paper-broadside/contribute/`，Chromium（Playwright headless），分支 `investigate/gr00t-droid-history-wrap`，基于 `origin/main` `e372094`。
- 输入：`submissions/gr00t-droid-history-wrap/README.md` 的八段正文与 `## 证据摘抄` 区块，投稿类型选“新主张”，论文链接填 `arXiv:2503.14734v2`；网页表单未添加图片或附件。

## 实际操作与观察

1. 打开页面，填写八段正文、论文链接与三段证据摘抄，点击“生成 Markdown 草稿”。
   - 预期：预览区出现三状态证据卡，无解析错误，证据摘抄可见。
   - 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；`preview_contains_excerpt=true`，预览文本包含 `iloc[indices_to_load]`、`delta_indices=[-15, 0]` 与“证据摘抄”。
2. 初始状态：按钮“原说法”为 `aria-pressed=true`，其余为 `false`；正文显示论文 §2.3 后训练说明、DROID README 的 `OXE_DROID_RELATIVE_EEF_RELATIVE_JOINT` 与视频 `delta_indices=[-15,0]`，证据边界和来源定位（含 `https://arxiv.org/abs/2503.14734v2`）始终可见。
3. 点击“动手核对”：`aria-pressed` 变为 `false,true,false`，正文显示 `embodiment_configs.py` 第 28–32 行、`sharded_single_step_dataset.py` 第 40–45 行、266 帧回合与第 0、5、14、15 步的预测问题；证据边界和来源定位仍可见。
4. 点击“原说法”：`aria-pressed` 回到 `true,false,false`，说明可前后切换。
5. 点击“揭晓结果”：`aria-pressed` 变为 `false,false,true`，正文显示默认 `allow_padding=False` 下第 0、5、14 步历史/当前帧为 251/0、256/5、265/14，第 15 步回到 0/15，有效步 227 中 15 步受影响（6.6%），开启 `allow_padding=True` 后历史帧均夹到 0；证据边界和来源定位仍可见。
6. 点击“复制证据卡”：按钮变为“已复制完整证据”，剪贴板读取成功，共 2720 字符。逐项检查：标题、一分钟读懂、“原说法 ·”“动手核对 ·”“核对结果 ·”“证据边界 ·”“来源定位 ·”、三条证据摘抄（各含一对 `⟦…⟧`、批注、来源、定位）均在；`clip_excerpt_contains_iloc=true`、`clip_excerpt_contains_delta=true`、`clip_excerpt_contains_marker=true`；没有 `#reader-` 回链（草稿预览尚无案件编号）。
7. 控制台记录到 1 条 403 资源错误（未阻断表单、切换或剪贴板操作）；未发现页面 JavaScript 异常。

## 脱离正文重读复制文本（evidence/copied-evidence-card.txt）

- 对象与条件：能读出对象是 arXiv:2503.14734v2 GR00T N1 与 `NVIDIA/Isaac-GR00T` 固定提交 `83485ee4…` 的 DROID 视频配置和 `extract_step_data`；明确这是 266 帧合成回合的脚本实测，不是重训模型或重跑论文成绩。
- 发现：能读出 `delta_indices=[-15,0]` 需要 15 步前历史帧，但默认 `allow_padding=False` 时负索引直接交给 pandas `.iloc`，从回合末尾回绕；实测第 0、5、14 步历史/当前帧为 251/0、256/5、265/14，第 15 步才变为 0/15；有效步 227 中前 15 步受影响（6.6%），开启 `allow_padding=True` 后历史帧固定为 0。
- 其他解释与局限：写出未加载真实 DROID 视频或模型、未跑训练或评估，不能推断论文成绩下降多少；若维护者有意回绕也属替代解释，但参数文档和推理端重复首帧的做法使训练/推理不一致。
- 来源：给出论文 §2.3、`sharded_single_step_dataset.py` 第 39–45 行与 `embodiment_configs.py` 第 28–32 行；摘抄保留固定提交、行号与一对重点标记。
- 缺口：草稿预览没有发布后的案件回链；未添加图片，故无框选图缺项。

## 结论

本地互动卡与三条证据摘抄均可正常预览、切换和复制；复制文本可独立说明对象、合成条件、发现、影响边界、替代解释、局限和来源，未把数据加载函数实测写成论文端到端成绩重算。

## 2027-01-03 04:27 修订后复核（清理 README 残留 Draft 句）

- 变更：仅更新 `README.md`「AI 参与与利益关系」中已过时的“操作者尚未本人核对……PR 保持 Draft”表述，改为如实记录操作者本人确认与授权（评论 `8313343142`）；八段正文其余内容、3 条证据摘抄及 `audit.py` 未变，`copied-evidence-card.txt` 经重新生成核对保持 2720 字符不变，本节追加到 `interaction-record.md`。
- 实际执行：重跑 `evidence/audit.py`（固定提交 9 个文件 SHA-256 一致，266 帧合成回合 227 步结果与既稿一致）；`parseSubmission` 八字段通过（长度 25/237/153/178/179/118/313，调查记录 4459 字）、`parseExcerpts` 解析 3 条摘抄（文本 1、代码 2）；4 个投稿文件 `scanText` 0 命中；`npm test` 324 项通过。
- 本地 Astro + Chromium（`http://127.0.0.1:4321/paper-broadside/contribute/`）：`#readerError` 为空、预览含摘抄；三步 `aria-pressed` 切换为 `true,false,false` → `false,true,false` → `true,false,false` → `false,false,true`，每步证据边界与来源定位均可见；点击“复制证据卡”读取剪贴板 2720 字符，与 `copied-evidence-card.txt` 逐字一致，含三条摘抄与 `⟦…⟧` 标记、无 `#reader-` 回链、无控制台错误。
