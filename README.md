# 地质背景调查 skill

`geo-background-survey` 从一个坐标、航迹或矿权边界出发，组织 AI 助手定位、查找和核读地质资料，制作图件并交付中文 Word、PDF、来源台账和量测记录。适用于矿区公开资料背景调查和前期论证。

## 在 AI 助手中发起调查

1. 从 [v1.2.0 下载 ZIP](https://github.com/Rainpious/geo-background-survey/archive/refs/tags/v1.2.0.zip)，解压到助手能访问的可写位置。也可以克隆本仓库。保留 `SKILL.md` 和配套目录的相对位置。
2. 在能读写该目录、访问资料网站并执行本地命令的助手中打开工作区。把 skill 目录和输入附件提供给助手，指出 `SKILL.md` 的位置。
3. 复制下方任务，替换坐标和用途。若提供航迹或矿权拐点，请附上原文件，写明坐标系、点位顺序和调查用途。

~~~text
请先读取我提供的地质背景调查 skill 目录中的 SKILL.md，按其流程开展调查。

目标：经度 118.26、纬度 25.81（WGS84）。请将其作为示例定位点。
用途：公开资料地质背景调查。先确认坐标、研究范围和所需图幅，
再查找并保存可取得的原始地质资料，制作适用图件，并注明资料缺口。

交付中文 Word、PDF、来源台账、图件和量测记录。
每条关键判断给出可回查的来源及页码、图号或表号。
遇到会改变位置或范围的坐标歧义，请先向我确认。
~~~

示例点用于熟悉操作。做实际项目时，按真实坐标、数据类型和调查目的填写。收到第一轮结果后，先核对位置和调查范围。验收时，从报告挑一条关键判断，回到台账找对应页图、原件及适用范围。完整流程见 [SKILL.md](SKILL.md)，成稿核查见 [验收说明](references/review.md)。

## 依赖和环境

| 组件 | 作用 |
| --- | --- |
| 能访问文件、网络和命令行的 AI 助手 | 按调查规则查资料、读原件、登记证据并撰写内容。 |
| Python 3.11–3.13，64 位 | 执行定位、制图、报告构建及核查脚本。Windows x64 的启动脚本可准备独立的 Python 3.13.14 环境。 |
| [requirements.txt](requirements.txt) | 固定 NumPy、Matplotlib、Rasterio、PyProj、Shapely、Pillow、python-docx 和 PyMuPDF 的版本。Windows 启动器所用的固定包和校验值见 [bootstrap](bootstrap)。 |
| 已安装并可运行的桌面 Word 或 LibreOffice Writer | 在报告生成后更新目录并导出 PDF。仅出 DOCX 草稿时可以使用 `--docx-only`。 |
| 已安装的中文字体 | 渲染中文图件与报告。地图脚本支持用 `GEO_FONT` 指定字体文件。 |

### Windows x64

在解压后的目录打开 PowerShell。第一次运行会准备 `.runtime`，通过官方来源下载并校验固定依赖。有配套离线介质时，可在同一个窗口设置 `$env:GEO_MEDIA`，指向包含 `uv.exe` 和 `windows-x64/wheels/` 的目录。

~~~powershell
.\run.cmd doctor
.\run.cmd start --point 118.26 25.81 --crs EPSG:4326 --project work/site01
~~~

`doctor` 检查 Python 依赖和办公软件的可发现状态。`start` 在独立项目目录写入原始坐标、检索范围、调查计划及台账。接下来由助手保存原件、填写台账和 `author/content.json`。待调查与核查完成后，再执行报告命令。

~~~powershell
# 桌面 Word
.\run.cmd report --project work/site01 --renderer word

# LibreOffice Writer
.\run.cmd report --project work/site01 --renderer libreoffice
~~~

Writer 安装在自定义位置时，在同一 PowerShell 窗口设置 `$env:GEO_SOFFICE` 为实际 `soffice.exe` 路径。Word 和 Writer 的安装及导出检查见 [Writer 导出说明](references/writer-setup.md)。

### macOS、Linux 或使用自己的 Python

在仓库目录执行以下命令。使用已有 Python 的 Windows 环境时，创建虚拟环境后执行 `.\.venv\Scripts\python.exe` 运行对应命令。

~~~bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python workflow.py doctor
.venv/bin/python workflow.py start --point 118.26 25.81 --crs EPSG:4326 --project work/site01
# 完成调查、台账和正文后导出
.venv/bin/python workflow.py report --project work/site01 --renderer libreoffice
~~~

### 常用输入和配置

- CSV 使用 UTF-8，表头为 `x,y`。经纬度填经度、纬度，投影坐标填东坐标、北坐标并注明实际 CRS。
- 使用 `start --csv 文件路径 --crs 坐标系 --geometry points|line|boundary --project 新目录`。独立点用 `points`，按顺序排列的单条航迹用 `line`，单一围合边界用 `boundary`。项目目录须为空。
- 若地图或 PDF 中文显示异常，给 `GEO_FONT` 一个本地中文字体文件路径。地图字体配置见 [制图说明](references/maps.md)。
- 默认报告模板带有 TwoHills 标识。对外出具报告时，填写实际责任单位，并用获准的标识。资源与第三方依赖见 [THIRD-PARTY.md](THIRD-PARTY.md)。

## 核对成果

`originals/` 保存输入和取得的原件，`records/` 保存计划、检索和证据台账。完成导出后，到项目 `delivery/` 下最新版本目录检查 `report.docx`、`report.pdf` 和 `qa/review.json`。图件和原件的回查位置随项目一起保留。

如只拿到题录、图幅目录或邻区成果，在台账记录实际取得的层级，并说明哪些判断还需原件支持。公开发布包包含技能流程、工具和模板。试用项目数据另行取得。

用已配置的 Python 运行 `python tools/verify_package.py`，可以核对发布包内文件的校验和。
