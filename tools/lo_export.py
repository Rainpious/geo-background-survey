"""LibreOffice PDF export with a fixed TOC verified against rendered chapter bookmarks."""
import json
import os
import re
import subprocess
from work_directory import work_directory
from pathlib import Path
import pymupdf
from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Mm

def norm(value):
    return re.sub(r"\s+","",value)

def outline(pdf,headings):
    with pymupdf.open(pdf) as book:
        pages=len(book)
        toc=[(level,norm(title),page) for level,title,page in book.get_toc() if level in (1,2)]
    if [(level,title) for level,title,_ in toc] != [(level,norm(title)) for level,title in headings]:
        raise ValueError("PDF heading bookmarks do not match source headings; check the document in LibreOffice Writer")
    if not toc or min(p for _,_,p in toc)<1: raise ValueError("No valid chapter page")
    return pages,[p-toc[0][2]+1 for _,_,p in toc]

def export(doc,pdf,exe,fontdir):
    original=doc.read_bytes()
    from io import BytesIO
    base=Document(BytesIO(original))
    headings=[(int(p.style.name[-1]),p.text) for p in base.paragraphs if p.style.name in ("Heading 1","Heading 2")]
    if not headings:raise ValueError("No report chapters")
    pagenums=[1]*len(headings);total=1
    with work_directory(Path(__file__).resolve().parents[1],"wr-") as folder:
        temp=Path(folder)
        app_temp=temp/"tmp"
        app_temp.mkdir()
        launcher=Path(exe)
        if os.name=="nt" and launcher.name.lower()=="soffice.exe" and launcher.with_suffix(".com").is_file():
            launcher=launcher.with_suffix(".com")
        for iteration in range(5):
            d=Document(BytesIO(original))
            for p in d.paragraphs:
                for field in p._p.xpath("./w:fldSimple"):
                    code=field.get(qn("w:instr"),"").strip()
                    if code=="NUMPAGES":
                        p._p.remove(field);p.add_run(str(total))
                    elif code.startswith("TOC "):
                        for i,(level,title) in enumerate(headings):
                            entry=p.insert_paragraph_before(style=f"toc {level}")
                            entry.paragraph_format.tab_stops.add_tab_stop(Mm(156),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
                            entry.paragraph_format.keep_with_next=(level==1 and i+1<len(headings) and headings[i+1][0]==2)
                            run=entry.add_run(title+"\t"+str(pagenums[i]))
                            run.font.name="宋体"
                            run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"),"宋体")
                        p._p.getparent().remove(p._p)
            draft=temp/doc.name; d.save(draft)
            rendered=draft.with_suffix(".pdf")
            if rendered.exists():rendered.unlink()
            env=os.environ.copy();env["SAL_FONTPATH"]=str(fontdir)
            env.update(TMP=str(app_temp),TEMP=str(app_temp),TMPDIR=str(app_temp))
            log_path=doc.parent/"writer-export.log"
            with log_path.open("ab") as log:
                result=subprocess.run([str(launcher),"-env:UserInstallation="+(temp/"profile").as_uri(),
                    "--headless","--convert-to","pdf:writer_pdf_Export","--outdir",str(temp),str(draft)],
                    env=env,stdout=log,stderr=subprocess.STDOUT,timeout=240)
            if result.returncode or not rendered.is_file():
                raise RuntimeError(f"Writer exit={result.returncode}, PDF exists={rendered.is_file()}; see {log_path}")
            pages,current=outline(rendered,headings)
            if current==pagenums and pages==total:
                doc.write_bytes(draft.read_bytes());pdf.write_bytes(rendered.read_bytes())
                pdf.with_suffix(".pagination.json").write_text(json.dumps({"renderer":"LibreOffice Writer","toc":"fixed at export; regenerate after editing","physical_pages":pages,"toc_entries":[[t,n] for (_,t),n in zip(headings,current)]},ensure_ascii=False,indent=2),encoding="utf8")
                return
            pagenums=current;total=pages
    raise ValueError("Pagination did not converge; review in Writer before release")

