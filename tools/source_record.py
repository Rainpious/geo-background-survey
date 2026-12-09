"""Add an already acquired original to a project's source ledger and compute its file hash."""
import argparse
import csv
import hashlib
import io
import os
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ["project","file","id","title","publisher","locator","read-at"]:
        p.add_argument("--"+name,required=True)
    for name in ["date","coverage","crs-scale","rights"]: p.add_argument("--"+name,default="")
    p.add_argument("--level",default="取得原件并定向核读")
    a=p.parse_args()
    project=Path(a.project).resolve(); src=(project/a.file).resolve()
    relative=src.relative_to(project).as_posix()
    with src.open("rb") as f:
        digest=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b""):digest.update(chunk)
    ledger=project/"records/sources.csv"
    row=dict(id=a.id,title=a.title,publisher=a.publisher,date=a.date,url_or_archive=a.locator,local_file=relative,access_level=a.level,read_at=a.read_at,crs_scale=a.crs_scale,coverage=a.coverage,rights=a.rights,sha256=digest.hexdigest())
    lock=ledger.with_suffix(".lock")
    with lock.open("x") as marker: marker.write(str(os.getpid()))
    try:
        with ledger.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);records=list(reader);fields=reader.fieldnames or []
        if "sha256" not in fields: fields=fields+["sha256"]
        if any(ref["id"]==a.id for ref in records):raise ValueError("Source ID already used: "+a.id)
        stage=ledger.with_suffix(".new")
        with stage.open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(records);writer.writerow(row)
        stage.replace(ledger)
    finally: lock.unlink()
    print(a.id,row["sha256"],relative)

if __name__=="__main__":main()

