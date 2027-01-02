"""Merge the four Chinese nuance seeds into data/nuance.zh.json and check them."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zh_nuance_1, zh_nuance_2, zh_nuance_3, zh_nuance_4  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")
out = {}
for mod in (zh_nuance_1, zh_nuance_2, zh_nuance_3, zh_nuance_4):
    for gid, g in mod.Z.items():
        assert gid not in out, gid
        out[gid] = {"title": g["title"], "note": g["note"], "w": dict(g["w"])}

groups = json.loads((HERE.parent / "data" / "nuance.json").read_text(encoding="utf-8"))["groups"]
problems = []
for g in groups:
    t = out.get(g["id"])
    if not t:
        problems.append("missing group " + g["id"])
        continue
    for field in ("title", "note"):
        if not t[field].strip() or not CJK.search(t[field]):
            problems.append("%s: bad %s" % (g["id"], field))
    for word in g["w"]:
        v = t["w"].get(word)
        if v is None:
            problems.append("%s: missing word %s" % (g["id"], word))
        elif not v.strip() or not CJK.search(v):
            problems.append("%s: bad value for %s" % (g["id"], word))
    for word in t["w"]:
        if word not in g["w"]:
            problems.append("%s: extra word %s" % (g["id"], word))
for gid in out:
    if gid not in {g["id"] for g in groups}:
        problems.append("extra group " + gid)

path = HERE.parent / "data" / "nuance.zh.json"
path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("groups: %d/%d, words: %d/%d, problems: %d" % (
    len(out), len(groups), sum(len(g["w"]) for g in out.values()),
    sum(len(g["w"]) for g in groups), len(problems)))
for p in problems[:40]:
    print("  ", p)
print("wrote", path)
