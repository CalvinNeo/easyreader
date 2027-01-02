#!/usr/bin/env python3
"""Cover the parts of a map that belong to later books with the map's own surroundings.

Every covered area takes its picture from a clean part of the same map that lies near it
(a stretch of the same forest, of the same water, of the same paper), and the colours at
the edge of the cover are bent to meet the map around it, so that the area reads as if
nothing had ever been drawn there. The map itself is not touched: the covers are separate
pictures that the book draws over it.

    python tools/veil_make.py --check     # the boxes drawn on the map, to measure by
    python tools/veil_make.py             # writes app/img/veil/*.jpg and tools/epub/veils.json
    python tools/veil_make.py --preview   # and build/veil-check/preview-*.png, the result
"""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'app'
EPUB_DIR = ROOT / 'tools' / 'epub'
CHECK_DIR = ROOT / 'build' / 'veil-check'
VEIL_DIR = APP / 'img' / 'veil'

# What is drawn on the map that a cover must never copy: the castle, the Quidditch pitch,
# the compass, the title. The names of the places of this book are found by themselves.
NOGO_DRAWINGS = [(590, 690, 800, 840), (730, 390, 870, 510), (700, 190, 860, 330), (0, 1290, 430, 1596)]


def load_map(src):
    pix = fitz.Pixmap(str(APP / src))
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].copy()


def save_png(arr, path):
    h, w = arr.shape[:2]
    fitz.Pixmap(fitz.csRGB, w, h, np.ascontiguousarray(arr).tobytes(), False).save(str(path))


def save_jpg(arr, path, quality=96):
    '''A cover as a baseline JPEG, the format of every other picture in the book.'''
    h, w = arr.shape[:2]
    pix = fitz.Pixmap(fitz.csRGB, w, h, np.ascontiguousarray(arr).tobytes(), False)
    if not shutil.which('sips'):
        pix.save(str(path), jpg_quality=quality)
        return
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'cover.png'
        pix.save(str(src))
        subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', str(quality), str(src), '--out', str(path)],
                       check=True, capture_output=True)


# ---- the red Chinese labels: where they really are -------------------------------------

def red_mask(arr):
    a = arr.astype(np.int16)
    return (a[:, :, 0] > 95) & (a[:, :, 0] - a[:, :, 1] > 45) & (a[:, :, 0] - a[:, :, 2] > 25)


def dilate(mask, r):
    for _ in range(r):
        n = np.zeros_like(mask)
        n[1:] |= mask[:-1]; n[:-1] |= mask[1:]
        n[:, 1:] |= mask[:, :-1]; n[:, :-1] |= mask[:, 1:]
        mask = n
    return mask


def components(mask):
    """The bounding boxes of the connected groups of a boolean mask."""
    h, w = mask.shape
    seen = np.zeros_like(mask)
    boxes = []
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack = [(int(y), int(x))]
        seen[y, x] = True
        x0 = x1 = int(x); y0 = y1 = int(y)
        while stack:
            cy, cx = stack.pop()
            x0 = min(x0, cx); x1 = max(x1, cx); y0 = min(y0, cy); y1 = max(y1, cy)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        boxes.append((x0, y0, x1 + 1, y1 + 1))
    return boxes


def label_groups(arr):
    """The boxes of the red labels, each a little wider than the lettering."""
    small = red_mask(arr)[::2, ::2]
    return [(x0 * 2, y0 * 2, x1 * 2, y1 * 2) for (x0, y0, x1, y1) in components(dilate(small, 2))]


def final_boxes(arr, veils):
    """The boxes the book covers, in pixels of the map.

    A box measured by eye can be a few pixels off, so it is widened to take in whatever
    red lettering reaches into it; "grow_px" adds what a label needs beyond its Chinese
    name (the English name under it, the drawing beside it).
    """
    H, W = arr.shape[:2]
    groups = label_groups(arr)
    out = []
    for v in veils:
        x0 = int(round(v['x'] / 100 * W)); y0 = int(round(v['y'] / 100 * H))
        x1 = int(round((v['x'] + v['w']) / 100 * W)); y1 = int(round((v['y'] + v['h']) / 100 * H))
        for (gx0, gy0, gx1, gy1) in groups:
            if gx0 < x1 and gx1 > x0 and gy0 < y1 and gy1 > y0:
                gx0, gy0, gx1, gy1 = gx0 - 2, gy0 - 2, gx1 + 2, gy1 + 2
                x0, y0, x1, y1 = min(x0, gx0), min(y0, gy0), max(x1, gx1), max(y1, gy1)
        g = v.get('grow_px') or [0, 0, 0, 0]
        x0 = max(0, x0 - g[0]); y0 = max(0, y0 - g[1]); x1 = min(W, x1 + g[2]); y1 = min(H, y1 + g[3])
        out.append((x0, y0, x1, y1))
    return out


# ---- where to take the picture from ------------------------------------------------------

def integral(a):
    """A summed-area table: the sum of any box of the array in four lookups."""
    out = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.float64)
    out[1:, 1:] = a.cumsum(axis=0).cumsum(axis=1)
    return out


def box_sum(sat, x0, y0, x1, y1):
    return sat[y1, x1] - sat[y0, x1] - sat[y1, x0] + sat[y0, x0]


def ring_coords(box, W, H, band):
    """The pixels in a band just outside a box: what the cover has to meet."""
    x0, y0, x1, y1 = box
    ys, xs = np.mgrid[max(0, y0 - band):min(H, y1 + band), max(0, x0 - band):min(W, x1 + band)]
    inside = (xs >= x0) & (xs < x1) & (ys >= y0) & (ys < y1)
    return ys[~inside].ravel(), xs[~inside].ravel()


def box_blur(a, r):
    """Every pixel replaced by the mean of the pixels within r of it: what a part of the
    map looks like when its detail is taken away and only the larger shapes are left."""
    H, W = a.shape
    sat = integral(a)
    ys, xs = np.arange(H), np.arange(W)
    y0, y1 = np.clip(ys - r, 0, H), np.clip(ys + r + 1, 0, H)
    x0, x1 = np.clip(xs - r, 0, W), np.clip(xs + r + 1, 0, W)
    return ((sat[y1[:, None], x1[None, :]] - sat[y0[:, None], x1[None, :]]
             - sat[y1[:, None], x0[None, :]] + sat[y0[:, None], x0[None, :]])
            / ((y1 - y0)[:, None] * (x1 - x0)[None, :]))


def find_source(arr, blur, box, nogo, red, names, step=4, band=12, near=0.01):
    """How far to move the box to find the best picture to cover it with.

    The best place is the one whose surroundings look most like the surroundings of the
    box, among the places that hold no lettering of any kind and nothing of the drawings
    named above; of two places that fit as well, the nearer one wins. The likeness is
    judged twice: on the larger shapes (a forest edge must meet a forest edge, a shore a
    shore) and on the detail.
    """
    H, W = arr.shape[:2]
    x0, y0, x1, y1 = box
    sat_nogo, sat_red = integral(nogo), integral(red)
    ys, xs = ring_coords(box, W, H, band)
    keep = ~names[ys, xs]                    # a name of this book's places may stand next to the box
    ys, xs = ys[keep][::2], xs[keep][::2]
    tgt = arr[ys, xs].astype(np.float32)
    tgt_soft = blur[ys, xs]

    def score(dx, dy):
        raw = ((arr[ys + dy, xs + dx].astype(np.float32) - tgt) ** 2).mean()
        soft = ((blur[ys + dy, xs + dx] - tgt_soft) ** 2).mean()
        return float(raw + 3 * soft)

    def allowed(dx, dy):
        sx0, sy0, sx1, sy1 = x0 + dx, y0 + dy, x1 + dx, y1 + dy
        if sx0 < band or sy0 < band or sx1 > W - band or sy1 > H - band:
            return False
        return not (box_sum(sat_nogo, sx0, sy0, sx1, sy1) > 0 or box_sum(sat_red, sx0, sy0, sx1, sy1) > 0)

    cands = []
    for dy in range(band - y0, H - band - y1 + 1, step):
        for dx in range(band - x0, W - band - x1 + 1, step):
            if allowed(dx, dy):
                cands.append((score(dx, dy) + near * (dx * dx + dy * dy), dx, dy))
    if not cands:
        return None
    _, bx, by = min(cands)
    # the search went in steps: look at every pixel around the best place
    fine = [(score(dx, dy) + near * (dx * dx + dy * dy), dx, dy)
            for dy in range(by - step, by + step + 1) for dx in range(bx - step, bx + step + 1) if allowed(dx, dy)]
    score, dx, dy = min(fine)
    return dx, dy, score


# ---- bending the picture to meet the map around it --------------------------------------

def pairs(a):
    n = a.shape[0]
    out = np.zeros(((n + 1) // 2, a.shape[1]), dtype=np.float64)
    even = n - n % 2
    out[:even // 2] = (a[0:even:2] + a[1:even:2]) / 2
    if n % 2:
        out[-1] = a[-1]
    return out


def blocks(a, h2, w2):
    h, w = a.shape[:2]
    out = np.zeros((h2, w2, a.shape[2]), dtype=np.float64)
    hh, ww = h - h % 2, w - w % 2
    out[:hh // 2, :ww // 2] = (a[0:hh:2, 0:ww:2] + a[1:hh:2, 0:ww:2] + a[0:hh:2, 1:ww:2] + a[1:hh:2, 1:ww:2]) / 4
    if h % 2:
        out[-1, :ww // 2] = (a[-1, 0:ww:2] + a[-1, 1:ww:2]) / 2
    if w % 2:
        out[:hh // 2, -1] = (a[0:hh:2, -1] + a[1:hh:2, -1]) / 2
    if h % 2 and w % 2:
        out[-1, -1] = a[-1, -1]
    return out


def down(u):
    """The same problem on a grid of half the size: the edge values averaged in pairs."""
    h, w = u.shape[0] - 2, u.shape[1] - 2
    h2, w2 = (h + 1) // 2, (w + 1) // 2
    out = np.zeros((h2 + 2, w2 + 2, u.shape[2]), dtype=np.float64)
    out[0, 1:w2 + 1] = pairs(u[0, 1:w + 1])
    out[h2 + 1, 1:w2 + 1] = pairs(u[h + 1, 1:w + 1])
    out[1:h2 + 1, 0] = pairs(u[1:h + 1, 0])
    out[1:h2 + 1, w2 + 1] = pairs(u[1:h + 1, w + 1])
    out[0, 0] = u[0, 0]; out[0, w2 + 1] = u[0, w + 1]
    out[h2 + 1, 0] = u[h + 1, 0]; out[h2 + 1, w2 + 1] = u[h + 1, w + 1]
    out[1:h2 + 1, 1:w2 + 1] = blocks(u[1:h + 1, 1:w + 1], h2, w2)
    return out


def jacobi(u, n):
    for _ in range(n):
        u[1:-1, 1:-1] = (u[:-2, 1:-1] + u[2:, 1:-1] + u[1:-1, :-2] + u[1:-1, 2:]) * 0.25


def membrane(frame, fine=150):
    """The values inside a box that meet the values on its edge and change as little as
    possible in between. frame is the box with a ring of values around it, (h+2, w+2, C).

    Solved on grids that get finer and finer, each one starting from the answer of the
    coarser one, so that the slow part of the answer is found on a small grid.
    """
    levels = [frame.astype(np.float64)]
    levels[0][1:-1, 1:-1] = 0
    while min(levels[-1].shape[0], levels[-1].shape[1]) > 14 and len(levels) < 9:
        levels.append(down(levels[-1]))
    u = levels[-1]
    jacobi(u, 6000)
    for lv in reversed(levels[:-1]):
        h, w = lv.shape[0] - 2, lv.shape[1] - 2
        inner = np.repeat(np.repeat(u[1:-1, 1:-1], 2, axis=0), 2, axis=1)[:h, :w]
        u = lv
        u[1:-1, 1:-1] = inner
        jacobi(u, fine)
    return u[1:-1, 1:-1]


def cover(arr, names, box, src, hard=False, clean=False, shear=None):
    """The picture that covers a box: the map's own content from src = (dx, dy) away, with
    its colours bent so that its edge meets the map around the box. src None: nothing but
    the map's own colours at the edge, spread evenly inside."""
    x0, y0, x1, y1 = box
    H, W = arr.shape[:2]
    bw, bh = x1 - x0, y1 - y0
    if src is None:
        ys, xs = ring_coords(box, W, H, 6)
        col = np.median(arr[ys, xs].reshape(-1, 3), axis=0).astype(np.float64)
        inside = np.broadcast_to(col, (bh, bw, 3))
        if hard:
            # for a box that lies in one colour with the forest's own edge beside it: the
            # cover is that colour and its edges are left hard, so the edge stays the map's
            return np.broadcast_to(col, (bh, bw, 3)).round().astype(np.uint8).copy()
        src_reg = np.broadcast_to(col, (bh + 2, bw + 2, 3))
    elif shear:
        # The source is slid up or down along its columns, a little at one end and the other
        # way at the other end, so that a line in it (a shore) meets the same line on the map
        # at both sides of the box. "shear" is how far to sample from at the left and right
        # edges, in pixels: positive takes the picture from lower down, which moves it up.
        dx, dy = src
        ext = int(np.ceil(max(abs(shear[0]), abs(shear[1])))) + 2
        big = arr[y0 + dy - ext:y1 + dy + ext, x0 + dx:x1 + dx].astype(np.float64)
        rows = np.arange(-1, bh + 1, dtype=np.float64)
        cols = np.arange(bw)
        slide = shear[0] + (shear[1] - shear[0]) * cols / max(1, bw - 1)
        pos = np.clip(rows[:, None] + slide[None, :] + ext, 0, big.shape[0] - 1.001)
        i0 = np.floor(pos).astype(int)
        f = (pos - i0)[:, :, None]
        warped = big[i0, cols[None, :]] * (1 - f) + big[i0 + 1, cols[None, :]] * f
        src_reg = np.empty((bh + 2, bw + 2, 3))
        src_reg[:, 1:-1] = warped
        src_reg[:, 0] = warped[:, 0]
        src_reg[:, -1] = warped[:, -1]
        inside = src_reg[1:-1, 1:-1]
    else:
        dx, dy = src
        inside = arr[y0 + dy:y1 + dy, x0 + dx:x1 + dx].astype(np.float64)
        src_reg = arr[y0 + dy - 1:y1 + dy + 1, x0 + dx - 1:x1 + dx + 1].astype(np.float64)
    # The map around the box, its own edge repeated where the box touches it. Where a name
    # of this book's places stands right next to the box, that side takes the colour of
    # the rest of itself: a cover must not take the red of the name beside it.
    around = np.pad(arr, ((1, 1), (1, 1), (0, 0)), mode='edge')[y0:y1 + 2, x0:x1 + 2].astype(np.float64)
    named = np.pad(names, 1, mode='edge')[y0:y1 + 2, x0:x1 + 2]
    sides = [around[0, 1:-1], around[-1, 1:-1], around[1:-1, 0], around[1:-1, -1]]
    marks = [named[0, 1:-1], named[-1, 1:-1], named[1:-1, 0], named[1:-1, -1]]
    for side, mark in zip(sides, marks):
        rest = side[~mark]
        if mark.any() and len(rest):
            side[mark] = np.median(rest, axis=0)
    if clean:
        # A path or a line that crosses an edge is not something to spread into the cover:
        # such a thin mark is dropped from the frame, and the edge then cuts it off cleanly.
        for side in sides:
            lum = side.mean(axis=1)
            odd = np.abs(lum - np.median(lum)) > 70
            if 0 < odd.mean() < 0.2:
                side[odd] = np.median(side[~odd], axis=0)
    return np.clip(inside + membrane(around - src_reg), 0, 255).round().astype(np.uint8)


# ---- the check pictures ---------------------------------------------------------------

FONT = {
    '0': ("111", "101", "101", "101", "111"), '1': ("010", "110", "010", "010", "111"),
    '2': ("111", "001", "111", "100", "111"), '3': ("111", "001", "111", "001", "111"),
    '4': ("101", "101", "111", "001", "001"), '5': ("111", "100", "111", "001", "111"),
    '6': ("111", "100", "111", "101", "111"), '7': ("111", "001", "001", "001", "001"),
    '8': ("111", "101", "111", "101", "111"), '9': ("111", "101", "111", "001", "111"),
}


def draw_number(img, x, y, text, s=2):
    """A number in the corner of a picture, white on blue, readable on any ground."""
    w = len(text) * 4 * s + s
    img[y:y + 5 * s + 2 * s, x:x + w + 2 * s] = (255, 255, 255)
    img[y + s:y + 6 * s, x + s:x + s + w] = (20, 60, 200)
    for i, ch in enumerate(text):
        for r, row in enumerate(FONT[ch]):
            for c, bit in enumerate(row):
                if bit == '1':
                    img[y + s + r * s:y + 2 * s + r * s, x + 2 * s + i * 4 * s + c * s:x + 3 * s + i * 4 * s + c * s] = (255, 255, 255)


def check_picture(arr, box, index, cell=(1000, 700), margin=45, outline=True):
    """The map around a box, enlarged, with a ruler on two sides."""
    H, W = arr.shape[:2]
    x0, y0, x1, y1 = box
    cx0, cy0 = max(0, x0 - margin), max(0, y0 - margin)
    cx1, cy1 = min(W, x1 + margin), min(H, y1 + margin)
    crop = arr[cy0:cy1, cx0:cx1]
    k = min(cell[0] / crop.shape[1], cell[1] / crop.shape[0], 3.0)
    ys = np.minimum((np.arange(int(crop.shape[0] * k)) / k).astype(int), crop.shape[0] - 1)
    xs = np.minimum((np.arange(int(crop.shape[1] * k)) / k).astype(int), crop.shape[1] - 1)
    img = crop[ys][:, xs].copy()
    blue = np.array([20, 60, 200], dtype=np.uint8)
    if outline:
        bx0, by0 = int((x0 - cx0) * k), int((y0 - cy0) * k)
        bx1, by1 = int((x1 - cx0) * k), int((y1 - cy0) * k)
        img[max(0, by0):by0 + 2, max(0, bx0):bx1] = blue
        img[max(0, by1 - 2):by1, max(0, bx0):bx1] = blue
        img[max(0, by0):by1, max(0, bx0):bx0 + 2] = blue
        img[max(0, by0):by1, max(0, bx1 - 2):bx1] = blue
    for x in range((cx0 // 10) * 10, cx1, 10):
        if x < cx0:
            continue
        px = int((x - cx0) * k)
        long = x % 50 == 0
        img[0:(14 if long else 6), px:px + 1] = blue
        if long:
            draw_number(img, min(px + 2, img.shape[1] - 60), 16, str(x))
    for y in range((cy0 // 10) * 10, cy1, 10):
        if y < cy0:
            continue
        py = int((y - cy0) * k)
        long = y % 50 == 0
        img[py:py + 1, 0:(14 if long else 6)] = blue
        if long:
            draw_number(img, 16, min(py + 2, img.shape[0] - 20), str(y))
    draw_number(img, img.shape[1] - 40, img.shape[0] - 22, str(index), s=3)
    return img


def sheets(pics, outdir, name):
    for i, p in enumerate(pics):
        save_png(p, outdir / ('%s-%02d.png' % (name, i)))
    for g in range(0, len(pics), 4):
        sheet = np.full((1400, 2000, 3), 235, dtype=np.uint8)
        for j, p in enumerate(pics[g:g + 4]):
            oy, ox = (j // 2) * 700, (j % 2) * 1000
            h, w = p.shape[:2]
            oy += (700 - h) // 2; ox += (1000 - w) // 2
            sheet[oy:oy + h, ox:ox + w] = p
        save_png(sheet, outdir / ('%s-sheet-%02d.png' % (name, g // 4 + 1)))


def make(m, preview=False, check=False):
    arr = load_map(m['src'])
    H, W = arr.shape[:2]
    veils = m['veil']
    boxes = final_boxes(arr, veils)
    if check:
        CHECK_DIR.mkdir(parents=True, exist_ok=True)
        sheets([check_picture(arr, b, i) for i, b in enumerate(boxes)], CHECK_DIR, 'box')
        for i, (b, v) in enumerate(zip(boxes, veils)):
            print('%2d %-46s x %4d..%4d  y %4d..%4d  (%dx%d)' % (i, v.get('what', ''), b[0], b[2], b[1], b[3], b[2] - b[0], b[3] - b[1]))
        return

    # What a cover must not copy: the covers themselves, the names of the places of this
    # book (their red lettering, and the English under it), the drawings named above.
    nogo = np.zeros((H, W), dtype=bool)
    for (x0, y0, x1, y1) in boxes:
        nogo[max(0, y0 - 6):min(H, y1 + 6), max(0, x0 - 6):min(W, x1 + 6)] = True
    for (gx0, gy0, gx1, gy1) in label_groups(arr):
        if any(gx0 < x1 and gx1 > x0 and gy0 < y1 and gy1 > y0 for (x0, y0, x1, y1) in boxes):
            continue
        nogo[max(0, gy0 - 10):min(H, gy1 + 34), max(0, gx0 - 14):min(W, gx1 + 14)] = True
    for (x0, y0, x1, y1) in NOGO_DRAWINGS:
        nogo[y0:y1, x0:x1] = True
    red = red_mask(arr)
    # every label on the map, as a mask of its own, for the frames: a cover's edge must
    # not take the red of a name that stands beside it, or of its own
    names = np.zeros((H, W), dtype=bool)
    for (gx0, gy0, gx1, gy1) in label_groups(arr):
        names[max(0, gy0 - 10):min(H, gy1 + 34), max(0, gx0 - 14):min(W, gx1 + 14)] = True

    work = arr.copy()
    out = [None] * len(veils)
    report = [None] * len(veils)
    # The small covers first: the big ones then meet a map that already has them on it.
    for i in sorted(range(len(veils)), key=lambda i: (boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1])):
        v, box = veils[i], boxes[i]
        if v.get('fill') == 'flat':
            found = None
        elif v.get('from'):
            found = (v['from'][0], v['from'][1], 0)
        else:
            found = find_source(work, box_blur(work.astype(np.float64).mean(axis=2), 6), box, nogo, red, names)
        src = found[:2] if found else None
        patch = cover(work, names, box, src, hard=bool(v.get('hard')), clean=bool(v.get('clean')), shear=v.get('shear'))
        work[box[1]:box[3], box[0]:box[2]] = patch
        col = patch.reshape(-1, 3).mean(axis=0).round().astype(int)
        out[i] = {'x': round(box[0] / W * 100, 4), 'y': round(box[1] / H * 100, 4),
                  'w': round((box[2] - box[0]) / W * 100, 4), 'h': round((box[3] - box[1]) / H * 100, 4),
                  'src': 'img/veil/veil-%s-%02d.jpg' % (m['id'], i),
                  'color': '#%02x%02x%02x' % tuple(col),
                  '_from': list(src) if src else 'flat'}
        report[i] = '%2d %-40s %4dx%-4d  %s' % (i, v.get('what', '')[:40], box[2] - box[0], box[3] - box[1],
                                               ('from (%+d, %+d)  fit %.0f' % found) if found else 'flat')
        if v.get('shear'):
            report[i] += '  shear %+.1f..%+.1f' % tuple(v['shear'])

    VEIL_DIR.mkdir(parents=True, exist_ok=True)
    for i, v in enumerate(out):
        save_jpg(work[boxes[i][1]:boxes[i][3], boxes[i][0]:boxes[i][2]], VEIL_DIR / ('veil-%s-%02d.jpg' % (m['id'], i)))
    path = EPUB_DIR / 'veils.json'
    data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    data[m['id']] = out
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('\n'.join(report))
    if preview:
        CHECK_DIR.mkdir(parents=True, exist_ok=True)
        save_png(work, CHECK_DIR / 'preview.png')
        sheets([check_picture(work, b, i, outline=False) for i, b in enumerate(boxes)], CHECK_DIR, 'cover')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='write the boxes drawn on the map to build/veil-check')
    ap.add_argument('--preview', action='store_true', help='write the covered map to build/veil-check')
    args = ap.parse_args()
    maps = json.loads((EPUB_DIR / 'maps.json').read_text(encoding='utf-8'))['maps']
    for m in maps:
        if m.get('veil'):
            make(m, preview=args.preview, check=args.check)


if __name__ == '__main__':
    main()
