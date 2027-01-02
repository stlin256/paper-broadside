#!/usr/bin/env python3
"""Annotated page crops for the DRILL WM-size scaling margin evidence.

Usage: python3 make_figures.py path/to/DRILL.pdf
The PDF is the public arXiv v1 paper: https://arxiv.org/pdf/2610.30814v1
"""

import json
import sys
from pathlib import Path

import fitz
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

PDF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("DRILL.pdf")
OUT = Path(__file__).resolve().parent
DPI = 200
ZOOM = DPI / 72
RED = (220 / 255, 0, 0)
PAD = 1.5  # pt of breathing room around a box

# Label placement: x in PDF points, ha/size for the small black text.
CELL_LABEL = dict(x=191.5, ha="right", size=5)
MARGIN_LABEL = dict(x=508, ha="left", size=6.5)

FIGS = [
    dict(
        file="drill-p7-table1.png",
        page=7,
        clip=fitz.Rect(100, 68, 505, 200),
        region=fitz.Rect(190, 90, 230, 160),  # LIBERO column of Table 1
        boxes=[
            dict(label="WMPO 64.2", queries=["64.2±1.6"], text=CELL_LABEL),
            dict(label="DRILL-IMG 81.3", queries=["81.3±1.3"], text=CELL_LABEL),
        ],
    ),
    dict(
        file="drill-p8-scaling.png",
        page=8,
        clip=fitz.Rect(100, 470, 590, 640),
        region=fitz.Rect(100, 470, 510, 640),
        boxes=[
            dict(label="S5.3: 13.1 at 1.2B",
                 queries=["Scaling and coupling", "16.4 at 7B"], text=MARGIN_LABEL),
            dict(label="S5.4: 17.1 points",
                 queries=["it recovers", "11.9 of the 17.1 points"], text=MARGIN_LABEL),
        ],
    ),
    dict(
        file="drill-p29-f6.png",
        page=29,
        clip=fitz.Rect(100, 212, 600, 285),
        region=fitz.Rect(100, 230, 510, 270),
        boxes=[
            dict(label="F.6: +7.9 on RoboCasa",
                 queries=["Small WM regime. Below", "on RoboCasa with 5 seeds"],
                 text=MARGIN_LABEL),
        ],
    ),
]


def line_rects(page):
    """Line bboxes from get_text('dict'), used to see the real column geometry."""
    return [fitz.Rect(l["bbox"]) for b in page.get_text("dict")["blocks"]
            if b["type"] == 0 for l in b["lines"]]


def snap(page, lines, queries, region):
    """Union of the text lines holding search_for hits inside the expected column."""
    picked = []
    for q in queries:
        for hit in (fitz.Rect(r) for r in page.search_for(q)):
            if not region.contains(hit):  # search_for can return hits from other columns
                continue
            for line in lines:
                if line.intersects(hit) and line.y0 <= hit.y0 + 0.5 and line.y1 >= hit.y1 - 0.5:
                    picked.append(line)
    assert picked, f"no line matched {queries} in {region}"
    return fitz.Rect(min(r.x0 for r in picked), min(r.y0 for r in picked),
                     max(r.x1 for r in picked), max(r.y1 for r in picked))


def render(doc, spec):
    page = doc[spec["page"] - 1]
    pix = page.get_pixmap(dpi=DPI, alpha=False)  # full page at 200 dpi
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    clip = spec["clip"]
    ox, oy = round(clip.x0 * ZOOM), round(clip.y0 * ZOOM)
    w, h = round(clip.x1 * ZOOM) - ox, round(clip.y1 * ZOOM) - oy
    crop = img[oy:oy + h, ox:ox + w]

    fig = plt.figure(figsize=(w / DPI, h / DPI), dpi=DPI)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(crop)
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")

    lines = line_rects(page)
    boxes = []
    for spec_box in spec["boxes"]:
        r = snap(page, lines, spec_box["queries"], spec["region"])
        r = fitz.Rect(r.x0 - PAD, r.y0 - PAD, r.x1 + PAD, r.y1 + PAD)
        px, py = r.x0 * ZOOM - ox, r.y0 * ZOOM - oy
        pw, ph = r.width * ZOOM, r.height * ZOOM
        ax.add_patch(Rectangle((px, py), pw, ph, linewidth=2.5,
                               facecolor=RED + (0.12,), edgecolor=RED))
        t = spec_box["text"]
        ax.text(t["x"] * ZOOM - ox, (py + ph / 2), spec_box["label"],
                fontsize=t["size"], color="black", ha=t["ha"], va="center")
        boxes.append((spec_box["label"], px, py, pw, ph))

    path = OUT / spec["file"]
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    png = plt.imread(str(path))
    png_h, png_w = png.shape[:2]
    sx, sy = png_w / w, png_h / h  # exact mapping onto the saved PNG
    pcts = [dict(label=label, x=round(100 * px * sx / png_w, 1),
                 y=round(100 * py * sy / png_h, 1),
                 w=round(100 * pw * sx / png_w, 1),
                 h=round(100 * ph * sy / png_h, 1))
            for label, px, py, pw, ph in boxes]
    return png_w, png_h, [b["label"] for b in pcts], dict(file=spec["file"], boxes=pcts)


def main():
    doc = fitz.open(PDF)
    regions = []
    for spec in FIGS:
        w, h, labels, entry = render(doc, spec)
        regions.append(entry)
        print(f"{spec['file']}: {w} x {h} px, {len(labels)} boxes: {', '.join(labels)}")
    doc.close()

    path = OUT / "box_regions.json"
    path.write_text(json.dumps(regions, indent=2) + "\n")
    print("\nbox_regions.json:")
    print(path.read_text(), end="")


if __name__ == "__main__":
    main()
