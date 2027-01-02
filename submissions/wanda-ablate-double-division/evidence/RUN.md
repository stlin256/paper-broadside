# Wanda 累加方式与困惑度对照

## 不取模型也能检查的部分

在本目录执行 `python3 -I verify_wanda_ablate.py`。Python 3.10 以上，标准库即可。脚本核对 [文件清单](outputs.sha256)，用分数运算对照 8 种入批安排，重算抽样位置、零位计数的界、逐矩阵汇总和逐块困惑度。还原逐次矩阵、分块和评分表的字节，比对单次测量时的哈希。对每个版本的实际模型输出、掩码或中间张量做独立检查仍需重跑。哈希只用于比对字节。

## 输入和环境

- 代码为 [locuslab/wanda](https://github.com/locuslab/wanda/tree/8e8fc87b4a2f9955baa7e76e64d5fce7fa8724a6)，[运行文件摘要](wanda-source.sha256) 路径相对该仓库。[其他材料](references.sha256) 的 src 路径以提交号开头，WA-iclr 例外，对应会议补充包内的 code 目录。论文为 [arXiv](https://arxiv.org/abs/2306.11695v3) 和 [ICLR 2024 论文集](https://proceedings.iclr.cc/paper_files/paper/2024/file/14c856c7a41297804de4c4890e846b25-Paper-Conference.pdf)。
- [模型和语料摘要](inputs.sha256) 列出所需文件。请自行核对适用条件，仅在有权使用时准备本地副本。文件保持原有格式和目录名，勿混入其他配置、权重或自定义代码。程序核对摘要，禁用在线获取和遥测，限制 PyTorch 只载入权重。仍应使用隔离环境，先检查源代码和依赖。
- 权重取自 [OpenLLaMA-7B](https://huggingface.co/openlm-research/open_llama_7b/tree/6fb184ff23774c25bf84b3628e49c8b78372c7be) 与 [TinyLlama 1.1B](https://huggingface.co/TinyLlama/TinyLlama-1.1B-intermediate-step-1431k-3T/tree/59f6f375b26bde864a6ca194a9a3044570490064)。[SmolLM2-135M](https://huggingface.co/HuggingFaceTB/SmolLM2-135M/tree/93efa2f097d58c2a74874c7e644dbc9b0cee75a2) 只用于接口试跑。三者页面标为 Apache 2.0。
- 语料为 [Salesforce WikiText](https://huggingface.co/datasets/Salesforce/wikitext/tree/b08601e04326c79dfdd32d625aee71d232d685c3/wikitext-2-raw-v1) 的三个 Parquet 文件，项目标为 CC BY-SA 3.0 与 GFDL。这里不给出语料、词元序列、权重、逐位置掩码或整份第三方源码。正文中的代码摘抄及许可见文末。
- Linux x86_64，Python 3.12.3，AMD Ryzen AI Max+ 395 的 Radeon 8060S（gfx1151，共享内存），ROCm 7.2，PyTorch 2.9.1（构建 7e1940d4），transformers 4.46.3，tokenizers 0.20.3，sentencepiece 0.2.1，accelerate 1.2.1，datasets 2.21.0，pyarrow 18.1.0，safetensors 0.8.0，huggingface-hub 0.36.2，protobuf 5.29.5，NumPy 1.26.4，pandas 2.3.3。[选用库摘要](libraries.sha256) 路径从各包的安装根算起。与 [INSTALL.md](https://github.com/locuslab/wanda/blob/8e8fc87b4a2f9955baa7e76e64d5fce7fa8724a6/INSTALL.md) 的 Python 3.9、PyTorch 1.10.1、CUDA 11.3、transformers 4.28.0 等组合有差异。

## 如何运行

Bash 示例从本证据目录运行。先在其他目录放好源代码、模型和数据，再给出对应路径。scratch 及每次输出目录应是新的。源文件和输入清单放在脚本旁。脚本不会修改源仓库。需要足够显存和磁盘，本地输出包括不宜分享的中间数据。

```bash
src=../wanda-source
models=../models
data=../wikitext
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export HF_HUB_DISABLE_TELEMETRY=1 TORCH_FORCE_WEIGHTS_ONLY_LOAD=1
mkdir scratch
python3 -IB batch_test.py "$src" scratch/batches.csv
python3 -IB coefficients.py "$src" scratch/coefficients.csv
cmp scratch/coefficients.csv coefficients.csv
python3 -IB windows.py "$models" "$data" scratch/windows
cmp scratch/batches.csv batches.csv
for f in windows.sha256 windows.csv tokens.csv
do
    cmp "scratch/windows/$f" "$f"
done
```

[小例](batch_test.py) 调用原版和等权版 AblateGPT 及同仓 WrappedGPT。内部构造两个输入通道和一个输出，权重都为 1，单条 a、b、c 分别为 (2,1)、(0,√5)、(1,2)。[批次读数](batches.csv) 每行是一次更新后的读数。impl 0、1、2 为原版、等权版、WrappedGPT，x0、x1 为两列累积量，h 为对称矩阵三项，空白表示该类没有 H。removed 为删掉的列号，从 0 起。最后一个类直接比较两列，前两个类调用原掩码函数。第 2、3、4 例为先 a 后 b、逆序、两条同时入批。

第 6 例先单送 a，再送 b 与 c 组成的批。上游输入是实数平方根的单精度近似。旧投稿的 [closed_form_ablate](https://github.com/samar1tan/paper-broadside/blob/adebbb32c0f2a0c6a35550a215696b1c0d282359/submissions/wanda-ablate-double-division/evidence/verify_wanda_ablate.py#L57-L75) 在整批平方和之外又乘批大小，造成这例与上游程序的删选相反。旧版哈希记在 [参考摘要](references.sha256) 的 src/adebbb32c0f2a0c6a35550a215696b1c0d282359/ 下。标准库核验器在该例另外复算被撤回的式子用于反证，不用它判断新表的分数。

[系数小例](coefficients.py) 在 CPU 上按顺序输入 128 维单位向量，每条只有一个词元。[结果](coefficients.csv) 的 schedule 为 0 到 3，分别为逐条、每两条、每批依次 1/3/4/8/16/32/64 条、整批。position 和 batch 均从 1 起。size、end 为该批大小及至该批末的累计条数。original、equal、ordinary 是三种实现的最终逐列数值。half_diag 为相应的 H 对角元除以 2。标准库核验器检查原版与 2/(128×end)、等权与 1/128 的相对误差。

[抽样复核](windows.py) 独立按上游索引规则取窗口。[长度表](tokens.csv)、[起止位置](windows.csv) 和 [流摘要](windows.sha256) 中 0、1 两套分词器对应 TinyLlama 和 OpenLLaMA。split 0、1、2 对应 test、validation、train。按原程序用空格连接训练行，用双换行连接测试行。另为验证集沿用双换行。种子 0 有放回抽取 128 个长 2048 的训练窗口。OpenLLaMA 另按种子 1 补抽一组，记作 cal1，first 包含，stop 不含，new_positions 为新增覆盖位置数。位置可重叠。流摘要来自连续的 64 位小端整数。

以下代码按 [实验表](cells.csv) 运行，每行先原版，再改一处。模型编号和后端绑定。0 为 TinyLlama 默认注意力，1 为 OpenLLaMA-7B 启用 ROCm 实验性 AOTriton，2 为 TinyLlama 启用同一选项。此选项允许使用融合内核，不保证实际每次调用都走它。两边的环境变量相同。平台、版本或并发条件不同，不能预期逐位相同。

```bash
set -e
methods=(ablate_wanda_seq ablate_wanda_iter ablate_mag_seq ablate_mag_iter wanda)
formats=(unstructured 4:8 2:4 70)
while IFS=, read -r id m r s q rest
do
    if [ "$id" = cell ]; then continue; fi
    unset TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL
    if [ "$m" != 0 ]
    then
        export TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL=1
    fi
    model=TinyLlama-1.1B-intermediate-step-1431k-3T
    if [ "$m" = 1 ]; then model=open_llama_7b; fi
    seed=0
    if [ "$q" = 2 ]; then seed=1; fi
    runner=run_wanda.py
    if [ "$m" = 1 ] && { [ "$q" != 0 ] || [ "$r" = 2 ] || [ "$r" = 4 ]; }
    then
        runner=score_again.py
    fi
    for v in 0 1
    do
        if [ "$r-$v" = 4-1 ]; then continue; fi
        extra=()
        if [ "$q" = 1 ]; then extra+=(--reverse); fi
        if [ "$v" = 1 ]; then extra+=(--equal); fi
        python3 -IB "$runner" "$src" "$models/$model" "$data" \
            "scratch/runs/$m-$r-$s-$v-$q" --validation --seed "$seed" --n 128 \
            --method "${methods[$r]}" --format "${formats[$s]}" "${extra[@]}"
    done
done < cells.csv
python3 -IB collect_wanda.py scratch/runs scratch/results
```

- [源文件准备](wanda_source.py) 核对输入。原版逐字节复制。等权版把第 43 行对平方和的更新移到第 41 行之前，该处先转 FP32。其余字节保持原样。原版 lib/ablate.py 的 SHA-256 是 e6e8841a0b96c11253f54c5901e84cd414afd14487c5e99794a6cbc9aa5eede5。等权版为 668ea75e871d4d5c67c9bc65692181ae23071a55d62a90b8c866d10d9c9b4dca。
- [运行器](run_wanda.py) 执行同一份上游 main.py。两个版本均把校准请求从 C4 转给上游 WikiText-2 加载器，用本地文件代替在线读表。给定种子、FP16 权重、每次 1 条、分块宽 128、阻尼 0.01、更新和测试路径保留。额外观察返回值并复算交叉熵，额外评估验证集。额外读数会引起设备同步。未给模型提供答案，未用验证或测试块挑选校准数据。
- method 0、1 是 Wanda 顺序与迭代更新，2、3 是幅值顺序与迭代，4 是不更新的 Wanda。format 0、1、2、3 依次代表非结构化 50%、每 8 删 4、每 4 删 2、非结构化 70%。order 0、1、2 对应种子 0 原序、种子 0 反序和种子 1 原序。seed 和 reverse 两列分别为实际种子和是否反序。种子 1 是看到第一套输入的部分分数后追加的检查。仅表中列出者做过。peak0、peak1 是剪枝过程逐层输出最大绝对值。无更新只跑原版，若列出则成对列共用一次读数，掩码差等项记为 −1。
- [汇总器](collect_wanda.py) 用 NumPy 解包检查显式掩码，核对每个显式标记的位置在更新后确实为零，逐矩阵核对输入和统计量，按最终权重等于零的位置进行异或计数。输出只含数字或摘要。每对核对初始矩阵、首层 H、校准及评测词元流一致。第一层之外的激活与 H 可能因上一层的选择而变化。
- [分块测试](blocks0.csv) 和 [分块验证](blocks1.csv) 每块预测 2047 次。尾部不足 2048 个词元的部分和每块首词未评分。ce0、ce1 是原版和等权版实际交叉熵，ce32 两列将同一组预测值转 FP32 后再算损失。上游用块均值乘 2048 再求和除以块数与 2048，因每块等长，困惑度等于块均值的算术平均取指数。[得分](scores.csv) 中 base 和 equal 直接取上游返回，离线核验允许相对误差 3×10⁻⁶。delta 为等权减原版，lower 是损失严格变低的块数，仅描述分布。
- [零位统计](counts.csv) 的 weights 只包含解码器中每层 7 个被剪线性矩阵。z0、z1 是两边实际零的数量，xor 是只在一边为零的位置数。mask_xor 用独立传入的掩码作同样比较，迭代更新时内部即时生成，未观察，记为 −1。first_weights、first_xor、first_mask 只统计首层七个矩阵的权重数、实际零位差和显式掩码差。该层的输入未受前层剪枝影响。无更新方法没有调用该类，首层三列均记为 −1。矩阵表按模型编号拆分。[7B 种子 0](matrices1.csv) 包含原序和倒序，[7B 种子 1](matrices1_seed1.csv) 同列另表，以便网页完整显示。编号从 0 起，每层顺序为 q、k、v、o、gate、up、down。m0、m1 是显式选择数。error 是累积量与 H 对角线一半之差的绝对值，除以该对角线一半与 10⁻¹² 中较大者，再取最大。same_H、same_scale、same_output 为相应摘要一致的标志或计数。
- [反序对照](orders.csv) 的 forward、reverse 是原序和倒序的实验编号。version 取 0 为原算法、1 为等权版。在每一版内部，逐矩阵比较两种顺序的零位、掩码、二阶统计量、累加量和输出权重，定义同矩阵表。哈希相同记 1。汇总器逐条检查窗口编号的反转及输入哈希。离线核验检查集合大小、整体摘要以及四个集合构成的环路能否自洽。要从头重算位置差仍须有原始运行输出。
- [运行摘要](streams.sha256) 按 cell、版本、对象命名。带扩展名的是单次实验的中间文件摘要。其余为按编号顺序串接各数组二进制摘要后再取 SHA-256。initial-H 指首层 7 个矩阵，before、after 是剪枝前后权重，mask 以每个布尔值一字节计算，zeros 按行展开后每八位压为一字节。只发布哈希，不发布数组。
- [失败记录](failure.sha256) 只供排查。0 为最早一次 TinyLlama 顺序更新原版试跑，1 为加上有限性观察后的同设置重试。第 56 号矩阵起两次记录有差异。第一次 Cholesky 分解失败，两份摘要和全为 NaN 的同型数组吻合。不能据此认定错误发生的层或根因。未将中断计作任何分数。

## 会议补充包的独立小例

从 [ICLR 补充包](https://proceedings.iclr.cc/paper_files/paper/2024/file/14c856c7a41297804de4c4890e846b25-Supplementary-Conference.zip) 保存原 ZIP，按引用清单比对。确认可用、检查源码后才运行 [conference.py](conference.py)。它只读 ZIP 内固定的 code/lib/ablate.py，在临时目录内调用原类和同一处等权改动。矩阵在 CPU 做 FP32 运算。两个上游类都会调用 GPU 同步，需要可用的 CUDA 或 ROCm 环境。

```bash
python3 -IB conference.py "$src" ../WA-iclr.zip scratch/conference.csv
cmp scratch/conference.csv conference.csv
```

[20 条结果](conference.csv) 按 example、edition、version、format 区分。edition 0 是论文附件，1 是 GitHub 版。version 0 是原算法，1 是只改累加的对照。format 同上。batch 是调用累加函数的次数。mask 是更新前传入的删选位置，zeros 是原函数更新后实际为零的位置。每选第 i 列就加上 2ⁱ，编号从 0 起，170 表示 1、3、5、7。x0、x1 为前两列的平方统计量。

例 0 与例 1 是卡片两条输入逐条、合批。例 2 有一行八个权重，初始全为 1。输入两段各 8 个词元，输入矩阵均为对角阵。对角元素平方依次为 (4,0,5,0,6,0,7,0) 和 (0,4.25,0,5.25,0,6.25,0,7.25)。因此 H 是正对角阵，更新时没有列间误差传递。补充包在分组时的分数随对角值递增，可直接比平方和。分组是刻意加的路径对照，补充包的说明只给非结构化命令。

## 单块敏感性与重复读数

[逐块剔除](omit_block.csv) 对每一对、每个评测集分别计算。每次同时去掉相同编号的一个块，将两侧分别剩下的原生交叉熵取均值、取指数，再算等权减原版。min_id、max_id 给出达到最低、最高差的一个编号，minimum 与 maximum 是相应差值。negative、tied、positive 给出差的符号计数，其和是该集合完整块的个数。没有用这种删法改动原有分数。这组读数不能解释为独立样本的置信区间。

[附加评估](score_again.py) 是看到小模型重跑结果后增加的。仅用于下列 OpenLLaMA-7B 条件。幅值顺序、普通 Wanda、种子 0 倒序和种子 1 全部测量。命令仍运行 [原运行器](run_wanda.py) 的完整入口，保留模型引用。得到主测试和验证分数后，再调用同一个上游 eval_ppl_wikitext 两轮。每轮对 test 和 validation 各做完整读数，不再剪枝或训练，不重新播种。与原 8 对种子 0 的读数分开。首次测量结束后模型已经释放的进程不能用这一步补测。

- [种子 0 重复测试](again0.csv)、[种子 0 重复验证](again1.csv)、[种子 1 重复测试](again0_seed1.csv)、[种子 1 重复验证](again1_seed1.csv) 按 cell、version、read、block 定位。version 0、1 表示原版、等权版。read 取 1、2，均是主读数之后的追加评估。ce 与 ce32 定义同主表。若损失非有限，额外表里记 −1。非有限值不能用于算困惑度。
- [额外读数](readouts.csv) 保留每轮每个划分的实际返回值。bad 和 bad32 是两种损失非有限的块数。若原生损失非有限，ppl 记 −1。changed 与 changed32 分别统计两种读数与该进程第一次评估不同的块数，包括非有限读数。不能将三次读数当成三份独立样本。
- [附加摘要](readouts.sha256) 同样按 cell 和 version 编号。model 在第一次测完后、追加两轮后分别记作 0、1、2。按模型 named_parameters 的返回顺序，逐个拼接名称、一个零字节和连续原始参数字节后取 SHA-256。输入摘要直接取词元流哈希。离线核验重新构造全部新增分数和分块表的字节，核对参数及输入的记录是否一致，不由此断言中间状态、硬件或所有运算都可复现。

## 中断与重复运行

[运行对照表](attempts.csv) 的 cell 对应实验表，version 取原版 0、等权版 1。kind 为 0 表示还没有记录逐次层输出时的 TinyLlama 试跑，1 表示加上相同观测后的中断，2 表示额外完整重复，3 表示已剪完、评估阶段中断。每项都和进入配对表的同版、同条件完整运行比较。早期试跑的运行器未记录中间的有限性。它的 layers、grams 为 0 表示没有观察，并不等于观察到了 0 个异常值。

- matrices 是完成更新的矩阵数。layers 是记录的解码层调用数，层从 0 编号，调用从 1 编号。前 128 次为统计输入，后 128 次为更新后重新传播。grams 是已检查的二阶矩阵个数。streams 和 diff 是按名称比较的共同数组数与有差异的数量。layer_diff 与 gram_diff 是另两张表中读数不同的行数。failed_line、minor 从各进程的本地报错提取。完整运行两列都为 0。分解报错记 lib/ablate.py 的第 98 行或第 100 行及报错中的顺序主子式阶数。评估中断记 run_wanda.py 第 176 行，minor 记 0。日志定位本身仍需结合实际运行记录核查。
- [共同矩阵读数](overlap.csv) 逐项比较额外进程和主表对应进程中均已完成的矩阵。列名同矩阵表，0 为额外进程，1 为主表中的同配置进程。两边都可能是原算法或都为等权版。因中断没有完成更新的矩阵不在此表。用记录的位图对比零位和掩码，迭代法的掩码没有单独记录。离线核验在每次共同完成的矩阵上，还将主表两算法的零位差与同算法重跑的零位差相减，取绝对值。每个变化位置最多抵消一处差异，故这个数是该次重跑与主表另一算法之间零位差的下界。
- [层输出差异](layers_changed.csv) 比较最大绝对值和非有限元素数。最大值遇到非有限数时记 −1。[矩阵统计差异](grams_changed.csv) 中 inputs、entries 是逐通道统计量和 H 里的非有限数，diag0 是 H 左上角元素，用 17 位有效数字的科学计数法记录，写表时核对读回数值完全一致。peer 是对应的完整参考运行。两表只列已观测且有变化的行。
- [完整重跑的交叉对照](cross_repeats.csv) 仅针对 kind 为 2 的完整重复。逐矩阵比较该次重跑与同条件下主表另一版的零位和掩码，均取两侧的对称差。例如重跑的是原版，就和主表的等权版比。离线核验把主表两版和重跑版作为三个集合，检查两两差值是否允许三者同时成立。要重新计数仍需实际位置记录。
- [逐块损失](repeat_blocks.csv) 与 [复跑分数](repeat_scores.csv) 来自额外进程，用于核对稳定性。若测试已完成而验证中断，保留测试得分、测试分块和验证已完成的前缀。不把不完整的前缀算成总分，不给中断处补值。没有把重试或重复当新样本。[对照摘要](attempts.sha256) 路径为试次、来源、项目。来源 0 代表额外进程，1 是主表相应进程。diff 下列出不同数组的摘要。
- [对照脚本](compare_runs.py) 读取参考目录及独立新目录。以实验表的 cell 和 version 选择要重跑的命令，保持该行对应的模型、选项与种子，给对应运行器换一个空的输出路径。例如把一次重跑放入 scratch/replay 后，给出下面的编号。每增加一次对照就再加一组 --attempt 及三个参数。按命令中给出的先后顺序从 0 编号。若重跑中断，需留存该次包含标准错误的控制台文本。例如第一个额外进程中断时再加 --failure 0 scratch/replay.log。脚本只接受这里出现的终止情况，其他错误需另行判读。不要上传原始日志。首次 TinyLlama 中断来自较早的观测器，附件保留了哈希，没有假定重跑会在相同位置出错。

```bash
read -r cell version
python3 -IB compare_runs.py scratch/runs scratch/comparison \
    --attempt "$cell" "$version" scratch/replay
```

原创脚本和说明使用仓库 MITNC-1.0，原创测量值使用 CC BY 4.0。其他材料权利归各自权利人。

## 固定首层激活只计算删选

在上文环境中另起进程。只需要原版源文件、相同的 OpenLLaMA-7B 和 WikiText-2 raw，不需要先跑整组剪枝。另留足约 19 GB 主存，用于在内存中保存七个矩阵的一组输入。

```bash
TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL=1 python3 -IB fixed_order.py "$src" "$models/open_llama_7b" "$data" scratch/fixed
```

[补充对照](fixed_order.py) 使用种子 0、128 条、非结构化 50% 和顺序更新的原版入口。在第一层内记录每个线性层的半精度输入，分别按原序和逆序重新交给两版累加器。逐条输入的值只算一次。实际调用上游掩码函数，到更新权重前停止。不把这个过程当作完整剪枝，也没有增加分数或样本数。

另以 CPU 双精度对给定输入逐条求各列平方和，对 128 项直接应用闭式权重。每条乘系数后用 math.fsum 求和，再开根号乘权重绝对值，按行稳定排序，选每行较小的一半。双精度结果是数值对照，也受舍入影响。没有将整个模型切换到双精度。

- [固定输入表](fixed.csv) 为 7 个矩阵各两行。version 0 是原累加，1 是等权。total 为权重数，native、reference 分别是原程序路径与双精度路径下正、反序掩码不同时的位置数。fwd_gap 和 rev_gap 固定顺序，分别看原序和逆序下两条路径的差异数。shared 为两条路径都因换序翻转的位置数，native_only、ref_only 分别是只在其中一条路径翻转的个数。
- [对照摘要](fixed.sha256) 的 input 给每个矩阵按原序拼接所有输入字节求哈希，before 给出对应的初始权重摘要。其余按版本、顺序、矩阵号和统计量记录。顺序 0、1 分别为原序和逆序。fp64 为独立排序结果，其余沿用主测量定义。核验器还与完整运行编号 1 和 14 中第一层的 H、scale、mask 和 before 分组摘要比对。不同硬件不保证逐字节重复。

## 用会议版的类实际更新第一层

使用前文的 ICLR 原 ZIP 和 OpenLLaMA-7B。只用种子 0 的 128 条校准输入，保持原序。这项检查需要模型和 GPU。执行后另建进程进行其余测量。

```bash
TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL=1 python3 -IB conference_layer.py \
    "$src" "$models/open_llama_7b" "$data" ../WA-iclr.zip scratch/iclr-first
```

[首层脚本](conference_layer.py) 沿用 [主运行器](run_wanda.py) 和 [会议类加载器](conference.py)。在 GitHub 版第一层 7 个线性矩阵首次更新前取得实际输入，按同一顺序各调用一次会议原类和同一处改动后的类。每种格式从未经剪枝的权重、该版本的 H 和累加量复制一份独立状态。在副本上按会议版 lib/prune.py 第 379–384 行的方式，先调用 get_wanda_mask，再以块大小 128、阻尼 0.01 调用完整 fasterprune。按矩阵依次跑原版、等权版。这里没有运行完整的会议版模型入口，没有测量会议版困惑度。

- [逐矩阵对照](iclr_layer.csv) 的 matrix 从 0 起。format 按 0 到 3 表示非结构化 50%、4:8、2:4 和非结构化 70%。0、1 后缀分别为原累加和等权版。total 为权重数。m 为提前生成的掩码选中数，z 为更新后的零值数。mask_xor 和 zero_xor 分别是两版掩码和最终零值位置的对称差。miss 是曾被掩码选中而更新后非零的位置数，extra 是掩码没选而最终为零的位置数。changed 直接比较两版更新后的权重值，数值不等时计 1。
- [首层数组摘要](iclr_layer.sha256) 的 input、before 与上述冻结首层检查同义。H、scale 按版本和矩阵号列出。mask、zeros、after 按版本、格式、矩阵号列出。与 [整网测量摘要](streams.sha256) 的 initial 开头各项比较时，取相应 7 个矩阵的摘要，按序转为二进制、拼接后再作一次 SHA-256。对应的 GitHub 顺序法实验编号依次为 1、3、5、7。

## 会议讨论的旁证

会议讨论只核对公开记录。原站未能读全。另查 [Jasonpicky/openreview_raw](https://huggingface.co/datasets/Jasonpicky/openreview_raw/tree/f1f3a814382e8697b69ad9793c105f4651160483) 的公开索引（数据库标注 ODC-By）。在默认划分 train 中筛选 forum_id 等于 PxoFut3dWW，返回 18 条，均标明所有人可读。服务器版本号与链接一致，两次取得的筛选结果逐字节相同。参考摘要中的 archive/PxoFut3dWW.json 指[这一筛选请求](https://datasets-server.huggingface.co/filter?dataset=Jasonpicky%2Fopenreview_raw&config=default&split=train&where=%22forum_id%22%3D%27PxoFut3dWW%27&length=100)返回的原始 JSON 字节。服务器会随数据更新。此文件仅用于定位，不随稿提供，也不进入任何分数。原始评审、答复和论文均保留各自的权利。

## 同一累加规则下比较两种更新

[更新方法排序表](methods.csv) 用 [两套累计规则的分数](scores.csv) 和 [测试](blocks0.csv)、[验证](blocks1.csv) 分块在测量结束后计算。执行 `python3 -I verify_wanda_ablate.py --methods` 可把 CSV 输出到标准输出。默认的 `python3 -I verify_wanda_ablate.py` 会逐格验算并同时检查清单。复跑模型后若要重建此表，将同一脚本复制到新汇总目录，在该处使用 --methods。不要覆盖原件。

- 限 OpenLLaMA-7B 正序。format 取 0 至 3，依次为 50%、4:8、2:4、70%。seed 是校准抽样编号。version 0 为原累加，1 是等权。split 0 为测试，1 为验证。seq 和 iter 是 [运行条件](cells.csv) 中顺序法和迭代法的 cell 编号。blocks 是该划分的整块数。
- 本表比较方法，gap 是同一累加方式下上游返回的顺序法困惑度减迭代法困惑度。正数表示迭代更低。gap32 只把损失换成用同一预测转单精度后重算的读数。原 [配对表](scores.csv) 的 delta 则比较同一方法内等权减原版，两种差值含义不同。
- 每次同时去掉一个评测块，两边在剩余块上分别用原生交叉熵的均值取指数，再相减。lowest、highest 为最小、最大差，low_block、high_block 为首次达到它们的被删块编号，从 0 开始。positive、tied、negative 依次为差值为正、零和负的次数。这只是对固定预测的事后敏感性检查。

## 摘抄许可

正文末尾的代码来自 [locuslab/wanda 8e8fc87](https://github.com/locuslab/wanda/blob/8e8fc87b4a2f9955baa7e76e64d5fce7fa8724a6/lib/ablate.py#L40-L43)。随附的[版权及许可](upstream-MIT.txt)与[该版本的 LICENSE](https://github.com/locuslab/wanda/blob/8e8fc87b4a2f9955baa7e76e64d5fce7fa8724a6/LICENSE) 逐字节相同。上游代码摘抄沿用原 MIT 许可。
