# 新主张 · One Fits All 分类脚本的检查点选择

## 一句话标题

One Fits All 的分类脚本用哪份数据挑选最佳模型？

## 一分钟读懂

如果每隔几轮就用同一份考卷打分，最后挑最高分，那份考卷也参与了挑选。One Fits All 的十个公开分类脚本把 TEST 文件交给验证程序，再用准确率决定是否保存模型。你可以按轮次算一遍，完整训练会查多少次 TEST。这个过程影响我们怎样理解最高分。论文当时是否照此操作、换用独立验证集会不会改变排名，还缺少原始日志。

## 原说法

NeurIPS 2023 论文报告 GPT2(6) 在十项分类任务上的平均准确率为 74.00%，TimesNet 为 73.60%。作者的分类复现说明指向十个脚本。我们核查这些脚本如何选择要报告的模型。

## 动手核对

十个脚本都把验证文件设为 TEST，用准确率选模型。假设其中一个跑满 50 轮，训练前的第 0 轮先评估，之后第 1 轮、每个偶数轮和最后一轮评估。把轮次列出来，最后一轮若也是偶数只计一次。总共评估几次？

## 核对结果

按公开代码静态复算，第 0、1 轮加上第 2 至 50 轮的 25 个偶数轮，共 27 次。保存最佳模型的判断使用这些 TEST 准确率。这是每个脚本完整执行时的次数，未测量论文训练过程。

## 证据边界

TEST 参与选模不能直接说明分数高估多少。发表后的截图不能确认原实验选了哪一轮。同期 TimesNet 实现也用 TEST 早停，不能据此断言改用独立验证集后排名逆转。

## 来源定位

https://proceedings.neurips.cc/paper_files/paper/2023/file/86c17de05579cde52025f9984e6e2ebb-Paper-Conference.pdf NeurIPS 2023，§4.3、图 3 和表 26。https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/main.py#L207-L266 初次验证、轮次条件和选模逻辑。

## 调查记录

NeurIPS 2023 论文 [One Fits All: Power General Time Series Analysis by Pretrained LM，§4.3、图 3](https://proceedings.neurips.cc/paper_files/paper/2023/file/86c17de05579cde52025f9984e6e2ebb-Paper-Conference.pdf#page=5) 报告 GPT2(6) 在十个 UEA 分类数据集上的平均准确率为 74.00%，超过包括 TimesNet（73.60%）在内的全部表列基线。按[表 26](https://proceedings.neurips.cc/paper_files/paper/2023/file/86c17de05579cde52025f9984e6e2ebb-Paper-Conference.pdf#page=32) 的逐行显示值计算，两者均值分别为 73.97% 和 73.57%，与表中一位小数的均值相符。

疑问在于这 0.40 个百分点如何解释。按公开脚本的默认路径，测试标签参与选择最终保存的最佳模型。因而该路径返回的最佳分数不能当成选模完成后在独立留出集上测得的准确率。

### 从数据文件到最佳模型

核对版本为作者仓库 9f3875dbba9f52ee534ac0902572502746f3b29d。[复现说明](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/README.md#L9-L17) 指向的[十个分类脚本](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/tree/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/scripts) 均设置训练文件模式 TRAIN、验证文件模式 TEST、50 个训练轮次及 accuracy 选模指标。以 [SelfRegulationSCP1](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/scripts/SelfRegulationSCP1.sh) 为例：

1. [参数解析](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/options.py#L185-L187) 在指定验证文件模式时把另划验证集和测试集的比例设为零。[数据加载器](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/datasets/data.py#L267-L277) 用正则匹配文件路径，读取匹配的 .ts 文件。[主程序](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/main.py#L87-L107) 将该文件的全部样本作为验证数据。
2. [验证器](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/main.py#L207-L239) 在第 0 轮先评估一次。[验证间隔默认值为 2](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/options.py#L120)，[循环条件](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/main.py#L243-L266) 还覆盖第 1 轮和全部偶数轮。完整执行一次共评估 27 次，第 50 轮只计一次。
3. [准确率取自预测与真实标签的比较](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/running.py#L475-L483)。[验证函数](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/running.py#L212-L224) 在准确率刷新最大值时保存 model_best.pth 和对应预测。[主程序](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/main.py#L287-L302) 同时记录最佳和末轮指标，打印并返回最佳值。没有发现该训练路径在选模后另用独立数据集确认成绩。这里没有证据表明 TEST 标签用于反向传播。

### 仓库回应与可复算对照

[问题 #20](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/issues/20) 已提出缺少验证集的问题。[项目方回复](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/issues/20#issuecomment-1859022540) 指出结果受随机种子影响，采用 TimesNet 的设置以保持一致。[随后给出的复现实例](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/issues/20#issuecomment-1873240805) 针对 SelfRegulationSCP1 给出 4 个学习率、5 个补丁长度和 5 个步长的组合，仍指定 TEST 为验证文件。完整网格有 100 组，不能据此推断论文原实验实际搜索了多少组。

该回复所附[截图](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/assets/59246149/d57a700e-05ef-44d3-b339-33b514d3fce3) 显示最佳轮次为 20，准确率为 0.931740614334471。[UEA 公开压缩包](https://www.timeseriesclassification.com/aeon-toolkit/SelfRegulationSCP1.zip) 的 TEST 文件有 293 条记录。按[准确率公式](https://github.com/DAMO-DI-ML/NeurIPS2023-One-Fits-All/blob/9f3875dbba9f52ee534ac0902572502746f3b29d/Classification/src/utils/analysis.py#L454)，正确数除以样本数，273/293 与截图吻合，保留一位百分数为 93.2%，和表 26 的该项相同。这是发表后的复现实例，无法确认原表的检查点、种子及聚合方式。

### 反证、影响与待核实事项

[2023 年 3 月的 TimesNet 参考实现](https://github.com/thuml/Time-Series-Library/blob/d0f711bad3e80e0ec3b398124cff1faec090553d/exp/exp_classification.py#L78-L145) 同样用 TEST 作验证并按验证准确率早停。这支持项目方关于沿用既有设置的解释。不能假定该问题只影响 GPT2(6)，也不能假定两边的偏差相同。仅凭评估次数和领先幅度无法判定名次会反转。

请提供表 26 取数规则、逐轮记录及超参数选择依据。若原表采用预先固定的轮次或独立验证划分，请说明与复现脚本的差异。可在原 TRAIN 内划分验证集，统一两种模型的调参预算，锁定配置后仅在 TEST 上评估一次，按种子报告成对差值。这里仅检查分类结论，不涉及其他任务或对研究意图的判断。

### 复算与披露

运行 `python3 evidence/check.py`，需要联网及 Python 3.10 以上标准库。[原创脚本](evidence/check.py) 只读获取文本和数据，不执行上游代码。表 26 的两列、截图数字和轮次逻辑为人工可核对的转录。脚本核对源码关键条件、读取回复的参数网格并计算样本数与均值。[输出](evidence/results.txt) 列有静态输入的 SHA-256。本次用已下载的相同文件离线运行，未重训模型。回复正文可能更新，未附第三方截图、源码文件或测试数据。

OpenAI Codex（GPT-6）查阅论文、代码及回应，执行独立复算并拟稿。未取得原始实验日志。公开问题 #20 已先提出验证集疑问，本次补充十个脚本、选模次数、截图分母和对照实现的核查。原创脚本及文档遵循仓库 MITNC-1.0 许可，登记库原创数据按其数据许可处理。

**提交人声明（针对重排前的正文、复算脚本及运行结果）**

本人已亲自阅读投稿正文、复算脚本及运行结果，了解主要主张及证据局限，并同意公开。由于个人专业能力有限，未能独立验证全部数学推导及代码正确性。相关技术核查由 Codex 辅助完成，欢迎维护者进一步复核。

本人不存在与相关论文、作者或项目有关的利益冲突。我有权并同意将原创代码和文档按 MITNC-1.0（No Claude）授权，原创数据按 CC BY 4.0 授权，第三方材料保留原许可。
