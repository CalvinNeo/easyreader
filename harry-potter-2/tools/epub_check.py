#!/usr/bin/env python3
"""Check a built EPUB against the chapter data it was built from.

    python tools/epub_check.py [chamber-of-secrets.epub]

Every word span of every chapter is read back out of the book and compared with the
token it stands for in app/data: the text must be the slice of the sentence the token
names, and there must be exactly as many spans as the chapter has tokens.
"""
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'app'
XHTML = '{http://www.w3.org/1999/xhtml}'
OPF = '{http://www.idpf.org/2007/opf}'


def load_chapter(cid):
    text = (APP / 'data' / (cid + '.js')).read_text(encoding='utf-8')
    key = 'window.HP_DATA["%s"] = ' % cid
    return json.loads(text[text.index(key) + len(key):].strip().rstrip(';'))


def check(path):
    problems = []
    checked = 0
    with zipfile.ZipFile(path) as z:
        names = z.namelist()

        # the container
        if not names or names[0] != 'mimetype':
            problems.append('mimetype must be the first entry of the book')
        elif z.read('mimetype') != b'application/epub+zip':
            problems.append('mimetype does not hold application/epub+zip')
        if 'mimetype' in names and z.getinfo('mimetype').compress_type != zipfile.ZIP_STORED:
            problems.append('mimetype must not be compressed')
        if 'META-INF/container.xml' not in names:
            problems.append('no META-INF/container.xml')

        # the package
        opf = ET.fromstring(z.read('OEBPS/package.opf'))
        manifest = {item.get('id'): item.get('href') for item in opf.iter(OPF + 'item')}
        for iid, href in manifest.items():
            if href and ('OEBPS/' + href) not in names:
                problems.append('the manifest names %s, which is not in the book' % href)
        spine = [ref.get('idref') for ref in opf.iter(OPF + 'itemref')]
        for idref in spine:
            if idref not in manifest:
                problems.append('the spine names %s, which the manifest does not' % idref)

        # every chapter: its words, and the pictures it names
        for href in manifest.values():
            if not href or not href.startswith('text/ch') or not href.endswith('.xhtml'):
                continue
            cid = href[len('text/'):-len('.xhtml')]
            try:
                ch = load_chapter(cid)
            except Exception as e:                       # a chapter the build did not read
                problems.append('%s: cannot read the chapter data (%s)' % (cid, e))
                continue
            sents = {}
            for block in ch['blocks']:
                for link in block['links']:
                    for sent in link.get('en') or []:
                        sents[sent['sid']] = sent
            try:
                root = ET.fromstring(z.read('OEBPS/' + href))
            except ET.ParseError as e:
                problems.append('%s: the page is not well-formed XML (%s)' % (cid, e))
                continue

            for img in root.iter(XHTML + 'img'):
                src = img.get('src') or ''
                if src.startswith('../') and ('OEBPS/' + src[3:]) not in names:
                    problems.append('%s: the page names the picture %s, which is not in the book' % (cid, src))

            seen = 0
            for span in root.iter(XHTML + 'span'):
                if 'w' not in (span.get('class') or '').split():
                    continue
                key = span.get('data-k') or ''
                if ':' not in key:
                    problems.append('%s: a word span without a key' % cid)
                    continue
                sid, ti = key.rsplit(':', 1)
                sent = sents.get(sid)
                if sent is None:
                    problems.append('%s: a word span of the sentence %s, which the data does not have' % (cid, sid))
                    continue
                tokens = sent.get('tokens') or []
                if not ti.isdigit() or int(ti) >= len(tokens):
                    problems.append('%s: a word span %s, which the sentence %s does not have' % (cid, key, sid))
                    continue
                tok = tokens[int(ti)]
                text = ''.join(span.itertext())
                if text != sent['text'][tok['s']:tok['e']]:
                    problems.append('%s: %s reads %r, the data has %r'
                                    % (cid, key, text, sent['text'][tok['s']:tok['e']]))
                seen += 1
            total = sum(len(s.get('tokens') or []) for s in sents.values())
            if seen != total:
                problems.append('%s: %d word spans for the %d words of the chapter' % (cid, seen, total))
            checked += seen

    return problems, checked


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'chamber-of-secrets.epub'
    problems, checked = check(path)
    for problem in problems[:60]:
        print('PROBLEM: ' + problem)
    print('%s: %d word spans checked, %s' % (path.name, checked, 'no problems' if not problems else '%d problems' % len(problems)))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
