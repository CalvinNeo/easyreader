"""Render the two sketch maps to app/img/map/*.png with headless Chrome.

    python tools/map/render_maps.py

Chrome is used rather than MuPDF because MuPDF leaves out the labels of the
Shire map: they are text inside a language switch, which MuPDF does not draw.
"""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "app" / "img" / "map"
WIDTH = 2000
MAPS = {"sketch_middle_earth.svg": "middle_earth.png", "sketch_shire.svg": "shire.png"}


def chrome() -> str:
    for name in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 "/Applications/Chromium.app/Contents/MacOS/Chromium",
                 "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
        if Path(name).exists():
            return name
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit("No Chrome or Chromium found.")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    browser = chrome()
    for svg_name, png_name in MAPS.items():
        svg = HERE / svg_name
        root = ET.parse(svg).getroot()
        vb = [float(x) for x in root.attrib["viewBox"].split()]
        width, height = WIDTH, math.ceil(WIDTH * vb[3] / vb[2])
        page = HERE / "_render.html"
        page.write_text(
            "<!doctype html><meta charset=\"utf-8\">\n"
            "<style>html,body{margin:0;background:#fff;overflow:hidden}"
            "img{display:block;width:%dpx;height:%dpx}</style>\n"
            "<img src=\"%s\" alt=\"\">\n" % (width, height, svg.name),
            encoding="utf-8")
        try:
            subprocess.run(
                [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                 "--force-device-scale-factor=1", "--window-size=%d,%d" % (width, height),
                 "--default-background-color=ffffffff",
                 "--screenshot=" + str(OUT / png_name), page.as_uri()],
                check=True, capture_output=True)
        finally:
            page.unlink()
        print("%s  %dx%d  <- %s" % (png_name, width, height, svg_name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
