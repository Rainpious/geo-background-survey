"""Build a report from independently authored JSON; no project facts embedded."""
import argparse
import json
import math
import unicodedata
from pathlib import Path
from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.section import WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT = Path(__file__).resolve().parents[1]


def el(tag, **attrs):
    e = OxmlElement('w:' + tag)
    for k, v in attrs.items():
        e.set(qn('w:' + k), str(v))
    return e


def font(run, name, size, bold=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    pr = run._element.get_or_add_rPr()
    rf = pr.find(qn('w:rFonts'))
    for a in ('asciiTheme', 'hAnsiTheme', 'eastAsiaTheme', 'cstheme'):
        rf.attrib.pop(qn('w:' + a), None)
    for a in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
        rf.set(qn('w:' + a), name)


def field(p, instruction, fallback=''):
    f = el('fldSimple', instr=instruction)
    r = el('r'); t = el('t'); t.text = fallback; r.append(t); f.append(r)
    p._p.append(f)


def page_number(section, fmt, start=1):
    pr = section._sectPr
    old = pr.find(qn('w:pgNumType'))
    if old is not None:
        pr.remove(old)
    pr.append(el('pgNumType', fmt=fmt, start=start))


def build(content, output, profile=None):
    cfg = json.loads(Path(profile or ROOT/'assets/style-profile.json').read_text(encoding='utf-8-sig'))
    m = content['meta']; s = content['summary']; blocks = content['blocks']
    for key in ('project', 'date', 'cutoff_date'):
        if not m.get(key):
            raise ValueError('Missing meta.' + key)
    for key in ('abstract', 'judgments', 'scope'):
        if not s.get(key):
            raise ValueError('Missing summary.' + key)
    d = Document(); points = cfg['points']; names = cfg['fonts']; sp = cfg['spacing_pt']
    title = m.get('title', '初步技术评价报告')
    subtitle = m.get('subtitle', '')
    version = m.get('version', 'v1.0')
    report_type = m.get('report_type', '公开资料审阅初评')
    normal = d.styles['Normal']
    normal.font.name = names['body']; normal.font.size = Pt(points['body'])
    normal._element.get_or_add_rPr().append(el('rFonts', ascii=names['body'], hAnsi=names['body'], eastAsia=names['body'], cs=names['body']))
    normal.paragraph_format.line_spacing = Pt(sp['body_line'])
    normal.paragraph_format.space_after = Pt(sp['body_after'])
    normal.paragraph_format.first_line_indent = Pt(points['body']*2)
    normal.paragraph_format.widow_control = True
    normal.paragraph_format.keep_together = False
    normal.paragraph_format.keep_with_next = False
    normal._element.get_or_add_pPr().append(el('snapToGrid',val='0'))
    for name, size in [('Title', points['title']), ('Heading 1', points['h1']), ('Heading 2', points['h2']), ('Heading 3', points['h3'])]:
        st = d.styles[name]; st.font.size = Pt(size); st.font.name = names['heading']
        for border in st.element.xpath('./w:pPr/w:pBdr'):
            border.getparent().remove(border)
        st.paragraph_format.first_line_indent = Pt(0)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.keep_together = True
        st.paragraph_format.page_break_before = False
    toc_cfg=cfg['toc']
    for level in (1,2):
        name='toc '+str(level)
        st=d.styles[name] if name in d.styles else d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        st.element.attrib.pop(qn('w:customStyle'),None)
        st.base_style=normal;st.font.name=toc_cfg['font'];st.font.size=Pt(toc_cfg['size_pt'])
        st.paragraph_format.line_spacing=Pt(toc_cfg['line_pt'])
        st.paragraph_format.space_before=Pt(toc_cfg['chapter_before_pt'] if level==1 else 0);st.paragraph_format.space_after=Pt(0)
        st.paragraph_format.first_line_indent=Pt(0)
        st.paragraph_format.left_indent=Pt(0 if level==1 else toc_cfg['section_indent_pt'])
        st.paragraph_format.right_indent=Pt(0)
        st.paragraph_format.page_break_before=False
        st.paragraph_format.keep_together=True
        st.paragraph_format.keep_with_next=False
    def setup(section, header=True):
        grid=section._sectPr.find(qn('w:docGrid'))
        if grid is None:
            grid=el('docGrid');section._sectPr.append(grid)
        grid.set(qn('w:type'),'default')
        section.page_width, section.page_height = [Mm(x) for x in cfg['page_mm']]
        for key, val in cfg['margins_mm'].items():
            setattr(section, key+'_margin', Mm(val))
        section.header_distance = Mm(cfg['header_mm']); section.footer_distance = Mm(cfg['footer_mm'])
        section.header.is_linked_to_previous = False; section.footer.is_linked_to_previous = False
        hp = section.header.paragraphs[0]
        hp.paragraph_format.first_line_indent = Pt(0); hp.paragraph_format.space_after = Pt(0)
        hp.paragraph_format.tab_stops.add_tab_stop(Mm(70))
        hb=el('pBdr');hb.append(el('bottom',val='single',sz='4',space='5',color='D9E2EC'));hp._p.get_or_add_pPr().append(hb)
        hp.add_run().add_picture(str(Path(cfg.get('logo_path', ROOT/'assets/logo.png'))), width=Mm(cfg['logo_width_mm']))
        if header:
            font(hp.add_run('\t'+m.get('header', m['project']+' 初步技术评价')), names['body'], points['header'])
        fp = section.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.paragraph_format.first_line_indent = Pt(0)
        fp.paragraph_format.space_after = Pt(0)
        return fp
    def para(text, size=None, face=None, center=False, before=0, after=None, indent=True, style=None, bold=False):
        p = d.add_paragraph(style=style)
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(sp['body_after'] if after is None else after)
        p.paragraph_format.first_line_indent = Pt(points['body']*2 if indent else 0)
        p.paragraph_format.keep_with_next = False
        if center: p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        font(p.add_run(text), face or names['body'], size or points['body'], bold)
        return p
    def front_heading(text):
        p=para(text, points['front_heading'], names['heading'], before=14, after=12, indent=False)
        p.paragraph_format.keep_with_next=True
        return p

    setup(d.sections[0], False)
    p=para(m['project'], points['subtitle'], names['cover'], center=True, before=75, after=75, indent=False)
    p.paragraph_format.line_spacing=Pt(28)
    p=para(title, points['title'], names['heading'], center=True, after=30, indent=False, style='Title')
    p.paragraph_format.line_spacing=Pt(32)
    p=para(subtitle, points['subtitle'], names['cover'], center=True, after=28, indent=False)
    p.paragraph_format.line_spacing=Pt(26)
    para(report_type, points['cover_other'], names['cover'], center=True, after=0, indent=False)
    para('资料截止日期  '+m['cutoff_date'], points['cover_other'], names['cover'], center=True, before=170, after=8, indent=False)
    para('编制日期  '+m['date'], points['cover_other'], names['cover'], center=True, after=8, indent=False)
    para('版本  '+version, points['cover_other'], names['cover'], center=True, after=0, indent=False)
    if m.get('author'):
        para(m['author'], points['cover_other'], names['cover'], center=True, after=0, indent=False)

    sec=d.add_section(WD_SECTION_START.NEW_PAGE); fp=setup(sec); page_number(sec, 'upperRoman'); field(fp,' PAGE ', 'I')
    front_heading('报告辑要与核心判断')
    para('报告名称：'+m['project']+title, indent=False)
    para('评价类型：'+report_type+'  ｜  查询日期：'+m['cutoff_date']+'  ｜  版本：'+version, indent=False)
    p=para('总页数：', indent=False); field(p, ' NUMPAGES ', '待更新')
    front_heading('摘要'); para(s['abstract'])
    para('关键词：'+'；'.join(s.get('keywords',[])), indent=False)
    p=para('核心判断',points['h2'], names['heading'], before=14, after=8, indent=False);p.paragraph_format.keep_with_next=True
    for item in s['judgments']: para(item, indent=False)
    para('适用范围：'+s['scope'], indent=False)
    p=front_heading('目次'); p.paragraph_format.page_break_before=True
    p.paragraph_format.space_before=Pt(toc_cfg['title_before_pt'])
    p.paragraph_format.space_after=Pt(toc_cfg['title_after_pt'])
    p=d.add_paragraph(); p.paragraph_format.first_line_indent=Pt(0)
    field(p, ' TOC \\o "1-2" \\h \\z \\u ', '目录待导出时更新')
    sec=d.add_section(WD_SECTION_START.NEW_PAGE); fp=setup(sec); page_number(sec,'decimal');field(fp,' PAGE ','1')

    lastlevel=0
    for b in blocks:
        typ=b['type']
        if typ=='heading':
            lev=int(b.get('level',1))
            if lev not in (1,2,3) or lev>lastlevel+1:
                raise ValueError('Heading level jumps: '+b['text'])
            lastlevel=lev
            p=d.add_paragraph(style='Heading '+str(lev));font(p.add_run(b['text']),names['heading'],points['h'+str(lev)])
            p.paragraph_format.space_before=Pt(sp['h1_before'] if lev==1 else sp['h2_before'])
            p.paragraph_format.space_after=Pt(sp['h1_after'] if lev==1 else sp['h2_after'])
            p.paragraph_format.line_spacing=Pt(24 if lev==1 else 22)
            p.paragraph_format.page_break_before=b.get('page_break_before',False)
        elif typ=='paragraph':
            p=para(b['text']);p.paragraph_format.page_break_before=b.get('page_break_before',False)
        elif typ=='image':
            from docx.image.image import Image as DocxImage
            path=Path(b['path'])
            if not path.is_file():raise ValueError('Image file not found: '+str(path))
            if not b.get('caption') or not b.get('note'):
                raise ValueError('Image requires caption and source/limitation note')
            width=float(b.get('width_mm',150))
            if not math.isfinite(width) or not 0<width<=157:
                raise ValueError('Image width must be within 157mm')
            im=DocxImage.from_file(str(path))
            available_height=cfg['page_mm'][1]-cfg['margins_mm']['top']-cfg['margins_mm']['bottom']
            if width*im.px_height/im.px_width>available_height-35:
                raise ValueError('Image too tall with caption/note; reduce width or split panels')
            p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            pf=p.paragraph_format;pf.first_line_indent=Pt(0);pf.line_spacing=1.0
            pf.space_before=Pt(8);pf.space_after=Pt(6);pf.keep_with_next=True
            pf.page_break_before=b.get('page_break_before',False)
            shape = p.add_run().add_picture(str(path),width=Mm(width))
            if b.get('figure_id'):
                shape._inline.docPr.set('descr', 'geo-report:' + b['figure_id'])
            cp=para(b['caption'],points['caption'],names['heading'],center=True,after=6,indent=False)
            cp.paragraph_format.line_spacing=Pt(15);cp.paragraph_format.keep_with_next=True
            cp.paragraph_format.keep_together=True
            np=para(b['note'],points['source'],after=6,indent=False)
            np.paragraph_format.line_spacing=Pt(15);np.paragraph_format.keep_together=True
        elif typ=='reference':
            p=para(b['text'],points['source'],indent=False,after=5)
            p.paragraph_format.left_indent=Pt(18)
            p.paragraph_format.first_line_indent=Pt(-18)
            p.paragraph_format.line_spacing=Pt(15)
            p.paragraph_format.keep_together=True
            if b.get('url'):
                link=OxmlElement('w:hyperlink');link.set(qn('r:id'),p.part.relate_to(b['url'],RT.HYPERLINK,is_external=True))
                rr=el('r');rp=el('rPr');rp.append(el('rFonts',ascii=names['body'],hAnsi=names['body'],eastAsia=names['body']));rp.append(el('sz',val=int(points['source']*2)));rr.append(rp)
                tt=el('t');tt.text='（原文链接）';rr.append(tt);link.append(rr);p._p.append(link)
        elif typ=='source':
            previous=d.element.body[-2] if len(d.element.body)>1 else None
            if previous is not None and previous.tag==qn('w:p'):
                previous.get_or_add_pPr().append(el('keepNext'))
            p=para('',points['source'],indent=False)
            if b.get('url'):
                link=OxmlElement('w:hyperlink'); link.set(qn('r:id'),p.part.relate_to(b['url'],RT.HYPERLINK,is_external=True))
                rr=el('r');rp=el('rPr');rp.append(el('rFonts',ascii=names['body'],hAnsi=names['body'],eastAsia=names['body']));rp.append(el('sz',val=int(points['source']*2)));rr.append(rp)
                tt=el('t');tt.text=b['text']+'（点击查看原披露）';rr.append(tt);link.append(rr);p._p.append(link)
            else:font(p.add_run(b['text']),names['body'],points['source'])
        elif typ=='table':
            cols=b['columns'];rows=b['rows']
            if not cols or any(len(row)!=len(cols) for row in rows):raise ValueError('Table column mismatch')
            widths=b.get('widths_mm')
            if widths is None:
                weights=[max(len(str(row[j])) for row in [cols]+rows)**.5 for j in range(len(cols))]
                widths=[157*w/sum(weights) for w in weights]
            if len(widths)!=len(cols) or sum(widths)>157.1:raise ValueError('Table wider than text area')
            cp=para(b['caption'],points['caption'],names['heading'],center=True,before=8,after=6,indent=False)
            cp.paragraph_format.keep_with_next=True;cp.paragraph_format.page_break_before=b.get('page_break_before',False)
            t=d.add_table(rows=1, cols=len(cols))
            t.autofit=b.get('widths_mm') is None
            pr=t._tbl.tblPr
            borders=el('tblBorders')
            for side in ('top','bottom'):borders.append(el(side,val='single',sz='6',color=cfg['table_rule_color']))
            for side in ('left','right','insideH','insideV'):borders.append(el(side,val='nil'))
            pr.append(borders)
            margins=el('tblCellMar')
            for side,value in [('top',65),('bottom',65),('left',80),('right',80)]:margins.append(el(side,w=value,type='dxa'))
            pr.append(margins)
            for col,width in zip(t.columns,widths):col.width=Mm(width)
            def text_units(text):
                return sum(1 if unicodedata.east_asian_width(c) in ('W','F') else .55 for c in str(text))
            estimated_height=sum(max(max(1,math.ceil(text_units(text)*points['table']/(widths[ci]*2.835-8))) for ci,text in enumerate(data))*sp['table_line']+7 for data in [cols]+rows)
            keep_table=estimated_height<=500
            for ri,data in enumerate([cols]+rows):
                row=t.rows[0] if ri==0 else t.add_row();row._tr.get_or_add_trPr().append(el('cantSplit'))
                if ri==0:row._tr.get_or_add_trPr().append(el('tblHeader'))
                for ci,(c,text) in enumerate(zip(row.cells,data)):
                    c.width=Mm(widths[ci]);c.vertical_alignment=1
                    if ri==0:
                        c._tc.get_or_add_tcPr().append(el('shd',fill=cfg['table_header_fill']))
                        cb=el('tcBorders');cb.append(el('bottom',val='single',sz='4',color=cfg['table_rule_color']));c._tc.get_or_add_tcPr().append(cb)
                    p=c.paragraphs[0];p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=Pt(sp['table_line'])
                    p.paragraph_format.keep_with_next=keep_table and (ri<len(rows) or bool(b.get('note')))
                    font(p.add_run(str(text)),names['body'],points['table'],ri==0)
            if b.get('note'):para(b['note'],points['source'],indent=False)
        else:raise ValueError('Unknown block '+typ)
    d.core_properties.title=m['project']+title;d.core_properties.author=m.get('author','');d.core_properties.subject=subtitle
    d.settings.element.append(el('updateFields',val='true'))
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);d.save(output)
    return output


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--content',required=True);ap.add_argument('--out',required=True);ap.add_argument('--profile');a=ap.parse_args()
    print(build(json.loads(Path(a.content).read_text(encoding='utf-8-sig')),a.out,a.profile))
