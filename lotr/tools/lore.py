"""Hand-written lore notes, attached to the words of the text.

Each entry names the thing, lists the surface forms that point at it and gives
a short note in English. A form is matched on the paragraph text, so hyphens
and apostrophes are handled by the pattern, and the longest match wins when
two forms overlap.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LORE_JSON = HERE.parent / "data" / "lore.json"
ARTICLES = {"the", "a", "an"}


def load(path: Path = LORE_JSON) -> list:
    return json.loads(Path(path).read_text(encoding="utf-8"))["entries"]


def compile_entry(entry: dict) -> list:
    out = []
    for form in entry["m"]:
        if form.startswith("the "):
            body = "[Tt]he\\s+" + re.escape(form[4:]).replace(r"\ ", r"\s+")
        else:
            body = re.escape(form).replace(r"\ ", r"\s+")
        if not entry.get("nop"):
            body += "s?"
        out.append(re.compile(r"(?<![\w\u2019])" + body + r"(?!\w)",
                              re.I if entry.get("ci") else 0))
    return out


class Lore:
    def __init__(self, entries=None):
        self.entries = entries if entries is not None else load()
        self.by_id = {e["id"]: e for e in self.entries}
        self.compiled = [(e, compile_entry(e)) for e in self.entries]

    def spans(self, text: str) -> list:
        """[(start, end, id)] for every match, longest first, without overlaps."""
        found = []
        for entry, pats in self.compiled:
            for rx in pats:
                for m in rx.finditer(text):
                    found.append((m.start(), m.end(), entry["id"]))
        found.sort(key=lambda t: (t[0] - t[1], t[0], t[2]))
        taken = []
        for s, e, lid in found:
            if any(not (e <= ts or s >= te) for ts, te, _ in taken):
                continue
            taken.append((s, e, lid))
        return taken

    def assign(self, text: str, tokens: list) -> int:
        """Mark every token that falls inside a match with its lore id."""
        hits = 0
        for s, e, lid in self.spans(text):
            for t in tokens:
                if t["s"] < e and t["e"] > s:
                    if t["s"] == s and t["t"].lower() in ARTICLES:
                        continue
                    t["lore"] = lid
                    hits += 1
        return hits

    def count(self, text: str) -> dict:
        out = {}
        for _s, _e, lid in self.spans(text):
            out[lid] = out.get(lid, 0) + 1
        return out
