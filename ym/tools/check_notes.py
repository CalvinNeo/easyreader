#!/usr/bin/env python3
"""Check the notes on the humour, the culture and the wordplay of a chapter.

    python tools/check_notes.py ch01 [ch02 ...]      (no arguments: every chapter)

Every note hangs on the sentence its anchor text points at. A note whose anchor
matches no sentence, or more than one, is reported: it would either vanish or
appear in places it was not written for.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from epub_build import norm  # noqa: E402
from textsplit import sentence_spans  # noqa: E402

NOTES_DIR = ROOT / 'data' / 'notes'
RAW_DIR = ROOT / 'data' / 'raw'
KINDS = ('humor', 'culture', 'pun')


def sentences(cid):
    """Every sentence of a chapter, split exactly as the book splits it."""
    ch = json.loads((RAW_DIR / (cid + '.json')).read_text(encoding='utf-8'))
    out = []
    for b in ch['blocks']:
        if b['t'] not in ('p', 'date', 'recalls', 'fn'):
            continue
        text = b['text']
        for s, e in sentence_spans(text):
            out.append(text[s:e])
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
    kinds = {k: 0 for k in KINDS}
    seen = set()
    for i, n in enumerate(notes):
        anchor = norm(n.get('anchor') or '')
        hits = sum(1 for s in sents if anchor and anchor in s)
        if hits != 1:
            print('  note %d: %d sentences match %r' % (i, hits, (n.get('anchor') or '')[:60]))
            bad += 1
        if anchor in seen:
            print('  note %d: the same anchor as an earlier note: %r' % (i, (n.get('anchor') or '')[:60]))
            bad += 1
        seen.add(anchor)
        kind = n.get('kind')
        if kind not in kinds:
            print('  note %d: kind is %r, not one of %s' % (i, kind, ', '.join(KINDS)))
            bad += 1
        else:
            kinds[kind] += 1
        if not (n.get('title') or '').strip() or not (n.get('text') or '').strip():
            print('  note %d: no title or no text' % i)
            bad += 1
    print('%s: %d notes (%s), %d problems' % (
        cid, len(notes), ', '.join('%d %s' % (v, k) for k, v in kinds.items()), bad))
    return bad


if __name__ == '__main__':
    ids = sys.argv[1:] or ['ch%02d' % n for n in range(1, 22)]
    total = sum(check(cid) for cid in ids)
    sys.exit(1 if total else 0)
