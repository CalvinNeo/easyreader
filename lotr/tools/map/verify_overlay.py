"""Draw the place pins on the two maps, for checking the coordinates by eye.

    python tools/map/verify_overlay.py [name ...] [--grid] [--labels]

Writes tools/map/ov_*.png: a red dot with the index of the place on the map,
a blue one for a second pin on the other map, and, with --labels, a green dot
where each label of the Shire map starts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
LOTR = HERE.parent.parent
PLACES = json.loads((LOTR / "data" / "places.json").read_text(encoding="utf-8"))

CROPS = {
    "me_nw": ("middle_earth", (0.0, 0.0, 0.64, 0.64), 1.5),
    "me_se": ("middle_earth", (0.36, 0.34, 1.0, 1.0), 1.5),
    "me_mid": ("middle_earth", (0.22, 0.12, 0.66, 0.56), 2.0),
    "sh_w": ("shire", (0.0, 0.0, 0.58, 1.0), 1.5),
    "sh_e": ("shire", (0.42, 0.0, 1.0, 1.0), 1.5),
    "sh_mid": ("shire", (0.24, 0.14, 0.56, 0.64), 2.4),

    "me_w": ("middle_earth", (0.0, 0.06, 0.24, 0.42), 3.6),
    "me_bree": ("middle_earth", (0.28, 0.12, 0.46, 0.30), 5.0),
    "me_riv": ("middle_earth", (0.44, 0.13, 0.58, 0.40), 4.0),
    "me_and": ("middle_earth", (0.42, 0.42, 0.74, 0.68), 2.6),
    "me_mor": ("middle_earth", (0.66, 0.48, 0.90, 0.70), 3.6),
    "me_ne": ("middle_earth", (0.50, 0.02, 0.92, 0.24), 2.2),
    "c_bree": ("middle_earth", (0.29, 0.17, 0.43, 0.275), 6.0),
    "c_pass": ("middle_earth", (0.46, 0.12, 0.58, 0.245), 6.0),
    "c_moria": ("middle_earth", (0.44, 0.29, 0.58, 0.40), 6.0),
    "c_mordor": ("middle_earth", (0.70, 0.52, 0.86, 0.66), 5.0),
    "c_and": ("middle_earth", (0.57, 0.47, 0.70, 0.60), 6.0),
    "c_glad": ("middle_earth", (0.50, 0.08, 0.64, 0.22), 6.0),
    "sh_stone": ("shire", (0.37, 0.42, 0.47, 0.53), 8.0),
    "sh_tuck": ("shire", (0.24, 0.48, 0.50, 0.74), 3.0),
    "z_buck": ("shire", (0.80, 0.40, 0.96, 0.62), 6.0),
    "z_hob": ("shire", (0.31, 0.26, 0.45, 0.44), 7.0),
}


def render(name: str, grid: bool, labels: bool, clean: bool = False) -> None:
    map_id, (x0, y0, x1, y1), zoom = CROPS[name]
    m = next(mm for mm in PLACES["maps"] if mm["id"] == map_id)
    pix = fitz.Pixmap(str(LOTR / "app" / m["src"]))
    W, H = pix.width, pix.height
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_image(page.rect, pixmap=pix)
    if grid:
        for i in range(0, 101, 5):
            col = (0.9, 0.1, 0.9) if i % 10 == 0 else (0.9, 0.6, 0.9)
            page.draw_line(fitz.Point(i * W / 100, 0), fitz.Point(i * W / 100, H),
                           color=col, width=1)
            page.draw_line(fitz.Point(0, i * H / 100), fitz.Point(W, i * H / 100),
                           color=col, width=1)
            page.insert_text(fitz.Point(i * W / 100 + 2, 12), str(i), fontsize=13,
                             color=(0.7, 0, 0.7), fontname="helv")
            page.insert_text(fitz.Point(2, i * H / 100 + 12), str(i), fontsize=13,
                             color=(0.7, 0, 0.7), fontname="helv")
    legend = []
    if labels and not clean:
        lab = json.loads((HERE / "shire_labels.json").read_text(encoding="utf-8"))
        for i, (txt, a) in enumerate(sorted(lab.items(), key=lambda kv: (kv[1]["y"], kv[1]["x"]))):
            px, py = a["x"] / 100 * W, a["y"] / 100 * H
            page.draw_circle(fitz.Point(px, py), 5, color=(1, 1, 1), fill=(0, 0.55, 0.1), width=1)
            page.insert_text(fitz.Point(px + 6, py - 5), "L%d" % i, fontsize=15,
                             color=(0, 0.45, 0.05), fontname="helv")
            legend.append("L%d=%s" % (i, txt))
    for i, (pid, e) in enumerate(sorted(PLACES["places"].items())) if not clean else []:
        for k, (mid, x, y) in enumerate(e["loc"]):
            if mid != map_id:
                continue
            px, py = x / 100 * W, y / 100 * H
            col = (0.85, 0.05, 0.05) if k == 0 else (0.05, 0.3, 0.9)
            page.draw_circle(fitz.Point(px, py), 7, color=(1, 1, 1), fill=col, width=2)
            page.insert_text(fitz.Point(px + 9, py - 6), str(i), fontsize=22,
                             color=col, fontname="helv")
            if k == 0:
                legend.append("%d=%s" % (i, pid))
    clip = fitz.Rect(x0 * W, y0 * H, x1 * W, y1 * H)
    out = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
    path = HERE / ("ov_%s.png" % name)
    out.save(str(path))
    print("%s  %dx%d  %s" % (name, out.width, out.height, path))
    print("   " + "  ".join(legend))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for n in (args or list(CROPS)):
        render(n, "--grid" in sys.argv, "--labels" in sys.argv, "--clean" in sys.argv)
