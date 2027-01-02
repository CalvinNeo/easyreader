"""Print a chapter's alignment, differences and a few token annotations."""
import json
import sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else "app/data/ch01.js").read_text(encoding="utf-8")
start = src.index("] = ") + 4
data = json.loads(src[start:].strip().rstrip(";"))
print("stats:", data["stats"])
for block in data["blocks"]:
    print("\n== " + block["bid"])
    for link in block["links"]:
        print("  [%s conf=%s]" % (link["kind"], link["conf"]))
        print("   EN:", " ".join(s["text"] for s in link["en"]))
        print("   ZH:", "".join(s["text"] for s in link["zh"]))
        for d in link["diffs"]:
            print("   DIFF:", d["type"], "|", d["note"], "|", d["evidence"])
if "--tokens" in sys.argv:
    print("\n== tokens of the first two sentences")
    shown = 0
    for block in data["blocks"]:
        for link in block["links"]:
            for s in link["en"]:
                if shown >= 2:
                    break
                print("\n" + s["text"])
                for t in s["tokens"]:
                    print("  %-10s %-6s %-30s %s | %s" % (t["t"], t["pos"], t["role"][:30], t["gloss"], t["note"]))
                shown += 1
