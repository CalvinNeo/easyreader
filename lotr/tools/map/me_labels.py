"""The label boxes of the Middle-earth sketch map, as percentages of the picture.

    python tools/map/me_labels.py       # writes tools/map/me_labels.json

Most labels of that map are outlines with an aria-label, so their box can be
computed from the glyph paths.  A few older ones have no label: they are
written to the console with their box, to be named by eye.
"""
from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SVG = HERE / "sketch_middle_earth.svg"
OUT = HERE / "me_labels.json"
NS = "{http://www.w3.org/2000/svg}"
NUM = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"


def mat_mul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1],
            a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def parse_transform(s):
    m = [1, 0, 0, 1, 0, 0]
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", s or ""):
        v = [float(x) for x in re.findall(NUM, args)]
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


def path_points(d):
    """Every point a path touches, control points included: enough for a box."""
    pts, x, y, cmd = [], 0.0, 0.0, ""
    for tok in re.finditer(r"([MmLlHhVvCcSsQqTtAaZz])|(" + NUM + ")", d):
        if tok.group(1):
            cmd = tok.group(1)
            if cmd in "Zz":
                continue
            continue
        n = float(tok.group(2))
        rel = cmd.islower()
        c = cmd.lower()
        if c == "h":
            x = x + n if rel else n
            pts.append((x, y))
        elif c == "v":
            y = y + n if rel else n
            pts.append((x, y))
        elif c == "a":
            pass  # handled when the whole segment is read: see below
        else:
            # pairs of numbers; the first pair of a relative move is relative
            pass
    # second pass, pair by pair, so that arcs and curves are handled
    pts, x, y = [], 0.0, 0.0
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|" + NUM, d)
    i, cmd = 0, ""
    need = {"m": 2, "l": 2, "t": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "a": 7}
    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in "Zz":
                continue
            if cmd in "Mm":
                # a move may be followed by line pairs
                continue
        c = cmd.lower()
        k = need[c]
        if i + k > len(tokens):
            break
        v = [float(x_) for x_ in tokens[i:i + k]]
        i += k
        if c in ("m", "l", "t"):
            nx, ny = (x + v[0], y + v[1]) if cmd.islower() else (v[0], v[1])
            pts += [(nx, ny)]
            x, y = nx, ny
            if c == "m":
                cmd = "l" if cmd.islower() else "L"
        elif c == "h":
            x = x + v[0] if cmd.islower() else v[0]
            pts.append((x, y))
        elif c == "v":
            y = y + v[0] if cmd.islower() else v[0]
            pts.append((x, y))
        elif c in ("c", "s", "q"):
            for j in range(0, k, 2):
                px, py = v[j], v[j + 1]
                if cmd.islower():
                    px, py = x + px, y + py
                pts.append((px, py))
            nx, ny = v[k - 2], v[k - 1]
            x, y = (x + nx, y + ny) if cmd.islower() else (nx, ny)
        elif c == "a":
            nx, ny = v[5], v[6]
            x, y = (x + nx, y + ny) if cmd.islower() else (nx, ny)
            pts.append((x, y))
    return pts


def main() -> int:
    root = ET.parse(SVG).getroot()
    vb = [float(x) for x in root.attrib["viewBox"].split()]
    named, unnamed = {}, []

    def box_of(node, m):
        xs, ys = [], []
        for p in node.iter(NS + "path"):
            mm = mat_mul(m, parse_transform(p.attrib.get("transform", "")))
            for px, py in path_points(p.attrib.get("d", "")):
                xs.append(mm[0] * px + mm[2] * py + mm[4])
                ys.append(mm[1] * px + mm[3] * py + mm[5])
        if not xs:
            return None
        return [round((min(xs) - vb[0]) / vb[2] * 100, 2),
                round((min(ys) - vb[1]) / vb[3] * 100, 2),
                round((max(xs) - vb[0]) / vb[2] * 100, 2),
                round((max(ys) - vb[1]) / vb[3] * 100, 2)]

    def walk(node, m):
        m2 = mat_mul(m, parse_transform(node.attrib.get("transform", "")))
        if node.tag == NS + "g":
            kids = [c for c in node if c.tag == NS + "path"]
            style = (kids[0].attrib.get("style") or "") if kids else ""
            is_text = bool(kids) and "font-" in style
            label = node.attrib.get("aria-label")
            if is_text and label:
                b = box_of(node, m2)
                if b:
                    named[" ".join(label.split())] = b
                return
            if is_text:
                b = box_of(node, m2)
                if b:
                    fs = re.search(r"font-size:([\d.]+)", style)
                    unnamed.append((b, len(kids), fs.group(1) if fs else "?"))
                return
        for c in node:
            walk(c, m2)

    walk(root, [1, 0, 0, 1, 0, 0])
    OUT.write_text(json.dumps(named, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("%d named labels -> %s" % (len(named), OUT))
    for k in sorted(named, key=lambda k: (named[k][1], named[k][0])):
        b = named[k]
        print("  %-32s x %6.2f..%6.2f  y %6.2f..%6.2f   mid %6.2f %6.2f" % (
            k[:32], b[0], b[2], b[1], b[3], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))
    print("%d unnamed text groups:" % len(unnamed))
    for b, n, fs in sorted(unnamed, key=lambda t: (t[0][1], t[0][0])):
        print("  x %6.2f..%6.2f  y %6.2f..%6.2f   mid %6.2f %6.2f   glyphs %d  size %s" % (
            b[0], b[2], b[1], b[3], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, n, fs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
