"""Verify the distributed files. Additional project outputs are ignored."""
from pathlib import Path
import hashlib
import sys
root=Path(__file__).resolve().parents[1]
errors=[]
lines=(root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
for row in lines:
    expected,rel=row.split('  ',1)
    p=root/rel
    if not p.is_file(): errors.append(rel+" (missing)");continue
    digest=hashlib.sha256()
    with p.open('rb') as stream:
        for part in iter(lambda:stream.read(2**20),b''):digest.update(part)
    if digest.hexdigest()!=expected: errors.append(rel+" (changed)")
print("Verified",len(lines)-len(errors),"of",len(lines),"distributed files")
for err in errors: print(err)
raise SystemExit(bool(errors))

