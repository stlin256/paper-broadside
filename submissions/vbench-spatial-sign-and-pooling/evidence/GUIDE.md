# VBench 空间关系复跑与数值核验

## 离线走一遍

在稿件目录执行。只用 Python 标准库，本轮用 3.12.3。不要关闭断言。

```sh
python3 -I evidence/verify_vbench_spatial.py
python3 -I evidence/verify_vbench_spatial.py --json > local-summary.json
```

脚本从随稿的框坐标以整数和有理数重建三套分数，再核验抽图编号、各模型均分、偏好比较和表 A5 算术。它会读取证据文件哈希，并比较视频对数。它不能鉴定视频真伪、重新运行检测、从摘要还原人工标注或替代人眼判断。复查原始输入需自备下面的上游材料。

## 自备的公开材料

主论文为 Ziqi Huang 等，[VBench: Comprehensive Benchmark Suite for Video Generative Models](https://doi.org/10.1109/CVPR52733.2024.02060)，CVPR 2024。完整正文、图表与附录按下列预印本定位。[团队发布说明](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/README.md#L351-L360)链接其评测视频。以下资源请在有权限的环境中自行取得，原始素材无需上传。


| 本地逻辑目录 | 固定来源和必要文件 |
|---|---|
| VBench | [主版本 fd18b3d0](https://github.com/Vchitect/VBench/tree/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490) 的完整检出 |
| detectron2 | [8b61e102](https://github.com/facebookresearch/detectron2/tree/8b61e102e7708427e039ecd9691bf159f4d34e5d) 的源码根目录 |
| weights/grit_model | [GRiT 检测权重](https://huggingface.co/OpenGVLab/VBench_Used_Models/blob/83290ee59b4e2c0a4d198857edbc79dd186b8d44/grit_b_densecap_objectdet.pth)，文件名 grit_b_densecap_objectdet.pth，417381733 字节 |
| weights/bert-base-uncased | [分词配置 86b5e093](https://huggingface.co/google-bert/bert-base-uncased/tree/86b5e0934494bd15c9632b12f734a8a67f723594) 的 config.json、tokenizer_config.json、vocab.txt |
| early | 初次提交 fed99821 的 [spatial_relationship.py](https://github.com/Vchitect/VBench/blob/fed99821796c304bb99a176cecaf1fafeac7c64b/vbench/spatial_relationship.py) 和 [utils.py](https://github.com/Vchitect/VBench/blob/fed99821796c304bb99a176cecaf1fafeac7c64b/vbench/utils.py) |
| related | 取 [2023 年的 determine_position_for_eval.py](https://github.com/Karine-Huang/T2I-CompBench/blob/5bd50dd453fbb18d01669442bb5dbc82397aeaf6/UniDet_eval/determine_position_for_eval.py#L23-L78) 及 [另一版 2D_spatial_eval.py](https://github.com/Karine-Huang/T2I-CompBench/blob/4aa404212eb5d06e5adbcd9cee696c750d0d25a5/UniDet_eval/2D_spatial_eval.py#L23-L78)，保留原字节 |
| annotation | 作者在 [sampled_videos 的偏好说明](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/sampled_videos/README.md#L444-L468) 另行链接的 [公开目录](https://drive.google.com/drive/folders/1jYAybu2BazShGV-DLityFi4j7BjTE-my) 中的 [Spatial_Relationship.json](https://drive.google.com/file/d/1XzhFOapCZCI519QUGB6HVJVosgnxS5nA/view)，595690 字节，未使用需填个人资料的镜像 |
| videos | 下表四个发布包的 spatial_relationship 目录内容。每个包 540 个文件，各自平铺到一层目录，保留原始文件名和扩展名 |

来源摘要还列出[后续论文 VBench++ v1](https://arxiv.org/pdf/2411.13503v1)、[项目页 PDF](https://github.com/Vchitect/VBench-project/blob/aa943fdb625fe9234a0dca2bc8f5a91d4f7c7a44/assets/vbench/VBench_paper.pdf)、[VBench v1](https://arxiv.org/pdf/2311.17982v1)、T2I-CompBench 的 [预印本第 5 页](https://arxiv.org/pdf/2307.06350v1#page=5) 和 [正式版第 6 页](https://proceedings.neurips.cc/paper_files/paper/2023/file/f8ad010cdd9143dbb0e9308c093aff24-Paper-Datasets_and_Benchmarks.pdf#page=6)，以及只做静态查找的 [排行榜源文件](https://huggingface.co/spaces/Vchitect/VBench_Leaderboard/tree/ebcdb2fdfd2e6b601e00218c90a9c13e4593d2c8)。这些文件不参与生成检测结果。

按 [作者列出的模型版本](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/sampled_videos/README.md#L58-L65) 核对，使用基础 LaVie 和 0.9 版 VideoCrafter。按论文附录 J.1 确认型号。

| 编号 | 视频目录 | 原发布包 | 整包字节数 |
|---|---|---|---:|
| 1 | videos/lavie | [lavie.zip](https://drive.google.com/file/d/1hviZzsInIgJA96ppVj4B2DHhTZWeM4nc/view) | 1643513820 |
| 2 | videos/modelscope | [modelscope.zip](https://drive.google.com/file/d/1UH2-lALFShjBywyImjDPPHTpE43eoMQE/view) | 912067668 |
| 3 | videos/videocrafter-09 | [videocrafter-09.zip](https://drive.google.com/file/d/1VoNPAttMFOV_6FIYCGW4fzFE9m18Ry22/view) | 2191956450 |
| 4 | videos/cogvideo | [cogvideo.zip](https://drive.google.com/file/d/1-oAHf6inm4CFeldKktWerXkjwQ_q26Ic/view) | 12230938943 |

本次只读 ZIP 目录与所需成员的数据段，逐成员验 CRC。没有计算四个完整 ZIP 的哈希。sources-sha256.txt 的 archive-tails-2097152 指各包末 2097152 字节，history 以提交号区分，snapshots 是源码压缩包。服务端若重新压缩，另核解包后的文件。videos-sha256.txt 给出实际进入主评分的每个视频文件的 SHA-256。用模型号、提示号和视频号替代可能含文本的原名。样图摘要以这三项加采样位置为键，输入为连续的 RGB 字节。来源文件、授权条件和信用归原发布方。请勿把私有工作目录作为投稿附件。

## 运行次序

建议用独立、受信的本地环境。脚本会运行指定的上游 Python 包，先核版本和哈希。本轮使用 [环境清单](environment.txt) 的 Python 3.12.3、NumPy 1.26.4、PyTorch 2.9.1、torchvision 0.24.0、ROCm 7.2，与 AMD Radeon 8060S 集成显卡。Python 3.12 用于监听特定函数的返回事件。PyTorch 的 cuda 设备名在这里调用 ROCm。本次用 detectron2 源码包及 torchvision 算子，没有另编 detectron2 的自定义扩展。第三方依赖和硬件可能改变检测输出。没有修改任何上游检测阈值或图像处理。

只复跑花瓶和缺类两个案例时，可用 CPU。依赖、权重、元数据与主运行相同。只需 LaVie 的空间条目 1 后缀 3、条目 31 后缀 0 两个 MP4。以元数据中空间条目的英文提示加连字符、数字后缀和扩展名寻找文件。脚本先核视频摘要。用 8 个 CPU 线程直接调原解码、GRiT 和评分函数，没有运行完整四模型流程。

```sh
OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=8 TOKENIZERS_PARALLELISM=false python3 -IBu evidence/example.py VBench detectron2 weights videos/lavie work/spot
```

得到的 example-scores.csv 和 example-targets.csv 用主表的行号，可与随稿同名表比较。两例在看完部分结果后选出，只核复跑一致性，不能用来估计总体分歧。以下是全量流程。

下列目录假设与 evidence 同级。隔离模式下应能导入所列依赖。保留完整提示文件，视频目录中不要混入其他扩展名。先生成只供自己查看的画面，按 SAMPLE.md 的固定方案独立记录，勿在看过分数后改标。若不做看图检查，可跳过 sample.py。本次评级表为 AI 观察，复跑时不保证观察者的判断一致。

```sh
set -eu
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=3 TOKENIZERS_PARALLELISM=false
mkdir -p work/logs
python3 -IB evidence/sample.py VBench videos work/sheets
for m in 1 2 3 4
do
  python3 -IBu evidence/run_video.py VBench detectron2 weights videos "work/scoring/$m" "$m" >"work/logs/main-$m.log" 2>&1
done
python3 -IBu evidence/all_frames.py VBench detectron2 weights videos work/scoring early/spatial_relationship.py early/utils.py --check-mp4
python3 -IBu evidence/all_frames.py VBench detectron2 weights videos work/scoring early/spatial_relationship.py early/utils.py >work/logs/full.log 2>&1
python3 -IBu evidence/replay.py VBench detectron2 work/scoring work/tables
python3 -IB evidence/gate.py VBench detectron2 work/tables work/tables
python3 -IB evidence/compare_position.py related/determine_position_for_eval.py related/2D_spatial_eval.py work/tables work/tables
python3 -IB evidence/preference.py VBench annotation/Spatial_Relationship.json work/tables --videos videos --scores work/tables/videos.csv
```

主评分从 VBench.evaluate 的标准模式进入，种子 0，每个模型一进程。放行本地已有的权重并启用只加载权重模式。检测、计分均调用原文件。在 load_video、get_dect_from_grit、check_generate 的返回事件中读取像素摘要、目标框及分数。逐帧、逐视频和总均分与官方输出比对。记录中只留下目标框、它们在原检测列表中的序号和全部检测数。位置是从 0 开始的序号，不表示人工置信度。

全帧补充将早期评分文件原样导入当前包，使用相同 GRiT，按段调早期 spatial_relationship。比较早期和当前解码输出、当前 16 个位置，以及新旧打分函数在同一组框上的值。前三组视频本来只有 16 帧，只核对解码。第 4 组另跑全帧。不用全帧结果替代主结果，不称为 2023 年原始环境复原。

只做小样例时，可运行以下命令。需要上游包与依赖，无需检测权重、视频或偏好标注。

```sh
python3 -IB evidence/replay.py VBench detectron2 work/scoring work/small --controls-only
```

本次复查先按原输入计分。在同一个 check_generate 入口，其他检测项以不匹配的占位标签保留原顺序，核实过滤前后分数一致。开第二路时只允许一甲一乙进入候选，逐对调用原函数并取最大值。第三路只再限制甲相对乙的方向。反向对照保留另一个符号。每对均交叉调用原 get_position_score。另用 T2I-CompBench 两份本地文件中未经修改的 determine_position 函数逐异类框对比对。该脚本核验源文件哈希后仅装载相应语法树节点。没有运行 UniDet 检测或采用 T2I 的置信度合分规则。

## 编号与表格

- group 1 至 4 对应上表。5 是对第 4 组同样视频的全帧复测，不能算作第五个模型。prompt 为 VBench_full_info.json 中空间条目的顺序，从 1 开始。video 是作者的后缀 0 至 4。slot 是本轮采样序号，从 0 开始，source 是解码序号。direction 的 1、2、3、4 分别要求甲在乙左、右、上、下。label 的 1 为甲，2 为乙。图像横向向右、纵向向下。
- frames 系列表的 id 为连续行号。total 是检测总数，a、b 是目标框数。表按行号分片，与模型分界无关。boxes 系列用 id 关联，rank 是过滤前的位置，x0、y0、x1、y1 是原程序输出的整数像素坐标。无目标框的帧没有框行。所有分数均以 1 为满分。original 为原版，paired 为限两类，signed 再限方向，opposite 为相反方向的异类框对。若相反两边都有合格框，同一帧两种方向都能给正分。
- videos.csv 的 n 是每段实际帧数。positive、lower、lost 分别统计原正分帧、与原版相差超过 0.00000001 的降分帧、原正分变零帧。权重测试将其他维度固定在脚本归一化最小值，weight.csv 只表示该脚本的系数。geometry.csv 中 both 是两类均有框的帧，pairs 是异类框对数，first_lower 统计只取首个异类配对时比遍历取最大值低的帧，max_error 为两套几何计算的最大差。
- prompts.csv 中 pair 是有序类别对首次出现的编号，mirror 是同一对类别反向题号，0 表示未找到。ok、flip、same 对应合成的正向、颠倒和仅保留甲类，后缀 0、2 表原版和最严对照。controls.csv 的 1 至 8 按四个方向各列正常和反例，9 仅甲，10 轴错，11 两轴相等，12 和 13 重叠，14 恰在阈值，15 仅一框，16 空，17 两类都有但只有同类符合主轴，18 交换检测顺序，19 两边都有甲。
- inspection.csv 每组每题抽一个位置，rating 0 至 4 见 [抽图方案](SAMPLE.md)。识别不清单列，未用偏好结果替换。它只反映本次 AI 观察。
- human.csv 的 subset 0 为存档全部，1 为与方向评分重合的提示，2 为余下的包含关系。twice_points 是双倍得分，故平局为 1。四个发布文件夹与存档中四个模型的对应还核对了提示、编号、关系和扩展名。存档将 VideoCrafter 写为 videocraft，路径为 videocrafter。根据作者公开版本与文件名配对，存档本身未逐件给出当年视频哈希。
- pair-counts.csv 按两个模型的编号和人工、三套程序的判定联合汇总，无逐条投票。以编号较小的模型为先，0、1、2 表示负、平、胜。sampling 0 全部用 16 帧，1 仅将 CogVideo 换全帧。tie_rule 0 用 0.00000001 容差，1 用精确浮点相等。agreement.csv 以每题 30 对为单位，match 为胜平负完全相同的对数，twice_error 为绝对分差之和的两倍。后缀 0、1、2 对应原版、限两类、再限方向。偏好任务与逐帧核对的分母和含义不同。
- 离线脚本从坐标构造中心差的平方，从面积计算交并关系，用有理数复核分数。数值容差为 0.000000000001。重新跑出的表可放在一个新目录，连同同版核验脚本、两份 CPU 例表、版本表和对应抽查结果运行，不要混入旧哈希表。若观察评级或具体模型输出不同，应保留差异并核查，不能直接套用已报告的数字。

输出的 JSON 里，by_pair_count 是事后把同帧甲框数与乙框数的乘积按 0、1、至少 2 分组。只考察两类各一个框，可避开多框取最大值的影响。分组 2 表示至少两种配对。lost 是原正分变零，reverse_only 是有反向合格框对却没有正向合格框对，both 是正反都有。这里的正反方向均相对提示。

核验表 A5 时另试每模型 630 对，防止从印刷值推断唯一分母。检验四点 Spearman 时，对每一边用 0 到 3 的全部四项排列组合形成排序，去掉常量，允许并列取平均名次。用相对均值的双倍名次向量，点积平方除以两边平方和之积，并保留点积符号，可精确枚举所有可能相关。仅限四个模型各贡献一个点、无加权的解释。

## 文件历史

补查每个改到目标文件、可由默认分支的文件历史追溯的版本。表按本轮 API 返回顺序倒排。这里只作静态语法树对照，忽略排版、注释和行号对相等性的影响。相等不保证依赖、配置、输入、调用者和整篇结果相同。版本脚本不执行读到的历史文件。若已备好包含这些对象的完整 Git 克隆，可从本地对象取文件。不要复用旧目标目录。

| 编号 | 提交和位置 | 署名日期 |
|---|---|---|
| 1 | [fed99821](https://github.com/Vchitect/VBench/blob/fed99821796c304bb99a176cecaf1fafeac7c64b/vbench/spatial_relationship.py) | 2023-11-27 |
| 2 | [5efbef71](https://github.com/Vchitect/VBench/blob/5efbef71695763a1ec393f80a1496224613defc6/vbench/spatial_relationship.py) | 2023-11-30 |
| 3 | [f4ca5160](https://github.com/Vchitect/VBench/blob/f4ca516065c73fccf3e15abd1d9c3bf51fc5f1a8/vbench/spatial_relationship.py) | 2023-12-07 |
| 4 | [d50d102e](https://github.com/Vchitect/VBench/blob/d50d102e5435e600dc0580772b3504df719295f3/vbench/spatial_relationship.py) | 2023-12-27 |
| 5 | [eff4d125](https://github.com/Vchitect/VBench/blob/eff4d125e63e100c592c9cef5a07b55336abe227/vbench/spatial_relationship.py) | 2024-01-02 |
| 6 | [c42a17cd](https://github.com/Vchitect/VBench/blob/c42a17cdf26a8c381f42cb4bc184879c1ea42bf6/vbench/spatial_relationship.py) | 2024-01-17 |
| 7 | [82019b9c](https://github.com/Vchitect/VBench/blob/82019b9c831960d6dc32b8b0fd10bb876c2f2574/vbench/spatial_relationship.py) | 2024-04-19 |
| 8 | [fc4620b4](https://github.com/Vchitect/VBench/blob/fc4620b4d620114b77842c336f7a193c37e8e12e/vbench/spatial_relationship.py) | 2024-07-13 |
| 9 | [6b1f1347](https://github.com/Vchitect/VBench/blob/6b1f1347914b070235bd0d73b4944c65dc1cdf65/vbench/spatial_relationship.py) | 2024-08-17 |
| 10 | [eaa8578f](https://github.com/Vchitect/VBench/blob/eaa8578ff2c58990e62e69d6f171729b0868302f/vbench/spatial_relationship.py) | 2024-09-20 |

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
    data = subprocess.check_output(["git","-C","VBench","cat-file","blob",
                                    rev+":vbench/spatial_relationship.py"])
    (Path("work/history")/(rev+".py")).write_bytes(data)
PYCODE
python3 -IB evidence/versions.py VBench work/history work/versions.csv
```

versions.csv 按表中编号给出位置函数、配对函数的起止行。same_position 和 same_check 的 1 表示分别和本次固定版语法树相同。frames 的 0 表示读取时未指定帧数，16 表示传入 16。returns 的 1 表示外围 compute_spatial_relationship 内有返回语句。

最早的外围入口只有赋值，没有显式返回。下一次修改加入了返回语句。本次补测使用最早版直接返回分数的内层函数，不拿外围入口当成当年跑表的证明。

## 怎样核对重复检测的差异

LaVie 第一次只完成了 245 段。后来从头重跑 420 段，按上文进入主对照。这里只核对第一次留下的 245×16 个位置。它们不独立，不进分数或偏好的分母。

- repeat.csv 用主表编号 1–3920，列出初次留存的总检测数、筛出框数、四个分数。repeat-boxes 各片给出对应的目标框和原序号。第一次的评分输入、次序和视频摘要另经核对，重新把原框送入原计分函数。
- 离线脚本从两次的整数坐标分别复算，再对照框总数、保留的类别和序号、四角坐标、分数和正分状态。次数按帧计。比较时不用未筛中框的内容。分数是否改变按绝对差大于 0.00000001 计，也列出不加容差的差异数。另在 CogVideo 以原视频中的位置对齐 16 帧和全帧两次独立解码与检测的共同部分。
- 若要自己取得第二次记录，主运行结束后，在新目录单独再跑一次第 1 组，取前 245 段。无需人为中断。下面以另一批检测为第一列，主运行为第二列，对应随稿的早期、完整两次。自己的复跑不能恢复已经结束的首次硬件状态。若只核主结果，可以不生成额外一次的表，但不能据此验证重复性描述。

```sh
python3 -IBu evidence/run_video.py VBench detectron2 weights videos work/another 1 >work/logs/another.log 2>&1
python3 -IB evidence/repeat.py VBench detectron2 work/another videos work/tables
```

重测表需要自备固定的源代码与数据。随稿表格均只包含编号和数值。核验已有附件时不需再次读取原视频。

## 只换一次框对判定

这是看到 16 帧主比较后增加的核验。已备齐上游代码和依赖时，单独取随稿坐标即可检查三版给分。无需重新生成视频或载入检测器。程序依次按原次序重建每帧目标检测列表，用无关标签补足被筛掉的位置。脚本由物体在列表中的位置追溯类别，坐标相同的不同框仍各自保有类别。

```sh
python3 -IB evidence/gate.py VBench detectron2 evidence work/gate-check
cmp evidence/gate.csv work/gate-check/gate.csv
```

先确认未改动的整帧 check_generate 与留存原分完全相同。用标准库的上下文管理器临时替换它调用的 get_position_score。第一轮只拦截同类框。第二轮在此基础上再拦截方向符号不符的框。其他框对仍交给原函数。随后恢复原函数重算。模型、上游文件、主轴和重叠规则、枚举顺序以及最大值聚合不变。此项只验证计分，既不恢复非目标类名称和坐标，也不重新检验检测质量。

gate.csv 中 positions 为采样位置数。calls 为整帧循环中框对被比较的次数，含重复。eligible_class 和 eligible_direction 分别是两组条件放行的次数。被放行后还可能因主轴不符而给 0 分。调用次数用于交叉核对执行路径，不能当成独立观测数。
