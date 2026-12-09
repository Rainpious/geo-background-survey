"""CJK 字体定位：包内 → 外置介质 → 系统字体，按顺序回退。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "NotoSansCJKsc-Regular.otf"
SYSTEM = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]


def candidates():
    env = os.environ.get("GEO_FONT")
    if env:
        yield Path(env)
    yield ROOT / "fonts" / NAME
    for base in (os.environ.get("GEO_MEDIA"), ROOT / ".media", ROOT.parent / "shared/bootstrap"):
        if base:
            yield Path(base) / "fonts" / NAME
            yield Path(base) / NAME
    for p in SYSTEM:
        yield Path(p)


def cjk_font(required=True):
    for p in candidates():
        if p.is_file():
            return p
    if not required:
        return None
    raise SystemExit(
        "No usable CJK font found. Any one of:\n"
        "  1) set GEO_FONT=<path to a CJK font file>\n"
        "  2) run: python tools/fetch_font.py  (downloads NotoSansCJKsc-Regular.otf)\n"
        "  3) set GEO_MEDIA=<offline media directory>"
    )


def font_dir():
    """SAL_FONTPATH 需要的是「真正含有字体文件」的目录。"""
    return cjk_font().parent
