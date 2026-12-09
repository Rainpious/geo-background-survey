"""List or download public Copernicus GLO-30/GLO-90 COG tiles (Python 3.8+)."""
import argparse
import hashlib
import math
import os
from pathlib import Path
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def longitude_spacing(row, height):
    # The bucket drops its original east column and south row. Each
    # northern/southern row uses the width defined for its latitude band.
    latitude = abs(row + 0.5)
    factor = next(f for limit, f in ((50, 1), (60, 1.5), (70, 2),
                                      (80, 3), (85, 5), (90, 10)) if latitude < limit)
    return factor / height


def tiles(args):
    height = {30: 3600, 90: 1200}[args.resolution]
    half_y = 0.5 / height
    if args.point:
        lon, lat = args.point
        if not (-180 <= lon < 180 and -90 <= lat < 90):
            raise ValueError("point must have -180 <= lon < 180 and -90 <= lat < 90")
        row = math.ceil(lat - half_y) - 1
        if row < -90:
            raise ValueError("point is south of the public COG grid footprint")
        col = math.floor(lon + longitude_spacing(row, height) / 2)
        return [((col + 180) % 360 - 180, row)]
    west, south, east, north = args.bbox
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("invalid bbox; split a dateline crossing into two boxes")
    cells = []
    for row in range(max(-90, math.floor(south - half_y)), math.ceil(north - half_y)):
        half_x = longitude_spacing(row, height) / 2
        start = math.floor(west + half_x)
        stop = min(math.ceil(east + half_x), start + 360)
        cells.extend(((col + 180) % 360 - 180, row) for col in range(start, stop))
    if not cells:
        raise ValueError("bbox is outside the public COG grid footprint")
    return cells


def tile_url(x, y, resolution):
    lat = f"{'N' if y >= 0 else 'S'}{abs(y):02d}_00"
    lon = f"{'E' if x >= 0 else 'W'}{abs(x):03d}_00"
    spacing = {30: '10', 90: '30'}[resolution]
    name = f"Copernicus_DSM_COG_{spacing}_{lat}_{lon}_DEM"
    return f"https://copernicus-dem-{resolution}m.s3.eu-central-1.amazonaws.com/{name}/{name}.tif"


def local_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(block)
    return digest.digest()


def download(url, folder):
    target = folder / url.rsplit("/", 1)[1]
    temp = None
    digest = hashlib.sha256()
    try:
        with urlopen(url, timeout=90) as response:
            if response.status != 200:
                raise ValueError(f"expected full HTTP 200, received {response.status}")
            expected = int(response.headers["Content-Length"])
            with tempfile.NamedTemporaryFile(dir=folder, suffix=".part", delete=False) as out:
                temp = Path(out.name)
                header = response.read(4)
                if header not in (b"II\x2a\x00", b"MM\x00\x2a", b"II\x2b\x00", b"MM\x00\x2b"):
                    raise ValueError("response is not a TIFF")
                digest.update(header)
                out.write(header)
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    out.write(chunk)
                    digest.update(chunk)
                if out.tell() != expected:
                    raise ValueError(f"expected {expected} bytes, received {out.tell()}")
        if target.exists():
            if local_hash(target) != digest.digest():
                raise ValueError(f"existing file differs; use a separate output folder: {target}")
        else:
            os.replace(temp, target)
        print(f"{target}  HTTP 200  {expected} bytes  sha256={digest.hexdigest()}")
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    area = parser.add_mutually_exclusive_group(required=True)
    area.add_argument("--point", nargs=2, type=float, metavar=("LON", "LAT"))
    area.add_argument("--bbox", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    parser.add_argument("--resolution", type=int, choices=(30, 90), default=30)
    parser.add_argument("--output", type=Path, help="download into this folder; omit to list candidate URLs")
    args = parser.parse_args()
    try:
        cells = tiles(args)
    except ValueError as exc:
        parser.error(str(exc))
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    failed = False
    for x, y in cells:
        url = tile_url(x, y, args.resolution)
        print(url, flush=True)
        if args.output:
            try:
                download(url, args.output)
            except (HTTPError, URLError, OSError, ValueError) as exc:
                print(f"{url}  {exc}", file=sys.stderr)
                failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
