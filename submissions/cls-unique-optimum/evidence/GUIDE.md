# CLS 满分条件与真实路网的复跑说明

## 一、无需下载数据的检查

以完整的 evidence 目录的父目录为起点，保持附件内容不变。各程序生成的新文件放在别处。若只核对数字和摘要，不用联网、模型或 GPU。这里用 Python 3.12.3，标准库复核程序用显式检查，勿跳过原作者代码的断言。

~~~sh
set -eu
umask 077
E="$PWD/evidence"
python3 -I "$E/verify.py"
python3 -I "$E/check.py" > rerun.tsv
diff -u "$E/cases.tsv" rerun.tsv
python3 -I "$E/check.py" census
(cd "$E" && sha256sum -c SHA256SUMS.txt)
~~~

verify.py 重建八个控制例、三组拼接图、全部单位边长小图与 7782 对打分。它也从数字表逐行重算长度分、检查分母和编号、核对 2526 个候选的长度差证据。仅凭数字表不能确定某段是否相连、重排有无漏计、坐标到长度的转换是否正确。要做这些检查，需要以下输入。

## 二、运行两版原程序

固定 [google-research 的 r4r 目录](https://github.com/google-research/google-research/tree/b58316bfe718ba898b4a6f332624186b17140061/r4r)中的 cls.py、dtw.py、graph_utils.py 和 r4r_generate_data.py，放在 r4r。再在 r4r2019 放[最初的 CLS](https://github.com/google-research/google-research/tree/86ed230af7c03db1d50e06c3ecfd4ee4227b87b5/r4r)的 cls.py。保留原文件字节，先验摘要，只从可信目录加载。原生成器用独立进程运行。单行诊断只在内存中改动 b58316b 版第 84 行，不改变两版原文件。

主环境为 Python 3.12.3、NumPy 1.26.4、NetworkX 3.4.2、Matplotlib 3.10.8。对照环境为 Python 3.8.20、NumPy 1.21.4、NetworkX 2.3、Matplotlib 3.7.5、decorator 4.4.2。旧依赖有语法警告。用 CPU，未使用模型推理、训练或测试服务器。

~~~sh
export MPLBACKEND=Agg PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
python3 -IB "$E/replay.py" r4r r4r2019 toy
python3 -IB "$E/small.py" r4r r4r2019 small.csv
python3 -IB "$E/structure.py" r4r r4r2019 structure.csv
cmp "$E/toy.csv" toy/toy.csv
cmp "$E/structure.csv" structure.csv
~~~

以上只用合成输入。toy.csv 前八行与 cases.tsv 对应，后两行是原生成器拼接后的照走与换序。cls_2026 和 cls_2019 是两版作者代码结果。diagnostic 对不同序列的得分施加上限，取 1 之前的双精度数，不能当成实用的顺序惩罚。

small-1.csv、small-2.csv 依次存放 4000、3782 条。n 个点编号 0 到 n−1。mask 按字典序枚举无向边 i＜j，第一条是最低位。ref 与 pred 是起点 0、终点 n−1 的简单路径按字典序排列后的序号，从 1 开始。rsteps、psteps、shortest 是参考、实走和最短路的段数，perfect 只在输出严格等于 1 时取 1。

structure.csv 的 run 依次为对称图、微扰、大扰动。原图 A＝(−√24,0)、B＝(0,1)、C＝(0,−1)、D＝(√24,0)，两端各向外接三条 2 米的边。按 check.py 构造的次序从 0 编号。微扰将每点纵坐标加上序号乘 10⁻⁸，大扰动则依次加上随机种子 2 的 random()。两段输入路线均先检查为最短，再拼接和交换。reference、actual、shortest 以米计，outputs 为生成条数。

## 三、获准使用数据后复查真实路线

遵守 [Matterport3D 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)及[模拟器的许可说明](https://github.com/peteanderson80/Matterport3DSimulator/blob/589d091b111333f9e9f9d6cfd021b2eb68435925/README.md#L317-L319)。只在有使用权的环境中操作。以下工作目录、原始输入、程序的中间输出和未脱敏日志保持私有。无需原始扫描。脚本不联网。

- connectivity 放[模拟器 589d091 的路网目录](https://github.com/peteanderson80/Matterport3DSimulator/tree/589d091b111333f9e9f9d6cfd021b2eb68435925/connectivity)，包括 scans.txt 和 90 个 JSON。按扫描索引中的字符串升序给摘要编号 001 至 090，和汇总表的匿名场景号不同。
- R2R 放[任务脚本第 3–5 行](https://github.com/peteanderson80/Matterport3DSimulator/blob/589d091b111333f9e9f9d6cfd021b2eb68435925/tasks/R2R/data/download.sh#L3-L5)指向的 train、val_seen、val_unseen 三个 JSON。只用这三份。
- archive 放 [HAMT 作者共享目录](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/README.md#L28)的 R2R/annotations 下 R4R_train_enc.json、R4R_val_seen_enc.json、R4R_val_unseen_enc.json，未用抽样版。这是额外交叉检查。没有这些文件仍可运行 replay.py 得到全部逐条表。
- maps.txt 是路网文件的摘要，inputs.txt 包含 R2R 和 archive 的原始摘要，generated 是本轮原生成器序列化文件，routes 是有序路线的摘要。摘要只用于核对版本。每条按场景、路径号、两段路径号、节点列表和指令条数这个顺序写为无缩进、无空格的 JSON 数组，末尾追加换行。逐行送入同一 SHA-256。两个环境的完整生成文件有浮点差别，有序路线摘要一致。

在上节命令之后运行，选未占用的输出目录。

~~~sh
python3 -I "$E/graphs.py" connectivity > maps.txt
cmp "$E/maps.txt" maps.txt
grep -E '  (R2R|archive)/' "$E/inputs.txt" | sha256sum -c -
python3 -IB "$E/replay.py" r4r r4r2019 scored --graphs connectivity --r2r R2R
python3 -I "$E/cross.py" connectivity R2R archive scored checked
python3 -I "$E/geometry.py" connectivity R2R geo.csv
python3 -IB "$E/geometry.py" connectivity R2R check-geo.csv --r4r r4r
cmp "$E/geometry.csv" geo.csv
cmp geo.csv check-geo.csv
python3 -IB "$E/sensitivity.py" r4r r4r2019 connectivity archive sensitivity.csv
cmp "$E/sensitivity.csv" sensitivity.csv
python3 -I "$E/tables.py" scored checked small.csv ready
for f in ready/*
do
  cmp "$f" "$E/$(basename "$f")"
done
~~~

replay.py 为每个划分单独运行原生成器。拼接阈值 3 米，未开启朝向门槛。针对每条无重复参考，先直接枚举两点交换，再按深度优先搜索所有固定首末的简单排列。要求两站交换的索引集合完全一致。原程序对照走、重排逐条计分。cross.py 使用另一份存档，按原编号和原顺序验证路线摘要。它用标准库重新建图、跑最短路，核实拼接成员和全部 36860 条长度，再通过已访问集合与末点的动态规划计数，不依赖上述搜索过程。它可在只有本地数据、原运行表和 Python 3.12 时单独使用。

如有上述兼容环境，将其解释器设为 PY38，用原版 NetworkX 2.3 再跑一次。下列命令的最后一步回到主环境执行，比较行标、数值、判决和路线摘要。

~~~sh
"$PY38" -IB "$E/replay.py" r4r r4r2019 legacy --graphs connectivity --r2r R2R
python3 -I "$E/compare.py" scored legacy
~~~

## 四、从汇总查到单条

1. counts.csv 的 dataset 取 2、4，split 取 1 训练、2 已见、3 未见、0 合计。moved＝2 表示两站互换，0 表示所有非原序的重排，已经包含互换。两行不能相加。rows 为所有记录，simple 为不重访记录，distinct 为划分内简单序列去重计数。instructions、eligible_instructions 分别是全体、简单参考的指令数。affected 按有候选的参考计数，candidates 按换法计数。adjacent 为相邻交换对数。default_one 为默认参数下满分的候选数。refs 开头为达到对应分数的参考数，旁边一列为候选数。
2. 参考表依次为 r2r 两份、r4r-train 八份、r4r-val 两份。每 3300 条拆一份，末份保留余数。R2R 顺序为训练、已见、未见，R4R 验证先已见再未见。row 是划分内从 1 起的文件行序，生成路线也按此编号。scene 是本轮涉及的 72 个场景按原标识排序后的组号。points 包含首末。meters 是参考长度，shortest 是两端最短距离，original 为照走分数。swaps、adjacent、reorderings 分别是两站交换、相邻交换和所有非原排列的数量。非简单参考不参加枚举，计数填零。first_row 是划分内同场景同序列最早的行号。
3. 以 dataset、split、row 连接 alternatives.csv。alternative 从 1 编号。moved 是变动位置数。交换两站时 i、j 是从零计的两个位置，其余填零。meters 是新路长。original、early 均显式使用三维边长，default_weight 在当前图上用默认参数。diagnostic 与 default_diagnostic 分别是两种口径的单行诊断结果。ndtw 由原 dtw.py 输出。
4. gap24 是每段米数乘 10²⁴ 后向下取整，新路的整数和减参考的整数和。读取时用整数，避免在电子表格中丢失位数。定义同样用于 structure.csv。unequal_certified 为 1 表示整数和之差的绝对值至少等于段数，说明在文件的十进制坐标下两路不等长。小于段数不能证明相同。
5. joins.csv 列出与存档一致的拼接数、恰在 3 米的数量、离门槛最近的米数差，以及动态规划重算的分母与换法数。longer.csv 单列 R2R 中参考比最短路长超过 10⁻⁸ 米的记录。recorded 是原文件的两位小数，skip_one 表示能否删去一个中间点就达到最短路。
6. geometry.csv 按场景给出 R2R 记录、节点、正长无向边、同图不同边的无序对数，最后一列为长度之比是有理数的对数。第一条命令只用标准库，第二条还用原图加载器和最简分数交叉检查。它们都按坐标文件中的十进制值做精确判断，未发布边的具体长度、标识或坐标。
7. sensitivity.csv 按 split、row、alternative 与候选表连接。reverse 是把两个参数对调所得的三维分数，horizontal 是保持顺序、仅改用平面距离的分数。ref_xy、pred_xy 是平面参考和实走长度。另在日志中对照原程序注释中的最后一个网格例子，核对文档调用与签名顺序会得到不同值。补充检查不用于挑选主结果。

sources.txt 中 papers/cls.pdf 是 ACL 版，papers/ndtw.pdf 是后续工作，papers/supp.pdf 是 HAMT 补充材料，papers/roots.pdf 是正文链接的 2007 年 9 月 12 日版《On the Linear Independence of Roots》，其他数字文件按 arXiv 编号命名。r4r、r4r2019、sim、VLN-HAMT 分别对应上文的固定快照。MP_TOS.pdf 是前述协议。SHA256SUMS.txt 核验除其自身外的全部附件。

自写代码和文档采用 MITNC-1.0，原创数据采用 CC BY 4.0。第三方材料和受原协议约束的衍生信息保留原权利和限制，使用及分享相关结果请附 [Matterport3D 条款](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)。不分发地图、坐标、节点序列、指令、原始影像或其他第三方文件。
