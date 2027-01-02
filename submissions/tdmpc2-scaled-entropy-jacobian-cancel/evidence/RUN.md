# 复查 TD-MPC2 的采样项与训练回报

## 先做离线检查

在本目录运行 `python3 -I verify_tdmpc2_scaled_entropy.py`，只需 Python 3.10 以上标准库。它检查清单和表的完整性、用分数运算找零点和分母为零处、复算采样项与导数，并从逐回合结果合成各组的均值和差值。它还检查逐段计数、训练前的配对及同一原版的重复实验。还用 90 位十进制运算在五个目标处分别对第一维均值做中心差分。步长取 10⁻²¹ 和 10⁻²³，逐项要求数值导数与解析导数之比偏离 1 小于 10⁻²⁰。该检查针对实数表达式的高精度近似，与原函数的单、双精度读数分开。文件摘要能查出内容变化。要确认原始轨迹如何产生，仍需重跑上游。

## 文件来源

本地自行准备 [主线仓库](https://github.com/nicklashansen/tdmpc2)、[上游 #95](https://github.com/nicklashansen/tdmpc2/pull/95) 及历史版本。主线内容由归档解包后与 GitHub 树中的 blob 编号逐项比对。各版本分别放入新的目录，保留原文件的换行。复现脚本只访问给定的本地文件。请先检查来源和依赖，在隔离环境执行所选代码。

| 用途 | 固定版本 |
| --- | --- |
| 训练基线 | [332f19e](https://github.com/nicklashansen/tdmpc2/tree/332f19e4aba4bffe2dc736f45ea7f7bdc585903a) |
| 方式对照 | [#95 头部](https://github.com/nicklashansen/tdmpc2/tree/b99512b9272f79566c4d85547acd8767aaf5c5e5) 的 world_model.py 和 tests/test_policy_entropy.py |
| 提案原基线 | [e9f5932](https://github.com/nicklashansen/tdmpc2/tree/e9f59321933cbc8e11a002b842adc7d4ffae8ff1) |
| 按 v2 日期查到的主线 | [5715828](https://github.com/nicklashansen/tdmpc2/tree/57158282b46ebc5c329c5be9cfe2b0094126d1ca) |
| 重构前与重构时 | [0a79c8b](https://github.com/nicklashansen/tdmpc2/tree/0a79c8bd38a0a49a011762ffc02c42dd15b0f5d4) 与 [32fc2bd](https://github.com/nicklashansen/tdmpc2/commit/32fc2bdf934004ac2e87ff60debdfd186ae9ed15) |

[主线摘要](td-source.sha256) 的路径相对于仓库根。[参考摘要](references.sha256) 中 src 之后第一级是提交号。5fe49a4 开头的四项来自 [DMControl 1.0.16](https://github.com/google-deepmind/dm_control/tree/5fe49a4ace4540089abc2aa2c4a5011e801f0d37)，与本机这四个已安装文件逐字节相同。其余 src 文件可把提交号和余下路径依次接到 [仓库文件入口](https://github.com/nicklashansen/tdmpc2) 的 blob 路径。论文为 [arXiv 各版本](https://arxiv.org/abs/2310.16828) 和 [ICLR 2024 论文集](https://proceedings.iclr.cc/paper_files/paper/2024/file/cf73d57b6dcda32b293df7c2d5341f49-Paper-Conference.pdf)。[库与模拟器摘要](libraries.sha256) 按安装包目录内的相对路径记录了三个任务的实现与模型、通用 XML、模拟器核心、取样和优化文件。训练数据由 DMControl 当场生成，无离线数据集、预训练权重或外部回报服务。

实测环境为 Linux x86_64、Python 3.12.3、AMD Ryzen AI Max+ 395 的 Radeon 8060S（gfx1151，共享内存）、ROCm 7.2、PyTorch 2.9.1（构建 7e1940d4）。上游要求 CUDA 接口，这里由 ROCm 提供。主要依赖为 dm-control 1.0.16、mujoco 3.1.2、gymnasium 0.29.1、glfw 2.7.0、torchrl 0.8.1、tensordict 0.8.3、hydra-core 1.3.2、hydra-submitit-launcher 1.2.0、submitit 1.5.1、omegaconf 2.3.0、termcolor 2.4.0、numpy 1.26.4、pandas 2.3.3。测试用 pytest 8.4.2。与主线 docker/environment.yaml 的 Python、Torch、NumPy 和 pandas 等版本有差异。不同平台、并行顺序、内核与浮点精度可能影响结果。

## 固定输入与上游测试

以下 Bash 命令从证据目录启动。目录变量约定各版根目录已按提交号放好。输出目录需要是新的。以下命令不联网，不会修改上游文件。

```bash
base=src/332f19e4aba4bffe2dc736f45ea7f7bdc585903a
pr=src/b99512b9272f79566c4d85547acd8767aaf5c5e5
prev=src/0a79c8bd38a0a49a011762ffc02c42dd15b0f5d4
march=src/57158282b46ebc5c329c5be9cfe2b0094126d1ca
method=$pr/tdmpc2/common/world_model.py
suite=$pr/tdmpc2/tests/test_policy_entropy.py
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MUJOCO_GL=egl
mkdir scratch
python3 -IB reset_check.py "$base" scratch/resets.csv --check states.sha256
cmp scratch/resets.csv resets.csv
python3 -IB probe_pi.py "$base" "$method" "$prev" "$march" scratch/probes.csv
python3 -IB suite95.py "$base" "$suite" scratch/test0.csv
python3 -IB suite95.py "$base" "$suite" scratch/test1.csv --proposal "$method"
```

第一个 pytest 命令在本次基线返回 1，24 项断言失败。单独查看输出后继续下一条。测试参数取自提案本身，检验是否符合提案定义的历史目标。它们没有测策略回报。

- [采样表](probes.csv) 每行一个算例。device 0、1 表示 CPU 和 GPU，bits 为浮点位数。version 0 为主线，1 为仅换 pi，2 为重构前，3 为 v2 日期快照。后两组调用各自原文件的 pi 及 math，不实例化历史训练系统。用给定的网络头输出和固定噪声隔离该函数，其余路径保留。G、L 按现主线定义算作各组共同坐标。S 才是不同版本返回的优化项，两个偏导只取第一个坐标，后者对变换后的对数标准差求导。
- 第 1、2 例为正常和贴边对照。第 3 至 8 例的 L 目标依次为 0、−5×10⁻⁹、−2×10⁻⁸、−9.9×10⁻⁹、−1.01×10⁻⁸、0.001。第 9 至 12 例改变噪声、维数或标准差。实际 L 受舍入影响，验算先检查实际 L 再代入比值。FP32 的第 8 例反向有相消，导数绝对误差在量级小于 1 时放宽到 0.004。其余 FP32 导数容差为 5×10⁻⁵，FP64 为 10⁻⁹，尺度为 1 与参照绝对值中的较大者。
- [主线测试](test0.csv) 和 [提案测试](test1.csv) 的 test 0、1、2 分别为缩放量、梯度、未缩放量及动作掩码。time_batch 表示有无时间维，dim 是分配维数，multi 表示多任务测试，passed 为 1 表示通过。

## 只重建起点

[起点脚本](reset_check.py) 可单独运行。设置前述 base 和环境变量，准备空的 scratch，执行第一段中调用 reset_check.py 的命令即可。使用同一主线的环境工厂和播种方法。无需执行训练，但需要对应的 PyTorch、模拟器和 Python 包。按当前环境的浮点格式做逐字节比较，换版本或平台可能不同。

每一万步有 20 个训练回合。每次评估还重置 5 次。每个任务、种子在建好环境后连续做 130 次重置，不走策略、不做动作，按 5、20、5、20 这样交替取出起点，最后一组只取评估的 5 个。保存所有 450 个评估起点和 75 个紧邻的前一次重置。前一次指每次后续评估开始前最后一个训练回合的起点。

[重置表](resets.csv) 的 ordinal 从 0 编号。ep 1 至 5 对应同一 step 的五回合评估。ep 0 是为错位对照保存的前一个起点，不参与计分。dim 是真实观测长度，分别为 17、24 和 6，尾部补零只为统一表宽。x0 起有效的 dim 个值按小端单精度还原，按顺序拼接，在每个任务和种子内计算 SHA-256，同 [训练时记录](states.sha256) 的 eval-resets 比对。对照模拟仅在第二组评估前少做一次训练重置，首次评估不变，其他五次均取 ep 0 至 4。该对照没有重新训练。

## 从头训练

```bash
for id in 1 2 3
do
    case "$id" in
      1) task=cheetah-run ;;
      2) task=walker-run ;;
      3) task=reacher-easy ;;
    esac
    for seed in 1 2 3 4 5
    do
        python3 -IB run_td.py "$base" "scratch/runs/$id-$seed-0" --task "$task" --seed "$seed"
        python3 -IB run_td.py "$base" "scratch/runs/$id-$seed-1" --task "$task" --seed "$seed" --proposal "$method"
    done
done
python3 -IB run_td.py "$base" scratch/runs/1-1-2 --task cheetah-run --seed 1
python3 -IB collect_td.py scratch/runs scratch/summary
```

每条命令都是新进程。本机不同任务和种子有并行，单对内先跑原版。两边使用相同 Gym 播种，额外记录输出，不替换训练器或优化器。基线和提案的主线 checkout 完全相同，提案只在本进程中把 WorldModel.pi 指向提案文件中的同名函数。直接换整个旧文件会同时倒退提案基线之后的其他修改。记录脚本核对了上游日志中的评估均值。未开启编译、视频、上传或存模。完整参数见 [运行脚本](run_td.py)。

- task 1、2、3 为上述三个任务。version 0、1 为原版和提案。2 为另跑一次原版，只作重复检查。训练表版本编号与采样表分开。
- [episodes](episodes.csv) 记录 31 条训练各 6 个时点、每次 5 回合。step 指训练器计数，updates 指评估前已完成的策略更新数。reward 是 500 个决策步的回报和，每步执行同一动作两次。评估沿用上游同一环境，评估会消耗随机数。没有额外挑选起点。
- [points](points.csv) 为直接读出的五回合平均值。[pairs](pairs.csv) 与 [summary](summary.csv) 分别记录每对与每个任务各时点的统计。delta 取提案减原版，sd_delta 用样本标准差，lo、hi 是五个差值的最小与最大值，positive 是严格大于 0 的对数。
- [逐对剔除检查](omit_one.csv) 是补充的敏感性分析。固定最后一个评估时点，每次剔除 omit 指定的一个种子，重算其余四对的两个均值和平均差。这里不作显著性判断。
- 策略更新诊断表的连续量使用 17 位有效数字的科学记数法。逐回合的回报和逐对剔除表的均值、差值，整数写到小数点后一位，其余用 16 位小数。遇到精度不足时回退到 17 位有效数字的科学记数法。旧文本中个别小数部分恰有连续 11 或 13 位，可能被网页当作电话号码。汇总时将每个值重新读成双精度数，与记录值按十六进制表示核对一致。
- [actor1](actor1.csv)、[actor2](actor2.csv)、[actor3](actor3.csv) 分任务，每行汇总连续 500 次策略更新，各 4×64 个采样项，共 128,000 个。min_abs_L、min_abs_den 分别取 L、L＋10⁻⁸ 绝对值的最小值。zeros 是 L 恰为零的个数，le_1em6、le_1em4、le_1em2 是后一绝对值不超过 10⁻⁶、10⁻⁴、10⁻² 的个数。提案不做该除法，保留相同读数用于比较。S 是训练量，H 列记录代码的单次 −L。max_grad 为裁剪前整个策略梯度范数的最大值，clip_count 为范数超过 20 的更新数，bad 为记录中非有限值的个数。
- [状态摘要](states.sha256) 只含哈希。模型哈希按参数名排序，逐个写入名称、零字节和连续参数字节，跳过 meta 占位。warm-2501 依次写入前 2,501 个实际训练动作和相应的观测、奖励，eval-resets 依次写入全部评估初始观测。它们不代表完整优化器状态。最后一条记录是循环多执行一步后的模型，与最后一次评估有别。

## 播种和梯度对照

以下都另开进程，不追加到正式配对。先在与主线相同的环境运行。目录编号和配置沿用上文。

```bash
python3 -IB action_seed.py "$base" scratch/plain99
python3 -IB action_seed.py "$base" scratch/space99 --action-seed
for r in 1 2
do
    python3 -IB run_td.py "$base" "scratch/watch99-$r" --seed 99 --task cheetah-run \
        --steps 3500 --period 3500 --episodes 1
done
for task in cheetah-run walker-run reacher-easy
do
    python3 -IB gradients.py "$base" "$method" "scratch/first-$task" --task "$task"
done
```

[播种对照脚本](action_seed.py) 不加训练测量钩子。[试跑](action_seed.csv) 来自各次 logs/cheetah-run/99 下的 eval.csv。run 0 为原仓库命令，1 为相同配置通过脚本执行，2 只给 Gym 动作空间额外播种，3 与 4 又加上观测，用完整训练的记录程序短跑。未播种动作空间的结果不要求数值重现。run 0 在固定源文件的 tdmpc2 子目录执行以下命令。

```bash
python3 -B train.py task=cheetah-run seed=99 model_size=1 batch_size=64 \
    num_samples=64 num_elites=8 num_pi_trajs=4 iterations=2 enable_wandb=false \
    save_video=false save_agent=false compile=false steps=3500 eval_freq=3500 \
    eval_episodes=1 exp_name=vanilla
```

[梯度对照脚本](gradients.py) 在三个任务上分别取原版种子 1 的前 500 次策略更新。每次从相同随机数状态额外调用提案函数，随后恢复状态再走主线。核对两者返回动作、均值、对数标准差、未缩放项和调用后 GPU 随机数状态。仅原版触发原来的反向和优化步骤。首个 500 次更新窗口的统计行、初始评估和起始模型摘要需与正式数据相同。[合并表](gradients.csv) 给每次生成的 gradients.csv 加上首列 task 后连续拼接。

- raw 为主线上游报告的裁剪前二范数。norm0 为相同参数梯度转双精度后求二范数。entropy0、entropy1 为两种 S 对应的损失梯度范数，均含相同的系数、时间权重及平均方式。Q 使用同一动作路径。
- change 为两种采样项的梯度向量之差的二范数。把向量差加在原总梯度上，得到同一点按提案改算的总梯度，范数为 norm1。转双精度后再作差及相加有助于数值比较，和实际用单精度走完整反向的舍入可能不同。ratio＝change/norm0。cosine 是两总梯度夹角的余弦。clip 为主线的 raw 大于 20 的标志。这个局部诊断只覆盖最早的预训练阶段。

### 用两次完整反向传播核对分项算法

先有上述同点诊断，看到前两项任务的早期相对变化较大，才追加这项检查。使用同一主线的 [update_pi](https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/tdmpc2.py#L208-L236)。每次先暂存 [尺度估计](https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/common/scale.py#L39-L47) 与随机状态，提案分支完整计算损失并反向传播。在调用裁剪处读出梯度并中止，清掉这一次的梯度，恢复尺度与随机状态。主线照常裁剪、更新。两分支要求动作、未缩放熵、两个 Q 的平均输出、尺度值以及调用后的 CPU 和 GPU 随机状态逐项相同。全过程只对主线的模型状态进行下一次更新。

```bash
for task in cheetah-run walker-run reacher-easy
do
    python3 -IB gradient_pair.py "$base" "$method" "scratch/direct-$task" --task "$task"
done
```

[直接核对脚本](gradient_pair.py) 复用 gradients.py 的加载和启动参数。每项任务的 direct.csv 加入 task 列后依次拼接为 [完整反传记录](direct.csv)。norm0、norm1 为两次裁剪前梯度的二范数。change 为两向量之差的二范数，ratio 为 change 除以 norm0，cosine 是两向量的余弦，clip0、clip1 表示相应范数是否超过阈值 20。向量先从单精度转双精度再求范数。两套诊断各用三个新进程，正式训练分母不变。分项算法在舍入精度内可作为对照，直接法给出的变化作为这一步的读数。

原创文档与脚本使用仓库 MITNC-1.0，原创测量数据按 CC BY 4.0。未附完整第三方源码、模型、论文或模拟器资源。第三方材料适用各自许可。

## 针对同一任务和种子的追加重复

从正式 15 对中选了伸手任务种子 3。全部重跑都用同一任务、同一种子和相同的 5 万步配置。编号 0 是先前的正式训练，不复制进追加表。编号 1 的主线首先用于查看一段更新，发现前面的轨迹与原训练有别后，另在本地固定了截至 3 的重复次数。没有根据能否重现某个数值改变次数。1 和 3 的主线做下述同点对照，2 的主线按正式命令运行。三个提案进程都用正式命令。

```bash
for r in 1 2 3
do
    if [ "$r" = 2 ]; then
        python3 -IB run_td.py "$base" "scratch/extra/$r-0" --task reacher-easy --seed 3
    else
        python3 -IB late_step.py "$base" "$method" "scratch/extra/$r-0"
    fi
    python3 -IB run_td.py "$base" "scratch/extra/$r-1" --task reacher-easy --seed 3 --proposal "$method"
done
python3 -IB collect_repeats.py scratch/extra scratch/extended
```

[追加汇总](collect_repeats.py) 只读这 6 个进程。[逐回合](repeat_episodes.csv)、[评估均值](repeat_points.csv)、[分段读数](repeat_actor.csv) 和[状态摘要](repeat_states.sha256) 的列义与正式表同。用 repeat 和 version 标记每个进程，摘要前缀为重复编号和版本。重跑对照保留出现差异的记录。离线核验器先用每一个进程的 5 个回合算出该时点均值，逐次比较与正式记录的差异。再用每个重复单独替换种子 3 那一对，余下四个种子的记录不动。此项只看对单次重跑的敏感性，不增加正式分母。

### 查看同一状态下的一步 Adam 更新

选择此段的依据是正式主线的最小分母与最大梯度出现在同一行，每行代表 500 次更新。这里分别核对第 1 和 3 次重复中第 39501 到 40000 次更新。每次数据都与该次重跑自己的分段读数比较。若此前已经分开，不能拿后来的单步记录指认原来某一步。

[逐次对照](late_step.py) 在每次更新上比较三个额外分支。1 使用提案，2 把全部 S 换成 −dG，3 只针对分母绝对值最小的一个采样位置换成 −dG。原算法、提案和后两项诊断都走同一更新入口。动作、未缩放量、Q、尺度、消耗后的 CPU 和 GPU 随机状态在每一步对应相同。每个分支都在裁剪前读一次梯度，复制策略参数及 Adam 的步号与两个动量统计，在副本上执行相同的裁剪和一步更新。三条诊断分支不改变后续训练。主线也做副本步进，要求其更新结果与实际权重完全相同。实际步进使用的是主线梯度。观测同点变化时，归一化统计和随机数状态都从更新前恢复。

- [主线](nearest.csv) 中 repeat 为追加重复编号，update 从 1 开始，是累计策略更新次数。pos 是该次 256 个位置中分母绝对值最小的位置，从 0 开始展平计数，有并列取首个。draws 为位置数，ties 为并列数，dim 为动作维度。G、L、den、S 取该位置的压缩前、压缩后对数密度估计值、分母绝对值和训练项。below 为本次分母绝对值不超过万分之一的个数。raw 是训练器所报策略梯度范数。grad 和 move 分别是裁剪前梯度、策略参数一步位移的二范数，先转双精度再求差和范数。
- [分支](alternatives.csv) 的 mode 为上述 1、2、3。其中 grad 和 move 沿用相同定义。dgrad、dmove 为相应向量与主线向量之差的长度，cos_grad、cos_move 为两向量的夹角余弦。比较一步位移时从相同的参数和优化器状态出发，没有把副本作为下一步的起点。

## 会议讨论的旁证

会议讨论只核对公开记录。原站未能读全。另查 [Jasonpicky/openreview_raw](https://huggingface.co/datasets/Jasonpicky/openreview_raw/tree/f1f3a814382e8697b69ad9793c105f4651160483) 的公开索引（数据库标注 ODC-By）。在默认划分 train 中筛选 forum_id 等于 Oxh5CstDJU，返回 23 条，均标明所有人可读。服务器版本号与链接一致，两次取得的筛选结果逐字节相同。参考摘要中的 archive/Oxh5CstDJU.json 指[这一筛选请求](https://datasets-server.huggingface.co/filter?dataset=Jasonpicky%2Fopenreview_raw&config=default&split=train&where=%22forum_id%22%3D%27Oxh5CstDJU%27&length=100)返回的原始 JSON 字节。服务器会随数据更新。此文件仅用于定位，不随稿提供，也不进入任何分数。原始评审、答复和论文均保留各自的权利。

## 摘抄许可

正文末尾的代码来自 [nicklashansen/tdmpc2 332f19e](https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/common/world_model.py#L178)。随附的[版权及许可](upstream-MIT.txt)与[该版本的 LICENSE](https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/LICENSE) 逐字节相同。上游代码摘抄沿用原 MIT 许可。
