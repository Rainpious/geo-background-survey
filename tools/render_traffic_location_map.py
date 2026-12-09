"""Render a regional and local transport map for a flight survey from a project JSON."""
import argparse
from pathlib import Path
import json, csv, xml.etree.ElementTree as ET
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm, patheffects as pe
from matplotlib.colors import LightSource
from matplotlib.patches import Rectangle, Polygon as PatchPolygon, Circle
from matplotlib.lines import Line2D
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from pyproj import Transformer, Geod
from shapely.geometry import MultiPoint

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path, help='Project JSON; relative inputs resolve beside this file')
    parser.add_argument('--output', required=True, type=Path, help='Output PNG path')
    parser.add_argument('--audit', type=Path, help='Optional geometry and scale check JSON')
    args = parser.parse_args()

    def read_json(path):
        return path.read_text(encoding='utf-8-sig')
    cfg = json.loads(read_json(args.config))

    def project_file(key):
        return args.config.resolve().parent / cfg[key]
    style = json.loads(read_json(project_file('palette')))
    colors = {key: value['hex'] for key, value in style['roles'].items()}
    render = style['reference_render']
    DEM = project_file('dem')
    raw = project_file('tracks_csv')
    line_id, longitude, latitude = cfg['columns']
    groups = {}
    with raw.open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            groups.setdefault(row[line_id], []).append((float(row[longitude]), float(row[latitude])))
    if not groups:
        raise ValueError('No tracks in the input CSV')
    h = MultiPoint([pt for group in groups.values() for pt in group]).convex_hull
    if h.geom_type != 'Polygon':
        raise ValueError('Flight tracks must enclose an area')
    C = (h.centroid.x, h.centroid.y)
    osm = json.loads(read_json(project_file('osm_ways')))['elements']
    forward = Transformer.from_crs(4326, 3857, always_xy=True).transform
    inverse = Transformer.from_crs(3857, 4326, always_xy=True).transform
    geod = Geod(ellps='WGS84')

    def dist(a, b):
        return geod.inv(*a, *b)[2] / 1000
    distances = {name: dist(point, C) for name, point in cfg.get('distance_anchors', {}).items()}
    audit = {'航迹条数': len(groups), '航迹点数': sum(map(len, groups.values())), '范围': h.bounds, '测区凸包中心': C, '中心直线距离_km': distances, '比例尺': {}}

    def xy(coords):
        return forward(*np.array(coords).T)

    def region(a):
        lo, la, hi, ha = a
        return (*forward(lo, la), *forward(hi, ha))
    R = cfg['region']['bounds']
    N = cfg['detail']['bounds']
    dark, road, local, river, motorway = (colors[k] for k in ('title', 'main_road', 'other_road', 'river', 'motorway'))
    survey_edge, survey_line = (colors['survey_edge'], colors['survey_line'])
    survey_fill = render['survey_fill_rgba']
    font = fm.FontProperties(fname=project_file('font_file'))
    fm.fontManager.addfont(font.get_file())
    plt.rcParams.update({'font.family': font.get_name(), 'axes.unicode_minus': False, 'pdf.fonttype': 42})
    fig = plt.figure(figsize=(11.6, 7.7), facecolor=colors['paper'])

    def tx(x, y, s, size, **kw):
        fig.text(x, y, s, fontsize=size, va='center', color=kw.pop('color', dark), **kw)
    tx(0.052, 0.94, cfg['title'], 24, weight='bold')
    tx(0.054, 0.896, cfg['subtitle'], 10, color=colors['subtitle'])
    fig.add_artist(Line2D([0.052, 0.95], [0.86, 0.86], transform=fig.transFigure, c=colors['header_rule'], lw=0.65))
    left = fig.add_axes([0.052, 0.226, 0.386, 0.563])
    right = fig.add_axes([0.46, 0.288, 0.49, 0.501])

    def base(ax, extent):
        x0, y0, x1, y1 = region(extent)
        columns = render['columns_per_panel']
        rows = round(columns * (y1 - y0) / (x1 - x0))
        arr = np.full((rows, columns), np.nan, np.float32)
        with rasterio.open(DEM) as ds:
            reproject(rasterio.band(ds, 1), arr, dst_transform=from_bounds(x0, y0, x1, y1, columns, rows), dst_crs='EPSG:3857', resampling=Resampling.bilinear, dst_nodata=np.nan)
        if not np.isfinite(arr).all():
            raise ValueError('DEM does not fully cover this panel; supply a complete mosaic for the chosen bounds.')
        lighting = style['hillshade']
        shade = LightSource(azdeg=lighting['azimuth_deg'], altdeg=lighting['altitude_deg']).hillshade(arr, vert_exag=lighting['vertical_exaggeration'], dx=(x1 - x0) / columns, dy=(y1 - y0) / rows)
        low, high = cfg.get('elevation_range_m', style['normalization']['range_m'])
        if high <= low:
            raise ValueError('elevation_range_m must be strictly increasing')
        start, end = np.array(style['palette']['rgb_float_low_to_high'])
        norm = np.clip((arr - low) / (high - low), 0, 1)
        rgb = start + norm[:, :, None] * (end - start) + (shade[:, :, None] - 0.52) * 0.145
        ax.imshow(np.clip(rgb, 0, 1), extent=(x0, x1, y0, y1), origin='upper', zorder=0)
        ax.set(xlim=(x0, x1), ylim=(y0, y1), aspect='equal', xticks=[], yticks=[])
        for spine in ax.spines.values():
            spine.set_color(colors['frame'])
            spine.set_linewidth(0.7)

    def draw(ax, co, **k):
        ax.plot(*xy(co), **k)
    root = ET.parse(project_file('osm_water')).getroot()
    nodes = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.findall('node')}
    for ax, e in [(left, R), (right, N)]:
        base(ax, e)
        detail = ax == right
        for w in root.findall('way'):
            tags = {t.get('k'): t.get('v') for t in w.findall('tag')}
            refs = [n.get('ref') for n in w.findall('nd')]
            if tags.get('natural') == 'water' and len(refs) > 3 and (refs[0] == refs[-1]):
                ax.fill(*xy([nodes[r] for r in refs]), color=colors['reservoir'], zorder=1, lw=0.3, ec=river)
        for w in osm:
            if w['type'] != 'way':
                continue
            t = w['tags']
            co = [(p['lon'], p['lat']) for p in w['geometry']]
            if 'waterway' in t:
                if detail:
                    draw(ax, co, c=river, lw=0.85, zorder=2)
                continue
            k = t.get('highway', '')
            if k not in ['motorway', 'trunk', 'motorway_link', 'trunk_link', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'service', 'track']:
                continue
            is_fast = k in ('motorway', 'motorway_link')
            major = k in ('primary', 'secondary', 'trunk', 'trunk_link')
            color = motorway if is_fast else road if major else local
            width = (1.25 if is_fast else 0.95 if major else 0.52) * (render['detail_road_width_multiplier'] if detail else 1)
            draw(ax, co, c=color, lw=width, zorder=4 if is_fast else 3, solid_capstyle='round')

    def note(ax, pt, s, off=(5, 4), size=9, mark=True, ha='left'):
        x, y = forward(*pt)
        if mark:
            ax.plot(x, y, 'o', ms=4.0, mec='white', mew=0.8, mfc=dark, zorder=8)
        a = ax.annotate(s, (x, y), xytext=off, textcoords='offset points', fontsize=size, color=colors['label'], ha=ha, va='center', zorder=9, annotation_clip=True)
        a.set_path_effects([pe.withStroke(linewidth=2.4, foreground=colors['halo'])])
    for ax in [left, right]:
        xx, yy = xy(h.exterior.coords)
        ax.fill(xx, yy, fc=survey_fill, zorder=5)
        ax.plot(xx, yy, c=survey_edge, lw=1.8, zorder=7)
    for co in groups.values():
        draw(right, co, c=survey_line, lw=0.6, zorder=6)
    x0, y0, x1, y1 = region(N)
    left.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=colors['inset_extent'], lw=0.95, ls=(0, (4, 2)), zorder=5))
    anchors = {'center': C, 'east_edge': (h.bounds[2], C[1])}
    for ax, panel in [(left, cfg['region']), (right, cfg['detail'])]:
        for label in panel.get('labels', []):
            point = label['point']
            if isinstance(point, str):
                point = anchors[point]
            note(ax, point, label['text'], label.get('offset', (5, 4)), label.get('size', 9), label.get('marker', False), label.get('align', 'left'))
    fig.canvas.draw()

    def header_north(ax):
        bb = ax.get_position()
        px = bb.x1 - 0.012
        py = 0.817
        fig.add_artist(Circle((px, py - 0.008), 0.0048, transform=fig.transFigure, fc='none', ec=dark, lw=0.6))
        for v, col in [([(-0.0036, -0.018), (0, 0.012), (0, -0.011)], dark), ([(0.0036, -0.018), (0, 0.012), (0, -0.011)], 'white')]:
            fig.add_artist(PatchPolygon([(px + u, py + w) for u, w in v], transform=fig.transFigure, fc=col, ec=dark, lw=0.55))
        tx(px, py + 0.022, 'N', 8, ha='center')
    for ax in [left, right]:
        header_north(ax)
    fig.canvas.draw()

    def scale(ax, km):
        bb = ax.get_position()
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        sx = x0 + 0.015 * (x1 - x0)
        sy = y0 + (-0.019 + 0.002) / bb.height * (y1 - y0)
        a = inverse(sx, sy)
        bx = forward(*geod.fwd(*a, 90, km * 1000)[:2])[0]
        width = (bx - sx) / (x1 - x0) * bb.width
        st = bb.x0 + 0.015 * bb.width
        y = bb.y0 - 0.019
        for j, c in enumerate([dark, colors['scale_light']]):
            fig.add_artist(Rectangle((st + j * width / 2, y), width / 2, 0.004, transform=fig.transFigure, fc=c, ec=dark, lw=0.65))
        tx(st, y - 0.012, '0', 7, ha='center')
        tx(st + width, y - 0.012, f'{km} km', 7, ha='center')
        audit['比例尺'][str(km) + 'km'] = {'起点': a, '终点': inverse(bx, sy), '地面千米': dist(a, inverse(bx, sy))}
    scale(left, cfg['region']['scale_km'])
    scale(right, cfg['detail']['scale_km'])
    lb = left.get_position()
    rb = right.get_position()
    tx(lb.x0, 0.818, cfg['region']['title'], 14, weight='bold')
    tx(rb.x0, 0.818, cfg['detail']['title'], 14, weight='bold')
    tx(rb.x0, rb.y0 - 0.079, cfg.get('distance_caption', '').format_map(distances), 9.1)
    tx(rb.x0, rb.y0 - 0.109, cfg.get('access_caption', ''), 9.1)

    def leg(x, kind, color, txt, width):
        y = 0.147
        if kind == 'area':
            fig.add_artist(Rectangle((x, y - 0.005), 0.022, 0.01, transform=fig.transFigure, ec=color, fc=survey_fill, lw=width))
        else:
            fig.add_artist(Line2D([x, x + 0.025], [y, y], transform=fig.transFigure, c=color, lw=width, ls='--' if kind == 'dash' else '-'))
        tx(x + 0.031, y, txt, 8.7)
    for k in [(0.054, 'line', motorway, '高速公路', 1.25), (0.19, 'line', road, '主要公路', 0.95), (0.323, 'line', local, '其他道路', 0.52), (0.45, 'area', survey_edge, '航迹外缘', 1.8), (0.58, 'line', survey_line, '实测航线', 0.6), (0.72, 'dash', colors['inset_extent'], '右图范围', 0.95)]:
        leg(*k)
    fig.add_artist(Line2D([0.052, 0.95], [0.118, 0.118], transform=fig.transFigure, c=colors['footer_rule'], lw=0.6))
    tx(0.054, 0.087, cfg['credits'][0], 8)
    tx(0.054, 0.058, cfg['credits'][1], 8)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, format='png', dpi=300, facecolor=fig.get_facecolor())
    if args.audit:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        args.audit.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf8')
if __name__ == '__main__':
    main()
