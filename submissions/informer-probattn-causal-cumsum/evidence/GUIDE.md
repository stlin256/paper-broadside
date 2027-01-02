# Informer 复跑与核验

只想复核数字时，在稿件目录运行下列命令。脚本只读随稿文件，只用 Python 标准库，本次用 3.12.3。请用开启断言的解释器。

```sh
python3 -I evidence/verify_informer_probattn_cumsum.py
```

脚本验附件哈希、位置选择数、例子的两种输出、每轮记录、配对条件和汇总数。它不能由误差表恢复温度序列、预测或权重，不能单凭哈希证明训练按描述运行。重做训练需按下列方法自备上游材料。

## 版本与目录

数据与方法请一并引用 Haoyi Zhou 等，[Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting](https://doi.org/10.1609/aaai.v35i12.17325)，AAAI 2021，第 11106–11115 页。见[数据发布者的引用说明](https://github.com/zhouhaoyi/ETDataset/blob/1d16c8f4f943005d613b5bc962e9eeb06058cf07/README.md#L11-L29)。上游原始序列未收入本文。

- [Informer2020](https://github.com/zhouhaoyi/Informer2020/tree/29f2a739226a509202a092b464163da81fa74960) 固定 29f2a739226a509202a092b464163da81fa74960，遵守上游 Apache-2.0。需要完整源码，不使用改过的工作树。
- [ETDataset](https://github.com/zhouhaoyi/ETDataset/tree/1d16c8f4f943005d613b5bc962e9eeb06058cf07) 固定 1d16c8f4f943005d613b5bc962e9eeb06058cf07，[许可](https://github.com/zhouhaoyi/ETDataset/blob/1d16c8f4f943005d613b5bc962e9eeb06058cf07/LICENSE) 为 CC BY-ND 4.0。用其中 ETT-small 目录的 ETTh1.csv、ETTh2.csv。数据和上游源码均不随稿分发。
- [输入摘要](sources-sha256.txt) 按逻辑名列 SHA-256。Informer2020 与 ETDataset 是两个固定版本根目录。paper 指 [arXiv v3](https://arxiv.org/pdf/2012.07436v3) 和 [AAAI 正式版](https://ojs.aaai.org/index.php/AAAI/article/download/17325/17132)。history 以提交号区分历史文件。snapshots 是本次取到的仓库压缩包，服务端重新压缩可改变包哈希，另核单文件字节。
- [运行环境](environment.txt) 记录实际库版本。Linux x86-64，Python 3.12.3，AMD Radeon 8060S 集显，gfx1151，单设备，ROCm 7.2，PyTorch 2.9.1 通过 cuda 接口调度，NumPy 1.26.4、pandas 2.2.3。NumPy 2 移除了上游用到的 np.Inf。本轮保持上游源码不动，使用兼容依赖。论文附录和仓库 requirements.txt 的软件环境都与本轮有别。
- 在独立环境自行安装匹配硬件的 PyTorch、NumPy、pandas 和 matplotlib。以下命令假定已审核本地源码、独立目录初始为空、解释器能在隔离模式导入依赖。入口会执行这份源码并装入本次训练产生的模型。不要代入陌生检查点。GPU 算子和软件版本差异可能影响位级重现及早停。

## 原入口与一行对照

从含 evidence 的目录运行，旁放两个本地检出目录。中间产物使用新建的 work 目录，仅供本地核验。第一次运行需要准备好空间。下列每个训练进程均从头启动。

```sh
set -eu
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=4
src=Informer2020
data=ETDataset/ETT-small
mkdir -p work/logs
python3 -IB evidence/probe.py "$src" work/probe.csv > work/logs/probe.log
for seed in 0 1 2 3 4
do
  for station in 1 2
  do
    for arm in 0 1
    do
      id=$station-$seed-$arm
      python3 -IBu evidence/train.py "$src" "$data" "work/runs/$id" "$station" "$seed" "$arm" > "work/logs/train-$id.txt" 2>&1
    done
  done
done
```

0 为原程序，1 只在私有副本的 models/attn.py 第 78 行把前缀和逐项除以 1 到 L。检查原文件哈希及改变的文件集合。原版该文件的 SHA-256 为 d9a294d829371759f1984f9f8fee12408774dda1a3de662313151d86e8513528，对照版为 5c86746247b0fec4b50a839edcd56e871d12f5ea0ad84f4f9dac32f7783f65fd。两版其余 Python 文件来自相同版本。入口直接执行 main_informer.py。只读的首次前向钩子记录初始状态和首批输入摘要。Python、NumPy 和 PyTorch 用同一种子，关闭 cuDNN 基准搜索，设确定性标志。没有要求所有算子强制确定，哈希仅用于比较本次配对与追溯。

## 补充检查与输出

短预测重测时，先加载各自的验证最优权重，再设测试种子。每个权重在原训练规则下测 101 至 105，在另一规则下只测 101。后者用于分辨已经学好的权重是否对规则切换敏感。独立进程按训练种子、站点、测试规则分组。复跑可在相应两版训练均完成后开始。

```sh
for seed in 0 1 2 3 4
do
  for station in 1 2
  do
    for rule in 0 1
    do
      python3 -IBu evidence/retest.py "$src" "$data" work/runs work/retest "$station" "$rule" --seeds "$seed" > "work/logs/resample-$station-$seed-$rule.txt" 2>&1
    done
  done
done
for seed in 0 1 2 3 4
do
  for arm in 0 1
  do
    python3 -IBu evidence/long_run.py "$src" "$data" work/runs work/retest "$seed" "$arm" > "work/logs/train-3-$seed-$arm.txt" 2>&1
  done
done
python3 -IB evidence/tables.py "$data" work/runs work/logs work/retest work/tables
```

长预测按 ETTh1.sh 第 11 行，原入口完成后再对已加载的相同权重用种子 101 测一次。短、长两项的追加理由见 [固定抽样](EXTRA.md) 和 [长预测](LONG.md)。本轮的主计划在 [PLAN.md](PLAN.md)。这些是本地记录。

检查新产生的表时，先完成首批补充检查、历史核验、交换系数和油温单列核对，再按本文末尾的命令独立验表。不要把旧版 SHA256SUMS.txt 带进新目录。核验脚本中的例子和计数假设使用相同配置。只试一个种子时可在导出时加 --series 1 2 --seeds 0，此时只有局部输出，不能使用完整性核验结论。

### 首批张量的补充检查

在短、长预测补测均完成后，继续使用相同目录和依赖。这是[事后补充检查](MOMENTS.md)。短预测读已有的 40 份 layers.npz。长预测用本地验证最优权重、与先前相同的测试种子 101，只调用原数据装载和首批处理函数。检查首批预测、目标与留存结果逐值相同，两臂分进程执行。只读取本次自己生成的权重和数组。不会增加原始成绩样本。

```sh
for mode in short 0 1
do
  python3 -IBu evidence/moments.py "$src" "$data" work/runs work/retest work/tables "$mode" > "work/logs/moments-$mode.txt" 2>&1
done
```

moments-short.csv 的每个组合只有测试种子 101。moments-0.csv 和 moments-1.csv 是长预测的原版和均值版，均固定在 101。last 为 0 时包含第一批 32 个窗口的所有解码位置，1 时只取每个窗口的最后一行。rows 是所选行数。每行对 512 个特征做中心化，三支分别减去各自本行均值。vx、vy、vz 是中心化后按元素求平方平均，依次为跳连、投影后注意力、两支相加。cov 是两支中心化后按元素求乘积平均。用 vx 加 vy 再加两倍 cov 核对 vz，容差为 0.000001 倍总方差再加 0.00000001。模式 0 或 1 的单个长预测种子可以另加 --seeds 0 试跑，不能把局部输出作为完整结果。

## 怎么读数

- 编号 series 为 1、2、3，依次指 ETTh1 预测 24 小时、ETTh2 预测 24 小时、ETTh1 预测 720 小时。seed 为训练种子，arm、trained、evaluated 以 0 表求和、1 表均值。每一行是同一组合下的一次观测。mse 是平方误差的平均，mae 是绝对误差的平均，两者越小越好。汇总给各训练种子等权。
- seeds.csv 的 epochs 是实际轮数，selected 是验证损失最小的轮次，steps 是实际更新数。history.csv 按轮记录训练、验证、测试的均方误差，来自上游七位小数输出。每轮也跑测试，选权重只比较验证损失。最后再测试的抽样不同，故不应把最后的测试值与中选轮日志强制对齐。
- windows-组号-种子.csv 每行是一个测试窗口。window 从 0 开始，首个预测目标是原始数据去表头、从 0 数第 11520 行。相邻窗口前进 1 小时。每个值先在 7 个变量及该窗口全部预测步内平均。0 或 1 后缀为两版，aligned 开头的列使用固定测试种子，短预测取五次误差均值，长预测用一次。未混入切换权重用途的跨规则诊断。
- lead-组号.csv 按从 1 开始的预测步列出原入口误差。variables.csv 的 variable 按源表除日期外的列顺序从 1 编号。两种分组各自重新汇总应与原入口结果相符。每轮、每个变量和逐步结果均不替代主表。另用每隔预测长度取一个测试窗口作事后对照，窗口起点固定为 0。长预测这样只剩 3 窗，不作统计推断。
- resample.csv 给出每次补测。layers.csv 是短预测测试种子 101 的首批。trained 固定权重来源，层编号 0 至 5 是跳连输入、合头前注意力、投影输出、加上跳连、第一次层归一化输出、最终预测。count 为首批张量元素数。rms0、rms1 是两种测试规则输出的均方根，rms_difference 是两输出之差的均方根，max_difference 是最大绝对差。这些都不代表方差贡献比例。
- probe.csv 是独立的 CPU 机制检查。case 1 至 3 依次是无掩码手选末位、有掩码手选末位、有掩码默认全选。4 是无掩码的 72 位。5 至 10 为带掩码的不同长度与系数。index 从 0 开始，selected 为 1 表示被精算。通过 Python 3.12 的返回事件直接记录选中下标。同分时不同环境的下标可能不同。零查询、零键、值全 1，未模拟训练数据。
- run-sha256.txt 为运行记录的逻辑标识，不是可下载文件名。前三个编号为组、训练种子和训练规则。补测另加测试规则和测试种子。initial 对有序状态名和连续张量字节拼接后计算，first_batch 对首批模型输入字节拼接后计算。attn 为实际源码文件，checkpoint 为权重文件，pred、true 和 metrics 为上游保存的数组文件，layers 为首批压缩包。rng 为随机状态字节摘要。摘要相同是复核线索，不能证明全部算子确定。
- 导出脚本从原 CSV 独立重建标准化目标，与上游全部已保存目标逐值比较。它另用双精度计算误差并输出至 12 位有效数字，和原程序单精度平均的容许绝对差为 0.000003。层差和逐窗口表不含原始读数、预测数组、参数或文本。不要上传 work 目录。

## 文件历史

补查每个改到目标文件、可由默认分支的文件历史追溯的版本。表按本轮 API 返回顺序倒排。这里只作静态语法树对照，忽略排版、注释和行号对相等性的影响。相等不保证依赖、配置、输入、调用者和整篇结果相同。版本脚本不执行读到的历史文件。若已备好包含这些对象的完整 Git 克隆，可从本地对象取文件。不要复用旧目标目录。

| 编号 | 提交和位置 | 署名日期 |
|---|---|---|
| 1 | [89aca081](https://github.com/zhouhaoyi/Informer2020/blob/89aca081af3792e9a85f51866fa1f4116d97ed23/models/attn.py) | 2020-12-07 |
| 2 | [366f31bf](https://github.com/zhouhaoyi/Informer2020/blob/366f31bfe363b72d6007d145f265f507449de166/models/attn.py) | 2020-12-07 |
| 3 | [70524e94](https://github.com/zhouhaoyi/Informer2020/blob/70524e942cdc80a07ea1caffa907d92544701cc5/models/attn.py) | 2020-12-08 |
| 4 | [c5fe10d1](https://github.com/zhouhaoyi/Informer2020/blob/c5fe10d19dfed6625b085c7733fee3abebb26de1/models/attn.py) | 2021-02-18 |
| 5 | [f55a50ee](https://github.com/zhouhaoyi/Informer2020/blob/f55a50eec7349931e9482515d1217bb8417b0158/models/attn.py) | 2021-02-19 |
| 6 | [b1db53f5](https://github.com/zhouhaoyi/Informer2020/blob/b1db53f5dcd6b4a420216ac78433258d03d49456/models/attn.py) | 2021-02-26 |
| 7 | [7f8b80c9](https://github.com/zhouhaoyi/Informer2020/blob/7f8b80c95f2dc2a37a16909d441df0aa62bf7a8e/models/attn.py) | 2021-03-20 |
| 8 | [7b737c30](https://github.com/zhouhaoyi/Informer2020/blob/7b737c30e8de81056de09fc0a22b2f80f278a47b/models/attn.py) | 2021-03-22 |
| 9 | [cf58e449](https://github.com/zhouhaoyi/Informer2020/blob/cf58e4493f7ddc966fc85ccc72a5b811f01fb05e/models/attn.py) | 2021-05-03 |
| 10 | [90e08059](https://github.com/zhouhaoyi/Informer2020/blob/90e080593e9c345f5f9676359bb3d1618e9aa735/models/attn.py) | 2021-12-17 |

```sh
mkdir work/history
python3 -I - <<'PYCODE'
import re
import subprocess
from pathlib import Path
entry = Path("evidence/versions.py").read_text()
commits = re.findall(r'^    "([0-9a-f]{40})",$', entry, flags=re.M)
assert len(commits) == 10
for rev in commits:
    data = subprocess.check_output(["git","-C","Informer2020","cat-file","blob",
                                    rev+":models/attn.py"])
    (Path("work/history")/(rev+".py")).write_bytes(data)
PYCODE
python3 -IB evidence/versions.py Informer2020 work/history work/versions.csv
```

versions.csv 依次给出初始上下文函数的起止行、无掩码分支是否取均值、掩码分支的累加轴和执行累加的行号。负数轴从最后一维往前数。same_init 和 same_update 表示初始化和覆盖函数分别与本次固定版的语法树是否相同。第一版按传入的掩码判别分支，后续版本读模块上的开关。不能仅凭出现累加就判定沿时间轴求和。

## 另查短预测系数

完成两站原组后，按 [追加方案](FACTOR.md) 分别用另一站的采样系数。主比较的调用在为启动器增加可选参数前完成。新增参数不传时保持原命令和分支。这里的系数是上游的 factor，进入编码器与解码器的 ProbAttention，每个系数下仍只改变第 78 行。ETTh1 为 5，ETTh2 为 3。用原入口自己最后一次测试，不另固定测试抽样。与其他运行共用上面的版本及环境变量。

```sh
mkdir -p work/swap/logs
for seed in 0 1 2 3 4
do
  for station in 1 2
  do
    for arm in 0 1
    do
      id=$station-$seed-$arm
      python3 -IBu evidence/train.py "$src" "$data" "work/swap/runs/$id" "$station" "$seed" "$arm" --swap-factor > "work/swap/logs/train-$id.txt" 2>&1
    done
  done
done
python3 -IB evidence/factor.py "$data" work/runs work/swap/runs work/swap/logs work/swap/tables
```

- factor-seeds.csv 与 factor-history.csv 在主表的站点号后增加 factor，其后同 seeds.csv 与 history.csv。两组结果分开，不改变原三组分母。
- factor-站点号-种子.csv 分别记录两站每个训练种子、窗口和两版误差。每行 24×7 个标量，编号从 0 开始，后缀 0 为求和，1 为均值。按双精度复算后保留十二位有效数字。逐窗口复算的平均与原入口的单精度汇总按绝对误差 0.000003 核对。
- factor-sha256.txt 与原组摘要采用相同命名。导出器读取新旧两次运行，核对软件和设备、初始状态、首批数据、源码、目标和输出目录的系数。标准库核验器再对照两份摘要中的共同条件、各轮选模和逐窗口均值。重训时模型舍入和早停可能变化。

## 单独核对油温

本项由列平均出现反向变化后追加。factor-variables.csv 比 variables.csv 多一列 factor，油温都是 variable 为 7 的行。把本机重新训练得到的两批原入口输出和各自的表交给脚本。

```sh
python3 -IB evidence/oil.py "$data" work/runs work/tables work/swap/runs work/swap/tables
```

脚本按原始 CSV 表头定位，另用标准库按训练段重算标准化目标。对照目标数组各窗，读取第七列预测再算均方误差和平均绝对误差，并与按列导出表比较。七列总均方误差读自汇总表。误差与七列总分都属于同一个多变量预测任务。这个检查不对油温列单独训练。

## 对自己的新输出验表

原目录的脚本核验随稿数据。若已完成上面全部实验，可在干净的输出目录另做数值检查。新表没有随稿的附件清单，脚本只执行数值、配对和运行摘要之间的交叉核对。

```sh
cp work/swap/tables/factor-*.csv work/swap/tables/factor-sha256.txt work/tables/
cp work/probe.csv work/versions.csv evidence/verify_informer_probattn_cumsum.py work/tables/
python3 -I work/tables/verify_informer_probattn_cumsum.py
```

GPU、依赖版本和浮点舍入可能导致早停轮次不同。若不能通过，应先查具体断言与逐轮日志，不能用本次误差数硬套新结果。
