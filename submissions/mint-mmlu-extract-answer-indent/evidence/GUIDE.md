# MINT 附件读法

所有命令从本目录执行，路径均为示意的相对路径。复算用 Python 3.12.3。使用 Unix 换行，勿开启 Python 的优化开关。下面三步可以分开做。

## 1　不下载原始材料，先核数字

~~~sh
sha256sum -c SHA256SUMS.txt
python3 -I verify_mint_mcq.py
~~~

第一条核附件字节，第二条只用标准库检查行号、终止条件、改判分类、分母、各列成功率、回归、排名、区间和证据卡的四组计数。显示的作者汇总与从题级计数重建的结果交叉核对。印刷数另比对三个固定摘要。这里只能确认附件内部的关系。

在 ranks.csv 里筛选 source=1、table=3、metric=4、model=11 或 12。setting=0 表示无反馈，1 为有反馈，2 为后者减前者。先看 old_n 和 new_n 两列整数。用下列命令可以只显示这六行。要数出整张表涉及的不同设置，按来源和表号筛选，将 run 与 subtract 两列合并去重并去掉 0。表 3 有 42 组。表 2 至 4 合并共 129 组。

~~~sh
python3 -I - <<'PY'
import csv
for r in csv.DictReader(open('ranks.csv', encoding='utf-8')):
    if (r['source'],r['table'],r['metric'])==('1','3','4') and r['model'] in ('11','12'):
        print(*(r[n] for n in 'model setting old_n new_n low_n high_n clear_n rank_old rank_new'.split()))
PY
~~~

## 2　用原文和数据核对输入

到 [ICLR 页面](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8a0d3ae989a382ce6e50312bc35bf7e1-Abstract-Conference.html) 取 [PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/8a0d3ae989a382ce6e50312bc35bf7e1-Paper-Conference.pdf) 和 [补充压缩包](https://proceedings.iclr.cc/paper_files/paper/2024/file/8a0d3ae989a382ce6e50312bc35bf7e1-Supplementary-Conference.zip)，分别存为 iclr.pdf 和 supplement.zip。主仓库可从 [3f7f12c](https://github.com/xingyaoww/mint-bench/tree/3f7f12c10bf763be1e6dbdeb42feb57624121f61) 取。把 [8eda598 的原文件](https://github.com/xingyaoww/mint-bench/blob/8eda5988d087cf2ba4d5dd5e759e2dcfe1bce19f/mint/tasks/reasoning.py) 存为 author.py。也可按下例取得两版代码，仓库含大量日志。

~~~sh
git clone --no-checkout https://github.com/xingyaoww/mint-bench.git mint-bench
git -C mint-bench checkout --detach 3f7f12c10bf763be1e6dbdeb42feb57624121f61
git -C mint-bench show 8eda5988d087cf2ba4d5dd5e759e2dcfe1bce19f:mint/tasks/reasoning.py > author.py
python3 -I options.py mint-bench supplement.zip
python3 -I verify_mint_mcq.py --pdf iclr.pdf
~~~

options.py 只读日志，不加载作者代码。它独立拆分题干，从记为成功的末次回答中找唯一完整选项。最后一条另需 Poppler 的 pdftotext（本次 24.02.0），提取表 2 至 4 逐项核对。也可将参数换成 [arXiv v2](https://arxiv.org/pdf/2309.10691v2) 或 [v3](https://arxiv.org/pdf/2309.10691v3)。[v1](https://arxiv.org/pdf/2309.10691v1) 只作版本对照。

输入校验清单里的相对路径均起于各自的原始根目录。inputs.sha256 列出主仓库的 2,490 份结果及 26 个相关输入。iclr.sha256 列出压缩包内 1,208 份结果和一份题目文件。sources.sha256 另列文献、压缩包、[源码归档](https://codeload.github.com/xingyaoww/mint-bench/tar.gz/3f7f12c10bf763be1e6dbdeb42feb57624121f61)、作者文件和内存中应用单处变化后的文件摘要。最后一个仅用于对照程序打印值，无须创建同名文件。

## 3　复跑作者评分和汇总函数

在隔离的本地环境安装依赖。用新建的空输出目录。程序核验来源字节后，只加载指定模块和六个笔记本函数。日志中的文本和程序不会作为代码运行，压缩包无需解压。

~~~sh
python3 -m venv env
env/bin/python -m pip install numpy==2.3.5 sympy==1.14.0 pandas==2.3.3 statsmodels==0.14.6 scipy==1.16.3 patsy==1.0.3
env/bin/python -IB replay.py mint-bench supplement.zip rerun --author author.py --notebook
python3 -I verify_mint_mcq.py --input rerun --pdf iclr.pdf
for f in repo.csv repo_other.json repo_nb.csv iclr.csv iclr_other.json iclr_nb.csv
do
    cmp "$f" "rerun/$f"
done
~~~

replay.py 默认比较主分支与只应用 8eda598 那一处修改的版本。加上 --author 后再运行作者原文件，核两种修订版结果是否相同。--notebook 启用汇总，省略时只需 NumPy、SymPy，但缺少后续整表核验所需的两份 nb 文件。不同浮点库有可能影响回归末位，表格显示和按整数重排的结果应单独比对。

## 文件和数字列

- repo 表示主仓库，iclr 表示会议附件。source 分别为 1、2。每个来源独立编号。将清单中以 /reasoning/mmlu/results.jsonl 结尾的路径去掉这个后缀，对剩下的完整字符串用 Python 默认顺序排序，从 1 起即为 run。不要先拆散路径排序。item 为原始 task_id，范围 0 到 75，文件中的行序未必是题号顺序。
- repo.csv 和 iclr.csv 每行一题。turns、tries 是实际消耗的总轮数和提交次数。log、old、new 依次为存档、原版重放、修订版重放的成功位。open=1 表示修订后没有结束，且两种预算都有余额。new=0 时不能把它自动视为一次完整交互失败。
- kind 仅划分改变的原成功记录。1 是开头单标记与错项全文唯一相符，2 是标记符合该条件但文字不符，3 是其他取出 B、C、D 的情况，4 是取出选项范围外字母。0 表示未改，5 预留给失败转成功，本次为零。also_ref、marks、leading、exact 依次表示是否也含标准项标记、形如字母加可选空格和右括号的标记数、是否以选项标记开头、是否属第 1 类。letter_hit 表示变化行原先能否直接通过字母包含测试。以上诊断在未变行填零。
- empty 是重建的空动作数，error 为出错终止位，tools、parsed_tools 分别是记录与重放的工具次数。closed_tags 是有完整答案标签对的动作数，segments 是末动作中闭合答案段数。
- 两份 other.json 按运行号依次为其他七个任务的原文件行序成功位。每个数组依次为 TheoremQA、GSM8K、HotpotQA、MATH、ALFWorld、HumanEval、MBPP。缺失任务是空数组，不当作零分。原文件内已检查题号不重复。
- 两份 nb.csv 是作者函数的汇总。version 为 0 或 1，分别表示原判或修订。reason、decision、code、micro 为四项百分数。web 列是原网站数据的对照，无对应值记 −1。slope、r2 是从五个无反馈分数拟合的斜率与决定系数，只记在有完整五点的第五轮行，不适用记 −99。
- options.csv 仅列能明确匹配独一选项全文的原成功记录。form=1 为只写文字，2 为还带一致的字母和标点。correct 依参考字母判断。simple=1 额外要求只出现一个带右括号的字母标记且以该标记开头。不匹配完整选项的记录不因缺席而判错。

## ranks.csv 的读法

model 按表 2、3 自上而下从 1 到 21 编号，22 是表 4 另有的 GPT-3.5 16k。第 1–6 行是 CodeLlama 的 7B、13B、34B，各先基础版后指令版。第 7–12 行是 Llama 2 的 7B、13B、70B，各先基础版后对话版。13、14 是 Lemur，15、16 是 Vicuna，17–21 为论文的闭源组。表 4 的模型号依印刷顺序为 21、19、22、5、11、12、6，标识的是提供反馈的模型。

| 表 | setting | metric |
|---|---|---|
| 2 | 1 至 5 是轮数上限，0 是五点回归 | 4 总分，5 斜率，6 决定系数 |
| 3 | 0 无反馈，1 有反馈，2 有反馈减无反馈 | 0 MMLU，1 推理，2 决策，3 代码，4 总分 |
| 4 | 0 提供方与受评方的无反馈分差，1 提供反馈后受评方的增益 | 4 总分 |

- run 是主项，subtract 是减项。0 表示不适用。den 为共同分母。old_n、new_n 是原始与固定回答重评的成功数或净增。low_n、high_n 为只允许未完记录继续时的上下限。clear_n 是从原判只扣第 1 类的敏感性对照。回归行不适用成功计数，den=0，计数位填 −99。
- paper、display_old、display_new 分别为印刷值、按作者显示精度重建的原值和修订值。表 3 未单列 MMLU，记 −99。old、new、low、high、clear 由未舍入计数计算，导出保留八位小数。比例单位是百分数，差值单位是百分点，决定系数无单位。
- rank 为全列名次，group 为论文组内名次。表 4 不分组，组内名次位填 −1。best、worst 对每个模型分别将自己的端点与各对手相反端点比较。表 4 各行共用的减项在排名时抵消。回归上下限枚举每个轮数下整数成功数的组合。并不声称所有端点能同时出现。
- 方案为运行前在本地记录，没有外部时间戳。完整选项的扩展格式检查、会议附件和作者分支是后续反查。数字文件不含题面、选项文字、模型答复、对话或个人资料。第三方资料按原来源取得。
