#!/usr/bin/env python3
"""Print candidate sentences of a chapter that are likely to carry humour or culture.

    python tools/note_candidates.py 7 [limit]
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.textsplit import split_paragraphs, split_sentences  # noqa: E402

CULTURE = re.compile(
    r"\b(blimey|ruddy|bloody|git|prat|mum|nicked|mental|daft|barmy|wonky|dodgy|bogey|bogies|knickers|"
    r"jumper|fortnight|shambles|kerfuffle|queue|torch|sweets|telly|loo|bog|brilliant|wicked|smashing|"
    r"cracking|proper|reckon|fancy|keen|quid|sickle|knut|galleon|apparate|disapparate|howler|squib|"
    r"mudblood|parseltongue|floo|whomping|house-elf|gnome|mandrake|pixie|pixies|basilisk|phoenix|"
    r"deathday|duel|dueling|duelling|polyjuice|vanishing|knockturn|burrow|leaky|diagon|kwikspell|"
    r"azkaban|ministry|daily prophet|invisibility cloak|sorting hat|quidditch|bludger|snitch|chamber|"
    r"heir|petrified|muggle|muggles|muggle-born|pure-blood|half-blood|skele-gro|bicorn|boomslang|"
    r"lacewing|leeches|horned slugs|salamander|powdered moonstone|shrivelfig|niffler|bogey|"
    r"hand of glory|dark arts|dark forces|gringotts|hogwarts express|king's cross|platform|privet drive)\b", re.I)

NAMES = re.compile(
    r"\b(Dobby|Lockhart|Gilderoy|Aragog|Myrtle|Riddle|Fawkes|Filch|Peeves|Nearly Headless Nick|"
    r"Colin|Creevey|Justin|Finch-Fletchley|Ginny|Percy|Fred|George|Mrs\. Weasley|Mr\. Weasley|"
    r"Uncle Vernon|Aunt Petunia|Dudley|Malfoy|Snape|McGonagall|Dumbledore|Hagrid|Binns|Sprout|"
    r"Flitwick|Madam Pomfrey|Mrs\. Norris|Fang|Errol|Scabbers|Crookshanks|Borgin|Fudge|Lucius|"
    r"Mason|Knickers|Norris)\b")

HUMOUR = re.compile(
    r"\b(like a|as if|as though|reminded|resembled|looked like|sounded like|for a moment|"
    r"couldn'?t help|had to admit|privately thought|wasn'?t sure|wondered|suspected|"
    r"incredibly|extremely|particularly|somehow|apparently|fortunately|unfortunately|"
    r"indignantly|furiously|morosely|sarcastically|dryly|helpfully|cheerfully|merrily|"
    r"stammered|spluttered|gasped|wailed|shrieked|squeaked|groaned|whimpered|huffed)\b", re.I)


def main():
    index = int(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    text = (ROOT / "data" / "raw" / "en" / f"ch{index:02d}.txt").read_text(encoding="utf-8")
    sents = [s for p in split_paragraphs(text, "en") for s in split_sentences(p, "en")]
    scored = []
    for i, s in enumerate(sents):
        score = 0
        if CULTURE.search(s): score += 3
        if NAMES.search(s): score += 1
        if HUMOUR.search(s): score += 2
        if "!" in s: score += 1
        if "?" in s and len(s) < 120: score += 1
        if 25 <= len(s) <= 150 and s.lstrip('“‘"').isupper(): score += 2
        if 30 <= len(s) <= 180 and re.search(r"\b(said|muttered|whispered|shouted|bellowed)\b.*[“”]", s): score += 1
        if score >= 2:
            scored.append((score, i, s))
    # keep order, cap by taking the best then sorting back by position
    scored.sort(key=lambda x: (-x[0], x[1]))
    picked = sorted(scored[:limit], key=lambda x: x[1])
    print(f"ch{index:02d}: {len(sents)} sentences, {len(scored)} scored >=2, showing {len(picked)}")
    for score, i, s in picked:
        print(f"[{i:03d}|{score}] {s}")


if __name__ == "__main__":
    main()
