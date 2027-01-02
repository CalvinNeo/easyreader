"""The symbols of the two sketch maps with their boxes, as percentages.

    python tools/map/symbols.py sketch_shire.svg [more.svg ...]

Used to place pins on things the map draws but does not label: a house, a
bridge, a wood, a river.  Everything is printed grouped by colour.
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import me_labels as M

NS = M.NS
HERE = Path(__file__).resolve().parent


def colour(style: str, attr: str) -> str:
    m = re.search(r"(?:^|;)\s*" + attr + r"\s*:\s*([^;]+)", style or "")
    if m:
        return m.group(1).strip().lower()
    return (style or "").strip().lower() if attr == "fill" else ""


def shape_points(el) -> list:
    a = el.attrib
    tag = el.tag.replace(NS, "")
    if tag == "rect":
        x, y, w, h = (float(a.get(k, 0)) for k in ("x", "y", "width", "height"))
        return [(x, y), (x + w, y), (x, y + h), (x + w, y + h)]
    if tag == "circle":
        cx, cy, r = (float(a.get(k, 0)) for k in ("cx", "cy", "r"))
        return [(cx - r, cy - r), (cx + r, cy + r)]
    if tag == "ellipse":
        cx, cy = float(a.get("cx", 0)), float(a.get("cy", 0))
        rx, ry = float(a.get("rx", 0)), float(a.get("ry", 0))
        return [(cx - rx, cy - ry), (cx + rx, cy + ry)]
    if tag == "path":
        return M.path_points(a.get("d", ""))
    return []


def main() -> int:
    for name in sys.argv[1:]:
        root = ET.parse(HERE / name).getroot()
        vb = [float(x) for x in root.attrib["viewBox"].split()]
        W, H = vb[2], vb[3]
        rows = []

        def walk(node, m):
            m2 = M.mat_mul(m, M.parse_transform(node.attrib.get("transform", "")))
            if node.tag.replace(NS, "") in ("rect", "circle", "ellipse", "path"):
                pts = shape_points(node)
                if pts:
                    xs = [m2[0] * x + m2[2] * y + m2[4] for x, y in pts]
                    ys = [m2[1] * x + m2[3] * y + m2[5] for x, y in pts]
                    style = node.attrib.get("style", "")
                    rows.append({
                        "tag": node.tag.replace(NS, ""),
                        "fill": colour(style, "fill") or node.attrib.get("fill", "").lower(),
                        "stroke": colour(style, "stroke") or node.attrib.get("stroke", "").lower(),
                        "box": [(min(xs) - vb[0]) / W * 100, (min(ys) - vb[1]) / H * 100,
                                (max(xs) - vb[0]) / W * 100, (max(ys) - vb[1]) / H * 100],
                    })
                return
            for c in node:
                walk(c, m2)

        walk(root, [1, 0, 0, 1, 0, 0])
        print("=====", name, "shapes:", len(rows))

        def show(title, pred, limit=400, smallest=False):
            got = [r for r in rows if pred(r)]
            got.sort(key=lambda r: (r["box"][1], r["box"][0]))
            if smallest:
                got.sort(key=lambda r: (r["box"][2] - r["box"][0]) * (r["box"][3] - r["box"][1]))
            print("--", title, len(got))
            for r in got[:limit]:
                b = r["box"]
                print("   %-5s %-8s %-8s  x %6.2f..%6.2f  y %6.2f..%6.2f   mid %6.2f %6.2f" % (
                    r["tag"], r["fill"][:8], r["stroke"][:8], b[0], b[2], b[1], b[3],
                    (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

        black = lambda r: r["fill"] in ("#000000", "#010101", "black", "#111111")
        if "shire" in name:
            # houses and villages: green boxes whose black outline is all one sees
            houses = [r for r in rows if r["tag"] == "rect" and r["stroke"] in ("#010101", "#000000")]
            print("-- buildings", len(houses))
            clusters = []
            for r in sorted(houses, key=lambda r: (r["box"][1], r["box"][0])):
                b = r["box"]
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                hit = None
                for c in clusters:
                    if abs(c["x"] - cx) < 1.3 and abs(c["y"] - cy) < 1.6:
                        hit = c
                        break
                if hit is None:
                    clusters.append({"x": cx, "y": cy, "n": 1, "box": list(b)})
                else:
                    hit["n"] += 1
                    hit["x"] = (hit["x"] * (hit["n"] - 1) + cx) / hit["n"]
                    hit["y"] = (hit["y"] * (hit["n"] - 1) + cy) / hit["n"]
                    bb = hit["box"]
                    hit["box"] = [min(bb[0], b[0]), min(bb[1], b[1]), max(bb[2], b[2]), max(bb[3], b[3])]
            labels = json.loads((HERE / "shire_labels.json").read_text(encoding="utf-8"))
            for c in sorted(clusters, key=lambda c: (c["y"], c["x"])):
                near = sorted(labels.items(), key=lambda kv: (kv[1]["x"] - c["x"]) ** 2 + (kv[1]["y"] - c["y"]) ** 2)[:2]
                print("   %3d houses  mid %6.2f %6.2f   box x %6.2f..%6.2f y %6.2f..%6.2f   near: %s" % (
                    c["n"], c["x"], c["y"], c["box"][0], c["box"][2], c["box"][1], c["box"][3],
                    ", ".join("%s (%.1f,%.1f)" % (k, v["x"], v["y"]) for k, v in near)))
            show("black strokes", black, 5)
            show("brown symbols", lambda r: any(c in (r["fill"] + r["stroke"]) for c in
                 ("9e4a20", "994f45", "9d5a41")) and (r["box"][2] - r["box"][0]) < 12, 60)
            show("hedge", lambda r: "479333" in (r["fill"] + r["stroke"]), 20)
            show("wide blue", lambda r: "1530c9" in r["fill"] or "1c29f3" in r["fill"], 20)
        else:
            show("black marks", black, 80)
            show("purple", lambda r: any(c in r["fill"] for c in ("aaa3f5", "9faaf2")), 20)
            show("green", lambda r: any(c in r["fill"] for c in ("2ec32b", "63c64f")), 30)
            show("red-brown", lambda r: any(c in (r["fill"] + r["stroke"]) for c in
                 ("a72c1a", "972c2c", "962828", "a03230", "321cbb")), 40)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
