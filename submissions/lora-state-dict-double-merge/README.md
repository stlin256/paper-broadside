# [补证] LoRA · 合并后的完整 checkpoint 会重复叠加低秩更新

## 一句话标题
LoRA 合并后完整 checkpoint 再加载会重复叠加更新

## 一分钟读懂
LoRA 论文说把 W₀+BA 合并进权重即可无额外推理分支。官方 Linear 在 `eval()` 中确实把 BA 原地加到 `weight`，但 `merged` 不是张量，不会随普通 `state_dict` 保存。若此时保存完整状态，再载入默认未合并的层，前向会计算 (W₀+BA)x+BAx。最小例子从 [10,13] 变成 [19,25]。README 推荐的 LoRA-only 保存路径可避免该问题。这是 checkpoint 边界的补证，不足以推翻主表。

## 原说法
论文 §4.1、§4.1 的部署段落称可显式存储 W=W₀+BA，从而不增加推理延迟。官方实现的 `eval()` 通过原地修改 `weight` 完成合并，`train()` 再减回。README 要求保存 `lora_state_dict(model)`，并先载入基础模型再载入 LoRA 参数。

## 动手核对
设 W₀=I₂、A=[1,2]、B=[[3],[4]]、x=[1,1]、scaling=1。未合并前和 `eval()` 后直接前向都得 [10,13]。保存合并后的完整 `state_dict`，载入默认 `merged=False` 的新层，前向再次加 BA，得 [19,25]。对照是未切 `eval()` 就保存，或只保存 LoRA 参数。

## 核对结果
独立算术复核输出为：正常完整状态重载 [10,13]，`eval()` 后直接推理 [10,13]，`eval()` 后保存完整状态再以训练态重载 [19,25]，LoRA-only 路径 [10,13]。因此该代码路径会把 BA 叠加两次。

## 证据边界
这是固定代码路径的静态加算，未在本机运行 PyTorch，也未重跑论文的 GLUE、GPT-2 或 GPT-3 实验。README 已给出避开路径。上游 issue #190 已报告完整状态保存与加载的相关不一致，本稿补充一个可手算的双重叠加反例，不主张这是论文造假或主表必然受影响。

## 来源定位
https://arxiv.org/abs/2106.09685v2 §4.1。 https://github.com/microsoft/LoRA/blob/a0a92e0/loralib/layers.py#L117-L141。README.md Quickstart 4–5、Additional Notes 4；上游 issue #190。

## 调查记录
论文固定为 arXiv:2106.09685v2，代码固定为 microsoft/LoRA commit `a0a92e0f26c067cf94747bdbf1ce73793fa44d19`，访问日 2026-12-30。先读论文合并公式，再沿 `eval()`、`train()`、`forward()` 追踪；用 2×2 正常对照和最小反例独立复算，并检查 README 推荐的 LoRA-only 路径。附件 `evidence/merge_state_repro.py` 与同名输出仅含自写算术脚本和日志，MIT 兼容、可公开。AI 用于检索、路径整理和初稿，算术由脚本独立复核。外部 issue #190 是最强替代解释和查重材料。
