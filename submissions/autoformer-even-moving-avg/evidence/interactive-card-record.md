# Astro `/contribute/` 互动证据卡验收记录

- 验收对象：`autoformer-even-moving-avg`（PR #443 修订版）
- 验收入口：本地构建的 Astro `/contribute/` 页面
- 表单校验：七项必填字段均通过长度与非空校验（错误提示为空，`previewHidden: false`）
- 互动步骤切换：
  1. `原说法`：`aria-pressed="true"`，其余为 `false`
  2. `动手核对`：`aria-pressed="true"`，其余为 `false`
  3. `揭晓结果`：`aria-pressed="true"`，其余为 `false`
- 复制按钮：点击前 `复制证据卡`，点击后变为 `已复制完整证据`，导出文本长度 `1141` 字符，已保存为 `evidence/share-card.txt`。
