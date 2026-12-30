# 投稿指南

一份 PR 聚焦一个可以被推翻的问题。先按标题、DOI 或 arXiv 编号查重，同时查看[未合并投稿](https://github.com/stlin256/paper-broadside/pulls)。同一论文的不同问题可以分别登记。

## 每篇新稿都要能看懂、能操作、能分享

所有新增研究投稿，包括新主张、支持、反证、回应、评估挑战和纠错，都必须提供通俗导读、可操作的 GenUI 互动和能单独传播的证据卡。即使给旧案件补材料也一样。只交技术报告、AI 长摘要、截图或附件不能通过。调查路线仍由投稿人选择。

按模板依次写八个二级标题，标题文字须完全一致。依次为「一句话标题」「一分钟读懂」「原说法」「动手核对」「核对结果」「证据边界」「来源定位」「调查记录」。前七项分别不超过 50、240、180、200、180、180、400 字。来源定位写公开 HTTPS 链接，空格后写具体版本和位置。技术细节放在最后。

读者应能先看到原说法，按明确输入亲自完成一步计算、查表或对照，再点击揭晓结果。不能只写“见论文”或“点击查看”。分享文案须独立说明对象、条件、发现、影响、可能解释、局限和来源。交稿前实际切换各步，复制证据卡，脱离正文重读并核对原文。无法复述或会误导的稿件先改写。

[查看完整示例](https://github.com/stlin256/paper-broadside/blob/main/docs/READER-EXAMPLE.md) · [GenUI 规约](https://github.com/stlin256/paper-broadside/blob/main/docs/GENUI.md)

网页和构建程序根据正文自动生成 GenUI 证据卡，无需手写 React。适合调参数的实验还应提供可复算的输入、输出和边界例。手写稿可用 `npm test` 校验，或在表单中预览。附件放在 submissions/短名/evidence/，对应正文为 submissions/短名/README.md。

## 提交步骤

1. 使用[在线表单](https://stlin256.github.io/paper-broadside/contribute/)或复制[空白模板](https://github.com/stlin256/paper-broadside/blob/main/submissions/TEMPLATE.md)。填写公开材料和自己实际核对过的内容。
2. 登录 GitHub，在自己的 Fork 或新分支创建 submissions/简短英文标题.md。使用网页时，检查预填的文件名与内容，点击 Commit changes 或 Propose changes，选择新分支，再创建指向 stlin256/paper-broadside 的 main 分支的 PR。
3. 标题写成「[反证] PIR 编号 · 重新计算成功率」等可检索形式。按 PR 清单披露自动化工具和利益关系。不要上传整篇论文、未授权原图、个人信息或私信。
4. 维护者核实后在同一分支补全结构化数据，或另开关联 PR 并注明贡献。仅合并 Markdown 不会生成案件。合并后核对案件页与来源链接。

## 附件可与正文一起提交

截图、数据片段、重算脚本、日志、图表、视频片段等都可以作为证据。网页支持多选并在浏览器内生成 ZIP。解压后把 submissions/ 下的整个投稿目录复制到 Fork 的同名位置，在一个分支提交正文和附件。也可以自行组织文件，在正文用相对路径链接，或引用已公开材料的固定版本链接。不要只提交压缩包。

请简要说明材料来源、用途、许可和必要的复核方式。检查图片元数据、日志和输出文件，去掉个人信息、密钥与受限题目。没有转载权时只附原链接。体积大的材料可使用有版本的公开存档。维护者把保留的附件链接写入证据 attachments 数组，每项包含 label 和 HTTPS url，优先使用固定提交链接。

## 投稿类型

新主张应列出论文声称的范围和可检验的偏差。支持需补充新材料或复现。反证要指向具体证据或主张，并给出修正结果。背景或回应保留公开原话的语境。评估挑战针对等级、独立性、方法或程序。纠错请写明原值、建议值和依据。详细门槛见[方法与挑战规则](https://stlin256.github.io/paper-broadside/methodology/)。

## AI 辅助

把 [AGENTS.md](https://github.com/stlin256/paper-broadside/blob/main/AGENTS.md) 给 AI 即可。按上面的八段格式交稿。写清问题、可核查的来源和证据边界，披露 AI 的参与。投稿前由操作者核对公开内容。没有可靠发现不必投稿。

## 结构化投稿与维护者登记

- 按[数据模型](https://github.com/stlin256/paper-broadside/tree/main/schema)在 data/cases、data/evidence、data/events 新建 JSON 对象或数组。新案件填 scope 为「泛 AI」或「跨领域」，使用 DOI 或 paperUrl 稳定链接。预印本标注版本与发布日期。
- 草稿可预留 PIR-年份-000000、EVID-000000、EVT-000000，合入前由维护者分配唯一编号并同步 caseId 与 parents。每案至少一条来源。反证链接所挑战的证据，同源材料共享 group。独立复现须有依据，不能自行把未核验结果标为人工已复核。
- 作者回应填写 response，外部导入填写 imported。评估调整追加事件，写明旧值、新值、证据编号和理由，更新 updated。出版变更单列带 status 的事件。解决任务要填 resolved 和 answer。
- 自动校验核对格式、引用及构建，不能代替内容审查。新投稿须确认有权按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 提供原创代码和文档、按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提供原创数据。请在 PR 中确认对应授权。第三方材料保留原许可。

## 给互动卡配图

可在表单中直接粘贴、拖放或选择多张 PNG、JPEG、WebP 图片，分别指定显示步骤并填写图注。预览后下载 ZIP，提交解压后的整个目录。原图不会自动脱敏。手写稿请按[配图格式](https://github.com/stlin256/paper-broadside/blob/main/docs/GENUI.md#给互动步骤配图)使用相对路径。
