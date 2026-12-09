"""Render north-up local mining-right maps from a project JSON file."""
import argparse
import hashlib
import json
import math
import tempfile
from pathlib import Path
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LightSource, LinearSegmentedColormap, Normalize, to_hex
from matplotlib.patches import Circle, Polygon
from PIL import Image
from pyproj import Geod
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject

from map_layout_guard import audit_layout

DEFAULTS = Path(__file__).resolve().parents[1] / "styles/defaults.json"
GEOD = Geod(ellps="WGS84")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_rings(path):
    rings = []
    for polygon in ElementTree.parse(path).iterfind(".//{*}Polygon"):
        for node in polygon.findall("./*/{*}LinearRing/{*}coordinates"):
            coords = np.array([list(map(float, item.split(",")[:2])) for item in node.text.split()])
            if len(coords) < 4 or not np.isfinite(coords).all() or not np.array_equal(coords[0], coords[-1]):
                raise ValueError("KML polygon requires finite, closed rings")
            rings.append(coords)
    if not rings:
        raise ValueError("No KML polygons")
    return rings


def warp_input(path, source, kind, bounds):
    width, height = source["grid_size"]
    transform = from_bounds(*bounds, width, height)
    method = Resampling[source.get("resampling", "nearest")]
    with rasterio.open(path) as dataset:
        crs, affine = dataset.crs, dataset.transform
        if crs is None:
            crs = source["source_crs"]
            affine = from_bounds(*source["source_bounds"], dataset.width, dataset.height)
        bands = source.get("bands", [1] if kind == "dem" else [1, 2, 3])
        if len(bands) != (1 if kind == "dem" else 3):
            raise ValueError("Expected one elevation band or three rendered RGB bands")
        layers = []
        for band in bands:
            raw = dataset.read(band, masked=True)
            if kind == "imagery" and raw.dtype != np.uint8:
                raise ValueError("Imagery input must be rendered uint8 RGB")
            data = raw.astype("float32").filled(np.nan)
            if kind == "dem":
                data = data * dataset.scales[band-1] + dataset.offsets[band-1]
            out = np.full((height, width), np.nan, np.float32)
            reproject(data, out, src_transform=affine, src_crs=crs, src_nodata=np.nan,
                      dst_transform=transform, dst_crs="EPSG:4326", dst_nodata=np.nan,
                      resampling=method)
            layers.append(out)
        meta = dict(source_crs=str(crs), source_transform=list(affine)[:6],
                    source_size=[dataset.width, dataset.height], bands=bands,
                    resampling=method.name, grid_size=[width, height], grid_transform=list(transform)[:6])
    return np.stack(layers, axis=-1), meta


def terrain(z, defaults, dx, dy):
    selected = read_json(defaults)["dem-default"]
    path = defaults.parent / selected["profile"]
    spec = read_json(path)
    pal, hs, normspec = spec["palette"], spec["hillshade"], spec["normalization"]
    if (any(selected[k] != spec[k] for k in ("style_id", "version"))
            or normspec["mode"] != "per_crop_valid_minmax" or normspec["percentile_clipping"]
            or not normspec["exclude_nodata"] or pal["interpolation"] != "continuous_linear_RGB"
            or hs["algorithm"] != "matplotlib.colors.LightSource.hillshade"
            or hs["blend"] != "RGB * (0.75 + 0.25 * hillshade)" or spec["nodata"]["alpha"] != 0):
        raise ValueError("Unsupported or inconsistent DEM profile: " + str(path))
    valid = np.isfinite(z)
    if not valid.any():
        raise ValueError("DEM crop has no valid pixels")
    low, high = map(float, (z[valid].min(), z[valid].max()))
    norm = Normalize(low, high, clip=True)
    cmap = LinearSegmentedColormap.from_list(spec["style_id"],
            list(zip(pal["control_positions"], pal["colors_low_to_high"])), N=65536, gamma=pal["gamma"])
    values = norm(z) if low != high else np.full(z.shape, 0.5)
    rgba = cmap(values)
    light = LightSource(azdeg=hs["azimuth_deg"], altdeg=hs["altitude_deg"])
    shade = light.hillshade(np.ma.masked_invalid(z), vert_exag=hs["vertical_exaggeration"], dx=dx, dy=dy)
    rgba[:, :, :3] *= (0.75 + 0.25 * np.ma.filled(shade, 0.5))[:, :, None]
    rgba[:, :, 3] = valid
    samples = [to_hex(cmap(float(u))) for u in pal["control_positions"]]
    if pal["gamma"] == 1 and samples != [c.lower() for c in pal["colors_low_to_high"]]:
        raise ValueError("Rendered palette disagrees with profile")
    audit = dict(style_id=cmap.name, version=spec["version"], profile=str(path),
                 profile_sha256=digest(path), gamma=pal["gamma"], positions=pal["control_positions"],
                 rendered_control_colors=samples, range_m=[low, high], valid_pixels=int(valid.sum()),
                 constant_position=0.5 if low == high else None, nodata_alpha=0,
                 light_deg=[light.azdeg, light.altdeg], vertical_exaggeration=hs["vertical_exaggeration"],
                 spacing_m=[dx, dy], blend=hs["blend"], attribution=pal["attribution"], palette_url=pal["source_url"])
    return rgba, ScalarMappable(norm=norm, cmap=cmap), audit


def render(kind, project, base, dest, rings, defaults):
    src = project[kind]
    path = (base / src["path"]).resolve()
    west, south, east, north = project["bounds"]
    mid = (south+north)/2
    layers, meta = warp_input(path, src, kind, project["bounds"])
    height, width = layers.shape[:2]
    dx = GEOD.inv(west, mid, west+(east-west)/width, mid)[2]
    dy = GEOD.inv(west, mid, west, mid+(north-south)/height)[2]
    mapper = None
    if kind == "dem":
        factor = {"m": 1.0, "ft": 0.3048}[src["unit"]]
        rgba, mapper, style = terrain(layers[:, :, 0]*factor, defaults, dx, dy)
        meta.update(style=style, metres_per_source_unit=factor)
    else:
        valid = np.isfinite(layers).all(axis=2)
        if not valid.any():
            raise ValueError("Imagery has no valid coverage")
        rgba = np.dstack((np.nan_to_num(layers).clip(0, 255)/255, valid))
        meta.update(stretch="none", valid_pixels=int(valid.sum()))
    dpi = project.get("dpi", 180)
    fig = plt.figure(figsize=(9, 6), dpi=dpi)
    ax = fig.add_axes([.11, .22, .68, .66])
    artist = ax.imshow(rgba, extent=(west, east, south, north), origin="upper",
                       aspect=dy*height/(north-south)/(dx*width/(east-west)),
                       interpolation=src.get("display_interpolation", "nearest"))
    color = "#78334e" if mapper else "#00e6de"
    outlines = []
    for ring in rings:
        for ink, weight in [("white", 3), (color, 1.5)]:
            outlines.extend(ax.plot(*ring.T, color=ink, linewidth=weight))
    ax.set(xlim=(west, east), ylim=(south, north), xlabel="经度 (°)", ylabel="纬度 (°)")
    ax.ticklabel_format(useOffset=False)
    fig.suptitle(project["title"] + (" · 地形" if mapper else " · 影像"))
    arrow = fig.add_axes([.84, .72, .08, .14], aspect="equal")
    arrow.set(xlim=(-9, 9), ylim=(-16, 22))
    arrow.axis("off")
    arrow.add_patch(Circle((0, 0), 7.5, fill=False, linewidth=.65))
    for x, face in [(-5.625, "white"), (5.625, "black")]:
        arrow.add_patch(Polygon([(0, 15), (x, -15), (0, -5.625)], fc=face, ec="black", lw=.65))
    arrow.text(0, 16, "N", ha="center", va="bottom", fontsize=8)
    legend = fig.legend([outlines[1]], [project.get("boundary_label", "矿权边界")],
                        loc="center", bbox_to_anchor=(.88, .64), frameon=False)
    groups = {"north": [arrow], "boundary legend": [legend]}
    if mapper:
        low, high = meta["style"]["range_m"]
        if low == high:
            groups["elevation"] = [fig.text(.81, .43, f"恒定高程 {low:g} m")]
        else:
            cb = fig.colorbar(mapper, cax=fig.add_axes([.835, .28, .018, .27]))
            cb.set_label("高程 (m)")
            cb.set_ticks(np.linspace(low, high, 5))
            groups["elevation"] = [cb.ax, cb.ax.yaxis.label, *cb.ax.get_yticklabels()]
    fig.canvas.draw()
    box = ax.get_position()
    span = GEOD.inv(west, south, east, south)[2]
    power = 10**math.floor(math.log10(span/4))
    length = max(n*power for n in (1, 2, 5) if n*power <= span/4)
    # Invert geodesic distance between two endpoints at the scale's latitude.
    a, b = west, east
    for _ in range(48):
        end = (a+b)/2
        if GEOD.inv(west, south, end, south)[2] < length:
            a = end
        else:
            b = end
    bar = fig.add_axes([box.x0, .102, box.width*(end-west)/(east-west), .012])
    bar.set(xlim=(0, 1), ylim=(0, 1), xticks=[], yticks=[])
    bar.axvspan(0, .5, color="black")
    barlabels = [bar.text(0, 1.4, "0", fontsize=8), bar.text(1, 1.4, f"{length:g} m", ha="right", fontsize=8)]
    groups["scale"] = [bar, *barlabels]
    credit = src["credit"] + ("   |   色卡 GRID-Arendal" if mapper and "GRID-Arendal" in meta["style"]["attribution"] else "")
    groups["source"] = [fig.text(.11, .033, credit, fontsize=8)]
    layout = audit_layout(fig, groups=groups, protected={"KML": outlines, "axis labels": [ax.xaxis.label, ax.yaxis.label]})
    if layout["status"] != "passed":
        raise ValueError(str(layout["issues"]))
    output = dest / (kind + ".png")
    fig.savefig(output, dpi=dpi)
    with Image.open(output) as img:
        img.verify()
    with Image.open(output) as img:
        size = list(img.size)
    meta.update(input=str(path), input_sha256=digest(path), source_record=src,
                display_interpolation=artist.get_interpolation(), extent=list(artist.get_extent()),
                scale_m=length, checked_scale_m=GEOD.inv(west, south, end, south)[2],
                scale_latitude=south, layout=layout, output=output.name, output_sha256=digest(output),
                boundary_color=outlines[1].get_color(), dpi=fig.dpi, output_size=size)
    plt.close(fig)
    return meta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("--defaults", type=Path, default=DEFAULTS)
    args = parser.parse_args(argv)
    cfg = read_json(args.project)
    base = args.project.resolve().parent
    west, south, east, north = cfg["bounds"]
    if not (-180 <= west < east <= 180 and east-west < 180 and -90 < south < north < 90):
        raise ValueError("Expected local west,south,east,north bounds")
    kml = (base / cfg["kml"]).resolve()
    rings = read_rings(kml)
    kinds = [kind for kind in ("dem", "imagery") if kind in cfg]
    if not kinds or args.output.exists():
        raise ValueError("Supply DEM and/or imagery and a new output directory")
    plt.rcParams.update({"font.family": cfg.get("font", "Microsoft YaHei"), "axes.unicode_minus": False})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as stage:
        dest = Path(stage) / "maps"
        dest.mkdir()
        record = dict(project=str(args.project.resolve()), kml=str(kml), kml_sha256=digest(kml),
                      bounds=cfg["bounds"], crs="EPSG:4326", ring_vertices=[len(r)-1 for r in rings],
                      script_sha256=digest(Path(__file__)), maps={})
        for kind in kinds:
            record["maps"][kind] = render(kind, cfg, base, dest, rings, args.defaults)
        (dest / "render.json").write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")
        dest.rename(args.output)


if __name__ == "__main__":
    main()
