"""The label anchors of the Shire sketch map, as percentages of the picture.

    python tools/map/shire_labels.py     # writes tools/map/shire_labels.json

The SVG keeps its labels as text, so each one has an exact anchor: the start
of its baseline, after the transforms of its groups.  The reader can then put
a pin beside the label instead of somewhere near it.
"""
from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SVG = HERE / "sketch_shire.svg"
OUT = HERE / "shire_labels.json"
NS = "{http://www.w3.org/2000/svg}"


def mat_mul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1],
            a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def parse_transform(s):
    m = [1, 0, 0, 1, 0, 0]
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", s or ""):
        v = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", args)]
        if name == "translate":
            t = [1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0]
        elif name == "matrix":
            t = v[:6]
        elif name == "scale":
            t = [v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0]
        elif name == "rotate":
            a = math.radians(v[0])
            c, si = math.cos(a), math.sin(a)
            if len(v) == 3:
                t = mat_mul([1, 0, 0, 1, v[1], v[2]],
                            mat_mul([c, si, -si, c, 0, 0], [1, 0, 0, 1, -v[1], -v[2]]))
            else:
                t = [c, si, -si, c, 0, 0]
        else:
            continue
        m = mat_mul(m, t)
    return m


def main() -> int:
    root = ET.parse(SVG).getroot()
    vb = [float(x) for x in root.attrib["viewBox"].split()]
    out = {}

    def walk(node, m, lang):
        m2 = mat_mul(m, parse_transform(node.attrib.get("transform", "")))
        sl = node.attrib.get("systemLanguage")
        if sl:
            lang = sl
        if node.tag == NS + "text":
            txt = " ".join("".join(node.itertext()).split())
            if txt and lang in (None, "", "en"):
                tsp = node.find(NS + "tspan")
                x = node.attrib.get("x") or (tsp is not None and tsp.attrib.get("x"))
                y = node.attrib.get("y") or (tsp is not None and tsp.attrib.get("y"))
                if x is not None and y is not None:
                    px = m2[0] * float(x) + m2[2] * float(y) + m2[4]
                    py = m2[1] * float(x) + m2[3] * float(y) + m2[5]
                    # direction of the baseline, to know which way the text runs
                    dx, dy = m2[0], m2[1]
                    n = math.hypot(dx, dy) or 1
                    out[txt] = {"x": round((px - vb[0]) / vb[2] * 100, 2),
                                "y": round((py - vb[1]) / vb[3] * 100, 2),
                                "dx": round(dx / n, 2), "dy": round(dy / n, 2)}
            return
        for c in node:
            walk(c, m2, lang)

    walk(root, [1, 0, 0, 1, 0, 0], None)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("%d labels -> %s" % (len(out), OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
