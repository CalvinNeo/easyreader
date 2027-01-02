"""Merge the phrase seeds into data/phrases.json.

    python tools/phrases_merge.py

tools/phrases/seed_1.py .. seed_4.py each hold PHRASES = {phrase: (English, Chinese)},
written against the examples in tools/phrases/kwic_*.json.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOTR = HERE.parent
SEEDS = sorted((HERE / "phrases").glob("seed_*.py"))
OUT = LOTR / "data" / "phrases.json"
MAX_WORDS = 20


def load(path: Path) -> dict:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.PHRASES


def main() -> int:
    phrases, problems = {}, []
    for path in SEEDS:
        try:
            got = load(path)
        except Exception as exc:  # a seed that does not import
            problems.append("%s: %s" % (path.name, exc))
            continue
        for key, value in got.items():
            if key in phrases:
                problems.append("%s: %s is given twice" % (path.name, key))
            if not (isinstance(value, (tuple, list)) and len(value) == 2
                    and all(isinstance(x, str) and x.strip() for x in value)):
                problems.append("%s: %s has no (English, Chinese) pair" % (path.name, key))
                continue
            en, zh = value[0].strip(), value[1].strip()
            if len(en.split()) > MAX_WORDS:
                problems.append("%s: %s is too long (%d words)" % (path.name, key, len(en.split())))
            phrases[key] = {"en": en, "zh": zh}
    wanted = set(json.loads((HERE / "phrases" / "kwic_all.json").read_text(encoding="utf-8")))
    for key in sorted(wanted - set(phrases)):
        problems.append("no gloss for %s" % key)
    for key in sorted(set(phrases) - wanted):
        problems.append("%s is not a phrasal verb of the book" % key)
    print("seeds: %s" % ", ".join(p.name for p in SEEDS))
    print("phrases: %d of %d" % (len(phrases), len(wanted)))
    if problems:
        print("problems: %d" % len(problems))
        for line in problems[:40]:
            print("   " + line)
        return 1
    OUT.write_text(json.dumps({"version": 1, "phrases": phrases}, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print("-> %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
