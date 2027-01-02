# 新主张 · ToolQA（arXiv:2306.13304v1）

## 一句话标题

ToolQA Coffee Hard 的价格区间生成器把正数最低价固定当成 0

## 一分钟读懂

ToolQA 要用外部表格生成需要工具才能回答的问题，并把程序算出的答案当金标。Coffee Hard 的“价格区间”应是所选日期内最高价减最低价。固定代码把最低价先设为 0，只在遇到更小数值时更新。咖啡价格为正时它永远不更新，所以区间会多算最低价。标准库 AST 实测两行价格从 2 到 6，代码给 6.0，正确值是 4.0。这个发现说明受影响题目的金标会错，不能直接推出整套榜单或模型排名变化。

## 原说法

论文第 2、5 页（§3.4）把程序生成描述为产生精确答案，并在第 6 页说明模型答案与规范化金标做精确匹配。第 4 页表 1 列出 Coffee 为表格语料，Hard 划分有 130 道题。按此口径，价格区间金标应由选定日期的最高价和最低价共同决定。

## 动手核对

打开固定 notebook 的 `cells[11]`（第 12 个代码单元）。给 `question21_gen` 两行同一货币数据，Low=[2.0,4.0]、High=[5.0,6.0]，运行一次。手算 `max(High)-min(Low)`，再与生成的 answer 比较。另用 Low=[0.0,2.0] 作边界对照。

## 核对结果

纯标准库 witness 在线拉取并校验固定 notebook 后，用 AST 提取并执行原函数。边界对照输出 6.0 USD，触发输入也输出 6.0 USD；手算分别为 6.0 USD 和 4.0 USD。差异来自 `lowest_price=0`，不是浮点舍入。结果已写入 witness-output.txt。

## 证据边界

这证明生成器在所有最低价为正的输入上会漏掉真实最低价，受影响的参考答案可能把区间扩大到最高价。没有逐条重算全部 130 道 Hard 题，也没有据此估计任何模型分数变化。若原始数据允许负价，初始化错误可能偶尔被掩盖，需用完整 Coffee 数据逐题统计实际命中数。

## 来源定位

https://arxiv.org/pdf/2306.13304v1 arXiv v1，PDF 第 2、4、5、6 页。 https://raw.githubusercontent.com/night-chen/ToolQA/acf55534d6dcd81df84df7b5d01ebdd14508367a/dataset_generation/hard_questions/hard_coffee.ipynb commit acf55534，`cells[11]` `question21_gen`。https://github.com/night-chen/ToolQA/issues/10 上游线索见附件。

## 调查记录

固定版本与查重：论文 PDF SHA-256 为 `ebffe799d729df742800ef42660f9071b7c53b70fd4a5e6dc335b2e47331bdc9`，notebook SHA-256 为 `35e833522aab866bca0fcd03ffe8ecd13083b0c998892c5fd7e6e591fa226049`（与仓库当前 `main` HEAD 一致）。四路查重于 2026-12-31 UTC 完成，本地 `data/cases`、本地 `submissions`、在线 `registry.json` 与 GitHub 全量 460 条 PR 均零命中，详见 `evidence/dedup-proof.txt`。

证据方法：`evidence/witness.py` 只用 Python 标准库，从 raw.githubusercontent.com 拉取固定 commit，校验哈希，用 AST 提取 notebook `cells[11]`（第 12 个代码单元）的 `question21_gen` 并执行。FakeFrame 只提供原函数访问的 `Date`、`Low`、`High`、`Currency`、`loc`、`iloc` 接口，不重写目标逻辑。正常边界与触发反例的原始输出在 `evidence/witness-output.txt`。PDF 页码、印刷页码、代码位置、上游 Issue 元数据和许可记录在 `evidence/paper-code-notes.txt`。

互动卡预览与许可：本稿已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，导出的完整分享文本与实测记录见 `evidence/share-card.txt` 与 `evidence/interactive-card-record.md`。官方代码仓库标注 Apache-2.0，本稿只提交原创核查文字、标准库 witness 和输出，不复制论文 PDF、notebook 源文件或原始数据。OpenAI Codex（GPT-6.3 Astra）与操作者协作完成资料定位、脚本编写、独立复核与互动卡实测，未调用 Claude。MITNC-1.0 / CC BY 4.0 仅按目标仓库投稿约定声明，第三方材料仍以其原许可为准。

上游 notebook 摘抄仅保留固定提交中五行原始 JSON 并置于其 Apache-2.0 许可语境，链接与批注用于核对，不重新授权 notebook 或数据。

附件清单：
- `evidence/dedup-proof.txt`：四路查重的精简结果，可公开。
- `evidence/witness.py`：固定 commit 拉取、哈希校验、AST 提取和标准库复算脚本，可公开。
- `evidence/witness-output.txt`：正常边界与触发反例的原始输出，可公开。
- `evidence/paper-code-notes.txt`：PDF 页码、哈希、代码位置、Issue 元数据和许可记录，可公开。
- `evidence/share-card.txt`：Astro `/contribute/` 互动卡导出的完整分享文本，可公开。
- `evidence/interactive-card-record.md`：`/contribute/` 页面三步切换与复制文本实测记录，可公开。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/night-chen/ToolQA/blob/acf55534d6dcd81df84df7b5d01ebdd14508367a/dataset_generation/hard_questions/hard_coffee.ipynb#L327-L331
定位 acf55534，hard_coffee.ipynb 原始 JSON 第 327–331 行（cells[11] 的 source[11–15]）
批注 第 12 个代码单元先把最低价设为 0，再只在更小值出现时更新，正数 Low 区间因此保留错误下界。
~~~
    "        lowest_price = ⟦0⟧\n",
    "        highest_price = 0\n",
    "        for row_id in range(len(sub_data)):\n",
    "            if sub_data.iloc[row_id][\"Low\"] < lowest_price:\n",
    "                lowest_price = sub_data.iloc[row_id][\"Low\"]\n"
~~~
