"""Matplotlib rendered layout check; caller registers semantic content explicitly.

groups/protected: {name: [Artist, ...]}. Each decoration group includes its
bar/symbols AND text. Lines/patch outlines are checked as paths; text/collections
use conservative display bboxes. Ordinary background fills need not be registered.
Call after final layout, before export. This does not validate geographic scale.
"""
from itertools import combinations
import math
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import Bbox


def _visible(artists):
    return [a for a in artists if a.get_visible()]


def _bbox(artists, renderer):
    boxes = [a.get_window_extent(renderer) for a in _visible(artists)]
    if not boxes or any(not all(math.isfinite(v) for v in b.extents) for b in boxes):
        raise ValueError('empty or non-finite rendered group bounds')
    return Bbox.union(boxes)


def audit_layout(fig, *, groups, protected, clearance_mm=2.0):
    """Return passed/failed/not_checked with rendered bounds and named issues.

    No auto-discovery guarantee: omitted layers, raster internals and nonrectangular
    clipping require separate visual review. Path checks are conservative, including
    dashed gaps; artist axes rectangular clipping is respected.
    """
    if clearance_mm < 0 or not math.isfinite(clearance_mm):
        raise ValueError('clearance_mm must be finite and nonnegative')
    if not groups or not protected or not any(_visible(v) for v in protected.values()):
        return dict(status='not_checked', issues=['missing decorations or protected content'])
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    pad = clearance_mm / 25.4 * fig.dpi
    issues = []
    boxes = {}
    for name, artists in groups.items():
        try:
            box = _bbox(artists, renderer)
        except ValueError as exc:
            issues.append(dict(kind='invalid_group', group=name, detail=str(exc)))
            continue
        boxes[name] = box
        if not fig.bbox.fully_contains(*box.p0) or not fig.bbox.fully_contains(*box.p1):
            issues.append(dict(kind='clipped_at_figure', group=name))
        expanded = box.padded(pad)
        for pname, content in protected.items():
            for artist in _visible(content):
                clip = artist.axes.bbox if artist.get_clip_on() and artist.axes else fig.bbox
                area = Bbox.intersection(expanded, clip)
                if area is None:
                    continue
                if isinstance(artist, (Line2D, Patch)):
                    # Boundary paths, not entire filled polygons: do not mark every
                    # interior point as blocked just because a boundary encloses it.
                    path = artist.get_transform().transform_path(artist.get_path())
                    stroke = artist.get_linewidth() * fig.dpi / 72 / 2
                    hit = path.intersects_bbox(area.padded(stroke), filled=False)
                else:
                    content_box = artist.get_window_extent(renderer)
                    if not all(math.isfinite(v) for v in content_box.extents):
                        issues.append(dict(kind='unsupported_bounds', protected=pname))
                        continue
                    hit = content_box.overlaps(area)
                if hit:
                    issues.append(dict(kind='content_collision_or_clearance', group=name, protected=pname))
                    break
    for (an, a), (bn, b) in combinations(boxes.items(), 2):
        if a.padded(pad).overlaps(b):
            issues.append(dict(kind='decoration_collision_or_clearance', group=an, other=bn))
    return dict(status='failed' if issues else 'passed', issues=issues,
                clearance_mm=clearance_mm, figure_inches=list(fig.get_size_inches()),
                dpi=fig.dpi, group_bounds_px={k:list(b.extents) for k,b in boxes.items()},
                protected_names=list(protected),
                coverage='registered vector paths and rendered bounds only; visual review still required')
