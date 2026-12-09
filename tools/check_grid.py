"""Check that deliverable GeoTIFFs share an internally georeferenced pixel grid."""
import argparse
from math import hypot, isfinite
from pathlib import Path
import sys
import warnings

import rasterio
from rasterio.errors import NotGeoreferencedWarning, RasterioError


def grid(path):
    with rasterio.open(path) as dataset:
        if dataset.driver != "GTiff" or not dataset.crs:
            raise ValueError(f"{path.name}: expected a GeoTIFF with an embedded CRS")
        transform = dataset.transform
        if transform.is_degenerate or not all(isfinite(v) for v in transform):
            raise ValueError(f"{path.name}: invalid affine transform")
        return dataset.crs, dataset.width, dataset.height, transform


def check(reference, candidate):
    crs, width, height, transform = reference
    other_crs, cols, rows, other_transform = candidate
    if crs != other_crs:
        return f"CRS differs: {other_crs} vs {crs}"
    if (cols, rows) != (width, height):
        return f"dimensions differ: {cols} x {rows} vs {width} x {height}"
    # Compare the four outer corners in reference pixel coordinates.
    # Equivalent affine transforms can differ in floating-point representation.
    pixel_from_ground = ~transform
    offsets = []
    for col, row in ((0, 0), (width, 0), (0, height), (width, height)):
        x, y = other_transform * (col, row)
        candidate_col, candidate_row = pixel_from_ground * (x, y)
        offsets.append(hypot(candidate_col - col, candidate_row - row))
    worst = max(offsets)
    if worst > 1e-6:
        return f"maximum corner offset {worst:.8g} reference pixels"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("layers", type=Path, nargs="+")
    args = parser.parse_args()
    errors = (OSError, ValueError, RasterioError, NotGeoreferencedWarning)
    failed = False
    with rasterio.Env(GDAL_GEOREF_SOURCES="INTERNAL", GDAL_PAM_ENABLED="NO",
                      GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), warnings.catch_warnings():
        warnings.simplefilter("error", NotGeoreferencedWarning)
        try:
            reference = grid(args.reference)
        except errors as exc:
            print(f"FAIL reference: {exc}", file=sys.stderr)
            return 1
        for path in args.layers:
            try:
                issue = check(reference, grid(path))
            except errors as exc:
                issue = str(exc)
            if issue:
                print(f"FAIL {path.name}: {issue}", file=sys.stderr)
                failed = True
            else:
                print(f"PASS {path.name}: aligned to {args.reference.name}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
