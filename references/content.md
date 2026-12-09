## 内容接口

写入JSON前按 [表达与编辑要求](survey.md) 完成取舍；构建器不会识别冗余、补足推理或验证事实。下文字数为排版参考，不是表达质量合格线。abstract组织整体判断及主要依据，judgments突出决策要点，scope说明适用范围，避免三个字段逐句重复。

UTF-8 JSON顶层字段如下。执行模型自行编写项目内容，构建器仅排版。不支持Markdown标记；换行使用段落块，不嵌入手工页码。

```json
{
  "meta": {
    "project": "某国 某金铜项目",
    "header": "某项目 初步技术评价",
    "title": "初步技术评价报告",
    "subtitle": "按本次用途填写，可省略",
    "report_type": "公开资料审阅初评",
    "cutoff_date": "2026-10-29",
    "date": "2026-10-29",
    "version": "v1.0",
    "author": "仅填写真实已知责任者，可省略"
  },
  "summary": {
    "abstract": "默认约300至450字的独立摘要，按内容调整，不重复堆砌风险标签。",
    "keywords": ["金铜项目", "矿产资源", "物探"],
    "judgments": ["项目定位及明确判断", "最优先核查事项", "证据边界"],
    "scope": "适用范围及本次未完成的独立验证"
  },
  "blocks": [
    {"type": "heading", "level": 1, "text": "1 评价依据与项目概况"},
    {"type": "heading", "level": 2, "text": "1.1 资料与检索范围"},
    {"type": "paragraph", "text": "有证据支持的完整论述。"},
    {"type": "source", "text": "来源：发布者 2026-10-13 资源公告，第2—5页", "url": "https://example.org/announcement.pdf"},
    {"type": "table", "caption": "表1 资源分类", "columns": ["类别", "吨位 Mt", "品位 g/t"], "widths_mm": [65, 45, 47], "rows": [["示例", "请用实际资料替换", "不得留占位符"]], "note": "明确计量及舍入说明。", "page_break_before": false},
    {"type": "heading", "level": 1, "text": "附录A 数字核查", "page_break_before": true},
    {"type": "paragraph", "text": "附录只在有实际内容时保留。"}
  ]
}
```

`meta`必需project、cutoff_date、date；其他默认值由构建器补充。`summary`必需abstract、judgments、scope。`heading`编号由作者写入text，不能跳级；正文一级章及附录会进入目录。paragraph可设`page_break_before`。table列宽总计不得超过157mm，省略时按各列内容估算；rows每行列数与columns一致。`note`可选。`source`的url可省略，但不能伪造。编号引用按 [引用规则](citations.md) 编写；文末先用一级heading写“参考文献”，再用`{"type":"reference","text":"[1] 发布者. 标题. 日期.","url":"已核实链接"}`逐项列出，text包含作者确定的编号，url可省略。原生支持image块，按下述接口及[图件规则](maps.md)编写，不再需要任务内临时扩展。

默认将辑要、摘要与核心判断控制在一页：摘要约300—450字，核心判断通常3条、每条约60—90字，scope一句话；长证据和技术论证放入正文，不能为压前置页而删除正文。若确需多页，避免第二页只有几行尾段。目录独立采用style-profile.json的toc配置，不继承正文段后；构建、导出与审计须使用同一配置。构建器会将估计可放入一页的中小表整体保持，超长表仍须视觉检查及人工续表处理。普通正文允许合理跨页，不应通过全篇段中不分页挤出大块留白。

推荐先使用资产模板`assets/report-template.docx`预览外观；它只含版式占位内容，不是评价答案。实际制作必须使用内容JSON重新构建，以免残留占位文字。使用`--profile`可传本任务的样式配置副本；不因单项任务修改共享默认配置。


## 报告品牌选择

任务样式配置可提供 `logo_path`（本地原图绝对路径）；省略时仍使用 `assets/logo.png`。宽度由 `logo_width_mm` 控制，保持原比例。本包附[报告系列默认 Logo](../assets/logo.png)，按实际出具单位和品牌授权使用。

## 图件接口

```json
{"type":"image","path":"figures/overview.png","width_mm":150,"caption":"图1 项目矿床与验证工程分布","note":"来源：[1，第3页，原图1]。标明披露年份、图示性质及影响解释的限定。","page_break_before":false}
```

path 使用相对于项目根目录的文件路径，图像格式须为python-docx可读取的PNG/JPEG等。caption及包含来源定位的note必填；width_mm默认150，不能超过157，按原比例插入。构建器拒绝无法与图题、图注一起放入正文页的过高图片，应调宽度或合理拆面板，并在导出后核查实际分页；不会自动裁图、编图号、代写解释或检查来源真实性。原PDF提取范围、渠道及处理另记项目现场。paragraph.text中的图号指代由作者与caption同步维护。
