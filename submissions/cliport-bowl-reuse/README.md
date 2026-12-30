# CLIPort 的放块入碗任务中，两块叠在同一只碗上也能得满分

在有两块目标方块和两只目标碗的场景中，本次用脚本控制仿真机械臂把两块都放到碗 A 的同一位置。上层方块只接触下层方块，整个碰撞包围盒都高于碗 A，碗 B 未接触任一目标方块。**在下述 8 个布局中，公开评分器都给出累计奖励 1.0 并结束回合。** 因此，仅凭这个任务的满分，无法断定两个目标方块都已入碗。

## 论文对成功的定义

核查对象为 [CLIPort: What and Where Pathways for Robotic Manipulation](https://proceedings.mlr.press/v164/shridhar22a.html)（CoRL 2021，PMLR 164，2022）。[会议补充材料](https://proceedings.mlr.press/v164/shridhar22a/shridhar22a-supp.zip) 内的 `46_cliport_what_and_where_appendix.pdf` 第 3 页（印刷页码 16）和 [arXiv:2109.12098v1](https://arxiv.org/abs/2109.12098v1)（2021-09-24）[第 16 页](https://arxiv.org/pdf/2109.12098v1#page=16) 的 A.4 *Put Blocks in Bowl* 描述一致。

A.4 写明 “Each bowl fits just one block”，且场景会提供足够的碗。成功条件是指定颜色的方块都在目标颜色的碗内，得分为正确入碗的目标方块占比。同节也说明任务主要考查颜色理解，对放置精度要求不高。值得核对的是，当上层方块完全高于碗时，是否仍应算作入碗。

## 控制第二次放置的位置

用公开的 `PutBlockInBowlSeenColors` 生成测试场景。下表三次都从种子 1 重新开始，先把第一块放到 A，累计得 0.5 分。仅改变第二块的放置点。两次动作后读取环境返回值，原始记录见 [measurements.csv](evidence/measurements.csv) 的 `step2` 行。

| 第二块放到哪里 | 第二步奖励 | 累计奖励 | 环境结束回合 | 若每只碗至多计一次 |
| --- | ---: | ---: | :---: | ---: |
| 另一只目标碗 B（split） | 0.5 | 1.0 | 是 | 1.0 |
| 远离两碗的桌面（table） | 0.0 | 0.5 | 否 | 0.5 |
| 碗 A 上的第一块上方（stack） | 0.5 | 1.0 | 是 | 0.5 |

桌面组还可再操作一次，表中只比较第二步。末列是诊断性重算，保留原有水平距离阈值，在两种一一配对中取命中数较多的那种，再除以 2。它用来隔离同一目标被重复计分的影响，不代表对论文成绩的修正。

**怎么确认上层方块没有入碗？** 种子 1 的 `stack,step2` 记录显示，两块到 A 目标点的水平距离分别为 23.95 和 22.74 毫米，到 B 均超过 409 毫米。PyBullet 返回的上层方块碰撞包围盒最低点为 49.06 毫米，碗 A 碰撞包围盒最高点为 38.96 毫米，垂直间隙为 10.10 毫米。下层接触 A，上层只接触下层。继续仿真两秒且不再发动作或计分，间隙仍有 10.20 毫米。

先在种子 1 探索动作，再按[场景生成顺序](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/tasks/put_block_in_bowl.py#L21-L28)从整数 0 至 30 中取出全部两碗两块的种子，得到 1、10、11、17、21、28、29、30。8 个布局均执行同一叠放策略，第二步时垂直间隙为 9.27 至 10.10 毫米，全部满足上述接触关系和满分条件。再过两秒，8 组均保持叠放。分装和桌面两组只在种子 1 做过。用同一环境重跑种子 1 的三组，CSV 记录逐行相同。

## 为什么两块可以共用同一目标

核对 [CLIPort 公开代码](https://github.com/cliport/cliport/tree/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad) 的以下位置。

1. [任务定义](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/tasks/put_block_in_bowl.py#L11-L57) 的第 50 行注释要求每块放入不同的碗。目标允许每块匹配任意目标碗，设定 `replace=False`，计分方式为 `pose`。生成示范的 [oracle](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/tasks/task.py#L71-L87) 会在副本中消去已占用的目标列。
2. [奖励函数](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/tasks/task.py#L176-L190) 逐块查找匹配，忽略 `replace`。一块命中后只跳出当前块的内层循环，下一块仍可命中同一列。[匹配函数](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/tasks/task.py#L254-L270) 只取平移的 x、y 分量。本任务方块的旋转对称参数为 0，因此水平距离小于 5 厘米即可命中，没有高度或接触检查。
3. [环境](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/environments/environment.py#L198-L233) 执行抓放并等到[物体线速度低于阈值](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/environments/environment.py#L125-L130)再评分。[奖励及结束逻辑](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/tasks/task.py#L216-L247) 返回增量并移除完成的目标。[评测循环](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/eval.py#L131-L142) 累加奖励，遇到 `done` 就停止。两块各命中 A 一次便足以结束回合。

对照 [2021-09-21 的提交](https://github.com/cliport/cliport/tree/76e523583efc67c9305187cf66884cf3f5ed8bfe) 和 [v1.0.0 对应提交](https://github.com/cliport/cliport/tree/47bf8298f6b664365ab042eb7ac0bcaf5df60254)，上述任务文件、`task.py` 和 `environment.py` 均与本次所用版本相同。仅凭公开历史无法确定论文实验当时运行的完整环境。

## 复核方法和附件

在本投稿目录下运行 `python evidence/check.py`，只需 Python 标准库。它从记录的四个水平距离复算两种分数，核对累计奖励与垂直间隙，列出在两个时点均保持叠放且第二步拿到满分的种子。核对 CSV 不能代替重跑仿真。

| 附件 | 来源、用途与可公开范围 |
| --- | --- |
| [measurements.csv](evidence/measurements.csv) | 本次仿真实测的 10 组、30 行数值与标志。距离和高度单位为米，`gap` 为第二块最低点减 A 最高点。`plus2s` 只记录物理状态，奖励和结束标志留空。原创测量数据可按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 公开。 |
| [check.py](evidence/check.py) | 本次编写的离线复算脚本，可按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 公开。 |
| [reproduce.py](evidence/reproduce.py) | 本次编写的场景生成、机械臂控制和测量脚本，按同一 MITNC-1.0 许可公开。需另取上游仓库，不附上游代码、资产、论文或模型。 |

仿真采用 Windows x86-64、Python 3.10.11、NumPy 2.2.6 和 conda-forge 的 PyBullet 3.25（构建 `py310h9d10cbf_5`，API 202010061）。[原依赖表](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/requirements.txt#L4-L13) 指定 PyBullet 3.0.4 和 Gym 0.17.3。这里用 Gymnasium 提供环境基类和空间定义，并跳过训练、绘图等未调用的导入。脚本先校验 8 个上游模块的合并摘要，直接调用原始场景重置、机械臂抓放、物理模拟与评分路径。以下命令可用于准备相应环境并复跑，物理结果可能随构建或平台变化。

```sh
conda create -n cliport-check -c conda-forge python=3.10 numpy=2.2.6 pybullet=3.25 pip
conda activate cliport-check
python -m pip install gymnasium==1.0.0 opencv-python-headless==4.11.0.86 transforms3d==0.4.2 six==1.17.0
git clone https://github.com/cliport/cliport.git cliport-src
git -C cliport-src switch --detach 2be5c47b5bb9bb7040ad90693288b87b1e18e7ad
python evidence/reproduce.py cliport-src replay.csv --all
python evidence/check.py replay.csv
```

输出文件名须未被占用。省略 `--all` 只运行种子 1 的三组。脚本设置 Python 和 NumPy 的随机种子，以 `test` 模式和[评测采用的 480 Hz](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/cliport/eval.py#L20-L27) 运行。按场景真值在方块中心上方抓取，放置点取碗局部坐标偏移（−20，+10）毫米，桌面组第二块放在世界坐标（0.48，0）米。全部动作通过 `Environment.step` 执行，未直接改写物体位姿。额外的 960 个物理步仅用于检查稳定性。

## 哪些结论仍需核实

- 如果“在碗内”只指落在俯视投影的容差范围内，且允许同一目标重复计分，现有实现可以符合这一宽松定义。A.4 没有规定具体的匹配算法。希望澄清这种解释与单碗容量描述及代码中分碗目标的关系。
- 若原始评测还有未包含在公开路径中的高度或占用检查，应据此收窄本观察的适用范围。用原版物理引擎复跑若无法保持叠放，也会限制该动作序列的可迁移性。若同版本复查发现两块实际分别命中不同目标，或叠放状态无法从该环境取得满分，则需重新核对本例。
- 本次只检验脚本构造的可达状态。未使用论文测试轨迹，未重跑学习策略或实机。8 个布局不能估计该现象在模型输出中的频率，也无法据此推算表中分数或排名的变化。

## 查重、来源与披露

按题名、CLIPort 和 arXiv 编号查阅[登记库](https://stlin256.github.io/paper-broadside/registry.json)与[已有 PR](https://github.com/stlin256/paper-broadside/pulls?q=is%3Apr+CLIPort)。[第 19 号 PR](https://github.com/stlin256/paper-broadside/pull/19) 涉及 LEO 的问答评测，明确排除了 CLIPort 操作，未找到同一主张。查阅[上游局限说明](https://github.com/cliport/cliport/blob/2be5c47b5bb9bb7040ad90693288b87b1e18e7ad/README.md#disclaimers--limitations)、论文附录及公开问题讨论，未发现针对本例的更正。[上游问题 23](https://github.com/cliport/cliport/issues/23) 讨论未见颜色条件下的复现差异，不能据此归因于本例。

OpenAI Codex（GPT-6 系列）参与选题、查阅文献和代码、设计与运行实验、复算及写作。代码分析、模拟结果和离线复算依赖同一上游实现，重复运行也共享环境，不能视作独立复现。投稿人无与本投稿相关的利益关系。原创文档采用上述 MITNC-1.0 许可，第三方材料保留原许可。
