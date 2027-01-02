# 新主张 · EvalPlus（NeurIPS 2023 / arXiv:2305.01210）

## 一句话标题

EvalPlus 先测浮点数，可能让有误差的整数也通过

## 一分钟读懂

EvalPlus 用测试用例判断生成的程序是否正确。固定版本遇到浮点期望值会放宽误差，进入下一例时没恢复。假设整数应为十亿，程序多算了 50。先测这道整数题会失败，先测一个答对的浮点数再测它却能通过。这个例子用替身复算近似比较，未重算榜单。

## 原说法

EvalPlus 论文 NeurIPS 2023 版附录 A 第 15 页「Test oracles」称，生成程序须对所有测试输入返回匹配期望值的结果，默认精确匹配；仅浮点比较按标注值或未标注时的 `10^-6` 绝对误差处理。

## 动手核对

初始绝对容差为 0。浮点例期望和输出均为 0.5，整数例期望为十亿，输出分别多 50、100、101。每组都交换两例顺序。按相对容差 10⁻⁷ 乘十亿，再加 10⁻⁶，判断哪些偏差能通过。

## 核对结果

执行固定函数并用替身计算近似比较。浮点例在前时，整数误差 50、100 通过，101 失败，阈值为 100.000001。整数例在前时三者都失败。快速检查遇错即停，未执行项不计入结果。

## 证据边界

本例只针对初始容差为零、同一次调用中混合浮点和整数期望值的路径。纯整数列表不会触发这次容差变化。未运行完整评测器或核查历史榜单样本。

## 来源定位

[NeurIPS 2023 论文 PDF](https://proceedings.neurips.cc/paper_files/paper/2023/file/43e9d647ccd3e4b7b5baab53f0368686-Paper-Conference.pdf#page=15)（arXiv:2305.01210）附录 A「Test oracles」第 15 页；[固定代码提交](https://github.com/evalplus/evalplus/tree/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e) `evalplus/eval/__init__.py` 第 122、150、195–205、274–281 行及 `evalplus/evaluate.py` 第 97–118 行。原件 SHA-256 见附件。

## 调查记录

### 固定材料与调用链

NeurIPS 2023 会议版 PDF（SHA-256 `d093684d4fad09ee372bd5195c2f040819b518549915033d9d5289be9a7b53ad`）已用 `pdftotext -f 15 -l 15 -layout` 逐页核对。第 15 页附录 A「Test oracles」把精确匹配作为默认规则，仅对浮点比较允许标注容差或 `10^-6`。固定上游主干提交为 `26d6d00bb1fd0fa37f39c99d5290da67891d1c5e`（`evalplus/eval/__init__.py` SHA-256 `3c833c39b842e33f251c83db4347e0a95191909f23b390c12d73ab29a28a4daf`，`evalplus/evaluate.py` SHA-256 `47f766df2dbb2280f7dd2c1040bfff0396c2b414a8d44b639424aa941bee7eab`）。`evaluate.py` 第 97–118 行将问题的 `atol` 传入 `untrusted_check` 再进入 `unsafe_execute`（第 122 行）。在逐输入循环（第 150 行）中，第 195–196 行在初始容差为零且期望值是浮点数时，将参数 `atol` 改成 10⁻⁶，导致第 197–203 行在后续未精确匹配的整数例中进入 `np.allclose(..., rtol=1e-07, atol=atol)`。

### 最小反例与独立执行

见证脚本 `evidence/witness.py` 只用 Python 标准库，在线拉取并校验固定提交的 SHA-256 后，用 `ast` 提取真实 `is_floats` 与 `unsafe_execute` 执行。候选为无状态纯函数 `f(0)=0.5`、`f(1)=1,000,000,050`，两组 `(输入, 期望)` 对分别为 `((0,), 0.5)` 和 `((1,), 1,000,000,000)`（整数绝对误差 50，小于 `rtol=1e-7` 给出的 100 容差）。单测整数对返回 `[False]`；浮点对在前时，无论 `fast_check=False` 还是 `True`，均返回 `[True, True]` 且 `stat=0`（整题通过）；仅将同一组 `(输入, 期望)` 对调换为整数对在前，`fast_check=False` 返回 `[False, True]`，`fast_check=True` 返回 `[False]` 且 `stat=1`（首例失败后停止）。输出按实际进度截取。关闭快速检查时，内部状态 0 仅表示循环完成，外层第 274–281 行还要检查所有逐例结果。未执行多进程外层。近似比较由标准库替身按绝对误差不超过 `atol + rtol × |期望|` 计算。只把整数输出改为 1,000,000,100 和 1,000,000,101，浮点例在前时前者通过、后者失败，整数在前时两者都失败。原始输出见 `evidence/witness-output.txt`。

### 反向核查与限制

论文未将整数比较纳入浮点容差，且按逐输入判定语义不应依赖测试用例排列顺序。本见证仅证明固定提交的函数级确定性行为，未重跑模型生成或历史排行榜。未将第三方 PDF 或上游源码文件放入交付目录。四重查重零命中记录见 `evidence/dedup-proof.txt`。本版复制文案由站点格式化函数生成，待主代理浏览器复测。记录见 `evidence/share-card.txt` 与 `evidence/interactive-card-record.md`。

### AI 与许可

原创见证脚本、说明和记录按 Paper Broadside 的 MITNC-1.0 约定提供，原创数据按 CC BY 4.0。本稿由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成检索、AST 见证、复算与复制文案核验，未调用 Claude。

### 附件清单

- [`evidence/witness.py`](evidence/witness.py)　原创标准库见证脚本，在线核验固定提交后 AST 直跑真实 `is_floats` 与 `unsafe_execute`。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　见证脚本原始输出，记录 HTTP、哈希、行号、单整数对照及两种顺序（含 `fast_check` 开关）结果。
- [`evidence/source-check.txt`](evidence/source-check.txt)　固定提交、文件定位、HTTP 状态和 SHA-256 摘要，不含上游源码片段。
- [`evidence/paper-check.txt`](evidence/paper-check.txt)　NeurIPS 2023 论文 PDF 哈希、第 15 页核对方法与摘要，不含 PDF 文本。
- [`evidence/url-status.txt`](evidence/url-status.txt)　公开 URL HTTP 状态与最终地址检查。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　本地、在线登记库和 GitHub 全量 PR 四重查重记录。
- [`evidence/share-card.txt`](evidence/share-card.txt)　站点格式化函数生成的完整分享文本。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　本版复制文案校验与待复测项。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/evalplus/evalplus/blob/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/eval/__init__.py#L195-L197
定位 26d6d00b，__init__.py 第 195–197 行
批注 逐例循环把函数参数改成非零值，下一轮比较仍读取它。
~~~
                    if atol == 0 and is_floats(exp):
                        ⟦atol = 1e-6⟧  # enforce atol for float comparison
                    if not exact_match and atol != 0:
~~~
