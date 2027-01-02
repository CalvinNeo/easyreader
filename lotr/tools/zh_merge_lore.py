"""Merge the Chinese lore seeds into data/lore.zh.json."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zh_seed_a, zh_seed_b, zh_seed_c  # noqa: E402

out = {}
for mod in (zh_seed_a, zh_seed_b, zh_seed_c):
    for k, v in mod.Z.items():
        assert k not in out, k
        out[k] = [v[0], v[1]]
entries = json.loads((HERE.parent / "data" / "lore.json").read_text(encoding="utf-8"))["entries"]
ids = [e["id"] for e in entries]
missing = [i for i in ids if i not in out]
extra = [k for k in out if k not in ids]
print("translated: %d, missing: %d, extra: %d" % (len(out), len(missing), len(extra)))
print("missing:", missing)
print("extra:", extra)
path = HERE.parent / "data" / "lore.zh.json"
out = {k: v for k, v in out.items() if k in ids}
path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", path)
