#!/usr/bin/env python3
"""Render a sky130 GDS (ORFS 6_final.gds) to PNG with matplotlib: full chip + optional zoom window."""
from __future__ import annotations

import sys
import gdstk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

# sky130 (layer, datatype) -> (name, colour, alpha, zorder)
LAYERS = {
    (64, 20): ("nwell", "#9fb3c8", 0.10, 1),
    (65, 20): ("diff", "#3aa655", 0.35, 2),
    (66, 20): ("poly", "#d94848", 0.45, 3),
    (67, 20): ("li1", "#b06ad9", 0.35, 4),
    (68, 20): ("met1", "#2a78d6", 0.40, 5),
    (69, 20): ("met2", "#e08a1e", 0.45, 6),
    (70, 20): ("met3", "#1f9e89", 0.45, 7),
    (71, 20): ("met4", "#c2408f", 0.40, 8),
    (72, 20): ("met5", "#6b6b6b", 0.35, 9),
}


def load(gds_path):
    lib = gdstk.read_gds(gds_path)
    top = max(lib.top_level(), key=lambda c: len(c.get_polygons(depth=0)) + len(c.references))
    polys = top.get_polygons(include_paths=True)
    by = {}
    for p in polys:
        k = (p.layer, p.datatype)
        if k in LAYERS:
            by.setdefault(k, []).append(p.points)
    (x0, y0), (x1, y1) = top.bounding_box()
    return by, (x0, y0, x1, y1), top.name


def render(gds_path, out_png, title="", zoom=None, layers=None, dpi=220, size=7.5):
    by, (x0, y0, x1, y1), name = load(gds_path)
    fig, ax = plt.subplots(figsize=(size, size * (y1 - y0) / max(1e-9, x1 - x0)), dpi=dpi)
    fig.patch.set_facecolor("#0b0e14"); ax.set_facecolor("#0b0e14")
    for k, pts in sorted(by.items(), key=lambda kv: LAYERS[kv[0]][3]):
        nm, col, a, z = LAYERS[k]
        if layers and nm not in layers:
            continue
        ax.add_collection(PolyCollection(pts, facecolors=col, edgecolors="none", alpha=a, zorder=z))
    if zoom:
        zx, zy, zw = zoom
        ax.set_xlim(zx, zx + zw); ax.set_ylim(zy, zy + zw)
    else:
        ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color("#444")
    if title:
        ax.set_title(title, color="white", fontsize=10)
    fig.savefig(out_png, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return {"die_um": (round(x1 - x0, 2), round(y1 - y0, 2)), "cell": name,
            "polygons": {LAYERS[k][0]: len(v) for k, v in by.items()}}


if __name__ == "__main__":
    print(render(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
