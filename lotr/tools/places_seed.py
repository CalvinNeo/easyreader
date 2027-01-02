"""Where the places of the book are on the two sketch maps.

    python tools/places_seed.py        # writes data/places.json

Coordinates are percentages of the picture (0..100 from the left and from the
top), read off the rendered maps with a grid; tools/map/verify_overlay.py draws
them back on the maps for checking.  A place has one pin on its own map and,
when it is also worth showing on the other map, a second pin there.

Three flags travel with a pin:
    approx  the map does not mark the place itself, so the pin is by eye
    edge    the place lies off the map; the pin sits on the edge it lies beyond
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "data" / "places.json"

MAPS = [
    {"id": "middle_earth", "title": "Middle-earth", "zh": "中洲",
     "src": "img/map/middle_earth.png", "w": 2000, "h": 1580, "work": "Sketch Map of Middle-earth",
     "by": "Chiswick Chap", "licence": "CC BY-SA 4.0",
     "url": "https://commons.wikimedia.org/wiki/File:Sketch_Map_of_Middle-earth.svg"},
    {"id": "shire", "title": "The Shire", "zh": "夏尔",
     "src": "img/map/shire.png", "w": 2000, "h": 1186, "work": "Sketch Map of The Shire",
     "by": "Chiswick Chap", "licence": "CC BY-SA 4.0",
     "url": "https://commons.wikimedia.org/wiki/File:Sketch_Map_of_The_Shire.svg"},
]

# id -> (x, y) on the Middle-earth map
MIDDLE_EARTH = {
    "greyhavens": (17.00, 23.20),
    "shire": (29.80, 24.10),
    "greateastroad": (30.2, 22.6),
    "bree": (32.50, 22.85),
    "breehill": (31.9, 22.6),
    "prancingpony": (32.9, 23.0),
    "chetwood": (33.9, 21.4),
    "greenway": (34.3, 24.4),
    "barrowdowns": (31.9, 24.4),
    "greatbarrow": (31.5, 24.6),
    "standingstone": (32.8, 24.2),
    "oldroad": (36.2, 23.75),
    "midgewater": (35.4, 24.0),
    "weathertop": (35.1, 22.6),
    "ettenmoors": (36.6, 19.0),
    "arnor": (33.7, 14.4),
    "angmar": (44.7, 10.9),
    "eriador": (29.1, 32.1),
    "mitheithel": (45.7, 17.5),
    "rivendell": (49.85, 23.00),
    "bruinen": (48.2, 23.9),
    "ford": (48.45, 23.3),
    "mistymountains": (52.9, 17.0),
    "highpass": (53.5, 21.8),
    "hollin": (45.2, 31.3),
    "moria": (49.8, 33.7),
    "westgate": (46.3, 35.0),
    "greathall": (50.3, 33.9),
    "mazarbul": (51.0, 33.4),
    "dimrill": (53.3, 33.6),
    "mirrormere": (52.9, 34.4),
    "caradhras": (50.0, 32.5),
    "celebdil": (51.2, 32.8),
    "lothlorien": (53.30, 35.60),
    "caras": (53.30, 38.00),
    "celebrant": (55.4, 37.7),
    "gladden": (56.6, 14.4),
    "anduin": (59.0, 28.2),
    "mirkwood": (65.3, 20.6),
    "wilderland": (66.0, 33.0),
    "lonelymountain": (70.20, 13.80),
    "fivearmies": (70.2, 14.6),
    "esgaroth": (70.15, 16.45),
    "dunland": (43.1, 39.7),
    "tharbad": (29.6, 40.4),
    "greyflood": (28.4, 43.0),
    "isengard": (44.80, 48.60),
    "fangorn": (50.70, 44.60),
    "gapofrohan": (46.3, 51.1),
    "rohirrim": (55.0, 48.8),
    "whitemountains": (54.5, 60.0),
    "argonath": (61.4, 52.45),
    "rauros": (62.15, 54.8),
    "tolbrandir": (62.0, 54.3),
    "amonhen": (61.0, 54.6),
    "parthgalen": (61.6, 54.3),
    "emynmuil": (63.6, 51.9),
    "brownlands": (66.5, 49.5),
    "deadmarshes": (66.90, 53.90),
    "blackgate": (70.95, 54.80),
    "udun": (72.3, 57.0),
    "baraddur": (77.2, 58.45),
    "orodruin": (74.75, 59.7),
    "mordor": (85.2, 67.5),
    "mountainsshadow": (71.2, 67.0),
    "morgul": (71.70, 61.80),
    "ithilien": (68.45, 59.4),
    "osgiliath": (67.90, 63.40),
    "minastirith": (67.33, 63.13),
    "gondor": (56.8, 66.3),
    "bluemountains": (12.9, 13.7),
    "mountainslune": (14.2, 21.8),
    "sea": (2.5, 30.0),
    "west": (0.9, 26.0),
    "undyinglands": (0.9, 29.0),
    "numenor": (0.9, 32.0),
}

# id -> (x, y) on the Shire map
SHIRE = {
    "hobbiton": (35.00, 34.50),
    "bagend": (34.10, 31.30),
    "hill": (35.50, 31.80),
    "bagshot": (33.90, 32.30),
    "water": (37.40, 36.80),
    "oldmill": (38.60, 38.10),
    "ivybush": (38.10, 39.10),
    "bywater": (39.90, 40.40),
    "greendragon": (39.40, 39.70),
    "farthing": (42.93, 46.49),
    "greenfields": (45.0, 12.0),
    "tuckborough": (29.60, 58.00),
    "greatsmials": (31.00, 55.90),
    "greenhills": (46.40, 66.10),
    "towerhills": (2.30, 47.50),
    "undertowers": (3.50, 47.40),
    "buckland": (86.20, 47.00),
    "brandyhall": (88.53, 50.80),
    "crickhollow": (88.31, 48.68),
    "highhay": (90.70, 57.20),
    "oldforest": (88.5, 40.2),
    "withywindle": (95.20, 51.00),
    "marish": (80.7, 66.9),
    "brandywinebridge": (80.75, 37.20),
    "brandywine": (78.50, 24.00),
    "fardowns": (0.9, 45.5),
    "westmarch": (0.9, 51.0),
    "michel": (0.9, 54.5),
    "whitedowns": (0.9, 58.0),
    "longbottom": (27.5, 98.5),
}

# A second pin, on the other map: id -> (map, x, y)
ALSO = {
    "hobbiton": ("middle_earth", 24.85, 23.30),
    "oldforest": ("middle_earth", 29.70, 24.40),
    "brandywine": ("middle_earth", 21.5, 35.0),
    "shire": ("shire", 42.2, 48.4),
}

# Places that stand where another entry does: id -> that entry
SAME_AS = {
    "lasthomely": "rivendell",
    "whitetower": "minastirith",
    "whitetree": "minastirith",
    "naur": "orodruin",
    "mathomhouse": "michel",
}

# The map does not mark these itself.
APPROX = {
    "breehill", "prancingpony", "chetwood", "greatbarrow", "standingstone",
    "midgewater", "ettenmoors", "tharbad", "caradhras", "celebdil", "celebrant",
    "gladden", "fivearmies", "brownlands", "udun", "mountainslune",
    "ivybush", "greendragon", "greenfields", "undertowers", "tolbrandir",
}

# These lie off the map; the pin marks the edge they lie beyond.
EDGE = {
    "west": "W", "undyinglands": "W", "numenor": "W",
    "fardowns": "W", "westmarch": "W", "michel": "W", "whitedowns": "W",
    "longbottom": "S",
}


# Names that were given a note after an audit of the book (tools/lore_more.py).
MIDDLE_EARTH.update({
    "amonlhaw": (63.0, 54.5),
    "nenhithoel": (61.9, 53.5),
    "sarngebir": (61.3, 50.3),
    "nindalf": (62.3, 56.8),
    "entwash": (56.8, 57.4),
    "dolguldur": (62.0, 37.5),
    "fornost": (38.0, 12.0),
    "dale": (70.9, 15.1),
    "archet": (34.9, 21.9),
    "combe": (33.9, 23.5),
    "staddle": (32.4, 23.7),
    "cerinamroth": (52.6, 37.0),
    "naith": (55.0, 37.5),
    "nimrodel": (52.0, 36.5),
    "sirannon": (45.4, 35.3),
    "belfalas": (54.4, 70.9),
    "forestriver": (65.0, 13.5),
    "nomanlands": (69.9, 52.4),
    "eldamar": (0.9, 35.0),
})
SHIRE.update({
    "bucklebury": (84.45, 50.63),
    "stock": (82.3, 49.6),
    "woodhall": (74.2, 57.3),
    "sarnford": (14.0, 98.0),
    "woodyend": (67.8, 68.5),
    "haysend": (91.0, 77.2),
})
APPROX.update({
    "amonlhaw", "nenhithoel", "sarngebir", "nindalf", "dolguldur", "fornost", "dale",
    "archet", "combe", "staddle", "cerinamroth", "naith", "nimrodel", "sirannon",
    "forestriver", "nomanlands", "bucklebury", "stock", "woodhall", "woodyend", "haysend",
})
EDGE.update({"eldamar": "W", "sarnford": "S"})


def main() -> int:
    loc = {}
    for pid, (x, y) in MIDDLE_EARTH.items():
        loc[pid] = [["middle_earth", x, y]]
    for pid, (x, y) in SHIRE.items():
        loc[pid] = [["shire", x, y]]
    for pid, (mid, x, y) in ALSO.items():
        loc[pid].append([mid, x, y])
    for pid, other in SAME_AS.items():
        loc[pid] = [list(p) for p in loc[other]]
    places = {}
    for pid in sorted(loc):
        e = {"loc": loc[pid]}
        if pid in APPROX:
            e["approx"] = 1
        if pid in EDGE:
            e["edge"] = EDGE[pid]
        places[pid] = e
    out = {"version": 2, "maps": MAPS, "places": places}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    on = {m["id"]: 0 for m in MAPS}
    for e in places.values():
        for mid, _x, _y in e["loc"]:
            on[mid] += 1
    print("places: %d, pins: %s -> %s" % (len(places), on, OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
