# 新主张 · https://proceedings.iclr.cc/paper_files/paper/2026/file/194b8dac525581c346e30a2cebe9a369-Paper-Conference.pdf

## 一句话标题

BabyAI 按颜色开门关卡，模拟中只开东门也能连过 500 局

## 一分钟读懂

研究者想让电脑看过几次示范，就学会判断任务何时完成。有一关要求按指令从四扇门里选一扇。指令指定的颜色会随局变化。查了公开的 1000 局示范，指令提到的门每次都在地图东墙。另跑 500 局，程序只看正前方一格的物体类别和自己的朝向，去找东门，第一次开门就全部成功。这一关的成功率分不清程序是按颜色还是按方位选门，原论文的方法究竟用了哪种信息仍待检验。

## 原说法

GRACE 论文用 BabyAI 的专家示范学习任务完成的判据。奖励程序能看到全图，每局示范只有最后的状态算正例。表 2 报告用学到的奖励训练后，OpenDoorColor 这一关的成功率为 1.00（Sapora et al. 2026）。

## 动手核对

用全图做对照。实测第一局，地图东、南、西、北墙的门分别是紫、红、黄、灰色。先按原指令开紫门，再保持地图不动，分别改成开红门、黄门和灰门。每次从头开始。如果总开东门，四次里有几次能在第一次开门时完成任务？如果按颜色走呢？

## 核对结果

原局两种走法都开对了。四种指令下，总开东门只对 1 次，按颜色走对 4 次。在全图下对同一批 500 局各做四次对照，模拟器实测首次开对分别为 500/2000 和 2000/2000。其中 1500 次改目标的任务是本次另设的对照。

## 证据边界

局部视野的程序仍需要绝对朝向。单关可能只要求在原有地图分布里完成任务。论文也没有承诺这一关必须读颜色。若作者另改过出题方式，目标方位可能变化。需要核对原实验地图，再让原模型在同图换色指令下选门，才能判断它用了什么信息。

## 来源定位

https://proceedings.iclr.cc/paper_files/paper/2026/file/194b8dac525581c346e30a2cebe9a369-Paper-Conference.pdf ICLR 2026 正式版第 7 页第 5.1 节及第 8 页表 2 的 OpenDoorColor 行。https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/envs/babyai/open.py#L210-L229 3.4.0 版出题代码。https://minari.farama.org/datasets/minigrid/BabyAI-OpenDoorColor/optimal-fullobs-v0/ 公开示范 v0。

## 调查记录

### 论文里的数字指什么

核对日期为 2026 年 12 月 31 日。[GRACE 正式版](https://proceedings.iclr.cc/paper_files/paper/2026/file/194b8dac525581c346e30a2cebe9a369-Paper-Conference.pdf)（Sapora et al. 2026）第 7 页交代了专家机器人、全局状态和末帧标注。第 8 页表 2 与第 15 页表 3 的 1.00 是训练后策略的任务成功率。第 5.2 节区分单关奖励和需要结合语言目标的多关奖励。本文只查单关能区分什么。

[预印本 v2](https://arxiv.org/abs/2510.02180v2)（Sapora et al. 2026）同样列出这一行。正式版附录 A.3 的三项自定义任务里另有一道按钥匙颜色找门的 OpenMatchingDoor，本文的结论不适用于它。第 19 页图 7 还展示了识别颜色词的奖励代码，不能由这里的对照推断 GRACE 忽略颜色。

### 为什么颜色会变，方位却固定

[BabyAI 早期关卡说明](https://github.com/mila-iqia/babyai/blob/65fb0cb6f816532a65014bf034a758244e2d5ae7/docs/bonus_levels.md#L28-L42)介绍按颜色开门时，在同一组关卡下列出了图像和文字理解。其[原始实现](https://github.com/mila-iqia/babyai/blob/65fb0cb6f816532a65014bf034a758244e2d5ae7/babyai/levels/bonus_levels.py#L65-L123)已取第一扇门的颜色。这个设计早于 GRACE。下文的模拟使用 MiniGrid 移植版本。

[任务注册](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/__init__.py#L810-L814)把 BabyAI-OpenDoorColor-v0 设为按颜色选门。[出题函数](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/envs/babyai/open.py#L210-L229)抽出四种不同颜色，依次给编号 0 至 3 的门上色，再取第 0 扇门的颜色写进指令。

[房间坐标](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/core/roomgrid.py#L152-L171)把编号 0 的门放在横坐标最大的一面墙上，纵坐标随机。本文把地图右方称作东，与角色面朝哪边无关。[3.0.0 版](https://github.com/Farama-Foundation/Minigrid/blob/0dba116feef167e4318626c7742603b42030253f/minigrid/envs/babyai/open.py#L210-L229)也按同样方式出题。该版在论文参考文献记载的访问日期 2025 年 9 月 24 日前已发布，但原实验的确切提交未知。

[核验代码](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/envs/babyai/core/verifier.py#L254-L288)确实检查打开的是否为指定门。问题出在目标分布。只要按这套规则出题，照方位走和按色选门会选中同一扇门。

### 先看已发布的专家示范

[Minari 数据说明](https://minari.farama.org/datasets/minigrid/BabyAI-OpenDoorColor/optimal-fullobs-v0/)列出的作者为 Omar G. Younis。下载[固定版本的文件](https://huggingface.co/datasets/farama-minari/minigrid/tree/b12b151019feb9ad53fcd0342082b7329eb0dc92/BabyAI-OpenDoorColor/optimal-fullobs-v0/data)，直接读取每局的指令、起始地图和每步后的状态。没有用模拟器重新生成这些记录。这批公开数据与作者训练和测试 GRACE 所用的轨迹并无已知对应关系。

按[对象、颜色和状态编码](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/core/constants.py#L20-L46)查出指令对应的门。红、绿、蓝、紫、黄、灰分别出现 155、176、147、181、175、166 局，合计 1000 局，目标横坐标全部为 14，即东墙。

另试一个只看东墙的判据。略过各局初始帧，在每个动作后的地图中，只查横坐标 14 处是否有已开的门。1000 个成功终态全部为真，7055 个中间状态全部为假，逐步核对环境终止信号和正奖励均吻合。示范里可能连任意门打开都足以识别末帧，故还需让错误的门也有机会被打开。

### 保持房间相同，改变要开的门

在两个版本上分别取种子 0 至 499。它们与上述数据记录的 1000 个种子没有重合。用[全局观测](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/wrappers.py#L483-L492)提供的对象类别和角色朝向，找到横坐标最大的门，走到内侧相邻格，转向并开门。另一策略按指令中的颜色选门，其余走法相同。

手写策略的朝向取自地图中角色所在格的第三通道，程序逐步检查它与环境单列的 direction 相同。只开东门的策略只接收对象类别矩阵和这个朝向值，拿不到颜色或文字。所测 MiniGrid 的门编号为 4，论文第 19 页下方示例第 22 行把门写作 3。该示例未标为本关实际配置。论文说明了奖励函数读取的状态，无法据此确认训练策略的输入或编码与这里相同。

种子 0 时角色朝西。东、南、西、北四门的坐标依次为 (14,8)、(9,14)、(7,8)、(9,7)，颜色见互动步骤。原任务要求开紫门。改为开红门时，同步让环境以红门为目标。此时开东门得不到成功信号，开南门才得到。

每局先跑原任务，再各自重置为同一初始状态，用 OpenInstr 和 ObjDesc 将文字与核验目标一起改到南、西、北门。逐一校验地图三个通道和角色朝向完全相同。[环境计分逻辑](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/envs/babyai/core/roomgrid_level.py#L90-L111)保持原样。两条手写策略都只开一次门，按当步终止且奖励为正计成功。开错后环境可能允许继续，故此处只比较第一次开门。

| 每个版本的任务 | 只开东门 | 按色开门 |
| --- | ---: | ---: |
| 原目标在东墙 | 500/500 | 500/500 |
| 改为南墙 | 0/500 | 500/500 |
| 改为西墙 | 0/500 | 500/500 |
| 改为北墙 | 0/500 | 500/500 |

原任务有六种目标色、六种东门纵坐标和四种起始朝向。两策略在每局的动作序列都相同，合计各 4043 步。另用随环境提供的 BabyAIBot 跑原任务，500 局均成功，4033 个动作后的状态中，东门打开恰好对应 500 个成功终态。两版结果一致，使用同一批种子，分母不叠加。

### 只看面前一格，还能找到东门吗

另在 MiniGrid 3.4.0 的[默认局部观测](https://github.com/Farama-Foundation/Minigrid/blob/f447bd1fdce864ba569a08d458ace084a10776da/minigrid/minigrid_env.py#L605-L665)下重跑同样的 500 个种子。策略只读取 7×7 视野里正前方一格的对象类别 image[3,5,0] 和环境提供的绝对朝向 direction。它先面朝东直走，沿东墙向南逐格检查，若到南端还没有找到门，便改为向北检查。

这种走法在原任务首次开门成功 500/500，共 7469 步，每局最少 2 步，最多 36 步。每局结束后才读取全图，确认房间内部没有障碍，四面墙各有一扇门。结果和全图实验用的是同一批房间。若移除指示绝对方向的字段，局部策略就缺少所需输入。

### 复查与推翻条件

这只说明公开关卡允许按方位选门。若原实验重新随机指定目标，或实际输入把绝对方位隐藏起来，本次策略就未必适用。可先查原始轨迹是否出现目标在其他墙的局，再借用配对任务检查原奖励程序和策略。未运行 GRACE 或基线，未测论文本身的负样本，不能据此改写奖励拟合分数、成功率或排名。

查过投稿登记库及截至 #534 的 PR 列表，用论文标识、GRACE、BabyAI、Minigrid 和 OpenDoorColor 匹配。另查 [MiniGrid](https://github.com/Farama-Foundation/Minigrid/issues?q=is%3Aissue%20OpenDoorColor) 和 [BabyAI](https://github.com/mila-iqia/babyai/issues?q=is%3Aissue%20OpenDoorColor) 的公开议题及 PR 标题与正文，并以关卡名配合 east、right、fixed、shortcut 检索。未找到专门说明这项方位限制的既有报告或勘误。检索不能排除另有记录。

### 附件与复算

在附件所在目录运行，以下为 Python 3.12.16 下的命令。第二次模拟换用单独环境，按历史版依赖安装 pygame。各项模拟汇总都保留版本号。公开数据下载约 40 MiB，程序先核对 SHA-256。

```sh
python -m venv v340
v340/bin/python -m pip install numpy==2.3.5 gymnasium==1.2.3 minigrid==3.4.0 pygame-ce==2.5.9 h5py==3.16.0
v340/bin/python audit.py > replay340.csv
diff -u v340.csv replay340.csv
v340/bin/python local.py > replay_local.csv
diff -u local.csv replay_local.csv
python -m venv v300
v300/bin/python -m pip install numpy==2.3.5 gymnasium==1.2.3 minigrid==3.0.0 pygame==2.6.1
PYGAME_HIDE_SUPPORT_PROMPT=1 v300/bin/python audit.py > replay300.csv
diff -u v300.csv replay300.csv
curl -fLsS https://huggingface.co/datasets/farama-minari/minigrid/resolve/b12b151019feb9ad53fcd0342082b7329eb0dc92/BabyAI-OpenDoorColor/optimal-fullobs-v0/data/main_data.hdf5 -o main_data.hdf5
v340/bin/python check_minari.py main_data.hdf5 > replay_minari.csv
diff -u minari.csv replay_minari.csv
```

[模拟程序](evidence/audit.py)、[局部视野程序](evidence/local.py)及[直接读文件的程序](evidence/check_minari.py)为本次编写，拟随正文按 MITNC-1.0 公开。[3.0.0 结果](evidence/v300.csv)、[3.4.0 结果](evidence/v340.csv)、[局部视野结果](evidence/local.csv)与[公开轨迹复算表](evidence/minari.csv)为本次生成的汇总计数，拟按 CC BY 4.0 公开。原论文、上游源码和专家轨迹只给链接，其权利归原权利人。

OpenAI Codex（GPT-6）参与资料检索、程序编写、运行和撰稿。公开示范与本次模拟沿用同一关卡设计，两个版本也有共同代码，不能视为多次独立复现。投稿人的利益关系和公开授权另见 PR 清单。
