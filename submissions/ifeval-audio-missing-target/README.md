# IFEval-Audio 指定词缺失时，两条大小写规则都通过

## 一句话标题

IFEval-Audio 指定词缺失时，两条大小写规则都通过

## 一分钟读懂

IFEval-Audio 检查音频模型是否按要求写词。假设指定词是 apple，回答 banana 时，大写和小写两条规则都给通过。回答 APPLE apple 也两条都过，每条都能找到一个合格的词。是否算误判，取决于题目有没有要求必须写出该词、每次都要符合。

## 原说法

论文 v2 第 3.5 节称规则化评分给出格式遵循率 IFR，表 1 报告六个维度的 IFR。附录 C 说明格式分由独立规则函数计算。

## 动手核对

分别检查 banana、APPLE 和 APPLE apple。先圈出所有 apple，忽略大小写。再问三件事，词出现了吗？至少一次全大写吗？出现且每次都全大写吗？换成全小写再算一次。

## 核对结果

固定程序允许缺词，有词时只要求一次合格。banana 缺词，两条都过。APPLE 只过大写。APPLE apple 两条都过。若必须出现，第一例两条都应失败。若还要求每次合格，混写例两条也都应失败。

## 证据边界

未取得受限题面与逐题输出。若题目只约束出现时的写法，缺词通过可以成立。只有题目明确要求出现时，才能把缺词通过判为误计。未重算 280 条样本的格式遵循率或排名。

## 来源定位

https://arxiv.org/pdf/2505.16774v2 PDF p.2 §3.1、p.3 §3.5、p.4 Table 1、pp.7–8 Appendix C。 https://github.com/AudioLLMs/AudioBench/blob/5bfe783da3dba8ee2732aedadbf9725ca22b6e87/src/dataset_src/eval_methods/eval_llama_3_70b_combined.py 固定提交，L79–91 与 L332–334。数据元数据 https://huggingface.co/api/datasets/YichenG170/AudioLLMInstructionFollowing revision e3934b30。第三方材料不重新授权，详见 `evidence/sources.json`。

## 调查记录

### 固定版本与来源

- 论文 PDF v2 下载成功，SHA-256 为 `0697a2e6d5825afa8d4ed60749fda1cf64931b6a8b6cb518b5af31ffcc210781`。真实 PDF 页码用于定位，不使用猜测页码。
- 上游仓库固定提交 `5bfe783da3dba8ee2732aedadbf9725ca22b6e87`。目标文件 SHA-256 为 `4757e39c0c4cffb75d25664e68f510fd05a3f37f5558451224b9c80c48e14d29`。四个固定 HTTPS 地址的 HTTP 200 记录见 `evidence/source-url-check.txt`。
- 数据集 API 元数据固定 revision `e3934b30e54d47707b7f3ce6f578c0e0c5a57fd8`。数据是 gated，未下载音频、题目行或模型输出，避免把受限材料复制到证据目录。

### 主张与代码路径

论文第 2 页 §3.1 将大小写列为 Capitalization Requirements。第 3 页 §3.5 说规则化评分产生 IFR。附录 C 第 7–8 页把 `format_test` 作为独立规则评分，并在联合判分中令 `success = correctness AND instruction_following`。

固定源码的 `format_test` 在 L41–44 将规则 5、6 分别分派给 `is_word_uppercase` 和 `is_word_lowercase`。两个函数在 L79–91 用不区分大小写的正则查找目标词。因此目标词没出现时，函数直接把规则判为满足。

### 实跑方法与结果

运行目录为本投稿根目录（`submissions/ifeval-audio-missing-target/`）。命令如下，`<UPSTREAM_ROOT>` 仅表示外部固定仓库目录，不是本机路径：

```text
python3 -S evidence/verify_rule.py --upstream <UPSTREAM_ROOT>/src/dataset_src/eval_methods/eval_llama_3_70b_combined.py
```

见证脚本只用 Python 标准库，先校验 SHA-256，再通过 AST 选取并动态执行上游真实函数。它覆盖规则 5/6 的存在、错误大小写、目标缺失、空规则跳过、未知规则，以及两个辅助函数的匹配与不匹配分支。没有复制上游 `.py` 到证据目录。结果见 evidence/run-output.txt。以 apple 为目标，两条规则分别运行。表中每格依次表示大写、小写的判定。

| 回答 | 出现 | 固定程序 | 必须出现且至少一次合格 | 必须出现且每次合格 |
| --- | --- | --- | --- | --- |
| banana | 否 | 过、过 | 否、否 | 否、否 |
| APPLE | 是 | 过、否 | 过、否 | 过、否 |
| apple | 是 | 否、过 | 否、过 | 否、过 |
| APPLE apple | 是 | 过、过 | 过、过 | 否、否 |

第 33–34 行另有规则 1 专查目标词是否出现。对同样四个输入，规则 1 的实测结果与表中“出现”列一致。未取得逐题指令，不能从大小写分类推导出强制出现的要求。若只要求出现时每次都合格，缺词可通过，混写仍会失败。

### 替代解释、未做项与影响

最强替代解释是数据构造约束保证每条目标答案都包含目标词，或实际评测使用了未公开的修正版文件。当前公开仓库固定提交与论文附录均指向该规则路径，但没有逐例数据、原始模型输出或论文当年运行日志，无法区分这些解释，也没有重算表 1、OSR、平均分或排名。该发现只报告局部机制与可执行反例。

### 四重查重

`evidence/dedup-proof.txt` 原样保存了本地 cases、submissions、在线 registry 和 GitHub PR 列表的命令与输出。本地两处、可访问的站点根 registry 和 PR 标题均未命中 IFEval-Audio、AudioBench 或本次规则关键词。站点根路径 `https://stlin256.github.io/paper-broadside/registry.json` 复核返回 HTTP 200 且无命中（`/data/registry.json` 路径返回 404）。

### 许可与 AI 参与

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

原创 README、脚本、文本和 Markdown 按 MITNC-1.0 (No Claude) 声明。原创 JSON 元数据按 CC BY 4.0 声明。第三方论文、代码和数据列出固定链接、版本、哈希与短摘抄，不重新授权。本调查由当前 Codex（GPT-6.3 Astra）完成，未调用 Claude；AI 负责源码定位、标准库见证脚本和文字整理，未调用外部模型 API，未下载 gated 音频或逐题数据。

### 附件清单

- `evidence/verify_rule.py`：标准库 AST 动态加载见证脚本。
- `evidence/run-output.txt`：实跑原样输出。
- `evidence/dedup-proof.txt`：四重查重命令与原样输出。
- `evidence/source-url-check.txt`：固定来源 HTTP 200 核验。
- `evidence/sources.json`：来源、版本、页码/行号、哈希和许可拆分。
- `evidence/LICENSE.txt`：双许可声明。
- `evidence/word-counts.json`：八段字数校验结果。
- `evidence/share-card.txt`：独立分享卡。
- `evidence/interactive-card-record.md`：复制卡校验与待复测说明。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/AudioLLMs/AudioBench/blob/5bfe783da3dba8ee2732aedadbf9725ca22b6e87/src/dataset_src/eval_methods/eval_llama_3_70b_combined.py#L82-L84
定位 5bfe783，eval_llama_3_70b_combined.py 第 82–84 行
批注 大写规则没有匹配时直接通过，有匹配时只需一次大写。小写规则见第 89–91 行。
~~~
    if not matches:
        ⟦return True⟧
    return any(match.isupper() for match in matches)
~~~
