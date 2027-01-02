"""Draw the app icons: a gold ring on a dark ground. No dependencies."""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "app" / "icons"


def png(path: Path, size: int, pixel) -> None:
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            rows.extend(pixel(x, y, size))
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


def ring(x, y, size, rounded):
    """RGBA for one pixel of a gold ring on a dark green ground."""
    cx = cy = size / 2
    u, v = (x + 0.5 - cx) / size, (y + 0.5 - cy) / size
    r = math.hypot(u, v)
    outer, inner = 0.34, 0.245
    # background
    base = (0.07, 0.10, 0.09)
    glow = max(0.0, 1 - r / 0.62) ** 2
    col = [base[i] + glow * (0.20, 0.16, 0.05)[i] for i in range(3)]
    if rounded and max(abs(u), abs(v)) > 0.5:
        return (0, 0, 0, 0)
    a = 1.0
    if inner < r < outer:
        t = (r - inner) / (outer - inner)          # 0 inner edge, 1 outer edge
        shade = 0.55 + 0.45 * math.sin(t * math.pi)  # rounded band
        light = 0.75 + 0.35 * math.cos(math.atan2(v, u) - 2.2)
        gold = (1.0 * shade * light, 0.78 * shade * light, 0.30 * shade * light)
        edge = min(t, 1 - t) / 0.12
        a = max(0.0, min(1.0, edge))
        col = [min(1.0, gold[i]) for i in range(3)]
    return tuple(int(255 * c) for c in col) + (int(255 * a),)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, rounded in (("icon-192.png", 192, False), ("icon-512.png", 512, False),
                                ("apple-touch-icon.png", 180, False), ("favicon.png", 64, True)):
        png(OUT / name, size, lambda x, y, s, r=rounded: ring(x, y, s, r))
        print("wrote", OUT / name, size)


if __name__ == "__main__":
    main()
