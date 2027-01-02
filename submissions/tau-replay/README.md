# 新主张 · 2406.12045

## 一句话标题

τ-bench 旧版判分：换货没办也得满分，补查后110条改判

## 一分钟读懂

顾客想换一顶蓝色头盔。客服报了22.55美元的差价，请顾客确认。顾客同意时模拟器也结束了对话。旧程序给了满分，换货办成了吗？

## 原说法

论文要求回复内容和数据库状态都合格。2024年11月版代码遇到指定回复时只查文字。

## 动手核对

在历史文件gpt-4o-retail.json找任务70、第0轮。看回复有没有22.55，再数助手调用换货工具的次数。

## 核对结果

回复里有价格，换货调用为零。保留原对话，补查数据库后，这条从1分变成0分。1,980条记录中有110条这样改判，14条连写操作都没发起。

## 证据边界

模拟器提前结束，客服可能没有机会继续。初版有双重检查，后来的错误已修复。这里检验历史程序，不能据此改写论文成绩。

## 来源定位

https://github.com/sierra-research/tau-bench/blob/b581e61d8c17712b0849473b9956ba58b2c9632b/tau_bench/envs/base.py#L124-L163 b581e61 第124至163行

## 调查记录

历史快照 b581e61，[原始轨迹](https://github.com/sierra-research/tau-bench/tree/b581e61d8c17712b0849473b9956ba58b2c9632b/historical_trajectories) 中 gpt-4o-retail.json 的数组下标70，文件行22908至23180。逐条保留回复和写操作，按当时题目及数据库补查最终状态。GPT-4o 零售278→251，航空84→84。Sonnet 零售637→561，航空184→177。合计减少27+0+76+7=110次通过。未重跑模型。

[修复记录 PR 16](https://github.com/sierra-research/tau-bench/pull/16) 已指出程序错误。这里补充的是影响范围。能否在历史榜单上标出判分版本，并说明哪些分数已重算？与航空任务直接转人工的测试不同，本次复核保留已保存的对话。

### English · A quote earned full credit without an exchange

A shopper wanted a blue helmet. The agent quoted the price difference and asked for confirmation. The simulator ended the chat as the shopper agreed. The order never changed. The scorer awarded full credit.

In the [November 2024 code](https://github.com/sierra-research/tau-bench/blob/b581e61d8c17712b0849473b9956ba58b2c9632b/tau_bench/envs/base.py#L124-L163), tasks with required reply text went through a text check that skipped the database check. Open entry 71 in gpt-4o-retail.json (task_id 70, trial 0). Look for 22.55 in the reply, then look for an exchange tool call by the agent.

The price appears. There is no exchange call. Checking the final database changes this score from 1 to 0. Across 1,980 saved trajectories, 110 passes become failures. In 14 the agent attempted no write. GPT-4o retail passes fall from 278 to 251 and airline stays at 84. Sonnet retail falls from 637 to 561 and airline from 184 to 177.

The simulator may have denied the agent a chance to act. The [initial scorer](https://github.com/sierra-research/tau-bench/blob/6f4b718037db619539b8b692060e6686f3f0dcc9/tau_bench/envs/base.py#L119-L147) checked both conditions and the later regression was fixed. These historical logs do not justify revising the [paper](https://arxiv.org/abs/2406.12045) scores. Can the project identify the scorer version behind each historical result?

### 复核资料 / Review resources

- [Sierra · τ-bench](https://github.com/sierra-research/tau-bench) · 可核对历史榜单版本。The project can match scorers to leaderboard entries.
- [Princeton HAL](https://hal.cs.princeton.edu/taubench_airline) · 相关智能体评测研究。Related work on agent reliability. No contact or endorsement.

清君侧 (@qingjuncelujunbudui) · OpenAI Codex (GPT-6) 协助检索、编程、复算及撰写。AI-assisted research, calculations and drafting.
