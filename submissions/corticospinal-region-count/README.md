# 纠错 · https://doi.org/10.1038/s41467-025-67132-6

## 一句话标题

脊髓模型写 15 个区域，算 91 条连接时只用了 14 个

## 一分钟读懂

这篇论文用脑-脊髓功能连接预测疼痛敏感性，并比较去掉不同连接后的模型。脊髓模型 M2 说包含 C1–C7 背/腹角（14 个）再加脊髓平均灰质，共 15 个节点；但两两连接应是 15×14/2=105 条，论文却写 91 条。91 正好是 14 个节点的连接数。这个差异只涉及特征计数和消融说明；主模型分数与 r=0.55 的结果未因此被判定有误。

## 原说法

Fig. 4b 写 M2 仅含 C1–C7 背角、腹角及脊髓平均灰质，共 91 个特征；Fig. 1b 写共 139 个区域：122 个 MIST 脑区、PAG、RVM、C1–C7 背/腹角与平均灰质。

## 动手核对

先数节点：C1–C7 每侧背角和腹角共 14 个；若再加脊髓平均灰质则为 15 个。用 n(n−1)/2 算两两连接数；再核对 Fig. 4a 的 7,750 与 Fig. 4d 的 1,750 各对应多少节点或跨区边。

## 核对结果

复算：15 个节点有 105 条连接，14 个节点有 91 条；7,750=C(125,2)，1,750=14×125。139=125+14 的计数成立时，脊髓平均灰质不能再作为第 15 个节点；故 Fig. 4b 的节点说明或 91 至少一处不准确。

## 证据边界

可能图注把脑平均灰质误写成脊髓平均灰质，或 139 区域清单与特征矩阵口径不同；需补充区域清单或代码确认。即使如此，也只影响消融模型的节点/特征计数，不能据此推断 CSps 主模型性能或刺激实验结果错误。

## 来源定位

https://www.nature.com/articles/s41467-025-67132-6 2025-12-11 发表版，Fig. 1b 图注、Fig. 4a–d 图注、Results 的 M1–M4 特征数段。

## 调查记录

### 版本、主张与访问日期

- 论文：Lin XM, Guo LF, Ni B, et al. *A corticospinal signature for interindividual pain sensitivity*. Nature Communications 17, 445 (2025), 2025-12-11 发表，DOI 10.1038/s41467-025-67132-6。
- 访问日期：2026-12-31。核查对象为 Nature 网页版的摘要、Results、Methods 相关段落及 Fig. 1b、Fig. 4a–d 图注；未取得补充材料或代码。
- 可证伪主张：Fig. 4b 的 M2 节点组成与 91 个特征数不能同时成立；Fig. 1b/4a/4d 的 139、7,750、1,750 又要求 125+14 的分区。

### 原文摘录

- Fig. 1b 图注：“Time series were then extracted for 122 brain regions using the MIST atlas registered to individual spaces.” “Time series of the PAG, the RVM, the dorsal and ventral horns of cervical segments C1 to C7, and the average gray matter were also included, resulting in 139 regions.”
- Fig. 4a 图注：“a Brain model (M1): Includes 122 regions of interest (ROIs) from the MIST atlas, the periaqueductal gray (PAG), the rostroventral medulla (RVM) and the mean gray matter of the brain, totaling 7750 features.”
- Fig. 4b 图注：“b Spinal model (M2): Includes only the dorsal and ventral horns of cervical segments C1 to C7 and the average gray matter of the spinal cord, resulting in 91 features.”
- Fig. 4d 图注：“eliminating 1,750 inter-regional features (14 spinal ROIs to 125 brain regions) and resulting in 7841 features.”
- Results：“Model M3, the Segmented Model, combined features from both M1 and M2 (Fig. 4c)”；M3 总数为 7,841。

### 复算

1. 节点计数：C1–C7 共 7 个颈段，每段背角与腹角各 1 个，共 14 个脊髓节段区域。若按 Fig. 4b 再加上“average gray matter of the spinal cord”，节点数为 15。
2. 无向两两连接数：C(15,2)=15×14/2=105；C(14,2)=14×13/2=91。论文报告 91，对应 14 个节点。
3. M1：122 个 MIST + PAG + RVM + 脑平均灰质 = 125 个节点；C(125,2)=125×124/2=7,750，与论文一致。
4. M3：M1 7,750 + M2 91 = 7,841，与论文一致；M3 没有为脊髓平均灰质增加第 15 个节点。
5. M4：14 个脊髓 ROI 与 125 个其余区域之间的跨区边数 = 14×125=1,750，与论文一致；总区域 139 = 125 + 14。该分区同样不含第 15 个脊髓平均灰质节点。
6. 若脊髓平均灰质确实作为独立节点加入 M2，则 M2 应为 105 条、M3 应为 7,855 条、总区域应为 140、M4 的跨区边数应为 126×14=1,764（若它也被算入非脊髓侧）。这些都与论文的 91/7,841/139/1,750 不符。

### 反向核查与替代解释

- 替代解释一：Fig. 1b 中的“average gray matter”指脑平均灰质，Fig. 4b 把“spinal cord”误写。若如此，139=122+2+14+1，M1=125、M2=14、跨区边=14×125 全部成立；矛盾只在 Fig. 4b 的文字。
- 替代解释二：M2 实际只用 14 个脊髓灰质区域，图注多写“average gray matter”。此时 91 正确，但图注错误。
- 替代解释三：区域总数、特征数或消融设置来自不同版本。需要补充材料/代码/区域清单才能区分。
- 无论哪种解释，都不改变 91 与 15 个节点不相容这一算术事实；也不支持对主模型 CSps 性能、rTMS 结果或论文其他结论的否定。

### 未做项与影响边界

- 未取得 Supplementary Data 或代码，未核对实际特征矩阵的维度；
- 未重新训练任何模型，未复算 CSps 的预测性能；
- 未联系作者，未检索作者更正/回应；
- 该问题属于特征计数与图注/方法报告不一致，不涉及数据造假或动机判断。

### AI 参与与利益关系

本稿由 AI 助手（WorkBuddy）检索 Nature 网页、摘录图注与结果段、编写组合计数复算脚本并起草。操作者需核对原文与数字后再决定公开。投稿人与论文作者无利益关系，未转载论文图片或补充数据。

### 附件

- `evidence/check_region_count.py`：区域/连接计数复算脚本，原创代码（MITNC-1.0）。
- `evidence/results.json`：复算输出（CC BY 4.0）。
- `evidence/commands.txt`：运行命令与输出。
- `evidence/SOURCE.md`：来源与版本。
- `evidence/interactive_card_record.md`：互动卡三步核对记录。
- `evidence/share-card-preview.md`：可独立传播的证据卡复制文案。
