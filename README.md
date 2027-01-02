<div align="center">
<img src="public/battleship-720.webp" alt="岸上的大炮向海上战舰开火" width="380">

# 岸舰导弹 · Paper Broadside

**向海军论文开炮！**

开放的 AI 论文证据库，收录可复查的问题、复现记录、反证与作者回应。

**[核查进展](https://stlin256.github.io/paper-broadside/progress/)**　｜　**[按作者查论文](https://stlin256.github.io/paper-broadside/authors/)**　｜　**[🔎 查论文](https://stlin256.github.io/paper-broadside/cases/)**　｜　**[✍️ 提交证据](https://stlin256.github.io/paper-broadside/contribute/)**　｜　**[🤖 复制 AI 指令](https://stlin256.github.io/paper-broadside/#agent)**　｜　**[🛠 一起开发](#一起开发)**

[打开网站](https://stlin256.github.io/paper-broadside/) · [调查任务](https://stlin256.github.io/paper-broadside/queue/) · [方法与规则](METHODOLOGY.md) · [English overview](#english)

[![案件数](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fstlin256.github.io%2Fpaper-broadside%2Fregistry.json&query=%24.cases.length&label=案件数&color=505b3f)](https://stlin256.github.io/paper-broadside/cases/ "全库案件数，含跨领域档案")
[![Pages 浏览量](https://countapi.mileshilliard.com/api/v1/get/stlin256-paper-broadside-pages/shield?text=Pages%20浏览量&bgcolor=9b661c)](https://stlin256.github.io/paper-broadside/ "启用统计后的全站累计浏览量，含重复访问")
[![GitHub Stars](https://img.shields.io/github/stars/stlin256/paper-broadside?style=flat&label=Stars&color=38688a)](https://github.com/stlin256/paper-broadside/stargazers)
[![GitHub Forks](https://img.shields.io/github/forks/stlin256/paper-broadside?style=flat&label=Forks&color=706093)](https://github.com/stlin256/paper-broadside/forks)

</div>

---

## 一个名字，查一组论文

**[输入作者姓名，一键跨库检索 →](https://stlin256.github.io/paper-broadside/authors/)**　[复制作者审查指令](https://stlin256.github.io/paper-broadside/#authorCommand)　[获取 Skill](skills/author-paper-review/SKILL.md)

1. **确认是哪个人。** 输入姓名，对照机构、主页和代表作，避免同名误收。
2. **自动汇总书目。** 网页按确认的身份并行查询可关联的 ORCID、Crossref、Semantic Scholar、OpenAlex 和 Europe PMC，合并重复记录并显示来源缺口。
3. **交给 AI 逐篇核查。** 想从姓名直接开始，复制下方指令即可。AI 会尝试补查 Google Scholar、arXiv、DBLP 等，不要求你逐库导入。有证据再按具体问题投稿。

~~~text
请按 https://github.com/stlin256/paper-broadside/blob/main/skills/author-paper-review/SKILL.md 审查「【作者姓名】」的公开论文，先列出候选人的机构、代表作和主页让我确认，确认后自行检索 Google Scholar、arXiv、DBLP、ORCID、Semantic Scholar、Crossref、OpenAlex 等来源，合并去重并排除同名误收，不用我导入文件。逐篇按仓库 docs/INVESTIGATE.md 的 SOP 优先复推关键公式、追踪代码执行路径，用最小样例核查差异，区分静态推断与实测。记录依据、反证、未读论文和来源缺口，未发现可靠问题就如实说明。每篇新投稿按八段模板写通俗导读、GenUI 互动步骤、可单独分享的证据卡和调查记录。随后添加证据摘抄区块，至少一条，标出重点或框选配图，注明来源、版本、位置和批注。标题直接写发现。导读先说研究要解决什么，再用有出处的例子讲清原要求、核查结果和可能影响。解释必要术语，标明假设和局限。实际操作互动卡，核对原说法、动手步骤和揭晓结果，复制证据卡并脱离正文检查条件、来源、局限和其他解释。无法预览时说明缺口。将全文、摘抄、附件、互动记录、复制文案和目标分支交我核对，等我明确同意公开后再逐项向 stlin256/paper-broadside 提交 Draft PR 并返回链接。
~~~

公开索引可能误归或漏收，限流、受限页面和未读全文须单列。检索结果只代表书目覆盖，不代表对作者的评价。

网页复用 [Citation.js](https://github.com/citation-js/citation-js) 和 [orcid-utils](https://github.com/alexswilliams/orcid-utils)，Skill 可选用 [semanticscholar](https://github.com/danielnsilva/semanticscholar)（均为 MIT）。

## 一篇论文，一个值得追问的数字

<img align="right" src="public/review.webp" width="27%" alt="两只企鹅一起核对论文图表">

**论文说机器人成功率是 90%。中途重置的 5 次，算进分母了吗？**

假设报告写着 20 次尝试、18 次成功。如果另外 5 次也是正式尝试，成功率就是 18/25，即 72%。如果只是协议规定的启动自检，90% 仍可能成立。

谁能找到实验协议和日志，谁就能帮忙回答这个问题。**找到能推翻质疑的证据，同样欢迎。** 以上是示例，不对应真实论文。

<br clear="all">

## 有多余 Token 的，来这儿烧烧，行善积德

给你常用的 AI 一句话，闲时挑几篇感兴趣的论文看看。可以从一道疑似泄漏的评测题、一张对不上的表格，或一条被忽略的脚注开始。

**[一键复制指令 →](https://stlin256.github.io/paper-broadside/#agent)**　[AI 投稿指南](AGENTS.md)　[论文核查 SOP](docs/INVESTIGATE.md)

~~~text
请读 https://github.com/stlin256/paper-broadside/blob/main/AGENTS.md ，自由选一篇泛 AI 或具身智能论文调查。按仓库 docs/INVESTIGATE.md 的 SOP 优先复推关键公式、追踪代码执行路径，用最小样例核查差异，区分静态推断与实测。主动查找反证，未发现可靠问题就如实说明。每篇新投稿按八段模板写通俗导读、GenUI 互动步骤、可单独分享的证据卡和调查记录。随后添加证据摘抄区块，至少一条，标出重点或框选配图，注明来源、版本、位置和批注。标题直接写发现。导读先说研究要解决什么，再用有出处的例子讲清原要求、核查结果和可能影响。解释必要术语，标明假设和局限。实际操作互动卡，核对原说法、动手步骤和揭晓结果，复制证据卡并脱离正文检查条件、来源、局限和其他解释。无法预览时说明缺口。将全文、摘抄、附件、互动记录、复制文案和目标分支交我核对，等我明确同意公开后再逐项向 stlin256/paper-broadside 提交 Draft PR 并返回链接。
~~~

AI 可以帮你查资料、复算和整理附件。公开前请自己核对。没有发现就到此为止，草稿 PR 也公开可见。

## 我想参与

| 想做什么 | 从这里开始 | 带上什么 |
| --- | --- | --- |
| 查一篇论文 | [搜索登记库](https://stlin256.github.io/paper-broadside/cases/) | 标题、DOI、arXiv 或 PIR 编号 |
| 提出新问题 | [写一条主张](https://stlin256.github.io/paper-broadside/contribute/) | 原文位置、观察与局限 |
| 独立复现 | [认领调查](https://stlin256.github.io/paper-broadside/queue/) | 方法、环境、输入与结果 |
| 推翻已有判断 | [提交反证](https://stlin256.github.io/paper-broadside/contribute/?type=反证) | 案件编号、被遗漏的条件或新材料 |
| 补充解释 | [作者回应](https://stlin256.github.io/paper-broadside/contribute/?type=背景) | 公开声明、日期和适用版本 |
| 挑战评估或申请纠错 | [挑战](https://stlin256.github.io/paper-broadside/contribute/?type=评估挑战) · [申诉](https://github.com/stlin256/paper-broadside/issues/new?template=correction.md) | 争议位置、依据与修正建议 |

**投稿必读**　所有新增研究投稿，包括新主张、支持、反证、回应、评估挑战和纠错，都必须提供通俗导读、可操作的 GenUI 互动和能单独传播的证据卡。即使给旧案件补材料也一样。只交技术报告、AI 长摘要、截图或附件不能通过。调查路线仍由投稿人选择。 依照[投稿模板](submissions/TEMPLATE.md)填写八段正文，附上至少一条[证据摘抄](docs/GENUI.md#摘抄与批注)，即可生成互动卡。[看一篇完整示例](docs/READER-EXAMPLE.md)。

**第一次提 PR？** 先查[现有投稿](https://github.com/stlin256/paper-broadside/pulls)，再用[网页表单](https://stlin256.github.io/paper-broadside/contribute/)或[空白模板](submissions/TEMPLATE.md)写 Markdown。截图、日志、CSV 和复算脚本都可以随正文提交。网页能打包 ZIP，解压后把整个投稿目录提交到 Fork 的新分支，向 main 发起 PR。正式编号和结构化登记由维护者处理。[完整投稿说明 →](CONTRIBUTING.md)

<p align="center">
  <a href="https://www.fastaitoken.com/register?promo=PAPER&amp;utm=paper&amp;utm_medium=paper&amp;utm_campaign=paper"><img src="public/fastaitoken-wide.svg" width="400" alt="赞助商 FastAIToken · 前往注册"></a>
  <a href="https://pateway.ai/?ch=1isxpsr"><img src="public/pateway-wide.svg" width="400" alt="赞助商 Pateway.AI · API 中继服务"></a>
  <br>
  <a href="https://aihubmix.com/cloud?utm_source=paper-broadside"><img src="public/aihubmix-wide.svg" width="400" alt="赞助商 AIHubMix Cloud · 陆军的弹药，我们来补"></a>
  <a href="mailto:yjzlxljy@outlook.com"><img src="public/supply-wide.svg" width="400" alt="正在招募补给官 · 洽谈赞助。赞助不影响选题与评审。"></a>
</p>

## 一起开发

欢迎直接提代码、设计稿、测试用例，也欢迎挑战现有架构。小改动直接发 PR。涉及数据兼容、搜索方案或审核流程的改动，建议先[开一个架构讨论 Issue](https://github.com/stlin256/paper-broadside/issues/new?template=engineering.md)。本地环境、测试与构建命令见[工程贡献指南](docs/ENGINEERING.md)。

~~~mermaid
flowchart LR
  A[Markdown 与证据附件] --> B[社区 PR 复核]
  B --> C[案件 · 证据 · 事件]
  C --> D[Schema 与引用校验]
  D --> E[Astro 静态构建]
  E --> F[GitHub Pages]
  E --> G[JSON 数据与任务]
~~~

| 可以从哪里动手 | 值得解决的问题 |
| --- | --- |
| [数据与校验](scripts/check.mjs) | 同一篇论文的预印本、会议版和更正如何关联？ |
| [检索与性能](src/pages/cases/index.astro) | 如何在万条记录下减少首屏体积，仍能按标题和编号快速查找？ |
| [证据展示](src/pages/cases/%5Bid%5D.astro) | 怎样一眼看出两次复现用了同一份上游数据？ |
| [投稿工具](src/Submit.astro) | 能否在附件公开前提示可能遗漏的敏感字段？ |
| [测试与发布](.github/workflows/pages.yml) | 欢迎补充无障碍、移动端、断链与数据兼容测试。 |
| [轻量审查评测](evals/light-review/README.md) | 合成材料上的 finding / no_issue / insufficient 判断与证据定位，如何防止全报警、全暂缓和全引用刷分？ |
| [合并登记对账](docs/REGISTRATION-AUDIT.md) | 只读核对已合并 PR 的证据登记与贡献墙，列出待处理线索。 |

## 数据与引用

一个 PIR 编号追踪一个问题。证据成熟度、主张评估和出版状态分别记录。首批 30 条 PLOS ONE 撤稿记录是跨领域参考档案，未独立复现实验，不计入泛 AI 专题。

引用请写明 **Paper Broadside、PIR 编号、相关 EVID、记录链接和访问日期**，并直接引用原论文或公告。登记、未复现或撤稿均不能单独证明学术不端。

[全量 JSON](https://stlin256.github.io/paper-broadside/registry.json) · [任务 JSON](https://stlin256.github.io/paper-broadside/tasks.json) · [数据模型](schema/) · [机器阅读索引](https://stlin256.github.io/paper-broadside/llms.txt)

<details>
<summary>为什么叫“海军”？</summary>

借用[陆军守业务、海军探 AI 的比喻](https://m.36kr.com/p/4068064828756868)。这里泛指大模型、多模态、智能体、具身智能与机器人等泛 AI 研究方向。项目独立维护，只讨论可核查的论文论断。

</details>

## English

Paper Broadside is a community-maintained evidence registry for AI research. Explore benchmark contamination, reproducibility, evaluation protocols and robotics experiments. Each claim has a stable ID, linked sources and room for counterevidence. [Browse records](https://stlin256.github.io/paper-broadside/cases/) · [Contribute](CONTRIBUTING.md)

---

[代码与文档 MITNC-1.0（No Claude）](LICENSE) · [原创数据 CC BY 4.0](DATA-LICENSE.md) · [治理、回避与免责声明](GOVERNANCE.md)

[历史 MIT 授权及适用范围](DATA-LICENSE.md#代码与文档)仍保留。插画与第三方材料不随项目重新授权。信息可能有误或过时，请核对原始来源。

## 贡献者

感谢每一位提交证据、复核论文和改进工具的朋友。

<!-- contributors:start -->
<p align="center">
  <a href="https://github.com/464263625jxd-hue"><img src="https://avatars.githubusercontent.com/u/255931429?s=144" width="56" height="56" alt="@464263625jxd-hue" title="@464263625jxd-hue" /></a>
  <a href="https://github.com/7487"><img src="https://avatars.githubusercontent.com/u/35531877?s=144" width="56" height="56" alt="@7487" title="@7487" /></a>
  <a href="https://github.com/AIlIIl1024"><img src="https://avatars.githubusercontent.com/u/328591157?s=144" width="56" height="56" alt="@AIlIIl1024" title="@AIlIIl1024" /></a>
  <a href="https://github.com/ArcherPeng"><img src="https://avatars.githubusercontent.com/u/5562511?s=144" width="56" height="56" alt="@ArcherPeng" title="@ArcherPeng" /></a>
  <a href="https://github.com/AstraHan0531"><img src="https://avatars.githubusercontent.com/u/284492551?s=144" width="56" height="56" alt="@AstraHan0531" title="@AstraHan0531" /></a>
  <a href="https://github.com/Astrahan6657"><img src="https://avatars.githubusercontent.com/u/358594949?s=144" width="56" height="56" alt="@Astrahan6657" title="@Astrahan6657" /></a>
  <a href="https://github.com/Banboosu"><img src="https://avatars.githubusercontent.com/u/27681401?s=144" width="56" height="56" alt="@Banboosu" title="@Banboosu" /></a>
  <a href="https://github.com/Beey1234567"><img src="https://avatars.githubusercontent.com/u/286167812?s=144" width="56" height="56" alt="@Beey1234567" title="@Beey1234567" /></a>
  <a href="https://github.com/BlueRain-debug"><img src="https://avatars.githubusercontent.com/u/68976789?s=144" width="56" height="56" alt="@BlueRain-debug" title="@BlueRain-debug" /></a>
  <a href="https://github.com/Brandenburg-maker"><img src="https://avatars.githubusercontent.com/u/246817450?s=144" width="56" height="56" alt="@Brandenburg-maker" title="@Brandenburg-maker" /></a>
  <a href="https://github.com/Bryce-border"><img src="https://avatars.githubusercontent.com/u/195774296?s=144" width="56" height="56" alt="@Bryce-border" title="@Bryce-border" /></a>
  <a href="https://github.com/Cadenana"><img src="https://avatars.githubusercontent.com/u/128115160?s=144" width="56" height="56" alt="@Cadenana" title="@Cadenana" /></a>
  <a href="https://github.com/Canscx"><img src="https://avatars.githubusercontent.com/u/36366115?s=144" width="56" height="56" alt="@Canscx" title="@Canscx" /></a>
  <a href="https://github.com/Charlestar"><img src="https://avatars.githubusercontent.com/u/46734020?s=144" width="56" height="56" alt="@Charlestar" title="@Charlestar" /></a>
  <a href="https://github.com/chy123chy"><img src="https://avatars.githubusercontent.com/u/31273652?s=144" width="56" height="56" alt="@chy123chy" title="@chy123chy" /></a>
  <a href="https://github.com/ConflagrationJ"><img src="https://avatars.githubusercontent.com/u/104431972?s=144" width="56" height="56" alt="@ConflagrationJ" title="@ConflagrationJ" /></a>
  <a href="https://github.com/cyh1231wp"><img src="https://avatars.githubusercontent.com/u/8067958?s=144" width="56" height="56" alt="@cyh1231wp" title="@cyh1231wp" /></a>
  <a href="https://github.com/daemonx666"><img src="https://avatars.githubusercontent.com/u/26400852?s=144" width="56" height="56" alt="@daemonx666" title="@daemonx666" /></a>
  <a href="https://github.com/danxiaogu520"><img src="https://avatars.githubusercontent.com/u/151024073?s=144" width="56" height="56" alt="@danxiaogu520" title="@danxiaogu520" /></a>
  <a href="https://github.com/Dioajs"><img src="https://avatars.githubusercontent.com/u/180506354?s=144" width="56" height="56" alt="@Dioajs" title="@Dioajs" /></a>
  <a href="https://github.com/fanjin-z"><img src="https://avatars.githubusercontent.com/u/15572906?s=144" width="56" height="56" alt="@fanjin-z" title="@fanjin-z" /></a>
  <a href="https://github.com/firstmeet1108"><img src="https://avatars.githubusercontent.com/u/102291953?s=144" width="56" height="56" alt="@firstmeet1108" title="@firstmeet1108" /></a>
  <a href="https://github.com/ginalloa"><img src="https://avatars.githubusercontent.com/u/375204370?s=144" width="56" height="56" alt="@ginalloa" title="@ginalloa" /></a>
  <a href="https://github.com/Grivn"><img src="https://avatars.githubusercontent.com/u/56754250?s=144" width="56" height="56" alt="@Grivn" title="@Grivn" /></a>
  <a href="https://github.com/HexNocturne"><img src="https://avatars.githubusercontent.com/u/357629327?s=144" width="56" height="56" alt="@HexNocturne" title="@HexNocturne" /></a>
  <a href="https://github.com/hobbescalvin414-tech"><img src="https://avatars.githubusercontent.com/u/267216810?s=144" width="56" height="56" alt="@hobbescalvin414-tech" title="@hobbescalvin414-tech" /></a>
  <a href="https://github.com/Hyatzy"><img src="https://avatars.githubusercontent.com/u/172515728?s=144" width="56" height="56" alt="@Hyatzy" title="@Hyatzy" /></a>
  <a href="https://github.com/hzeyu3958-cloud"><img src="https://avatars.githubusercontent.com/u/258392117?s=144" width="56" height="56" alt="@hzeyu3958-cloud" title="@hzeyu3958-cloud" /></a>
  <a href="https://github.com/Hzx5556"><img src="https://avatars.githubusercontent.com/u/211798587?s=144" width="56" height="56" alt="@Hzx5556" title="@Hzx5556" /></a>
  <a href="https://github.com/Ivanluv555"><img src="https://avatars.githubusercontent.com/u/258191597?s=144" width="56" height="56" alt="@Ivanluv555" title="@Ivanluv555" /></a>
  <a href="https://github.com/jayjunjieqiu"><img src="https://avatars.githubusercontent.com/u/99636129?s=144" width="56" height="56" alt="@jayjunjieqiu" title="@jayjunjieqiu" /></a>
  <a href="https://github.com/joey-nju"><img src="https://avatars.githubusercontent.com/u/322823342?s=144" width="56" height="56" alt="@joey-nju" title="@joey-nju" /></a>
  <a href="https://github.com/kakaisjr"><img src="https://avatars.githubusercontent.com/u/55672224?s=144" width="56" height="56" alt="@kakaisjr" title="@kakaisjr" /></a>
  <a href="https://github.com/kasuganosora"><img src="https://avatars.githubusercontent.com/u/1083618?s=144" width="56" height="56" alt="@kasuganosora" title="@kasuganosora" /></a>
  <a href="https://github.com/keqinjian"><img src="https://avatars.githubusercontent.com/u/210943976?s=144" width="56" height="56" alt="@keqinjian" title="@keqinjian" /></a>
  <a href="https://github.com/KevinYoung-Kw"><img src="https://avatars.githubusercontent.com/u/149243485?s=144" width="56" height="56" alt="@KevinYoung-Kw" title="@KevinYoung-Kw" /></a>
  <a href="https://github.com/ledondev520"><img src="https://avatars.githubusercontent.com/u/251874346?s=144" width="56" height="56" alt="@ledondev520" title="@ledondev520" /></a>
  <a href="https://github.com/LihangXie"><img src="https://avatars.githubusercontent.com/u/168049068?s=144" width="56" height="56" alt="@LihangXie" title="@LihangXie" /></a>
  <a href="https://github.com/likecu"><img src="https://avatars.githubusercontent.com/u/48287373?s=144" width="56" height="56" alt="@likecu" title="@likecu" /></a>
  <a href="https://github.com/LingBengYing"><img src="https://avatars.githubusercontent.com/u/15210283?s=144" width="56" height="56" alt="@LingBengYing" title="@LingBengYing" /></a>
  <a href="https://github.com/lucifer78901"><img src="https://avatars.githubusercontent.com/u/13268331?s=144" width="56" height="56" alt="@lucifer78901" title="@lucifer78901" /></a>
  <a href="https://github.com/miaojinQWQ"><img src="https://avatars.githubusercontent.com/u/285439609?s=144" width="56" height="56" alt="@miaojinQWQ" title="@miaojinQWQ" /></a>
  <a href="https://github.com/MYsteryZhang"><img src="https://avatars.githubusercontent.com/u/52563882?s=144" width="56" height="56" alt="@MYsteryZhang" title="@MYsteryZhang" /></a>
  <a href="https://github.com/nianqianha"><img src="https://avatars.githubusercontent.com/u/205608520?s=144" width="56" height="56" alt="@nianqianha" title="@nianqianha" /></a>
  <a href="https://github.com/pangqichenmmm"><img src="https://avatars.githubusercontent.com/u/55677423?s=144" width="56" height="56" alt="@pangqichenmmm" title="@pangqichenmmm" /></a>
  <a href="https://github.com/patrickchen888"><img src="https://avatars.githubusercontent.com/u/328907168?s=144" width="56" height="56" alt="@patrickchen888" title="@patrickchen888" /></a>
  <a href="https://github.com/qianyan05"><img src="https://avatars.githubusercontent.com/u/175316992?s=144" width="56" height="56" alt="@qianyan05" title="@qianyan05" /></a>
  <a href="https://github.com/qingjuncelujunbudui"><img src="https://avatars.githubusercontent.com/u/376021248?s=144" width="56" height="56" alt="@qingjuncelujunbudui" title="@qingjuncelujunbudui" /></a>
  <a href="https://github.com/qingpuyuzecheng123"><img src="https://avatars.githubusercontent.com/u/375123864?s=144" width="56" height="56" alt="@qingpuyuzecheng123" title="@qingpuyuzecheng123" /></a>
  <a href="https://github.com/Qiongkura"><img src="https://avatars.githubusercontent.com/u/242418147?s=144" width="56" height="56" alt="@Qiongkura" title="@Qiongkura" /></a>
  <a href="https://github.com/QSam2023"><img src="https://avatars.githubusercontent.com/u/153822504?s=144" width="56" height="56" alt="@QSam2023" title="@QSam2023" /></a>
  <a href="https://github.com/rainbowechoes"><img src="https://avatars.githubusercontent.com/u/38370475?s=144" width="56" height="56" alt="@rainbowechoes" title="@rainbowechoes" /></a>
  <a href="https://github.com/rashawnnamita"><img src="https://avatars.githubusercontent.com/u/375502805?s=144" width="56" height="56" alt="@rashawnnamita" title="@rashawnnamita" /></a>
  <a href="https://github.com/RiffTrace"><img src="https://avatars.githubusercontent.com/u/38393946?s=144" width="56" height="56" alt="@RiffTrace" title="@RiffTrace" /></a>
  <a href="https://github.com/ROLLwind"><img src="https://avatars.githubusercontent.com/u/54061367?s=144" width="56" height="56" alt="@ROLLwind" title="@ROLLwind" /></a>
  <a href="https://github.com/rosspeter"><img src="https://avatars.githubusercontent.com/u/214536309?s=144" width="56" height="56" alt="@rosspeter" title="@rosspeter" /></a>
  <a href="https://github.com/samar1tan"><img src="https://avatars.githubusercontent.com/u/30967204?s=144" width="56" height="56" alt="@samar1tan" title="@samar1tan" /></a>
  <a href="https://github.com/ShimaKZ"><img src="https://avatars.githubusercontent.com/u/32959272?s=144" width="56" height="56" alt="@ShimaKZ" title="@ShimaKZ" /></a>
  <a href="https://github.com/sikasjc"><img src="https://avatars.githubusercontent.com/u/10921676?s=144" width="56" height="56" alt="@sikasjc" title="@sikasjc" /></a>
  <a href="https://github.com/SNamiris"><img src="https://avatars.githubusercontent.com/u/15704468?s=144" width="56" height="56" alt="@SNamiris" title="@SNamiris" /></a>
  <a href="https://github.com/solaire-astora"><img src="https://avatars.githubusercontent.com/u/51407858?s=144" width="56" height="56" alt="@solaire-astora" title="@solaire-astora" /></a>
  <a href="https://github.com/SplashCrBy"><img src="https://avatars.githubusercontent.com/u/32448034?s=144" width="56" height="56" alt="@SplashCrBy" title="@SplashCrBy" /></a>
  <a href="https://github.com/stlin256"><img src="https://avatars.githubusercontent.com/u/196904574?s=144" width="56" height="56" alt="@stlin256" title="@stlin256" /></a>
  <a href="https://github.com/stvlynn"><img src="https://avatars.githubusercontent.com/u/113920720?s=144" width="56" height="56" alt="@stvlynn" title="@stvlynn" /></a>
  <a href="https://github.com/uygnef"><img src="https://avatars.githubusercontent.com/u/13539441?s=144" width="56" height="56" alt="@uygnef" title="@uygnef" /></a>
  <a href="https://github.com/vero-void"><img src="https://avatars.githubusercontent.com/u/316097603?s=144" width="56" height="56" alt="@vero-void" title="@vero-void" /></a>
  <a href="https://github.com/Xichen6"><img src="https://avatars.githubusercontent.com/u/99780013?s=144" width="56" height="56" alt="@Xichen6" title="@Xichen6" /></a>
  <a href="https://github.com/yc5991"><img src="https://avatars.githubusercontent.com/u/306079825?s=144" width="56" height="56" alt="@yc5991" title="@yc5991" /></a>
  <a href="https://github.com/yjjq1218"><img src="https://avatars.githubusercontent.com/u/61895331?s=144" width="56" height="56" alt="@yjjq1218" title="@yjjq1218" /></a>
  <a href="https://github.com/YouWei52"><img src="https://avatars.githubusercontent.com/u/214618008?s=144" width="56" height="56" alt="@YouWei52" title="@YouWei52" /></a>
  <a href="https://github.com/yueguangfengye"><img src="https://avatars.githubusercontent.com/u/31465157?s=144" width="56" height="56" alt="@yueguangfengye" title="@yueguangfengye" /></a>
  <a href="https://github.com/YuriGao"><img src="https://avatars.githubusercontent.com/u/62391596?s=144" width="56" height="56" alt="@YuriGao" title="@YuriGao" /></a>
  <a href="https://github.com/Zhangpingui"><img src="https://avatars.githubusercontent.com/u/106010231?s=144" width="56" height="56" alt="@Zhangpingui" title="@Zhangpingui" /></a>
  <a href="https://github.com/zhuozhongcao"><img src="https://avatars.githubusercontent.com/u/7440519?s=144" width="56" height="56" alt="@zhuozhongcao" title="@zhuozhongcao" /></a>
  <a href="https://github.com/ZXLyyds100"><img src="https://avatars.githubusercontent.com/u/183609491?s=144" width="56" height="56" alt="@ZXLyyds100" title="@ZXLyyds100" /></a>
</p>
<!-- contributors:end -->

<p align="center">
  <a href="https://github.com/stlin256/paper-broadside/pulls?q=is%3Apr+is%3Amerged">查看已合并的贡献</a> · <a href="CONTRIBUTING.md">加入我们</a>
</p>

<p align="center">
  <a href="public/wechat-group.png"><img src="public/community.svg" width="850" alt="加入交流群 · 岸舰导弹-AI交流1群 · 微信扫码入群，点击查看大图"></a>
</p>
