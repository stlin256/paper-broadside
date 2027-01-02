# 本地 GenUI 互动与复制证据卡记录

- 时间（UTC）：2026-12-31T09:28:52.399Z
- 页面：`/paper-broadside/contribute/`，由目标仓库的本地 Astro 7.5.4 开发服务器渲染。
- 浏览器：独立临时 profile 的无头 Chromium 127.0.6533.17；通过 localhost CDP 操作，未向 GitHub 写入或提交。
- 输入：`README.md`；类型：新主张；关联：arXiv:2412.18194；正文 SHA-256：`15be0a1aa449e2cc374dcb5e8a18efbd84cf27d222f93cf12ef82f766104af3f`。
- 表单生成：`#readerError` 为空，`.proofCard` 可见；卡片标题与原稿完全一致。

## 三步互动实测

依次点击“原说法”→“动手核对”→“揭晓结果”，再反向／回到首步检查互斥状态。每次只有被点按钮为 `aria-pressed="true"`，`.reading` 的标签与正文均与稿件逐字相同。

### 1. 原说法（按钮：原说法）

原说法 VLABench 论文表 6 把 Set Dining Table 列为餐具摆放任务。固定提交 condition.py 第 23 行称 offset 为“其他轴上实体间可接受的偏移”，第 39 行用于非排序轴；set_dining_table 与 set_dining_chopstick 配置都设 axis=[0]、offset=0.1。

截图：[ui-step-1.png](ui-step-1.png)

### 2. 动手核对（按钮：动手核对）

动手核对 打开固定提交 condition.py 第 30–41 行。设刀、盘、叉的 x 坐标分别为 −0.2、0、0.2 米，三点等高、y 都为 0；再把叉子的高度从 0.84 改成 1.34 米。按文档，0.5 米应超过 0.1 米容差。先判断第 39 行在“叉子高 0.5 米”和“叉子低 0.5 米”时各返回什么。

截图：[ui-step-2.png](ui-step-2.png)

### 3. 核对结果（按钮：揭晓结果）

核对结果 执行真实 OrderCondition（坐标为桩）：等高 True；叉子高 0.5 米仍 True，低 0.5 米 False；靠后 0.5 米 True，靠前 0.5 米 False。set_dining_chopstick 配置的 1000 个种子中，501 个初始 order 已为 True；set_dining_table 为 0/1000。

截图：[ui-step-3.png](ui-step-3.png)

## 复制证据卡实测

- 点击 `.proofCard` 的“复制证据卡”后，按钮实际变为“已复制完整证据”。
- 从系统剪贴板读回独立分享文案，原样保存为 [share-card.txt](share-card.txt)。
- 复制文案共 1231 个 Unicode 字符，7 行，SHA-256：`bb32e0ca7838140749edf275c28ed33ff2679f6885d1b7f938b6381560fd41fa`。
- 文案包含标题、导读、三段核对文本、证据边界和来源；不包含“调查记录”，不依赖正文或附件跳转即可复述发现和限制。

## 预览隐私预检状态

- 页面摘要：未发现常见敏感字段。图片元数据与受限材料仍需人工检查。
- 备注：（无）
- 条目数：0

## 脱离正文复核

遮蔽 VLABench 名称后，分享文案仍说明：顺序条件把 offset 说成其他轴可接受的偏移，代码却只做单向相减；叉子高出盘子 0.5 米仍成功，低 0.5 米失败。真实配置生成器下，set_dining_chopstick 的 1000 个初始种子有 501 个已满足唯一成功条件。只测配置坐标与桩物理，未跑 MuJoCo，不能外推榜单。

本记录只说明本地页面实际展示与复制成功；不等同于独立科学复核，也不代表已经发布或创建 PR。
