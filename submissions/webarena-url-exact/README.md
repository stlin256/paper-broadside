# WebArena：Table 1 写 `exact_match` 的 URL 任务，公开评分器实际按子串匹配

**对象**：WebArena: A Realistic Web Environment for Building Autonomous Agents（ICLR 2024），[arXiv:2307.13854v4](https://arxiv.org/abs/2307.13854v4)（2024-04-16）Table 1；[web-arena-x/webarena](https://github.com/web-arena-x/webarena) 提交 [`dce04686a56253aefba7b18a4fa0937cf1dc987b`](https://github.com/web-arena-x/webarena/commit/dce04686a56253aefba7b18a4fa0937cf1dc987b)（2025-11-26，本次核对时的 `main`）。

**结论**：Table 1 第 4 行把意图 “Checkout merge requests assigned to me” 的 URL 判定写成 `exact_match(URL, "gitlab.com/merge_requests?assignee_username=byteblaze")`。但公开仓库中同一意图的任务（`task_id=156`）配置为 `url_note: "GOLD in PRED"`，`URLEvaluator` 把参考 base path 当作预测 base path 的**子串**来查，并且只检查参考 query 是否存在、不拒绝额外过滤条件。对 `task_id=156` 实际运行评分器时，参考 URL、在其路径后加 `XYZ`、加 `/closed`，以及增加 `state=closed` 或 `state=merged` 的 URL 都得到 `1.0`；只有把 `assignee_username` 改错才得到 `0.0`。该任务只有 `url_match` 一个评分器，没有网页内容或文本答案兜底。

## 论文怎么说

[论文 HTML 的 Table 1](https://arxiv.org/html/2307.13854v4#S3.T1) 在 `r_prog(s)` 部分举了四个与评测实现有关的例子。第 4 行的意图是 “Checkout merge requests assigned to me”，给出的实现是：

```text
url = locate_current_url(s)
exact_match(URL, "gitlab.com/merge_requests?assignee_username=byteblaze")
```

论文 §3.2 同时区分 `exact_match`（只有完全相同的答案才得 1）与 `must_include`（包含参考串即可）。此处论文明确把该 URL 任务列为 `exact_match`。

论文 Table 1 的示例 URL 字符串还省略了配置中的 `/dashboard` 路径段；公开任务 156 的 `reference_url` 是 `__GITLAB__/dashboard/merge_requests?assignee_username=byteblaze`。表格式举例可能对字符串做了简写，但 `exact_match` 与 `GOLD in PRED` 是两种不同的判定规则，这一点不能由简写解释。

## 公开实现怎么判

- [`config_files/test.raw.json` 第 5014–5030 行](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json#L5014-L5030)：`task_id=156`、意图与论文 Table 1 第 4 行相同，`eval_types` 只有 `["url_match"]`，`reference_url` 为 `__GITLAB__/dashboard/merge_requests?assignee_username=byteblaze`，`url_note` 为 `GOLD in PRED`。
- [`evaluation_harness/evaluators.py` 第 192–236 行](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/evaluation_harness/evaluators.py#L192-L236)：`parse_url(pred)` 返回 `(str, dict)`，赋给 `pred_base_paths, pred_query`；随后执行

  ```python
  base_score = float(
      any([ref_base_path in pred_base_paths for ref_base_path in ref_base_paths])
  )
  ```

  右侧的 `pred_base_paths` 是**单个字符串**，因此 `in` 是 Python 子串判断，而不是“预测路径是否等于某个参考路径”的成员判断。query 部分只遍历参考里出现的 key，并要求其值出现在预测 query 中；它不检查预测是否还有额外的 key/value。因此 `assignee_username` 写错会失败，base path 加后缀或额外加 `state=closed`、`state=merged` 都不会失败。

## 最小复算

附件 [`evidence/repro_weba_url_match.py`](evidence/repro_weba_url_match.py) 从检出的 WebArena 读取任务和真实的 `URLEvaluator`，只改动 URL 字符串，直接调用评分器；不启动网站、浏览器或模型。仅对与 URL 判定无关的 `browser_env`／helper 导入做了占位，`URLEvaluator` 本身未改动。运行依赖和命令写在脚本开头；本次完整输出见 [`evidence/results.txt`](evidence/results.txt)：

```text
task_id=156
intent='Checkout merge requests assigned to me'
eval_types=['url_match']
url_note='GOLD in PRED'
url_match tasks=205/812
URL-only tasks=66/812
url_match url_note: explicit GOLD in PRED=196, missing/default=9
scores:
  1.0  http://gitlab.local/dashboard/merge_requests?assignee_username=byteblaze
  1.0  http://gitlab.local/dashboard/merge_requestsXYZ?assignee_username=byteblaze
  1.0  http://gitlab.local/dashboard/merge_requests/closed?assignee_username=byteblaze
  1.0  http://gitlab.local/dashboard/merge_requests?assignee_username=byteblaze&state=closed
  1.0  http://gitlab.local/dashboard/merge_requests?assignee_username=byteblaze&state=merged
  0.0  http://gitlab.local/dashboard/merge_requests?assignee_username=someone_else
```

测试中的 `http://gitlab.local` 是对配置占位符 `__GITLAB__` 的具体化；判定只看 `page.url`，主机名不影响子串结论。

## 范围与影响

- 这份 `test.raw.json` 有 812 个任务，其中 205 个包含 `url_match`。这 205 个里 196 个显式写 `GOLD in PRED`，9 个省略 `url_note`；后者按评分器第 215 行也默认成 `GOLD in PRED`。因此 205 个都走同一条 base-path 子串规则。
- 其中 66 个任务的 `eval_types` **只有** `["url_match"]`（全部显式 `GOLD in PRED`）；没有 `program_html` 或字符串答案可纠正 URL 误判。`task_id=156` 是这 66 个之一。本稿只对 156 做了运行时复算，其余 65 个的同一判定路径来自配置与代码静态核对。
- 这证明评分器会给“参考路径后追加任意路径文本、或保留参考 query 但增加状态过滤条件”的最终 URL 满分。`state=closed` / `state=merged` 是 GitLab 使用的状态过滤值，它们对应与原参考不同的列表页。它不证明某个具体历史模型轨迹已经因此被误判：本次核对没有重放模型轨迹，也没有测真实部署对这些 URL 是 404、重定向还是有效页面。因此不主张既有榜单分数的具体变化幅度。

## 版本关系与已知更正

- 配置历史显示，任务 156 在 2023-07-24 的初始发布中 `url_note` 为 `EXACT`；提交 [`f8d636aec3969c9113a8205227d8c6eb103a81b9`](https://github.com/web-arena-x/webarena/commit/f8d636aec3969c9113a8205227d8c6eb103a81b9)（2023-09-26，“update URL matching, fix typos”）把它改成了 `GOLD in PRED`。此后论文 v4（2024-04-16）的 Table 1 仍把同一任务写成 `exact_match`。该配置改动早于论文 v4，因此论文与公开配置的差异不是一次发表后的临时回归。
- 后续的 [WebArena-Verified](https://github.com/ServiceNow/webarena-verified) 在其 README 中明确说已移除 substring matching，改用类型感知的归一化和结构化比较。本稿范围是**原始 WebArena 论文与其公开仓库/榜单流程**；不主张 WebArena-Verified 也有同样问题，也不把它的修复当作原始仓库的更正。
- `GOLD in PRED` 可能是有意允许带查询参数或子路径的 URL。若是这样，代码行为本身不是意外，但论文 Table 1 的 `exact_match` 表述仍不准确，而且评分器无法区分参考页与任意延长路径，这一点对仅由 URL 判分的任务构成评测效度问题。

## 实际核对的内容与 AI 参与

本次核对读取了论文 arXiv HTML 的 Table 1 与 §3.2、固定提交的 `test.raw.json` 和 `evaluators.py`、配置与评分器提交历史，并用所附脚本运行了真实 `URLEvaluator`。没有运行 WebArena 的 Docker 站点、没有访问真实浏览器、没有重放榜单轨迹，也没有调用模型 API。未在原始仓库的公开 issue 中找到同一 URL 子串问题的报告；这是检索结果，不保证穷尽。

AI 工具：DeepSeek Harness（`deepseek-v4.1-flash`）协助选题、读代码、运行复算与起草。投稿前由 GitHub 账号 `@kakaisjr` 核对；无资助或利益关系。

## 附件与许可

- [`evidence/repro_weba_url_match.py`](evidence/repro_weba_url_match.py)：原创复算脚本，按 MITNC-1.0 提供；用途是执行 WebArena 真实 `URLEvaluator` 并打印结果。
- [`evidence/results.txt`](evidence/results.txt)：上述脚本在本次运行中的输出，按 CC BY 4.0 提供；无个人信息或密钥。

引用的 WebArena 代码和配置来自 Apache-2.0 仓库，只作短引和链接；论文按 arXiv 页面所列许可引用，未转载 PDF 或原图。原创正文按 MITNC-1.0、原创证据数据按 CC BY 4.0 提供。
