"""Merge the two seed files into data/nuance.json and check the result."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nuance_seed_a as A  # noqa: E402
import nuance_seed_b as B  # noqa: E402

OUT = HERE.parent / "data" / "nuance.json"

# Which parts of speech a group's words are attached to.
DEFAULT_POS = {
    "feel": None,                                   # nouns of feeling and the verbs alike
    "quantity": ["adjective", "determiner", "adverb"],
}
ADJ = ["adjective", "adverb"]
VERB = ["verb"]
# Words whose other uses would make the note misleading.
OVERRIDE = {
    "sound": {"still": ["adjective"], "mute": ["adjective"], "dumb": ["adjective"]},
    "weight": {"hard": ["adjective"]},
    "beauty": {"plain": ["adjective"]},
    "happy": {"content": ["adjective"], "desolate": ["adjective"], "melancholy": ["adjective"]},
    "angry": {"cross": ["adjective"], "mad": ["adjective"]},
    "character": {"grave": ["adjective"], "kind": ["adjective"], "savage": ["adjective"],
                  "earnest": ["adjective"], "cunning": ["adjective"], "true": ["adjective"],
                  "false": ["adjective"]},
    "truth": {"clear": ["adjective"], "manifest": ["adjective"], "plain": ["adjective"]},
    "quantity": {"complete": ["adjective"], "all": ["determiner", "adverb"],
                 "some": ["determiner"], "every": ["determiner"], "each": ["determiner"]},
    "tired": {"spent": ["adjective"], "faint": ["adjective"], "idle": ["adjective"]},
    "light": {"pale": ["adjective"]},
    "colour": {"pale": ["adjective"], "silver": ["adjective"], "dark": ["adjective"]},
    "oldnew": {"grey": ["adjective"], "aged": ["adjective"]},
    "taste": {"bitter": ["adjective"], "rank": ["adjective"]},
    "distance": {"close": ["adjective", "adverb"], "near": ["adjective", "adverb"],
                 "far": ["adjective", "adverb"], "nigh": ["adjective", "adverb"]},
}


def main() -> int:
    groups = []
    for src in (A.GROUPS, B.GROUPS):
        for g in src:
            gid = g["id"]
            pos = dict(g.get("pos") or {})
            pos.update(OVERRIDE.get(gid, {}))
            words = g["words"]
            panel = g["panel"]
            assert len(panel) == 6, (gid, panel)
            for w in panel:
                assert w in words, (gid, w)
            groups.append({
                "id": gid,
                "title": g["title"],
                "note": g["note"],
                "pos": DEFAULT_POS.get(gid, ADJ if src is B.GROUPS else VERB),
                "subject": g["subject"],
                "same": g.get("same", True),
                "panel": panel,
                "show": g.get("show") or {},
                "img": "img/nuance/%s.jpg" % gid,
                "cap": "Top row: %s. Bottom row: %s." % (", ".join(panel[:3]), ", ".join(panel[3:])),
                "w": words,
            })
    ids = [g["id"] for g in groups]
    assert len(set(ids)) == len(ids), "duplicate group id"
    OUT.write_text(json.dumps({"version": 1, "groups": groups}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    total = sum(len(g["w"]) for g in groups)
    print("groups: %d, word notes: %d -> %s" % (len(groups), total, OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
