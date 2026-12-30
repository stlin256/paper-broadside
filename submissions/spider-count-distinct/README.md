# 新主张 · [Spider（EMNLP 2018）](https://aclanthology.org/D18-1425/)

## 一句话标题

Spider 问有几种宠物，数成几只也能得“完全匹配”

## 一分钟读懂

Spider 测试模型能否把日常提问写成数据库查询。它把查询拆成几部分来评分。问“有几种宠物”时，同一种只能数一次。仓库示例却把每只都算上，仍得了“完全匹配”。在仓库的 1034 条示例中，有 27 条参考查询只做一件事，数出一张表中某一列有多少种取值。这 27 条预测都漏了去重，其中 25 条算出的数字与参考查询不同。按数据库和参考查询合并重复问法，14 组里有 13 组结果不同。作者公开说明过评分会忽略去重，读分数时要留意这个约定。下面可以亲手数一次。

## 原说法

Spider 论文第 6 节用“完全匹配”衡量两条查询整体是否等价，要求各部分都正确，允许某些部分调换顺序，忽略具体取值。配套示例说明另写明，评分脚本不检查表示去重的 DISTINCT 关键词。

## 动手核对

打开示例目录的 dev.sql 第 56 题，它问有几种宠物。把数据库里宠物类别这一列写成三张纸条，猫、狗、狗。照参考查询，把相同的纸条叠起来，数有几叠。照预测查询，摊开数有几张。哪一个数回答了原题？如果打开“保留去重”选项，按执行结果打分和按查询结构打分会一致吗？

## 核对结果

实测参考查询返回 2（种），示例预测返回 3（只），原评分器仍判完全匹配。把数字不同的 25 条单独交给后续评分器，每题只用原库，打开“保留去重”后，按执行结果比较，0 条通过。同一次运行按查询结构判完全匹配，25 条全通过。

## 证据边界

评分器可能为兼容旧成绩而沿用宽松规则。有两条示例所在列没有重复值，漏掉去重也算出相同的数。本次只比较公开示例和参考查询，未复现论文测试集或完整多库评测，不能据此推算任何模型的分数或排名变化。

## 来源定位

https://github.com/taoyds/spider/tree/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation_examples EMNLP 2018 论文 D18-1425 第 3916 页第 6 节。目录内 README.md 第 11 行、dev.sql 第 166–170 行、gold_example.txt 与 pred_example.txt 第 56–57 行。数据库 pets_1 的 Pets 表 PetType 列。后续 taoyds/test-suite-sql-eval 版本 e97acc5，evaluation.py 第 608–628、770–772 行，参数 --keep_distinct。

## 调查记录

### 要核对的主张

当题目要求数不同取值时，Spider 公开评分器给出完全匹配，能保证两条查询在题目所用的数据库上返回同一个数吗？只要有一对非空、可执行、返回不同整数的查询获得该分，就能反驳这种读法。这里的判据是参考查询的实际输出，不假设每道自然语言题都只有一个合理答案。

[Yu 等，EMNLP 2018 正式版](https://aclanthology.org/D18-1425.pdf#page=6)（[DOI](https://doi.org/10.18653/v1/D18-1425)）第 3916 页第 6 节介绍分部比较和整体等价，第 3917 页解释了不同写法可能被误拒、单库执行也可能碰巧相同。[arXiv v5](https://arxiv.org/pdf/1809.08887v5#page=6) 第 6 节的完全匹配条件相同。论文没有承诺检查每一个 SQL 关键词。[示例说明第 11 行](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation_examples/README.md#L3-L11)明确写了去重例外。这里核对该例外是否会改变一个数，以及怎样读后续工具的两列成绩。

### 最小核对

打开[第 56、57 题](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation_examples/dev.sql#L166-L170)，对照[参考文件](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation_examples/gold_example.txt#L56-L57)和[预测文件](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation_examples/pred_example.txt#L56-L57)的同一行。可在 pets_1.sqlite 上把两种算法并排运行。

```sql
SELECT COUNT(DISTINCT PetType), COUNT(PetType) FROM Pets;
```

对每个非空取值 v，记出现次数为 n(v)。普通计数是各 n(v) 之和，去重计数是出现过的非空取值个数。两者相差 ∑ᵥ(n(v) − 1)，只对出现过的非空值求和。这里猫出现 1 次，狗出现 2 次，差值为 1。分别执行原查询，各自只返回一个整数，排除了多行结果的排序或重复行比较规则。对照第 296、297 行，shop 表的 9 个位置互不重复，两种算法都返回 9。

### 怎样选样

2026-12-30 核对。先定下单列去重计数和只删去重词的测试，再查代码和数据。看到仓库自带预测后，增加了更窄的原样示例分析。以下两组有重叠，不能相加。

1. 用固定版本 Spider 的 gold_example.txt 和 pred_example.txt 按行配对，各 1034 行。37 行参考查询含 COUNT(DISTINCT …)，排除同时返回两个计数的 598、599 行。其余 35 行均只返回一个计数，逐行核实数据库名和参考查询都与镜像中的 dev_gold.sql、dev.json 一致。没有假定两个版本整份文件相同。
2. **原有示例**取其中全部形如 `SELECT COUNT(DISTINCT 列) FROM 表` 的 27 行，不含筛选和连接。只按参考查询选取。忽略大小写和空白后，这 27 行对应的仓库预测都恰好只少去重词。实际运行原文件中的查询，25 行数字不同。按「数据库名、参考 SQL 原文」合并后是 14 组中的 13 组。行号按 1 起算见[逐行结果](evidence/results.txt)，末列 1 表示入选本组。
3. **人工对照**取全部 35 行，分别从参考查询中只删除括号内的 DISTINCT 及紧随的空白。33 行数字改变，按相同方法合并后为 18 组中的 17 组。另外把参考查询原样当预测，核对评分器能否放行正确输入。

### 评分实测

表中每格是「完全匹配通过数 / 执行比较通过数」。两项各自的分母见列头。每个库目录只放该题原始的一个 SQLite 文件。两种工具都用 `--etype all`，后续工具未开启常量替换。第 4 行是为查原因临时改过的程序。

| 工具与条件 | 原有示例 27 行 | 其中数字不同的 25 行 | 人工删词 35 行 | 原样对照 35 行 |
| --- | ---: | ---: | ---: | ---: |
| Spider 原脚本 | 27 / 2 | 25 / 0 | 35 / 2 | 35 / 35 |
| 后续工具默认 | 27 / 27 | 25 / 25 | 35 / 35 | 35 / 35 |
| 后续工具加 `--keep_distinct` | 27 / 2 | 25 / 0 | 35 / 2 | 35 / 35 |
| 上一行再将内部 `DISABLE_DISTINCT` 改成 False | 0 / 2 | 0 / 0 | 0 / 2 | 35 / 35 |

原脚本的执行比较能区分这 25 行。后续工具加上保留选项也能区分它们，但同一次运行给出的完全匹配仍全部通过。诊断改动让结构比较识别了缺词，连碰巧同数的两行也拒绝了。它不能充当通用的语义裁判。

### 追到代码

- Spider 版本 b7b5b8c。[解析器](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/process_sql.py#L194-L226)能记录列的去重标记。[默认开关](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation.py#L31-L34)使[列重建](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation.py#L697-L720)把这一标记清空。[评分入口](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation.py#L537-L554)用重建后的结构比较完全匹配，执行比较仍[运行原字符串](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/evaluation.py#L614-L632)。[2018 年首次公开版本](https://github.com/taoyds/spider/blob/62399af0ac54710c80feac61545b7385c65b1e75/evaluation.py#L31-L33)已有此开关，历史版本仅静态核对。
- Spider [更新记录](https://github.com/taoyds/spider/blob/b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c/README.md#L7-L15)含标注修订和 2020 年改用测试套件准确率的公告。后续工具 e97acc5 的[参数说明](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/README.md#L32-L36)和[兼容性说明](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/README.md#L71-L72)解释了默认设置。[执行路径](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/exec_eval.py#L184-L203)默认在两边[移除去重词](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/parse.py#L139-L141)。[同一入口](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/evaluation.py#L608-L629)只把命令行选项传给执行比较。结构比较仍由[内部开关](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/evaluation.py#L766-L772)控制。报告结果时宜分别写明两项设置。

### 复算材料

实测用 Python 3.12.15、SQLite 3.53.1。将 [check.py](evidence/check.py) 和 [results.txt](evidence/results.txt) 放在同一空目录，在该目录执行以下命令。脚本按完整提交号从本地 Git 对象读取评分代码，在临时目录运行。下载后复算本身不联网。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install nltk==3.9.2 sqlparse==0.5.5 tqdm==4.67.1
export NLTK_DATA="$PWD/nltk_data"
python -m nltk.downloader -d "$NLTK_DATA" punkt_tab
git clone https://github.com/taoyds/spider.git spider
git clone https://github.com/taoyds/test-suite-sql-eval.git suite
curl -fL 'https://huggingface.co/datasets/HAL-9001/spider-databases/resolve/4a01bbac6520cd35b216db9e1724e5e1ada60aa4/spider_data.zip' -o spider_data.zip
python check.py > reproduced.txt
diff -u results.txt reproduced.txt
```

[数据镜像说明](https://huggingface.co/datasets/HAL-9001/spider-databases/blob/4a01bbac6520cd35b216db9e1724e5e1ada60aa4/README.md)标注来源为 Yale 分发包。脚本校验压缩包 SHA-256 为 `00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b`。另从[第二份镜像](https://huggingface.co/datasets/Chinastark/spider_datasets/blob/f0a791ee0347baa9f63ea9404df59edcfea2d7f3/database/pets_1/pets_1.sqlite)下载宠物数据库，比对两份文件的 SHA-256 一致。未逐库与 2018 年发行包核对。Python 3.12 会对后续工具中的正则写法给出转义警告，两次运行的标准输出逐字节一致。

### 反证、适用范围和披露

[Zhong 等（2020）第 5.3 节](https://aclanthology.org/2020.emnlp-main.29.pdf#page=5)已讨论规则放宽，[ETM 第 3–4 页](https://arxiv.org/pdf/2407.07313#page=3)也讨论了关闭去重检查及聚合内外的区别。本次补充仓库原预测的配对计数，以及命令行开关和内部开关的实测差别。已查两个仓库的更新记录或说明、公开议题标题和正文，未找到针对这组配对数字的更正。若固定输入实测返回同数，或相同配置下完全匹配拒绝了差异样本，应撤回相应行的结论并重算。替换数据库、换版本或改配置需要另测。

仓库仅将预测列作示例，未据此归属某个模型。文中所有数量均来自上述核对。未用论文表 2 的测试预测，未跑完整多库套件，未推断线上配置、成绩变化或作者意图。某些问法可能有歧义，例如第 579 题看起来要列出地址，参考查询却给出计数。本稿比较两条 SQL 的输出，不把 25 行全部判作自然语言理解错误。

OpenAI Codex（GPT-6）辅助选题、检索、写脚本、执行、核对与撰稿。两套工具、两个数据镜像和重复运行均有共同来源，属于同一次自查。利益关系随 PR 披露。附件仅含本次编写的复算脚本和实测输出，允许公开。原创文档与代码按 MITNC-1.0（No Claude），原创结果数据按 CC BY 4.0 授权。论文、原始数据、示例文件与评分器仅链接，权利归各自权利人。
