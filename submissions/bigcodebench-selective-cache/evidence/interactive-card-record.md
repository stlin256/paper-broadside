# 本地 GenUI 互动与复制证据卡记录

- 时间（UTC）：2026-12-31T09:42:51.113Z
- 页面：`/paper-broadside/contribute/`，由目标仓库的本地 Astro 7.5.4 开发服务器渲染。
- 浏览器：独立临时 profile 的无头 Chromium 127.0.6533.17；通过 localhost CDP 操作，未向 GitHub 写入或提交。
- 输入：`README.md`；类型：新主张；关联：https://github.com/bigcode-project/bigcodebench；正文 SHA-256：`e27399c326f0d0461c85c97b9c740d43fb846f890ecf03a37d6fe3e7adbe1ec1`。
- 表单生成：`#readerError` 为空，`.proofCard` 可见；卡片标题与原稿完全一致。

## 三步互动实测

依次点击“原说法”→“动手核对”→“揭晓结果”，再反向／回到首步检查互斥状态。每次只有被点按钮为 `aria-pressed="true"`，`.reading` 的标签与正文均与稿件逐字相同。

### 1. 原说法（按钮：原说法）

原说法 ADVANCED_USAGE.md 说 --selective_evaluate 只评指定子集，--subset full 指 BigCodeBench-Full 数据集；README 说评估在样本旁写 *_eval_results.json 和 *_pass_at_k.json。文档提醒结果会缓存、删除可重跑，没说子集结果能冒充全量，也未要求全量前删缓存。

截图：[ui-step-1.png](ui-step-1.png)

### 2. 动手核对（按钮：动手核对）

动手核对 跑 evidence/verify_partial_eval_cache.py：它从 git 对象读取 evaluate.py，用 3 道合成题（每题 2 个样本，题 0 对、题 1/2 错）。先全量运行，应评 3 题、得 1/3。再带 --selective_evaluate 评题 0、1，然后对同一份样本取消该参数跑一次，记录两次实际题号集合与结果。

截图：[ui-step-2.png](ui-step-2.png)

### 3. 核对结果（按钮：揭晓结果）

核对结果 实测：全量对照实际评 {0,1,2} 题，pass@1=0.333。反例首跑 {0,1}、0.500；取消参数后仍只有 {0,1}、标 full；按文档删结果文件重跑另报 KeyError。换全新结果与缓存路径后恢复 {0,1,2}、0.333。

截图：[ui-step-3.png](ui-step-3.png)

## 复制证据卡实测

- 点击 `.proofCard` 的“复制证据卡”后，按钮实际变为“已复制完整证据”。
- 从系统剪贴板读回独立分享文案，原样保存为 [share-card.txt](share-card.txt)。
- 复制文案共 1222 个 Unicode 字符，7 行，SHA-256：`77a1db14453cd683846292c9b4730fdaa344347de7637eceb30ef1ddfb73cf5a`。
- 文案包含标题、导读、三段核对文本、证据边界和来源；不包含“调查记录”，不依赖正文或附件跳转即可复述发现和限制。

## 预览隐私预检状态

- 页面摘要：未发现常见敏感字段。图片元数据与受限材料仍需人工检查。
- 备注：（无）
- 条目数：0

## 脱离正文复核

遮蔽“BigCodeBench”名称后，分享文案仍可复述：某代码评测工具先只评题 0、1，再跑“全量”仍只实际返回题 0、1；换成全新结果和缓存路径才返回三题并把通过率从 0.500 恢复到 0.333。实测为合成三题，未证明已发表榜单受影响。

本记录只说明本地页面实际展示与复制成功；不等同于独立科学复核，也不代表已经发布或创建 PR。
