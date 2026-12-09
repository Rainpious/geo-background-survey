"""Series-layout preflight + PDF renders; headings do not prove content coverage."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from docx import Document
from docx.text.run import Run
from docx.oxml.ns import qn
import pymupdf
from PIL import Image, ImageDraw


def effective_size(run, paragraph):
    if run.font.size is not None:return run.font.size.pt
    st=paragraph.style
    while st is not None:
        if st.font.size is not None:return st.font.size.pt
        st=st.base_style
    return None


def effective_face(run, paragraph):
    st=paragraph.style;properties=[run._element.find(qn('w:rPr'))]
    while st is not None:
        properties.append(st.element.find(qn('w:rPr')));st=st.base_style
    for pr in properties:
        if pr is not None:
            rf=pr.find(qn('w:rFonts'))
            if rf is not None and rf.get(qn('w:eastAsia')):return rf.get(qn('w:eastAsia'))
    return None


def effective_paragraph_property(paragraph, name):
    value=getattr(paragraph.paragraph_format,name)
    st=paragraph.style
    while value is None and st is not None:
        value=getattr(st.paragraph_format,name);st=st.base_style
    return value


def figure_bindings(document, content_path, page_texts):
    """Check the image paragraph followed by its caption, as emitted by build_report."""
    blocks = json.loads(Path(content_path).read_text(encoding='utf-8-sig'))['blocks']
    expected = [block for block in blocks if block['type'] == 'image']
    embedded = []
    for drawing in document.element.body.xpath('.//w:drawing'):
        paragraph = drawing.xpath('ancestor::w:p[1]')[0]
        next_element = paragraph.getnext()
        caption = ''
        if next_element is not None and next_element.tag == qn('w:p'):
            caption = ''.join(next_element.xpath('.//w:t/text()'))
        images = drawing.xpath('.//a:blip/@r:embed')
        digest = None
        if len(images) == 1 and images[0] in document.part.related_parts:
            digest = hashlib.sha256(document.part.related_parts[images[0]].blob).hexdigest()
        embedded.append((caption, digest))

    rows = []
    normalized_pages = [''.join(text.split()) for text in page_texts]
    for index in range(max(len(expected), len(embedded))):
        block = expected[index] if index < len(expected) else {}
        caption = block.get('caption')
        path = Path(block['path']) if block.get('path') else None
        source_hash = hashlib.sha256(path.read_bytes()).hexdigest() if path and path.is_file() else None
        actual_caption, actual_hash = embedded[index] if index < len(embedded) else (None, None)
        rows.append({
            'caption': caption, 'source': str(path) if path else None, 'source_sha256': source_hash,
            'docx_caption': actual_caption, 'docx_sha256': actual_hash,
            'match': bool(caption and source_hash and caption == actual_caption and source_hash == actual_hash),
            'pdf_caption_pages': [i for i, text in enumerate(normalized_pages, 1)
                                  if caption and ''.join(caption.split()) in text],
        })
    return rows


def audit(docx, pdf, out, profile=None, content=None, fixed_toc=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);d=Document(docx)
    cfg=json.loads(Path(profile or Path(__file__).resolve().parents[1]/'assets/style-profile.json').read_text(encoding='utf-8-sig'))
    toc_cfg=cfg['toc']
    checks=[]
    def check(name, ok, detail):checks.append({'item':name,'pass':bool(ok),'detail':detail})
    for i,s in enumerate(d.sections):
        check(f'section_{i}_geometry',abs(s.page_width.mm-210)<.1 and abs(s.page_height.mm-297)<.1 and all(abs(a-b)<.1 for a,b in zip([s.top_margin.mm,s.bottom_margin.mm,s.left_margin.mm,s.right_margin.mm],[42,25,28,25])),
              {'page_mm':[s.page_width.mm,s.page_height.mm],'margins_mm':[s.top_margin.mm,s.bottom_margin.mm,s.left_margin.mm,s.right_margin.mm]})
    headings=[]
    for p in d.paragraphs:
        if p.style.name.lower().startswith('heading '):
            lev=int(p.style.name.split()[-1]);sizes=[effective_size(r,p) for r in p.runs if r.text.strip()]
            headings.append({'text':p.text,'level':lev,'points':sizes})
            check('heading_size',all(x=={1:16,2:14,3:12}[lev] for x in sizes) and bool(sizes),headings[-1])
    titles=[p for p in d.paragraphs if p.style.name=='Title']
    check('cover_title_22pt',bool(titles) and all(effective_size(r,p)==22 for p in titles for r in p.runs if r.text.strip()),[p.text for p in titles])
    check('cover_title_no_rule',not d.styles['Title'].element.xpath('./w:pPr/w:pBdr') and all(not p._p.xpath('./w:pPr/w:pBdr') for p in titles),'No inherited decorative rule under title')
    check('title_chinese_font',all(effective_face(r,p) in ('黑体','SimHei') for p in titles for r in p.runs if r.text.strip()),'Title uses 黑体 even for Latin project characters')
    nums=[s._sectPr.find(qn('w:pgNumType')) for s in d.sections]
    check('front_and_body_numbering',len(nums)>=3 and nums[1] is not None and nums[-1] is not None and nums[1].get(qn('w:fmt'))=='upperRoman' and nums[-1].get(qn('w:fmt'),'decimal')=='decimal' and nums[-1].get(qn('w:start'))=='1','Front upperRoman; body decimal restarts at 1 (Word may omit default decimal attribute)')
    text='\n'.join(p.text for p in d.paragraphs)
    tabletext='\n'.join(c.text for t in d.tables for row in t.rows for c in row.cells)
    check('no_placeholders',not re.search(r'\{\{|\}\}|待填写|请用实际资料替换|不得留占位符|某国|某项目',text+'\n'+tabletext),'Known unresolved template tokens')
    xml=d.element.xml
    if not fixed_toc:
        check('toc_field','TOC ' in xml,'Word TOC field required')
    toc_paragraphs=[p for p in d.paragraphs if p.style.name.lower() in ('toc 1','toc 2')]
    check('toc_entries_complete',len(toc_paragraphs)==len([h for h in headings if h['level']<=2]),{'entries':len(toc_paragraphs),'headings':len([h for h in headings if h['level']<=2])})
    if toc_paragraphs:
        def normalized_title(value):
            return re.sub(r'\s+','',value)
        toc_titles=[normalized_title(p.text.rsplit('\t',1)[0]) for p in toc_paragraphs]
        expected_titles=[normalized_title(h['text']) for h in headings if h['level']<=2]
        check('toc_titles_match',toc_titles==expected_titles,{'actual':toc_titles,'expected':expected_titles})
        toc_spacing=[]
        for p in toc_paragraphs:
            line=effective_paragraph_property(p,'line_spacing')
            toc_spacing.append(line.pt if hasattr(line,'pt') else line)
        check('actual_toc_line_spacing',all(v==toc_cfg['line_pt'] for v in toc_spacing),toc_spacing)
        toc_fonts=[]
        toc_sizes=[]
        for p in toc_paragraphs:
            for rr in p._p.xpath('.//w:r[w:t]'):
                toc_fonts.append(effective_face(Run(rr,p),p))
                toc_sizes.append(effective_size(Run(rr,p),p))
        check('actual_toc_font',bool(toc_fonts) and all(v in ('宋体','SimSun') for v in toc_fonts),sorted(set(toc_fonts)))
        check('actual_toc_size',bool(toc_sizes) and all(v==toc_cfg['size_pt'] for v in toc_sizes),sorted(set(toc_sizes),key=str))
        def points(p,name):
            v=effective_paragraph_property(p,name)
            return v.pt if hasattr(v,'pt') else (v or 0)
        check('actual_toc_indents',all(abs(points(p,'left_indent')-(0 if p.style.name.lower()=='toc 1' else toc_cfg['section_indent_pt']))<.1 and points(p,'first_line_indent')==0 and points(p,'right_indent')==0 for p in toc_paragraphs),'Chapter 0; section indent from profile; no first-line/right indent')
        check('actual_toc_chapter_spacing',all(points(p,'space_before')==toc_cfg['chapter_before_pt'] for p in toc_paragraphs if p.style.name.lower()=='toc 1'),'Chapter spacing from profile')
        check('toc_no_hard_page_breaks',all(not effective_paragraph_property(p,'page_break_before') and not p._p.xpath('.//w:br[@w:type="page"]') for p in toc_paragraphs),'Natural pagination')
        check('toc_chapter_with_first_section',all(effective_paragraph_property(p,'keep_with_next') for i,p in enumerate(toc_paragraphs[:-1]) if p.style.name.lower()=='toc 1' and toc_paragraphs[i+1].style.name.lower()=='toc 2'),'Chapter entry stays with first section')
    check('summary_before_body', '报告辑要与核心判断' in text and '核心判断' in text and text.index('核心判断')<text.find(headings[0]['text']) if headings else False,'Front summary precedes numbered content')
    # Topic coverage depends on the task and evidence; headings are reported below for review.
    body_started=False;body_errors=[]
    for p in d.paragraphs:
        if p.style.name.lower()=='heading 1':body_started=True
        if body_started and p.style.name=='Normal' and p.text.strip():
            for r in p.runs:
                if r.text.strip() and (effective_size(r,p) not in (9,10.5) or effective_face(r,p) not in ('宋体','SimSun','黑体','SimHei')):
                    body_errors.append({'text':p.text[:50],'size':effective_size(r,p),'font':effective_face(r,p)})
    check('body_font_and_size',not body_errors,body_errors)
    for i,t in enumerate(d.tables):
        check(f'table_{i+1}_repeat_header',bool(t.rows[0]._tr.xpath('./w:trPr/w:tblHeader')),'First row repeats')
        check(f'table_{i+1}_no_exact_heights',not t._tbl.xpath('.//w:trHeight[@w:hRule="exact"]'),'No truncating row height')
        sizes=[effective_size(r,p) for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs if r.text.strip()]
        check(f'table_{i+1}_font_size',bool(sizes) and all(x==9 for x in sizes),'9pt table text')
    check('logo_in_headers',all(bool(s.header._element.xpath('.//w:drawing')) for s in d.sections),'Logo drawing on each section')
    coverfooter=d.sections[0].footer._element
    check('cover_no_page_field',not coverfooter.xpath('.//w:fldSimple') and not coverfooter.xpath('.//w:instrText'),'Cover footer has no PAGE field')
    pages=[];sheets=[];page_texts=[]
    if pdf:
        pdoc=pymupdf.open(pdf)
        for i,p in enumerate(pdoc):
            txt=p.get_text();page_texts.append(txt)
            path=out/f'page-{i+1}.png';p.get_pixmap(matrix=pymupdf.Matrix(1.6,1.6)).save(path)
            pages.append({'page':i+1,'characters':len(txt.strip()),'image':str(path)})
            im=Image.open(path).convert('RGB');im.thumbnail((360,510));tile=Image.new('RGB',(380,550),'#dddddd');tile.paste(im,((380-im.width)//2,25));ImageDraw.Draw(tile).text((10,7),str(i+1),fill='black');sheets.append(tile)
        joined='\n'.join(page_texts)
        check('no_blank_pdf_pages',all(p['characters']>30 for p in pages),[p['page'] for p in pages if p['characters']<=30])
        check('toc_updated','目录待导出时更新' not in joined and '待更新' not in joined,'Field fallback absent from exported PDF')
        for start in range(0,len(sheets),4):
            sheet=Image.new('RGB',(1520,550),'white')
            for j,t in enumerate(sheets[start:start+4]):sheet.paste(t,(380*j,0))
            sheet.save(out/f'contact-{start//4+1}.png')
    if fixed_toc:
        from lo_export import outline
        h=[(x['level'],x['text']) for x in headings if x['level']<=2]
        total, rendered_pages=outline(pdf,h)
        cached=[p.text.rsplit('\t',1)[-1] for p in toc_paragraphs]
        check('fixed_toc_matches_rendered_chapters',cached==list(map(str,rendered_pages)),{'cached':cached,'actual':rendered_pages})
        check('fixed_page_count',bool(re.search(r'总页数[：:]\s*'+str(total)+r'\b',text)),total)
    bindings = figure_bindings(d, content, page_texts) if content else None
    if bindings is not None:
        check('docx_figure_bindings', all(row['match'] for row in bindings),
              {'checked': len(bindings), 'mismatched_positions': [i for i, row in enumerate(bindings, 1) if not row['match']]})
    result={'docx':str(Path(docx).resolve()),'pdf':str(Path(pdf).resolve()) if pdf else None,'checks':checks,'headings':headings,'pages':pages,
            'figure_bindings':bindings, 'acceptance_status':'待按 references/review.md 的定稿核对及其他适用维度汇总',
            'preflight_pass':all(c['pass'] for c in checks),'visual_review':'REQUIRED: inspect every page; automated checks do not prove visual acceptance'}
    (out/'review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'preflight_pass':result['preflight_pass'],'acceptance_status':result['acceptance_status'],'pages':len(pages),'failed':[c for c in checks if not c['pass']]},ensure_ascii=False))
    return result


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--docx',required=True);a.add_argument('--pdf');a.add_argument('--out',required=True);a.add_argument('--profile')
    a.add_argument('--content', help='Same-version build_report content JSON for caption and embedded image checks')
    a.add_argument('--fixed-toc',action='store_true');args=a.parse_args();result=audit(args.docx,args.pdf,args.out,args.profile,args.content,args.fixed_toc);sys.exit(0 if result['preflight_pass'] else 2)
