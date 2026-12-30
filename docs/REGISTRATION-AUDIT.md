# 合并登记对账（维护者本地运行）

合并投稿与结构化登记可能发生在两次 PR 中。对账器将 GitHub 已合并的 PR 与本地 Git 快照中的证据、登记事件、导读和贡献墙进行比对，只输出待办线索，不修改文件、标签、评估或合并状态，不运行投稿附件，也不调用模型。

## 使用方法

先正常更新本地 main，确保登录 GitHub CLI（`gh auth status`）。从仓库目录运行：

```sh
npm run audit:registrations
npm run audit:registrations -- --limit 200 --all
npm run --silent audit:registrations -- --json
```

默认最多取 200 个已合并至 main 的 PR（gh 默认以创建时间排序，不是合并时间，也不是全历史扫描；达到上限会提示），只展示待处理与待确认；`--all` 展示每条，`--json` 始终输出全部检查结果。工具仅使用 Node、Git 和 gh，不需要安装额外依赖。Git 快照取 HEAD 的**已提交内容**，不读工作区未提交的登记数据；遇到尚未包含在该提交中的合并 PR，标为待确认。

可以保存 PR 列表并离线复查，也可以针对旧快照复盘：

```sh
gh pr list -R stlin256/paper-broadside --base main --state merged --limit 200 --json number,url,author,files,changedFiles,headRefOid,mergeCommit,mergedAt > prs.json
npm run audit:registrations -- --input prs.json --ref HEAD --all
```

`--ref` 可指定本地已有的 commit、branch 或 tag。工具不自行 fetch；旧快照中的合并关系以本地 Git 为准。

## 如何解读

- `ok`：有相符的登记线索，或仅需核对贡献墙的非投稿 PR 已有署名。
- `attention`：新增正文无可定位登记、导读映射不完整、贡献墙未找到账号或存在重复条目等可处理线索。
- `uncertain`：快照落后、文件列表不完整、正文已改名/删除、既有稿件改动、只有附件、旧记录或版本/署名关系不明等，需人工核对。

每份正文及其全部同版证据分别检查，并反查本 PR 的案件事件是否有证据对应；正文是否与其他稿件附件混改也单列：固定 GitHub 正文链接的路径、与合并提交正文一致的 Git blob、准确的原 PR 事件链接和对应案件、导读映射；历史豁免仅沿用已有 legacy 清单；早于导读映射制度的旧快照不追溯要求该字段。维护批次可以引用已关联的其他原稿 PR，但本次输入须包含对应原 PR，且要核对其变更正文及相同 blob；范围外原稿只标待确认，不要求把全部证据重登记为维护 PR。无投稿正文的工程贡献只查贡献墙。贡献墙使用账号名（忽略大小写），若输入提供数字账号 ID，也可识别改名；已知数字 ID 冲突不能仅凭账号名确认。没有数字 ID 的改名不确定情况需人工复核。

任意状态都不是科学结论、证据充分性、授权或线上部署成功的证明。此工具不会解析自由文本来猜测来源或科学判断。如果材料改名、合并方式无法还原、合法替代登记、特殊署名或历史资料字段不足，需要人工核对。成功退出只表示生成了报告；输入错误或读取失败返回非零退出码。

离线测试：`node --test scripts/audit-registrations.test.mjs`（亦纳入 `npm test`）。
