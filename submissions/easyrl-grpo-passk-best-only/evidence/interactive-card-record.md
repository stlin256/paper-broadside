# Astro `/contribute/` 互动证据卡验收记录

- 验收对象：`easyrl-grpo-passk-best-only`（PR #464，含 `## 证据摘抄` 适配版）
- 验收入口：本地主线 `567bf19` 构建的 Astro `/paper-broadside/contribute/` 页面（Ego Browser 实测，未对外上传）
- 表单与预检：八段正文与 `## 证据摘抄` 全部通过校验（`#readerError` 为空，`previewHidden: false`，`#copyDraft.disabled: false`，`#privacyList` 命中 `0` 项）
- 互动步骤往返切换：依次点击 `原说法` → `动手核对` → `揭晓结果` → `原说法` → `动手核对` → `揭晓结果`，各步互斥切换正常。
- 复制按钮：点击前 `复制证据卡`，点击后变为 `已复制完整证据`，剪贴板导出文本共 `1484` 个 Unicode 字符（`2388` 字节，无末尾换行），与 `src/submit-helpers.mjs::formatEvidenceCopy` 逐字节一致；原始剪贴板字节已原样保存为 `evidence/share-card.txt`（Git 文件原始字节 SHA-256：`a42149d431ee2cd21bee2f6fd0d81543c18deee4a6cb996fec6c758bbbbacf2b`）。
