"""下载 NotoSansCJKsc-Regular.otf 到 fonts，并校验 SHA256。"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = ("https://raw.githubusercontent.com/notofonts/noto-cjk/main/"
       "Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf")
SHA256 = "2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b"
ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "fonts/NotoSansCJKsc-Regular.otf"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if DEST.is_file() and sha256(DEST) == SHA256:
        print("Already present and verified:", DEST)
        return 0
    DEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = DEST.with_suffix(".part")
    print("Downloading (~15.7 MB):", URL)
    urllib.request.urlretrieve(URL, tmp)
    got = sha256(tmp)
    if got != SHA256:
        tmp.unlink()
        print("Checksum mismatch, removed. expected", SHA256, "got", got, file=sys.stderr)
        return 1
    tmp.replace(DEST)
    print("Done:", DEST)
    return 0


if __name__ == "__main__":
    sys.exit(main())
