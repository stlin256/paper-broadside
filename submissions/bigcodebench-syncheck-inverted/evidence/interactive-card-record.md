# 本地 GenUI 互动与复制证据卡记录

- 时间（UTC）：2027-01-01T14:30:17.760Z
- 页面：`/paper-broadside/contribute/`，由目标仓库的本地 Astro 7.5.4 开发服务器渲染。
- 浏览器：独立临时 profile 的无头 Chromium 127.0.6533.17；通过 localhost CDP 操作，未向 GitHub 写入或提交。
- 输入：`README.md`；类型：新主张；关联：arXiv:2406.15877v5；正文 SHA-256：`5ab6a606651edad4704bab920a214c1469260c0505d84d0d59e6682ff99befd6`。
- 表单生成：`#readerError` 为空，`.proofCard` 可见；卡片标题与原稿完全一致。

## 三步互动实测

依次点击“原说法”→“动手核对”→“揭晓结果”，再反向／回到首步检查互斥状态。每次只有被点按钮为 `aria-pressed="true"`，`.reading` 的标签与正文均与稿件逐字相同。

### 1. 原说法（按钮：原说法）

原说法 ADVANCED_USAGE.md 说 syncheck 用于在清洗前后检查代码是否有效，并打印有问题的代码。syncheck.py 第 66 行的告警是“only has N samples! But K are expected.”，第 71 行注释说这里检查样本是否足够。按此，nfiles 少于 nsample_check 才应判为不完整。

截图：[ui-step-1.png](ui-step-1.png)

### 2. 动手核对（按钮：动手核对）

动手核对 跑 evidence/verify_syncheck_inverted.py：它从 git 对象读取固定提交的真实 syncheck.py，调用 script()；数据集和 load_solutions 用合成桩。设 nsample_check=2，给单道题 1、2、3 个可编译解，观察告警与“complete/incomplete”汇总。对照组设 nsample_check=None。

截图：[ui-step-2.png](ui-step-2.png)

### 3. 核对结果（按钮：揭晓结果）

核对结果 实测：nfiles=1 无告警，报“All 1 tasks complete!”；nfiles=2 完成；nfiles=3 报“only has 3 samples! But 2 are expected.”及“1/1 tasks incomplete!”。三题同跑时只告警 3 样本题，汇总“1/3 tasks incomplete!”，1 样本题仍算完成。

截图：[ui-step-3.png](ui-step-3.png)

## 复制证据卡实测

- 点击 `.proofCard` 的“复制证据卡”后，按钮实际变为“已复制完整证据”。
- 从系统剪贴板读回独立分享文案，原样保存为 [share-card.txt](share-card.txt)。
- 复制文案共 1234 个 Unicode 字符，7 行，SHA-256：`aef354e54fac0cc8ec95cfb39ba4d18645d107825038183e5eb7f22e5c50244a`。
- 文案包含标题、导读、三段核对文本、证据边界和来源；不包含“调查记录”，不依赖正文或附件跳转即可复述发现和限制。

## 预览隐私预检状态

- 页面摘要：未发现常见敏感字段。图片元数据与受限材料仍需人工检查。
- 备注：（无）
- 条目数：0

## 脱离正文复核

遮蔽“BigCodeBench”名称后，分享文案仍可复述：某代码评测工具的完整性诊断在预期两份时把只有一份的题报成全部完成，反而把三份报成不足；按 enough 与 only has 的语境，预期数更自然是下限，若要求恰好两份，一份仍被错误放行；若只作上限且要求题目存在，数量判定可自洽，但与措辞难合。样本为零时会先走缺失分支，不在此结论内。该完整性判断不被 evaluate 或 sanitize 调用，不改写已有分数。

本记录只说明本地页面实际展示与复制成功；不等同于独立科学复核，也不代表已经发布或创建 PR。
