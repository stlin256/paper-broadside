# 新主张 · SEED-Bench 评测脚本汇总字段缺失

## 一句话标题

SEED-Bench 评测脚本丢掉正确答案字段，汇总即报 KeyError

## 一分钟读懂

这套公开评测用图像和视频多选题测量多模态模型，论文把准确率定义为答对题数除以总题数。固定提交的脚本确实写出题号和预测，却没把正确答案与题型写进记录；随后汇总时读取这两个不存在的字段。标准库见证用一题正常样例得到预测 A，原本应为 100%，却先报 KeyError；空输入还会除零。它说明这条公开复现入口不能完成汇总，不足以推出论文表格分数已改变。

## 原说法

论文第 3.4 节规定按四个选项的似然选出预测，第 4.2 节称准确率是答对题数除以总题数。仓库脚本应执行该评测并输出准确率。

## 动手核对

在投稿目录运行 `python3 evidence/reproduce.py --upstream <UPSTREAM_ROOT>/eval.py`。脚本先验 SHA-256，再用一条 `answer=A` 图像题与返回 A 的假模型直跑 `run_inference`，再改为空列表核对边界。

## 核对结果

实测记录只有 `question_id` 和 `prediction`。非空样例在汇总第一条时抛出 `KeyError: 'gt'`，没有准确率；空列表跳过循环后抛出 `ZeroDivisionError`。独立对照的单题准确率是 100%。

## 证据边界

这证明固定 `eval.py` 的公开入口在非空和空输入都不能完成汇总。未运行模型、数据集或全量表格，不能据此改写论文分数、排名或已发布结果。另有未公开包装器或历史脚本时，需拿到对应版本再对账。

## 来源定位

https://arxiv.org/pdf/2307.16125v2 论文 v2，PDF 第 9 页第 3.4 节与第 4.2 节；https://github.com/AILab-CVC/SEED-Bench/blob/77617150aa1f8606543b6976214efeafbaabe747/eval.py 固定提交，`run_inference` 第 80–147 行；原文件 SHA-256 见 `evidence/replication-output.txt`。

## 调查记录

### 固定版本与主张

调查对象是公开的 SEED-Bench 多模态多选题评测。论文 PDF 下载后核得真实页码为第 9 页。第 3.4 节写明按每个选项的生成似然选最高者，第 4.2 节把 accuracy 定义为正确题数除以总题数。固定代码提交为 `77617150aa1f8606543b6976214efeafbaabe747`，`eval.py` SHA-256 为 `daa0673370cf8e7600974fc7674f1f7b044573de22d50ace7f8c5b61dc594863`。论文 PDF 与提交页均返回 HTTP 200。

### 代码路径与最小对照

`run_inference` 在第 115 行把题目答案放入局部变量 `gt`，第 116–119 行构造的 `answer_record` 只有 `question_id` 与 `prediction`。第 129–130 行却读取 `item['gt']` 和 `item['q_type_id']`。因此一条有效题写完结果后就会在第一条记录处抛出 `KeyError: 'gt'`。若题目列表为空，第 129 行循环不执行，第 146 行 `total_correct / total_count` 变成零除。

见证脚本只导入 Python 标准库。它先校验外部 `--upstream` 文件 SHA-256，再用 AST 提取并直接执行上游的 `filter_questions` 与 `run_inference` 函数体，使用假模型提供四个确定损失值。正常图像题、视频题型 10/11/12、空输入、非法数据类型和非法视频题型均已覆盖。图像/视频/全部/整数题型过滤及非法任务分支也已记录。正常对照预测 A、金答案 A，独立准确率为 100%。完整输出见 `evidence/replication-output.txt`。

### 反例与替代解释

反例不是改变模型输出，而是让评测器面对一个合法的最小样本。它区分了“预测已生成”与“准确率已计算”。一个可能解释是作者用过另一份未公开包装器、旧版脚本或手工汇总生成论文表格；本次没有这些材料，所以不把局部崩溃外推为论文成绩错误。要分辨解释，应取得发布结果所用的确切脚本和运行日志，再用同一版本对账。

### 四重查重

`evidence/dedup-proof.txt` 记录了本地 `data/cases/`、本地 `submissions/`、在线 `https://stlin256.github.io/paper-broadside/registry.json` 及 `gh pr list -R stlin256/paper-broadside --state all --limit 450 --json number,title,state` 的原样零命中输出。

### 许可与 AI 参与

原创代码与文档（本 `README.md`、`evidence/*.py`、`evidence/*.txt`、`evidence/*.md`）采用 `MITNC-1.0 (No Claude)`。原创数据与结构化元数据 JSON（`evidence/sources.json`、`evidence/word-counts.json`）采用 `CC BY 4.0`，依据 `DATA-LICENSE.md`。第三方论文和代码只保留固定 HTTPS 链接与 SHA-256，不重新授权。AI 参与：本稿由 Codex GPT-6.3 Astra 完成，未使用 Claude。

### 附件清单

- `evidence/reproduce.py`：标准库见证脚本，读取外部固定提交并校验哈希后执行真实函数体。
- `evidence/replication-output.txt`：正常对照、反例、边界和错误分支的实跑输出。
- `evidence/dedup-proof.txt`：四重查重命令与原样输出。
- `evidence/sources.json`：来源、版本、页码、哈希和双许可声明。
- `evidence/word-counts.json`：八个正文段落的 Python `len(body)` 计数。
- `evidence/LICENSE.txt`：原创代码/文档、原创 JSON 与第三方材料的许可边界。
- `evidence/share-card.txt`：本地 Astro `/contribute/` 导出的带名称原始复制文本；遮蔽名称仅用于另行回读，见 `evidence/interactive-card-record.md`。
- `evidence/interactive-card-record.md`：本地 Astro `/contribute/` 三步互动实测与遮蔽名称可读性复核记录。
- `evidence/http-check.txt`：论文 PDF、固定提交页和 raw 文件的 HTTP 200 核验。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/AILab-CVC/SEED-Bench/blob/77617150aa1f8606543b6976214efeafbaabe747/eval.py#L130
定位 77617150，eval.py 第 130 行
批注 对照第 116–119 行，写出的记录只有题号和预测。这里先取不到 gt，随后还要读 q_type_id。
~~~
pred, gt, data_type = item['prediction'], ⟦item['gt'], item['q_type_id']⟧
~~~
