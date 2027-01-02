## 一句话标题
零相似度仍返回候选：banana被配成Yes.

## 一分钟读懂
MMAD测多模态模型看工业图片判断异常。公开评估代码在解析不到选项时，用字符相似度硬配最近选项且阈值0。banana与Yes.、No.相似度都0，仍返回Yes.；交换选项顺序仍返回Yes.，故不是偏向首选项。这只说明零相似度不弃权，不证明原分数全错。

## 原说法
MMAD报告39672道选择题准确率，GPT-4o平均74.9%。固定版gpt4o.py在解析失败分支调用get_close_matches(response_text, options_values, n=1, cutoff=0.0)。

## 动手核对
先猜：banana配Yes./No.会弃权吗？再交换顺序猜一次。运行evidence/repro.py揭晓；对照No应返回No.。

## 核对结果
实测两种顺序banana相似度均[0.0,0.0]且都返回Yes.；No返回No.。零阈值仍返回候选，平局偏首选项不成立。

## 证据边界
仅复算标准库最小例并定位固定版调用，未全量重跑、未统计解析失败率，不能推算原榜单影响。模型合规答题时可能不触发。

## 来源定位
https://github.com/jam-cc/MMAD/blob/49db95b39b49acd344c7b915d0b422b09d303102/evaluation/examples/GPT4/gpt4o.py 固定版49db95b，摘抄：closest_matches = get_close_matches(response_text, options_values, n=1, cutoff=0.0)
https://proceedings.iclr.cc/paper_files/paper/2025/hash/d91ffbe9c126765755ff52d36b715683-Abstract-Conference.html ICLR2025摘要39672题74.9%

## 调查记录
2027-01-02按维护者意见修订，PR #613保留Draft，未提交新版。主张收窄为零相似度仍返回候选；反证检查交换顺序仍Yes.，推翻首选项说法。正常对照No正确。GenUI步骤：1展示banana与两选项 2猜弃权/Yes/No 3交换顺序再猜 4揭晓相似度与返回 5对照No；已实际运行脚本，未预览网页互动卡。分享卡：对象MMAD评估代码，条件解析失败且cutoff=0，发现banana零相似度仍配Yes.且倒序不变，影响限于不合规回答，可能解释为兜底匹配，局限未全量重跑，来源固定版gpt4o.py。附件evidence/repro.py、output.txt自写复算。AI工具Meta Muse Spark参与复算起草，待Fan逐项核对确认利益关系与许可。
