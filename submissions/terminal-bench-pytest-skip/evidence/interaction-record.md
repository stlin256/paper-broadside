# 互动卡与证据卡复核记录

- 时间：2027-01-01（Asia/Shanghai）
- 环境：本地 `astro dev`，`http://127.0.0.1:4321/paper-broadside/contribute/`，Chromium（Playwright headless）。
- 输入：`submissions/terminal-bench-pytest-skip/README.md` 的八段正文，投稿类型选“新主张”，论文链接填 `arXiv:2601.11868v1`，网页表单未添加图片或附件。

## 实际操作与观察

1. 打开页面，填写八段正文，点击“生成 Markdown 草稿”。
   - 预期：预览区出现三状态证据卡，无解析错误。
   - 实际：`#readerError` 为空；隐私提示为“未发现常见敏感字段。图片元数据与受限材料仍需人工检查。”；卡片标题为“Terminal-Bench 跳过的测试算通过，空壳 Bitcoin 服务也能过关”。
2. 初始状态：按钮“原说法”为 `aria-pressed=true`，正文显示原说法；证据边界与来源定位（含 `https://arxiv.org/abs/2601.11868v1`）同时可见。
3. 点击“动手核对”：只有“动手核对”为 `aria-pressed=true`，正文显示动手步骤，末尾提问“任务会被判解决吗？”。
4. 点击“原说法”：回到原说法，`aria-pressed` 回到 `true,false,false`，说明可前后切换。
5. 点击“揭晓结果”：只有“揭晓结果”为 `aria-pressed=true`，正文显示“解析器实测”及“整题可被判成功”；证据边界、来源定位仍可见。
6. 点击“复制证据卡”：按钮变为“已复制完整证据”，剪贴板读取成功（1367 字符）。逐项检查：标题、一分钟读懂、“原说法 ·”“动手核对 ·”“核对结果 ·”“证据边界 ·”“来源定位 ·”均在；论文链接、代码固定提交链接均在；未发现 `#reader-` 回链（草稿预览尚无案件编号时符合页面说明）。

## 脱离正文重读复制文本（evidence/copied-evidence-card.txt）

- 对象与条件：能读出对象是 Terminal-Bench 的 terminal-bench-core 0.1.1 任务 get-bitcoin-nodes，并要求“当且仅当”容器状态可接受时测试通过、不能靠捷径作弊。
- 发现：能读出解析器把 4 条 SKIPPED 映射为 PASSED、`_is_resolved` 返回 True；空转 bitcoin_service.py 进程通过进程检查，4 个接口测试因 fixture 跳过。
- 影响：写明该题可被判成功，同时写明不能据此说 2.0 的 89 题成绩已受影响。
- 其他解释与局限：写出作者可能把 skipped/xfail 视为非失败、容器总耗时可能先触发 180 秒超时、该题不在附录 H 的 89 题中、未运行 Docker/真实 harness。
- 来源：给出论文 §2.3、附录 H 与固定提交代码文件行号。
- 缺口：草稿预览无案件回链；正式发布并分配 EVID 后由站点补上。未把本地截图作为附件提交。

## 结论

本地互动卡可正常预览与切换，复制文本可独立说明条件、发现、影响、其他解释、局限和来源；未发现会误导读者或缺失必填项的问题。
