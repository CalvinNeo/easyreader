#!/usr/bin/env python3
"""Check the notes on the culture and the humour of a chapter.

    python tools/check_notes.py ch01 [ch02 ...]

Every note hangs on the sentence its anchor text points at. A note whose anchor
matches no sentence, or more than one, is reported: it would either vanish or
appear in places it was not written for.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epub_build import ROOT, load_chapter, norm  # noqa: E402

NOTES_DIR = ROOT / 'data' / 'notes'


def sentences(cid):
    """Every sentence of a chapter, as the book prints it."""
    out = []
    for blk in load_chapter(cid)['b']:
        runs = []
        if 'p' in blk:
            runs.append(blk['p'])
        elif 'v' in blk:
            runs += blk['v']
        elif 'q' in blk:
            runs += blk['q']
        for run in runs:
            text = run[0]
            for sent in (run[2] or []):
                out.append(text[sent[0]:sent[1]])
    return out


def check(cid):
    path = NOTES_DIR / (cid + '.json')
    if not path.is_file():
        print('%s: no file' % cid)
        return 1
    data = json.loads(path.read_text(encoding='utf-8'))
    notes = data.get('notes') or []
    sents = [norm(s) for s in sentences(cid)]
    bad = 0
    kinds = {'humor': 0, 'culture': 0}
    for i, n in enumerate(notes):
        anchor = norm(n.get('anchor') or '')
        hits = sum(1 for s in sents if anchor and anchor in s)
        if hits != 1:
            print('  note %d: %d sentences match %r' % (i, hits, (n.get('anchor') or '')[:60]))
            bad += 1
        kind = n.get('kind')
        if kind not in kinds:
            print('  note %d: kind is %r, not humor or culture' % (i, kind))
            bad += 1
        else:
            kinds[kind] += 1
        if not (n.get('title') or '').strip() or not (n.get('text') or '').strip():
            print('  note %d: no title or no text' % i)
            bad += 1
    print('%s: %d notes (%d humor, %d culture), %d problems' % (cid, len(notes), kinds['humor'], kinds['culture'], bad))
    return bad


if __name__ == '__main__':
    total = sum(check(cid) for cid in sys.argv[1:])
    sys.exit(1 if total else 0)
