---
name: geo-background-survey
display_name: 地质背景调查（按坐标出中文报告）
display_name_en: Geological Background Survey from Coordinates
description: 从坐标、航迹或边界拐点出发查明矿区地质背景，搜集地物化遥资料，制作图件，交付可追溯的中文 Word 与 PDF 报告及来源台账。涉及坐标定位、地质图幅、资料检索、证据引用、四阶段验收时使用。
description_zh: 从坐标、航迹或边界拐点出发查明矿区地质背景，搜集地物化遥资料，制作图件，交付可追溯的中文 Word 与 PDF 报告及来源台账。涉及坐标定位、地质图幅、资料检索、证据引用、四阶段验收时使用。
description_en: Given coordinates, a survey track or boundary vertices, investigate the geological setting of a mining area, collect locatable geological/geophysical/geochemical/remote-sensing sources, build traceable maps, and deliver a Chinese Word and PDF report with an evidence ledger.
examples_zh:
  - "给出坐标 118.26 25.81，做一份矿区地质背景调查报告"
  - "只有一条航迹或几个边界拐点，帮我定研究范围并出交通位置图"
  - "把已有地质图和物化探资料整理成带来源台账和核查记录的报告"
examples_en:
  - "Investigate the geological background around 118.26E 25.81N"
  - "I only have a survey track or boundary vertices - determine the study area and make a location map"
  - "Turn existing geological maps and geochemical data into a sourced, cross-checked report"
version: 1.2.0
author: "rainpious"
---
# 从坐标开展地质背景调查

1. **定位并计划。** 打开[启动说明](README.md)，用 start 保存原坐标、坐标假设和实物图层。记录县乡或对应行政单元的依据，据地质图幅四至选幅。单点为定位点，成组点先分清样点、测线或界址；未指定 CRS 的十进制度作暂定 WGS84 并留痕。坐标带号、顺序、东西经或边界归属可致实质移位时，先解决歧义。按[13 模块大纲](references/technical-outline.md)填 records/plan.csv，先写每个适用模块要回答的问题、原始渠道、所需图表、负责人。早期背景项目可把不适用模块标记并说明。
2. **分头找源。** 主查与第二位研究者均从坐标和计划开始，首轮独立收集。单 agent 无第二执行者时记录实际条件。按[资料渠道与检索式](references/sources.md)从所在国地调机构、矿权登记、论文及其附录向外追索，保存原文件、网页和目录响应。在 records/search.csv 记实际检索；sources.csv 给每份原件唯一编号；uses.csv 按页图、样号或图层把同一原件连到多个问题。参见[调查与解释](references/survey.md)。
3. **套核并制图。** 从原件建立地质、历史权界、物化探、遥感和水系等适用图层。至少先做交通位置和地形的查资与可用性判断，再按任务实际制作。把直接量测、图读位置和地质推断分开；据[空间核查与制图](references/maps.md)写 measurements.csv、图件来源及不确定度。按证据排定需补的原件和关闭条件。
4. **写报告和交付。** 按[报告内容接口](references/content.md)和[引用方法](references/citations.md)组织 author/content.json。建立“关键判断 → 来源号与页图/字段 → 图表或复算文件”的对应。在原始点位没有矿权身份时，封面用地名或坐标目标命名。报告回答本区有什么依据、只有哪些区域类比、哪些结论受现有材料限制、下一步要取哪件原件。调用 report 成图文合一的 Word 与 PDF，按[四阶段验收](references/review.md)核对；独立结论由真正未参与相应工作的审阅人给出。交回报告及配套资料。


分工、覆盖深度与停止条件沿用[原调查与结构方法](references/research.md)。选图、跨节复用参考[从原文选取图表](references/figure-reading.md)，逐小节及图文签收见[详细验收项](references/checks.md)。

## 编写、排版和审稿查哪份规范

| 环节 | 查阅顺序与用途 |
|---|---|
| 编写正文 | 先读[《表达与编辑要求》](references/editorial.md)。逐章明确要回答的问题，用原图、原表或量测结果支撑判断，再按[引用规则](references/citations.md)标到页、图、表或字段。 |
| Word 排版 | 先按[《排版规范及来源边界》](references/layout.md)定封面、页边距、标题层级、目录及图文分页，再按[《Word 共享排版》](references/word-layout.md)处理数据表列宽、跨页表头，以及地图的指北针和图形比例尺。 |
| 审稿与签收 | 先按[《表达与编辑要求》](references/editorial.md)通读并回查关键判断，再按[《排版规范及来源边界》](references/layout.md)逐页核对交付版 PDF，并按[《Word 共享排版》](references/word-layout.md)复核数据表及地图。把问题页码、修改和复核结果记入[验收清单](references/checks.md)对应环节。 |

表中链接打开便携查阅版，脚本示例从解压后的包根目录运行。逐字核对时可直接打开三份 UTF-8 原文：[《表达与编辑要求》原文](standards-original/表达与编辑要求.txt)、[《排版规范及来源边界》原文](standards-original/排版规范及来源边界.txt)、[《Word 共享排版》原文](standards-original/Word 共享排版.txt)。原文保留编制时的盘符及历史出处。

## 转交航磁解译

随已验收的背景报告交付所用地质原图和图例、图读或配准的接触段、坐标系、比例尺与定位精度，以及来源台账中的页图号。分别标出测区内的直接观测和区域参考资料。取得原始航磁 CSV 后，从「航磁解译与报告编制」技能继续。

Windows 默认调用本机桌面 Word 导出。没有 Word 时按[Writer 安装与导出](references/writer-setup.md)配置，并在 report 命令后加 `--renderer libreoffice`。

## 首次运行

Windows x64，在本技能目录执行 `run.cmd doctor`。缺少 `.runtime` 时自动调用 `setup.ps1` 建立本阶段环境，两种介质任选：

- **联网安装**（默认）：按 `bootstrap/windows-x64-sources.json` 的固定官方地址下载 CPython 3.13.14 与 24 个锁定依赖，逐个校验 SHA256，约 125 MB，仅首次。
- **离线介质**：有随包分发的离线介质目录时，设 `$env:GEO_MEDIA = '<介质目录>'`，从本地安装，不联网。

中文字体按「包内 `fonts/` → 离线介质 → 系统字体（微软雅黑、黑体、宋体、思源）」回退。都没有时运行 `python tools/fetch_font.py` 下载思源黑体，或设 `$env:GEO_FONT` 指向任一字体文件。

导出 PDF 默认用本机桌面 Word；没有 Word 时按[Writer 安装与导出](references/writer-setup.md)配置 LibreOffice Writer，并在 report 命令后加 `--renderer libreoffice`。
