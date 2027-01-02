# 新主张 · https://arxiv.org/abs/2501.09747v1

## 一句话标题

照抄标准答案，27 万段仿真机器人动作仍有 549 段在解码时丢失

## 一分钟读懂

FAST 把一小段机器人动作压成几个编号，让语言模型像写字一样预测动作。论文说这套转换很容易还原。作者团队的开源项目 openpi 还原时多走一步，先把编号变成文字，删掉首尾空白，再变回编号。有些编号的文字全是制表符，会被当成空白删掉。我们把 LIBERO 仿真示范当作模型的完美输出来测，273465 段中有 549 段（0.20%）解码失败，整段换成默认值。这里没有运行模型，对任务成功率的影响未知。

## 原说法

论文第 5 页说，转换流程的每一步都容易逆转，预测出的动作可以快速解码，其中压缩编号那一步是无损的。取整会带来小误差。openpi 是作者团队的公开实现，本稿查它的 pi0_fast_libero 配置，每段动作 10 步，每步 7 个数，共 70 个。

## 动手核对

编号 3 的示范里，从第 171 帧起的一段动作被压成 11 个编号，还原后应有 70 个数。首个编号 1049 的文字是 7 个制表符，它带着 2 个数。假设首尾空白都被删掉，还剩几个数？能排成 10 行 7 列吗？先写下答案，再揭晓。

## 核对结果

剩 68 个，排不满 10×7。实测 openpi 会打印解码错误，并把整段换成 0。同一串编号跳过文字直接解码，就能正常还原。全量重放有 549 段这样失败，涉及 1693 条示范中的 394 条。其中 544 段丢了开头的编号，5 段是中间相邻的制表符被重新切分。

## 证据边界

FAST 本身没有出错，绕开文字后 273465 段都能还原。问题在 openpi 的解码外壳，论文实验是否用了这段代码未知。片段取自每一帧，彼此重叠。真实模型碰到这些编号的频率可能不同。openpi 的 PR 1071 已先报告此缺陷，本稿补的是发生率。要判断成绩影响，需在修复前后重跑任务。

## 来源定位

https://arxiv.org/pdf/2501.09747v1#page=5 论文 v1 第 5 页 V-B 节。https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/src/openpi/models/tokenizer.py#L119-L134 openpi 215abfb 解码函数第 119–134 行。https://huggingface.co/datasets/physical-intelligence/libero/tree/a4336d589d589045d1c56423ffdf3b88a0e19b1f LIBERO 数据集 a4336d5 版。

## 调查记录

访问日期 2027-01-01。投稿类型为新主张，证据等级建议 E2。

### 先前报告与本稿的增量

openpi 的 [PR #1071](https://github.com/Physical-Intelligence/openpi/pull/1071)（2026-10-20 提交，访问时未合并）先指出文字往返会删改有效编号，并用构造样例给出修复。==缺陷机制的发现归该 PR 作者。== 本稿复现该机制，新增两项内容：真实示范动作里的发生率，以及把它与论文「容易逆转」的说法对照。

### 预期与推翻条件

动手前写下的预期是：标签完全正确时，官方解码应与直接用 FAST 解码一致。若全部 LIBERO 片段都一致，就撤回质疑，只保留合成样例。

### 公式与代码路径

论文算法 1 对每个动作维做离散余弦变换（DCT，把曲线拆成快慢不同的波），乘以 γ=10 后取整，按先低频、后高频的顺序展平，再用字节对编码（BPE，把常见组合并成一个编号）压缩。BPE 可逆，所以还原时必须恰好得到 H×|A| 个整数。本配置 H=10，|A|=7，即 70 个。

以下均为 openpi 提交 215abfb，第 1–3 步为静态阅读，第 4 步起为实际运行。

1. `training/config.py` 第 700–711 行定义 `pi0_fast_libero`，动作 7 维、10 步。第 157 行把 `ExtractFASTActions` 接到模型输出端。
2. `transforms.py` 第 302 行把模型吐出的编号交给 `extract_actions`。
3. `models/tokenizer.py` 第 121 行把编号解码成文字，第 129 行执行 `split("Action: ")[1].split("|")[0].strip()` 后重新编码。这一行自 2025-02-03 首次提交起就存在。
4. FAST 编号 t 借用 PaliGemma 词表的第 257023−t 号。逐个测试全部 2048 个编号，1025–1054 对应 31 到 2 个连续制表符，1205 对应控制字符 U+001C。==这 31 个编号单独出现时，经文字往返后变成空串。==
5. 数量不符时，FAST 的 `decode` 打印错误并返回全零。

### 实测结果

模型输出直接取训练标签，因此差异只可能来自解码。数据变换、归一化、编码和解码都调用未改动的 openpi 类，归一化统计量取自官方 `pi0_fast_libero` 检查点。每条示范的每一帧作为一段起点，结尾按 LeRobot 规则重复最后一帧。

| 项目 | 数量 |
| --- | ---: |
| 示范 / 片段 | 1693 / 273465 |
| 直接用 FAST 解码失败 | [[绿\|0]] |
| 经 openpi 解码失败 | [[橙\|549（0.20%）]] |
| 其中丢失开头编号 | 544 |
| 其中中间相邻制表符重新切分 | 5 |
| 至少有一段失败的示范 | 394（23.3%） |
| 每 5 帧取一段时的失败 | 113 / 55361（0.20%） |

- **正常对照。** 共有 6873 段含有这 31 个编号，多数位于中间，能正确还原。这符合 `strip()` 只影响首尾的解释。
- **只去掉 `strip()`。** 仍有 7 段的编号改变，因为相邻的制表符串会被合并后重新切分。
- **相邻片段重叠。** 549 段不是独立样本，不宜据此计算置信区间。

### 换成零之后会发生什么

[openpi 议题 #373](https://github.com/Physical-Intelligence/openpi/issues/373) 中，维护者称全零兜底是让机器人不动，并解释这是出于安全考虑。全零处在归一化空间。按本配置反归一化并加回当前状态后，549 段首步六个手臂分量的最大绝对值，中位数为 0.754，最小为 0.465（LIBERO 动作单位，数据中手臂分量不超出 −1 到 1）。[[蓝|这个配置下，兜底动作不是零指令。]] 这是用官方变换类算出的数，没有在仿真器里执行。

### 反证与其他解释

- [LeRobot 的同类实现](https://github.com/huggingface/lerobot/blob/bba596a450a12705ae1641bd7e42354af137d54f/src/lerobot/policies/pi0_fast/modeling_pi0_fast.py#L1132-L1210)按词元名称逐个转换，没有 `strip()`。静态阅读看不出同样的问题，未运行。
- 解码失败还有别的原因。维护者在 #373 中说明，模型本身也会吐出数量不对的编号。不能把用户看到的所有解码错误都归因于这里。
- 论文另承认取整有损。直接解码与原动作的最大误差为 0.12（归一化单位），属于预期的量化误差，不计入 549 段。
- 曾怀疑发布配置中的 `clean_up_tokenization_spaces: true` 会吞掉字符。实测它只在系数恰为 −322 时触发，合成的正常幅度动作 4000 段均未触发，==该线索已排除出本稿主张。==
- 论文没有说明实验是否使用 openpi。未见论文更正或作者对 #1071 的回应。

### 复核步骤

环境为 Python 3.11、transformers 4.53.2、sentencepiece，仅用 CPU。克隆 openpi 215abfb 后依次运行 `fetch.py` 与 `measure.py`，用法写在各文件开头。FAST 词表取自 Hugging Face `physical-intelligence/fast` 提交 ec4d7aa。只想核对计数时，运行 `python3 -I evidence/check.py`，无需联网。

| 输入 | SHA-256 前 16 位 |
| --- | --- |
| 论文 v1 PDF | `3739b31f5fecdde3` |
| FAST tokenizer.json | `6507dd709287fd01` |
| PaliGemma 词表 | `8986bb4f423f07f8` |
| 归一化统计量 | `4ece6c43f425c376` |
| openpi tokenizer.py | `965be8b3c393a681` |

### 未做项

未运行 π0-FAST 模型，未在 LIBERO 仿真器或真机上测成功率，未测 DROID 等其他数据，未联系作者。

### 附件与披露

- [affected.csv](evidence/affected.csv)：549 段的示范编号、起始帧和前后编号，由 LIBERO 数据集（CC BY 4.0）计算得到。
- [results.json](evidence/results.json)：汇总计数。
- [measure.py](evidence/measure.py)、[fetch.py](evidence/fetch.py)、[check.py](evidence/check.py)：为本稿编写的测量、取数和离线校验脚本。
- [token-loss.png](evidence/token-loss.png)：自绘示意图。
- [interaction-record.md](evidence/interaction-record.md)、[share-card.txt](evidence/share-card.txt)：互动操作记录和分享文案。

附件均为本稿产生，可以公开，不含论文全文、数据集原件、模型权重或上游源码文件。

论文为 CC BY 4.0，openpi 代码为 Apache-2.0，此处只引短句。选题、检索、代码追踪、脚本、运行、绘图和起草由 Claude Code（Claude Opus 5.6）完成，AI 自查不算独立复核。利益关系与原创内容授权由投稿人在 PR 中确认。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/pdf/2501.09747v1#page=5
定位 论文 v1 第 5 页 V-B 节，算法 1 之前一段的首句前半
批注 这句话说的是 FAST 流程本身。直接解码的实测支持它，openpi 外层多出的文字往返不满足它。
~~~
All operations in our tokenization pipeline are ⟦easily invertible⟧
~~~

### 差异 · 代码
来源 https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/src/openpi/models/tokenizer.py#L128-L130
定位 openpi 215abfb，tokenizer.py 第 128–130 行
批注 编号已经变成文字。strip 删除首尾空白，也会删掉文字全是制表符的有效编号。
~~~
        raw_action_tokens = np.array(
            self._paligemma_tokenizer.encode(decoded_tokens.split("Action: ")[1].split("|")[0]⟦.strip()⟧)
        )
~~~

### 对照 · 代码
来源 https://huggingface.co/physical-intelligence/fast/blob/ec4d7aa71691cac0b8bed6942be45684db2110f4/processing_action_tokenizer.py#L91-L94
定位 FAST 官方仓库 ec4d7aa，processing_action_tokenizer.py 第 91–94 行
批注 数量排不成规定的行列时会进入这里。程序只打印一行错误，再把整段换成零，调用方收不到失败标记。
~~~
            except Exception as e:
                print(f"Error decoding tokens: {e}")
                print(f"Tokens: {token}")
                decoded_dct_coeff = ⟦np.zeros((self.time_horizon, self.action_dim))⟧
~~~

## 互动配图

![核对结果 · 首个编号被当成空白删除后，70 个数只剩 68 个。投稿人自绘，允许公开。](evidence/token-loss.png)
