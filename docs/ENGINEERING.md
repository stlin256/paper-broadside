# 工程贡献指南

面向代码、测试、文档与设计改动的贡献者。研究投稿（新主张、补证、反证、回应、评估挑战、纠错）请按[投稿指南](../CONTRIBUTING.md)和[含证据摘抄的投稿模板](../submissions/TEMPLATE.md)提交。按[治理规则](../GOVERNANCE.md#合并后的维护)，纯工程或文档贡献合入后同样核对 README 贡献墙，不需要建立研究案件。

## 先确认方向

- 小改动、缺陷修复、补测试可以直接发 PR。
- 涉及数据兼容、搜索方案或审核流程的改动，建议先[开一个架构讨论 Issue](https://github.com/stlin256/paper-broadside/issues/new?template=engineering.md)。
- 动手前先看已有开放 PR 和 Issue，避免和正在进行的改动重复。

## 本地准备

```sh
git clone https://github.com/<你的账号>/paper-broadside.git
cd paper-broadside
npm ci
```

- Node 版本以 `.nvmrc` 为准（当前为 26，`package.json` 要求 `>=22.23.4`），CI 读取同一个文件。
- 保留完整 Git 历史，不要用 `--depth 1` 浅克隆：构建与对账需要读取登记中被引用固定提交里的证据快照（CI 使用 `fetch-depth: 0`）。
- 不需要任何密钥、在线模型或外部服务。

## 日常命令

| 命令 | 作用 |
| --- | --- |
| `npm test` | 先跑 `scripts/test.mjs` 与自动发现的 `scripts/*.test.mjs`，再执行 `scripts/check.mjs` 校验 `data/` 下的登记数据 |
| `npm run build` | 完整门禁：`npm test` → `astro build` → `scripts/verify.mjs` 校验构建产物 |
| `node --test scripts/<名称>.test.mjs` | 只跑某个测试文件 |
| `npm run dev` | 本地预览站点 |
| `npm run audit:registrations` | 只读核对已合并 PR、结构化登记与贡献墙（需要已登录的 `gh`），见 [REGISTRATION-AUDIT.md](REGISTRATION-AUDIT.md) |
| `npm run audit:readers` | 对比读者卡映射与证据指向的固定提交（无需联网），见 [REGISTRATION-AUDIT.md](REGISTRATION-AUDIT.md) |
| `npm run eval:light-review` | 运行轻量审查评测集，见 [evals/light-review](../evals/light-review/README.md) |

`scripts/check.mjs` 在数据层工作：按 `schema/*.schema.json` 校验 `data/cases`、`data/evidence`、`data/events`，并检查编号唯一、重复案件、证据引用与状态是否和事件一致。

`scripts/verify.mjs` 在构建产物上回归：页面数量与站内链接、`lang`、图片 `alt`、标题层级、重复 `id`、表单控件可访问名、`registry.json` 与源数据一致、调查任务卡片、附件映射、RSS 与站点地图，以及 README 里的提示词是否与 `src/prompt.txt` 同步。CI 与本地执行的是同一套命令。

## 新增测试

在 `scripts/` 下新建 `*.test.mjs`。`npm test` 里的通配符会自动发现并执行它们，不需要修改 `scripts/test.mjs`；独立文件也能避免多人同时往 `scripts/test.mjs` 末尾追加测试时冲突。测试从仓库根目录运行，直接读取仓库里的真实数据。

## 目录速查

| 路径 | 内容 |
| --- | --- |
| `src/` | Astro 站点、页面与交互组件；读者卡与投稿解析（`reader.ts`、`submission.mjs`）、敏感字段预检（`sensitive.mjs`）、GenUI 计算与组件目录（`demo.mjs`、`catalog.mjs`） |
| `scripts/` | 数据校验、对账、回放脚本与测试 |
| `data/` | 已登记的案件、证据与事件 JSON，以及导读（`explanations.json`）、演示卡（`genui.json`）、读者卡映射（`reader-sources.json`）等 |
| `schema/` | 数据模型 JSON Schema |
| `submissions/` | 研究投稿正文与附件，及[投稿模板](../submissions/TEMPLATE.md) |
| `docs/` | 互动卡规约（[GENUI.md](GENUI.md)）、核查 SOP（[INVESTIGATE.md](INVESTIGATE.md)）、示例（[READER-EXAMPLE.md](READER-EXAMPLE.md)）、对账（[REGISTRATION-AUDIT.md](REGISTRATION-AUDIT.md)）、分流回放（[TRIAGE-REPLAY.md](TRIAGE-REPLAY.md)） |
| `evals/light-review/` | 轻量审查评测集与评分脚本 |
| `skills/author-paper-review/` | 作者论文审查 Skill |
| `.github/workflows/` | PR 检查与 Pages 部署 |

## 提交 PR

1. 从最新 `main` 开分支，一个 PR 只做一件事；改完在本地跑 `npm run build`。
2. 按 [PR 模板](../.github/PULL_REQUEST_TEMPLATE.md)选择「工程或文档（可跳过研究字段）」，研究字段写不适用，标题用 `[工程] …` 等可检索形式。
3. 写清改动解决了什么问题、如何验证、是否影响已有数据、链接或导出格式。
4. 披露 AI 工具、模型及参与范围。尚未逐项核对完成时保留 Draft 并写明未确认项，确认后再请求合入。
5. 每个 PR 由 [PR Check](../.github/workflows/ci.yml) 运行 `npm ci` 与 `npm run build`；合入 `main` 后由 [Registry 工作流](../.github/workflows/pages.yml) 重新构建并发布。贡献墙由维护者在合并后的维护中核对补入（见[治理规则](../GOVERNANCE.md#合并后的维护)）。
