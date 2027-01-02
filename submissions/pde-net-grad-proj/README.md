# PDE-Net 已有梯度时，首次约束投影对整数求和报错

## 一句话标题

PDE-Net 已有梯度时，首次约束投影对整数求和报错

## 一分钟读懂

PDE-Net 训练时要把部分梯度清零。假设已有可读梯度，至少有一组阶数要处理。固定程序读取第一份梯度后，尝试对整数 0 求和，随即报错，尚未进入清零函数。若还没有梯度，会更早在读取数据时失败。

## 原说法

论文第 7 页的 PDE-Net 约束段要求目标矩为 1、指定低阶矩为 0。第 8 页说明训练时从冻结滤波器切换到这些可学习约束。按这一口径，梯度投影应能运行并保持约束。

## 动手核对

比较第 133 和 145 行。令第一组阶数为 [0,0]，先对列表求和，再对整数 0 求和。把梯度改成空值，按从左到右的顺序检查函数参数，看这次能否执行到求和。

## 核对结果

有可读梯度且进入循环时，普通与整数约束都在 sum(0) 抛出 TypeError。梯度为 None 时，读取其数据先抛出 AttributeError。阶数列表为空或选用 free 时，均未执行这次求和。

## 证据边界

实跑的是固定投影函数，张量由列表替代。训练入口和优化器调用关系按源码核对。没有重跑完整训练，也不能从这条路径推出论文分数变化。

## 来源定位

论文固定版 [arXiv:1710.09668v2](https://arxiv.org/pdf/1710.09668v2)，第 4–5、7–8 页。代码固定提交 [FD.py](https://github.com/ZichaoLong/PDE-Net/blob/88516cf56c53e1b3f48e5c2fedf5c2f6e4b584da/FD.py#L125-L146) 与 [aTEAM/NFI.py](https://github.com/ZichaoLong/aTEAM/blob/ca16c5a8cf6f2c9b77797a78b5ef3604b0ef15e3/optim/NFI.py#L167-L197)。调用入口、哈希和逐页记录见 evidence/code-check.txt、evidence/paper-check.txt。

## 调查记录

### 固定版本与主张

- 论文：PDE-Net: Learning PDEs from Data，arXiv v2，访问时实际下载并逐页核对 17 页 PDF。
- 代码：ZichaoLong/PDE-Net 的 PDE-Net 分支提交 88516cf56c53e1b3f48e5c2fedf5c2f6e4b584da。
- 目标主张：滤波器矩约束在训练中可保持，反向梯度投影应执行并清零指定低阶矩。

### 代码路径与对照

learn_variantcoelinear2d.py 和 learn_singlenonlinear2d.py 都把 MomentBank.grad_proj 传入 NumpyFunctionInterface。aTEAM 的 _flat_grad 在读取参数梯度前调用全部 grad_proj。固定 FD.py 的 x_proj 使用每个目标阶数构造投影范围，而 grad_proj 将同一处范围参数写成对整数调用 sum。见证脚本只用标准库 AST 选取这些真实定义，先验证上游 SHA-256，再用列表对象替代张量容器运行实际函数。

第 133 行对阶数序列 o 求和。第 144–145 行先取第一份梯度，再对整数 0 求和。见证给普通约束和整数约束提供非空梯度及至少一个阶数组，另用带记录的容器核对读取顺序。读到索引 0 后，求和接收整数 0，投影调用次数为零。未反向传播且梯度仍为 None 时，读取 data 就会抛出 AttributeError。阶数组为空时循环不执行，free 分支则在循环前返回。复跑命令见 [调用链记录](evidence/code-check.txt)。

### 实测附件

- [witness.py](evidence/witness.py)　标准库 AST 见证，要求 --upstream，覆盖 moment、整数约束、free、正常 x_proj 对照和参考投影。
- [witness-results.json](evidence/witness-results.json)　实跑结果，含异常类型、分支状态和上游 SHA-256。
- [code-check.txt](evidence/code-check.txt)　固定提交、行号、调用链、来源链接和文件哈希，不含上游源码片段。
- [paper-check.txt](evidence/paper-check.txt)　PDF 固定版本、页码、章节和公式定位，不含 PDF 原文复制。
- [paper-sha256.txt](evidence/paper-sha256.txt)　论文 PDF SHA-256。
- [dedup-proof.txt](evidence/dedup-proof.txt)　本地 cases、submissions、线上 registry、全部上游 PR 标题四重查重均为零命中。
- [word-counts.json](evidence/word-counts.json)　八段正文字数核验，前七段有限额，CC BY 4.0。
- [LICENSE.txt](evidence/LICENSE.txt)　原创代码、文档、JSON 元数据及第三方材料分层许可声明，MITNC-1.0（No Claude）。
- [share-card.txt](evidence/share-card.txt) 与 [interactive-card-record.md](evidence/interactive-card-record.md)　复制卡校验及待复测说明。

### 结论与许可

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

证据支持“在梯度可读且阶数非空时，固定提交的约束反向投影对整数求和报错”，不支持“论文作者故意造假”或“全部实验分数必然失效”。若维护者提供修补提交，应按同一见证重新核对。原创 Markdown 与见证代码按 MITNC-1.0（No Claude）提供，原创结构化 JSON 结果按 CC BY 4.0 提供，第三方材料列出固定链接、哈希与必要短摘抄。调查使用 Codex GPT-6.3 Astra，未使用 Claude。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/ZichaoLong/PDE-Net/blob/88516cf56c53e1b3f48e5c2fedf5c2f6e4b584da/FD.py#L144-L145
定位 88516cf，FD.py 第 144–145 行
批注 进入循环后先读取梯度，再对整数求和。第 133 行参数投影求和的对象是阶数序列。
~~~
        for i,o in enumerate(self.flat_order_bank()):
            self._proj_(self.moment.grad.data[i],⟦sum(0)⟧+acc,0)
~~~
