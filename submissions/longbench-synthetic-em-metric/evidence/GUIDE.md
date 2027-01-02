# LongBench 附件读法

从本目录运行，使用 UTF-8 和 LF，勿开 Python 优化。所有操作在自己新建的工作目录或副本里做。原始输入按各来源许可另取。前一节不需要下载资料或接触模型。下文表中的百分数都在 0 至 100 之间，百分数作差用百分点。

## 1　先验数字

~~~sh
sha256sum -c SHA256SUMS.txt
python3 -I check.py
~~~

第二条只依赖 Python 标准库，按题把命中数除以数字总数，先加分数再求平均，另算两种二元口径，核对 13 组自造对照、三版实测分数、证据卡和印刷数的算术关系。把任务编号 3 的 167、175 行与其余行分开看，可得中文检索例子的两项加数。切勿把百分数列直接当作每题满分为 1 的得分。

~~~sh
python3 -I - <<'PY'
import csv
for r in csv.DictReader(open("archive_rows.csv", encoding="utf-8")):
    if r["task"] == "3" and int(r["hits"]):
        print(*(r[k] for k in "row blocks distinct hits original_pct single strict".split()))
PY
~~~

若同时有 [ACL 正式 PDF](https://aclanthology.org/2024.acl-long.172.pdf)、[arXiv v1](https://arxiv.org/pdf/2308.14508v1)、[v2](https://arxiv.org/pdf/2308.14508v2)，可运行 python3 -I check.py --pdf acl.pdf。v1、v2 用对应文件替换。此选项另需 Poppler 的 pdftotext（本次 24.02.0），校验 PDF 哈希及表 3 的 24 个印刷值，不解读源预测。核验附件只能确认内部关系，要验证输出特征还需原文件。

## 2　复跑上游评分器

本次为 Python 3.12.3。只取 [LongBench](https://github.com/THUDM/LongBench) 的 Git 对象即可，须含早期历史。三版对应 5998677、26505c8、2e00731，完整提交号及输入哈希在 inputs.sha256。提示还可从 [26505c8 源码包](https://codeload.github.com/THUDM/LongBench/tar.gz/26505c81c149b0b6232e9e1ae4e9bac2477f0397) 取得，清单中称 orig.tar.gz。输入摘要的路径先列提交号再列该提交内的相对路径。

~~~sh
git clone --no-checkout https://github.com/THUDM/LongBench.git LongBench
git -C LongBench checkout --detach 26505c81c149b0b6232e9e1ae4e9bac2477f0397
python3 -m venv env
env/bin/python -m pip install numpy==2.3.5 jieba==0.42.1 fuzzywuzzy==0.18.0 rouge==1.0.1 setuptools==80.9.0 six==1.17.0
env/bin/python -IB reproduce.py LongBench toy
python3 -I check.py --input toy --limit 0
~~~

不修改仓库。脚本从 Git 读固定文件并核对哈希，临时生成普通 pred 目录，运行原来的 eval.py 主入口和逐条 scorer。对照版只将普通 scorer 的第 73 行换为去首尾空白后的整串相等，文件 SHA-256 为 0f978e25167f3629c4b88cff817f2cb478e3c07b16f8ae9e2d32bb0c48f48d33。上游依赖全部真实导入。本次 jieba 产生弃用提示，fuzzywuzzy 提示使用纯 Python 路径，三项计分只用正则表达式和算术。输出目录要为空或尚不存在。

只想用已公开的计数再走一遍上游入口，可执行下列两组命令。程序按每行数字个数、不同数个数、命中个数和整串匹配标志生成虚构的等分字符串。它能复核评分逻辑，不能从数值反推出原回答，不能检验最初的数字提取是否正确。

~~~sh
env/bin/python -IB reproduce.py LongBench substitute --substitute rows.csv
env/bin/python -IB reproduce.py LongBench substitute-archive --substitute archive_rows.csv
for f in rows.csv scores.csv
do
    cmp "$f" "substitute/$f"
    cmp "archive_$f" "substitute-archive/$f"
done
~~~

## 3　用可公开取得的实际预测核对

将 [LongBench 固定数据](https://huggingface.co/datasets/zai-org/LongBench/blob/5e628be450b7e67fb7ae6e201bd6d8f7056f7672/data.zip) 保存为 data.zip。第三方 [tokenmix2 存档](https://github.com/wenhaoli-xmu/tokenmix2/tree/b12a3880906c048772df83d07c2bbb7c94055249/pred/llama2-7b-chat.json) 只作输入。核对时按 archive.sha256 所列的 6 个路径保存到 tokenmix2 目录下，保留目录层次。可用下面的命令只取这 6 个文件，其他仓库文件和模型权重都不需要。不要执行第三方存档的脚本。

~~~sh
umask 077
mkdir tokenmix2
root=https://raw.githubusercontent.com/wenhaoli-xmu/tokenmix2/b12a3880906c048772df83d07c2bbb7c94055249
while read -r hash file
do
    mkdir -p "tokenmix2/$(dirname "$file")"
    curl -fLsS --proto '=https' --proto-redir '=https' "$root/$file" -o "tokenmix2/$file" || exit 1
done < archive.sha256
(cd tokenmix2 && sha256sum -c ../archive.sha256)
python3 -I audit_inputs.py data.zip --external tokenmix2
env/bin/python -IB reproduce.py LongBench third --archive data.zip --external tokenmix2
python3 -I check.py --input third --external
cmp third/rows.csv archive_rows.csv
cmp third/scores.csv archive_scores.csv
~~~

audit_inputs.py 不执行上游代码，逐字符识别十进制数字，按原顺序核对参考项、长度和逐行特征。另记录事后检查的文字形式，如英文先出现 format 再出现 like。关键词不足以判断回答意图。指向别处的数值表时，可加 --results 目录，此目录里第三方表名前须有 archive_。

可选检查早期数据。把 [2023-07-29 的数据包](https://huggingface.co/datasets/zai-org/LongBench/blob/175e6aeff489e0ed95733a055a47cb786df8ea0d/data.zip) 和 [2023-08-01 的数据包](https://huggingface.co/datasets/zai-org/LongBench/blob/d54153dd9afb2a426632308d464e9eefd29063be/data.zip) 各按 40 位提交号加 .zip 存入 early。运行 python3 -I audit_inputs.py data.zip --early early。两个包及早期中文文件的哈希写在脚本开头。两版原始参考值与此次核对的 600 条均一致，早期中文的包装类型有变。

## 4　在本地另做一次推理

本次 Ollama 0.40.26，模型名 qwen3.5:35b，Q4_K_M，清单 SHA-256 为 3460ffeede5453ead027dbd2f821b12ad0aa3de54630971993babdb2165221f7，模型层 23,869,179,840 字节，实读 SHA-256 为 900dde62fb7ebe8a5a25e35d5b7633f403f226a310965fed51d50f5238ba145a。核查时 [默认 35b 标签](https://ollama.com/library/qwen3.5:35b) 对应 72aac7c28be8，不能仅靠名称判断版本。查到[另一公开标签](https://ollama.com/dhiltgen/qwen3.5:35b-a3b-q4_K_M-ggml)的清单与本机已有清单逐字节相同，未从该处下载权重或运行新版本。标签以后可能再变。

如已有对应版本并已确认来源与使用条件，在隔离的本地模型库里把该清单对应的模型命名为 qwen3.5:35b，不要覆盖已有的其他版本。脚本只访问本机 Ollama 默认端口，逐题检查版本和摘要，不能自动拉取、替换模型。独立新会话，无系统提示或工具调用。显式参数为种子 42、温度 0、上下文 65,536、输出上限 32，关闭思考。其余参数保留模型默认值，清单中的 presence_penalty 为 1.5，top_k 为 20，top_p 为 0.95。同样的设置也不能保证跨硬件逐字复现。

~~~sh
umask 077
python3 -IB -u generate.py LongBench data.zip private --limit 5
python3 -IB -u generate.py LongBench data.zip private
env/bin/python -IB reproduce.py LongBench live --archive data.zip --private private
python3 -I check.py --input live
python3 -I audit_inputs.py data.zip --private private --results live
~~~

先跑每项前 5 题。全量命令核对输入和设置摘要后跳过已保存行，包含这 15 题，重复执行可续跑。另做独立重跑要用不同的空目录。为每个任务依行号排列所有回答，再按任务号将三个数组放进一个数组。以 Python json.dumps 的 ensure_ascii=False、separators=(",",":") 输出 UTF-8 字节，不加换行，计算集合摘要。保存回答的目录只能自己读取，勿上传。若重跑结果不同，记录实际差异，切勿为了匹配本稿重选样本。

## 5　事后单空格对照

中文检索实际出现了整串为零、数字正确率接近满分的情况。以下检查在看到原输出后追加，不能与事前比较混淆。

~~~sh
env/bin/python -IB spacing.py LongBench data.zip --external tokenmix2
env/bin/python -IB spacing.py LongBench data.zip --private private
python3 -I audit_inputs.py data.zip --templates LongBench/config/dataset2prompt.json --external tokenmix2
~~~

前两条可各自独立运行。使用与主实验相同的固定输入，重新调用三版未改程序和两种单行替换。新的一行只额外接收中文参考前两个字与编号之间的一个普通半角空格。该变体的 eval.py SHA-256 为 7757a52a95064ad9e9a961dd7655833ab2a5331508a39e177f370a1c649c1c23。原评分、严格整串、放宽一个空格三者逐题一致性按版本核对。只要输入有两个这样的空格、制表符、不同的前导零、附文或第二个编号，就不享受这一放宽。

spacing.py 默认比较本次记录。对另行生成的数据可加 --out new-spacing.csv，写入尚不存在的文件。要按原始回答核对，请同时把重跑产生的逐题表和空格表按相应名称放入同一目录，再把目录作为 audit_inputs.py 的 --results 参数。该脚本读取原始输入，若目录里有空格表也会独立核对它。--templates 会另查模板参数、清空答案及编号后提示是否改变、检索摘要是否直接含有编号格式。它不检测训练数据重叠。

## 6　列字典

- 两组 rows.csv 每组 600 行。task 为 1、2、3，分别对应计数、英文检索、中文检索。row 从 1 开始，指原始文件行号，不是模型给出的数字。带 archive_ 前缀的是第三方存档，不与本机合并。
- prompt、generated 是 Ollama 的 prompt_eval_count 和 eval_count。attempts 是写入该行的那次进程内的请求次数。limit 为返回原因是否为 length。第三方缺少这四项信息，统一填 0，不能由此推断实际次数或是否截断。empty 表示去首尾空白后为空。
- blocks 是连续十进制数字串的出现次数，distinct 为不同串数，hits 为与唯一参考数字串相等的次数。计数保留前导零，7.0 会分成两个串。strict 要求去首尾空白后整串与参考相同。single 要求至少一个数字串且每次都命中，允许重复和附文。format 为 single 减 strict，列名只是缩写，不能据此认定语义正确。original_pct、strict_pct 是两次实际调用的单题百分数。按 hits、blocks 重算总分，不能先舍入单题再求均值。
- spacing.csv 与 archive_spacing.csv 各 200 行，只含相应组的中文检索。spaced 标记去首尾空白后整条回答是否为“段落”、恰好一个普通空格和连续 ASCII 数字。allowed_pct 为多允许这一个空格后的单题百分数，另两列沿用原分和严格整串分。只给出数值，逐题号码不包含答案编号。
- 两组 scores.csv 分别列 3 版普通主入口的任务汇总，revision 按第 2 节顺序从 1 起，case 为 0 时是实际样本，其余为自造对照，n 是每组题数。两个文件各有 3 × 3 × 14 = 126 行，对照重复出现。宽松的 single 是本次从计数另算的诊断项，没有假称它是上游的另一种模式。
- case 1–4 依次为规范正确、规范错误、空、两个不同编号中一个正确。5 为一对一错，6 为一对加一个含两个不同编号的回答。7–13 依次为带答题前缀、正确编号重复、两次正确加一次错误、带小数点和零、前导零、首尾空白、非数字文字。三个任务各用相应的答案格式。
- 所有证据只随附原创程序、方案、解释、编号、数值和文件摘要。参考答案、文章、预训练权重、上游程序、提示与回答原文均不随附件分发。
