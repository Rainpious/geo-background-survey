# 来源、版本与署名

报告模板、研究大纲、报告构建与校验、DEM 下载及制图脚本来自本次工作流的方法快照（2026-11-25）。便携版把路径改到包内，加入从点起步、通用路网与地形、独立交接和 LibreOffice 分页校验。模板中的 TwoHills 标识用于复现既有版式；对外出具报告时填写实际责任单位并使用获准的标识。矿业项目初评技术大纲的交易专项、后续航磁处理及个人协作配置独立于本包。

- Windows 私有 Python 使用 [CPython 3.13.14 官方发布页及原始源码](https://www.python.org/downloads/release/python-31314/)，原版嵌入 ZIP 内含许可证。
- [uv](https://github.com/astral-sh/uv/tree/0.9.13) 的官方 Windows 可执行文件按 `bootstrap/windows-x64.lock` 与 `windows-x64-sources.json` 记录的固定地址下载（或从离线介质读取），MIT/Apache 许可证随附。Python wheel 均为 PyPI 原版，含各自发行元数据和许可证；固定版本见 bootstrap/windows-x64.lock，原始文件和对应源码链接见 bootstrap/windows-x64-sources.json。[PyMuPDF 源码](https://github.com/pymupdf/PyMuPDF/tree/1.26.5) · [MuPDF 发布与源码](https://mupdf.com/releases)。
- 办公软件由接手机提供。安装 Writer 和验证导出的步骤见[安装说明](references/writer-setup.md)。
- 包内 [Noto Sans CJK SC](https://github.com/notofonts/noto-cjk/tree/main/Sans) 字体保留原始 OFL 许可证，供地图与接手机中文显示使用。
- 另行分发的大峡谷试用项目记录了 USGS 图幅、说明书、GIS、NPS、DEM 和 OSM 的资料来源。新项目按实际使用的原件记录发布者、版本、取得日期与使用条件。

