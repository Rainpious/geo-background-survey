"""Portable coordinate intake, report build and review entry points."""
import argparse
import csv
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
import sys as _sys
_sys.path.insert(0, str(TOOLS))
from fonts import font_dir  # noqa: E402
MODULES = ("numpy", "matplotlib", "rasterio", "pyproj", "shapely", "PIL", "docx", "pymupdf")
TABLES = {
    "plan": "问题号,调查模块,适用性,拟回答的问题,原始渠道,执行人,验收人,阶段状态",
    "sources": "id,title,publisher,date,url_or_archive,local_file,access_level,read_at,crs_scale,coverage,rights,sha256",
    "uses": "问题号,来源id,页图表或字段,可复用内容,与目标的空间关系,支持的判断,不能支持什么,报告位置",
    "search": "日期,执行人,问题号,渠道,原检索串或图号,命中对象,访问及取得状态,原文件或回执,下一步",
    "measurements": "量测号,目标对象与期次,对照对象与期次,来源id及页图,坐标系单位,计算与掩膜,实测或图读,读数与精度,原始分母或误差,复算文件",
    "gaps": "问题号,缺口,已查过的渠道,对结论的影响,关闭所需原件,下一步",
    "review": "阶段,执行人,独立验收人,实物版本,核验依据,结果及处置,复验",
}
MODULE_NAMES = "身份空间与权界 区域和矿区地质 勘查与工程 采样化验与质量 化探 物探 遥感地形 资源储量 采矿岩土 选冶矿物 水文交通基础设施 环境土地社区 开发与经济".split()

def word_registered():
    if os.name!="nt": return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,r"Word.Application\CLSID"):
            return True
    except OSError:
        return False

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

def office():
    explicit=os.environ.get("GEO_SOFFICE")
    if explicit and Path(explicit).is_file(): return explicit
    local=next((ROOT/".office").rglob("soffice.exe"),None)
    if local: return str(local)
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if exe:
        return exe
    for p in [Path(os.environ.get("ProgramFiles", "."))/"LibreOffice/program/soffice.exe",
              Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")]:
        if p.is_file():
            return str(p)

def doctor():
    import importlib
    for name in MODULES:
        importlib.import_module(name)
    print("Python", sys.version.split()[0], "| analysis and report libraries OK")
    print("LibreOffice:", office() or "not detected")
    if os.name=="nt": print("Word desktop COM registration:",word_registered())
    if not office() and not word_registered(): print("PDF export requires desktop Word or LibreOffice Writer. See references/writer-setup.md")
    print("Fonts: use an installed CJK font; review the exported pages.")

def start(args):
    from pyproj import CRS, Transformer
    from shapely.geometry import LineString, MultiPoint, Point, Polygon, mapping
    from shapely.validation import explain_validity
    project = args.project.resolve()
    crs = CRS.from_user_input(args.crs or "EPSG:4326")
    kind = args.geometry
    if args.point is not None:
        if kind not in (None,"points"): raise ValueError("--point requires point geometry")
        pairs = [args.point]
        kind = "points"
    else:
        with args.csv.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        pairs = [(float(row["x"]),float(row["y"])) for row in rows]
        kind = kind or "points"
    if not pairs or not all(math.isfinite(v) for p in pairs for v in p):
        raise ValueError("Empty input or nonfinite coordinate")
    if not math.isfinite(args.radius_km) or args.radius_km <= 0:
        raise ValueError("Use a positive search buffer in kilometres")
    transform=Transformer.from_crs(crs,4326,always_xy=True)
    xy=[transform.transform(x,y,errcheck=True) for x,y in pairs]
    if any(not (-180 <= lon <= 180 and -90 < lat < 90) for lon,lat in xy):
        raise ValueError("Check datum, units, axis order and latitude/longitude limits")
    if max(x for x,y in xy)-min(x for x,y in xy)>180:
        raise ValueError("Dateline crossing: retain the original vertices and split the GIS query windows at 180 degrees; see references/maps.md")
    if kind=="boundary":
        if len(set(xy))<3: raise ValueError("A boundary needs three distinct vertices in original order")
        geom=Polygon(xy)
        if not geom.is_valid: raise ValueError("Original boundary needs review: "+explain_validity(geom))
    elif kind=="line":
        if len(set(xy))<2: raise ValueError("A line needs two distinct positions")
        geom=LineString(xy)
    else:
        geom=Point(xy[0]) if len(xy)==1 else MultiPoint(xy)
    from shapely.ops import transform as project_geom
    lon,lat=geom.centroid.coords[0]
    local=CRS.from_proj4(f"+proj=aeqd +lon_0={lon} +lat_0={lat} +datum=WGS84 +units=m")
    fwd=Transformer.from_crs(4326,local,always_xy=True)
    back=Transformer.from_crs(local,4326,always_xy=True)
    window=project_geom(back.transform,project_geom(fwd.transform,geom).buffer(args.radius_km*1000))
    if not window.is_valid or window.bounds[2]-window.bounds[0]>180:
        raise ValueError("Search window crosses dateline or pole. Split window in GIS; see references/maps.md")
    if project.exists() and any(project.iterdir()): raise ValueError("Choose an empty project directory")
    for name in ["originals","gis","figures","records","author","delivery"]:
        (project/name).mkdir(parents=True,exist_ok=True)
    if args.csv: shutil.copy2(args.csv, project/"originals"/"coordinates_input.csv")
    write_json(project/"originals"/"coordinate_input.json",dict(input_xy=pairs,source_crs=crs.to_string(),crs_basis="specified" if args.crs else "provisional WGS84",order="x,y",geometry=kind,radius_km=args.radius_km))
    for name,g,label in [("target",geom,"用户给定位置"),("search_area",window,"资料检索窗口")]:
        write_json(project/"gis"/(name+".geojson"),{"type":"Feature","properties":{"role":label},"geometry":mapping(g)})
    for key,fields in TABLES.items():
        with (project/"records"/(key+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.writer(f);writer.writerow(fields.split(","))
            if key=="plan":
                for i,name in enumerate(MODULE_NAMES,1):writer.writerow([f"Q{i:02}",name,"待判断","","","","","待计划核查"])
    shutil.copyfile(ROOT/"assets/content-skeleton.json",project/"author/content.json")
    print("Project:",project,"\nWGS84 search bounds (W S E N):",*window.bounds)
    print("Read SKILL.md. Complete records/plan.csv before starting the source search.")

def render(args):
    project=args.project.resolve()
    content=project/"author/content.json"
    data=json.loads(content.read_text(encoding="utf-8-sig"))
    if "填写" in data["meta"]["project"] or not data["blocks"]:
        raise ValueError("Complete author/content.json with actual research before building")
    with (project/"records/sources.csv").open(encoding="utf-8-sig",newline="") as f: records=list(csv.DictReader(f))
    if not records: raise ValueError("Record consulted sources in records/sources.csv")
    seen=set()
    for row in records:
        if not row["id"] or row["id"] in seen: raise ValueError("Missing or duplicated source id")
        seen.add(row["id"])
        if row["local_file"] and not (project/row["local_file"]).is_file():
            raise ValueError("Source file missing: "+row["local_file"])
    dest=project/"delivery"/datetime.now(timezone.utc).strftime("v%Y%m%dT%H%M%S%fZ")
    dest.mkdir(parents=True)
    doc=dest/"report.docx";pdf=dest/"report.pdf"
    def run(*cmd): subprocess.run(list(map(str,cmd)),cwd=project,check=True)
    run(sys.executable,TOOLS/"build_report.py","--content",content,"--out",doc)
    print("DOCX:",doc,flush=True)
    if args.docx_only: return
    backend=args.renderer
    if backend=="auto":
        backend="word" if word_registered() else "libreoffice"
    if backend=="word":
        if not word_registered(): raise ValueError("Desktop Word COM is unavailable. DOCX saved. See references/writer-setup.md and rerun with --renderer libreoffice.")
        ps=shutil.which("powershell.exe")
        if not ps: raise ValueError("Use --renderer libreoffice on this system")
        run(ps,"-NoProfile","-File",TOOLS/"export_word.ps1","-Docx",doc,"-Pdf",pdf)
    else:
        exe=office()
        if not exe: raise ValueError("Writer was not found. See references/writer-setup.md or set GEO_SOFFICE. DOCX is saved.")
        sys.path.insert(0,str(TOOLS))
        from lo_export import export
        export(doc,pdf,exe,font_dir())
    if not pdf.is_file(): raise ValueError("PDF was not created")
    run(sys.executable,TOOLS/"audit_report.py","--content",content,"--docx",doc,"--pdf",pdf,"--out",dest/"qa",*(["--fixed-toc"] if backend=="libreoffice" else []))
    print("Open the PDF and inspect all pages before sign-off:",pdf)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    cmd=ap.add_subparsers(dest="command",required=True)
    cmd.add_parser("doctor")
    a=cmd.add_parser("start");a.add_argument("--project",type=Path,required=True)
    g=a.add_mutually_exclusive_group(required=True)
    g.add_argument("--point",nargs=2,type=float,metavar=("X","Y"));g.add_argument("--csv",type=Path)
    a.add_argument("--crs");a.add_argument("--geometry",choices=["points","line","boundary"])
    a.add_argument("--radius-km",type=float,default=5)
    b=cmd.add_parser("report");b.add_argument("--project",type=Path,required=True)
    b.add_argument("--renderer",choices=["auto","word","libreoffice"],default=("word" if os.name=="nt" else "libreoffice"))
    b.add_argument("--docx-only",action="store_true")
    args=ap.parse_args()
    if args.command=="doctor": doctor()
    elif args.command=="start": start(args)
    else: render(args)

if __name__=="__main__":
    main()

