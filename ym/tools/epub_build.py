#!/usr/bin/env python3
"""Build yes-minister.epub: the reader's text as a scripted EPUB 3.

Every chapter is rendered to XHTML here, with each word in its own span, so the
book reads as an ordinary EPUB in a reading app that does not run scripts. The
script (tools/epub/reader.js) only adds the word cards and the sentence notes on
top.

    python tools/epub_build.py                         # writes yes-minister.epub
    python tools/epub_build.py --unzipped build/epub   # and leaves it unpacked
    python tools/epub_build.py --debug                 # writes yes-minister-debug.epub
"""
import argparse
import datetime
import json
import re
import shutil
import sys
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'app'
EPUB_DIR = ROOT / 'tools' / 'epub'
UP = '../'                 # the chapters live in OEBPS/text, everything else in OEBPS
W = 10                     # integers per token
NOTE_KIND = {'humor': 0, 'culture': 1, 'pun': 2}
KIND_ZH = {0: '幽默', 1: '文化', 2: '双关'}
NOTES_DIR = ROOT / 'data' / 'notes'
XHTML = '{http://www.w3.org/1999/xhtml}'
BOOK_ID = uuid.uuid5(uuid.NAMESPACE_URL, 'https://ym-reader.local/yes-minister')

# Seven of the role templates read wrong once the head word is filled in
# ("clause modifying of ..."): they take the bare word, not "of ...".
ROLE_FIX = {
    'clause modifying{h}': 'clause modifying{m}',
    'relative clause modifying{h}': 'relative clause modifying{m}',
    'adverbial clause modifying{h}': 'adverbial clause modifying{m}',
    'joined with{h}': 'joined with{m}',
    'links{h} with the other part': 'links{m} with the other part',
    'clause loosely joined to{h}': 'clause loosely joined to{m}',
    'related to{h}': 'related to{m}',
}

CONTAINER = '''<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles>
<rootfile full-path="OEBPS/package.opf" media-type="application/oebps-package+xml"/>
</rootfiles>
</container>
'''

FRONT = '''<section epub:type="frontmatter" class="front">
<h1>How to use this edition</h1>
<p class="sub">使用说明</p>
<ul>
<li><b>Tap a word</b> to see what it means in this sentence: the English definition with its Chinese equivalent, the part it plays in the sentence, and a note where the grammar or the idiom is worth a look.
<span class="zh">点一个词，看它在句中的意思：英文释义和中文对照，它在句子里充当什么成分，需要时再给一条语法或习语提示。</span></li>
<li><b>A dotted underline</b> marks a person, an institution or a term of British politics that has a note of its own.
<span class="zh">点状下划线是背景注释（人物、机构、英国政治术语）。</span></li>
<li><b>A small badge after a sentence</b> — 幽默, 文化 or 双关 — opens a note on the passage: what makes it funny, the British political background behind it, or the double meaning in its wording.
<span class="zh">句子后面的小标记（幽默 / 文化 / 双关）点开是一条注解：这句话好笑在哪，背后有什么英国政治背景，或者措辞里藏着什么双关。</span></li>
<li><b>A name or a phrase is one unit.</b> A name of more than one word, a fixed phrase and a phrasal verb open as a whole, not word by word.
<span class="zh">多词专名、固定搭配和短语动词是一个整体，点一下解释整个短语。</span></li>
<li><b>A longer press still selects text</b>, so the reader's own dictionary and translation stay available.
<span class="zh">长按仍然可以选中文字，阅读器自带的词典和翻译照常可用。</span></li>
</ul>
<p>In a reading app that does not run the book's scripts, the text reads as an ordinary book.
<span class="zh">在不运行脚本的阅读应用里，本书就是一本普通的书。</span></p>
</section>'''


def load(path):
    text = Path(path).read_text(encoding='utf-8')
    return json.loads(text[text.index('=') + 1:].strip().rstrip(';'))


def load_chapter(cid):
    text = (APP / 'data' / (cid + '.js')).read_text(encoding='utf-8')
    key = 'window.YM_CH["%s"] = ' % cid
    return json.loads(text[text.index(key) + len(key):].strip().rstrip(';'))


def esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def norm(text):
    return re.sub(r'\s+', ' ', text.lower().replace('\u201c', '"').replace('\u201d', '"')
                  .replace('\u2018', "'").replace('\u2019', "'")).strip()


def load_notes(cid):
    """The hand-written notes on the humour, the culture and the wordplay of a chapter."""
    path = NOTES_DIR / (cid + '.json')
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding='utf-8'))
    out = []
    for n in data.get('notes', []):
        anchor = norm(n.get('anchor') or '')
        if not anchor:
            continue
        out.append({'anchor': anchor, 'kind': NOTE_KIND.get(n.get('kind'), 1),
                    'title': n.get('title') or '', 'text': n.get('text') or ''})
    return out


def cuts(text, a, b, em):
    """[a, b) cut at every italic boundary, each piece flagged inside or outside."""
    while a < b:
        nxt = b
        for start, end in em:
            if start > a and start < nxt:
                nxt = start
            if end > a and end < nxt:
                nxt = end
        yield a, nxt, any(start <= a < end for start, end in em)
        a = nxt


class Chapter:
    def __init__(self, ch, images, cnotes=None):
        self.ch = ch
        self.lemmas = ch['T']['l']
        self.images = images
        self.runs = []            # the sentences of every run, in the order they are printed
        self.cnotes = cnotes or []
        self.n = {}               # sentence key -> its notes
        self.note_count = 0
        self.unmatched = list(self.cnotes)
        self.words = self.glossary = 0

    def plain(self, text, a, b, em):
        out = []
        for x, y, inside in cuts(text, a, b, em):
            piece = esc(text[x:y])
            out.append('<em>%s</em>' % piece if inside and piece.strip() else piece)
        return ''.join(out)

    def token(self, text, s, e, em, tok, key):
        cls = 'w'
        if tok[8] >= 0:
            cls += ' g'
            self.glossary += 1
        self.words += 1
        inner = []
        for x, y, inside in cuts(text, s, e, em):
            piece = esc(text[x:y])
            inner.append('<em>%s</em>' % piece if inside and piece.strip() else piece)
        return '<span class="%s" data-k="%s">%s</span>' % (cls, key, ''.join(inner))

    def notes_for(self, text):
        if not self.cnotes:
            return []
        key = norm(text)
        hit = []
        for n in self.cnotes:
            if n['anchor'] in key:
                hit.append([n['kind'], n['title'], n['text']])
                if n in self.unmatched:
                    self.unmatched.remove(n)
        return hit

    def run(self, run):
        text, em, sents = run[0], run[1] or [], run[2] or []
        if '\r' in text:
            raise SystemExit('a carriage return in the text would move every word after it: %r' % text[:60])
        ri = len(self.runs)
        self.runs.append(sents)
        out, pos = [], 0
        for si, sent in enumerate(sents):
            rows = sent[2]
            for ti in range(len(rows) // W):
                s, e = rows[ti * W], rows[ti * W + 1]
                if s > pos:
                    out.append(self.plain(text, pos, s, em))
                out.append(self.token(text, s, e, em, rows[ti * W:ti * W + W], '%d:%d:%d' % (ri, si, ti)))
                pos = e
            notes = self.notes_for(text[sent[0]:sent[1]])
            if notes:
                key = '%d:%d' % (ri, si)
                self.n[key] = notes
                self.note_count += len(notes)
                for i, n in enumerate(notes):
                    out.append('<button class="note-badge k%d" type="button" data-s="%s" data-ni="%d">%s</button>'
                               % (n[0], key, i, KIND_ZH[n[0]]))
        if pos < len(text):
            out.append(self.plain(text, pos, len(text), em))
        return ''.join(out)

    def body(self):
        out = []
        for blk in self.ch['b']:
            if 'p' in blk:
                cls = ' class="ed"' if len(blk['p']) > 3 and blk['p'][3] else ''
                out.append('<p%s>%s</p>' % (cls, self.run(blk['p'])))
            elif 'd' in blk:
                out.append('<p class="date">%s</p>' % self.run(blk['d']))
            elif 's' in blk:
                out.append('<p class="recalls">%s</p>' % self.run(blk['s']))
            elif 'x' in blk:
                n, run = blk['x'][0], blk['x'][1:]
                out.append('<p class="fn"><span class="fn-n">%d</span>%s</p>' % (n, self.run(run)))
            elif 'f' in blk:
                src, w, h, cap = blk['f']
                self.images.add(src)
                attr = ' width="%d" height="%d"' % (w, h) if w and h else ''
                out.append('<figure class="book-fig"><img src="%s"%s alt=""/>%s</figure>' % (
                    UP + src, attr, '<figcaption>%s</figcaption>' % esc(cap) if cap else ''))
            else:
                raise SystemExit('a block this build does not know: %r' % blk)
        return '\n'.join(out)

    def xhtml(self, entry, debug=False):
        head = '\n'.join([
            '<header class="chapter-head">',
            '<p class="kicker">Episode %s</p>' % esc(entry['label']),
            '<h1>%s</h1>' % esc(entry['title']),
            '<p class="chapter-stats">About %d minutes</p>' % entry['stats']['minutes'],
            *(['<p id="diag" class="diag">诊断：脚本尚未运行</p>'] if debug else []),
            '</header>',
        ])
        section = ('<section epub:type="chapter" id="%s">\n%s\n%s\n</section>'
                   % (entry['id'], head, self.body()))
        return page('%s · %s' % (entry['label'], entry['title']), section, UP, ('data', entry['id'], 'reader'))

    def data_js(self, entry):
        payload = {'T': self.ch['T'], 'r': self.runs, 'g': entry['glossary'], 'n': self.n}
        return 'window.YM_CHDATA=' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + ';\n'


def page(title, body, base, scripts=()):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">',
        '<head>',
        '<meta charset="utf-8"/>',
        '<title>%s</title>' % esc(title),
        '<link rel="stylesheet" type="text/css" href="%scss/reader.css"/>' % base,
        '</head>',
        '<body>',
        body,
    ]
    for name in scripts:
        lines.append('<script type="text/javascript" src="%sjs/%s.js"></script>' % (base, name))
    lines += ['</body>', '</html>', '']
    return '\n'.join(lines)


def editors_note():
    """The Editors' Note, rebuilt from the extracted front matter.

    The title page and the credits come out of the PDF one centred line at a time;
    they are put back together here.
    """
    blocks = json.loads((ROOT / 'data' / 'raw' / 'front.json').read_text(encoding='utf-8'))['blocks']
    paras, buf, in_note = [], [], False
    for b in blocks:
        if b['t'] != 'p':
            continue
        text = b['text']
        if text == 'Editors’ Note':
            in_note = True
            continue
        if not in_note:
            continue
        m = re.match(r'^\(([a-e])\)$', text)
        if m:
            buf.append('(%s)' % m.group(1))
            continue
        if buf and re.match(r'^\([a-e]\)$', buf[-1]):
            paras.append(buf[-1] + ' ' + text)
            buf = []
            continue
        if buf and buf[-1] in ('Jonathan Lynn', 'Antony Jay'):
            paras.append(buf.pop())
        paras.append(text)
    if buf:
        paras.append(' '.join(buf))
    body = '\n'.join('<p>%s</p>' % esc(p) for p in paras)
    return ('<section epub:type="frontmatter" class="front">\n'
            '<h1>Editors’ Note</h1>\n'
            '<p class="byline">Jonathan Lynn and Antony Jay</p>\n'
            '%s\n</section>' % body)


def title_page():
    return ('<section epub:type="titlepage" class="titlepage">\n'
            '<p class="tp-series">The Complete</p>\n'
            '<h1>YES MINISTER</h1>\n'
            '<p class="tp-sub">The Diaries of a Cabinet Minister</p>\n'
            '<p class="tp-author">by the Right Hon. James Hacker MP</p>\n'
            '<p class="tp-ed">Edited by Jonathan Lynn and Antony Jay</p>\n'
            '</section>')


def nav_page(entries):
    items = [
        '<li><a href="text/title.xhtml">Title Page</a></li>',
        '<li><a href="text/front.xhtml">How to use this edition</a></li>',
        '<li><a href="text/editors.xhtml">Editors’ Note</a></li>',
    ]
    for entry in entries:
        items.append('<li><a href="text/%s.xhtml">%s</a></li>' % (
            entry['id'], esc('%s · %s' % (entry['label'], entry['title']))))
    body = '\n'.join([
        '<nav epub:type="toc" id="toc">',
        '<h1>Contents</h1>',
        '<ol>',
        *items,
        '</ol>',
        '</nav>',
        '<nav epub:type="landmarks" hidden="hidden">',
        '<h2>Guide</h2>',
        '<ol>',
        '<li><a epub:type="titlepage" href="text/title.xhtml">Title Page</a></li>',
        '<li><a epub:type="bodymatter" href="text/ch01.xhtml">Start of the book</a></li>',
        '</ol>',
        '</nav>',
    ])
    return page('Contents', body, '')


def build(debug=False):
    manifest = load(APP / 'data' / 'manifest.js')
    glossary = load(APP / 'data' / 'glossary.js')
    entries = manifest['chapters']
    images = set()

    data_js = 'window.YM_DATA=' + json.dumps({
        'glossary': glossary,
        'roles': [ROLE_FIX.get(role, role) for role in manifest['roles']],
        'roles_zh': manifest['roles_zh'],
        'pos': manifest['pos'],
    }, ensure_ascii=False, separators=(',', ':')) + ';\n'

    files = {'META-INF/container.xml': CONTAINER.encode('utf-8')}
    items = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="css" href="css/reader.css" media-type="text/css"/>',
        '<item id="js-data" href="js/data.js" media-type="application/javascript"/>',
        '<item id="js-reader" href="js/reader.js" media-type="application/javascript"/>',
        '<item id="title" href="text/title.xhtml" media-type="application/xhtml+xml"/>',
        '<item id="front" href="text/front.xhtml" media-type="application/xhtml+xml"/>',
        '<item id="editors" href="text/editors.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine = ['<itemref idref="title"/>', '<itemref idref="front"/>', '<itemref idref="editors"/>']
    words = glossary_words = 0
    note_count = 0
    unmatched_notes = []

    for entry in entries:
        cid = entry['id']
        chapter = Chapter(load_chapter(cid), images, load_notes(cid))
        xhtml = chapter.xhtml(entry, debug)
        ET.fromstring(xhtml)                      # fails here rather than in the reading app
        files['OEBPS/text/%s.xhtml' % cid] = xhtml.encode('utf-8')
        files['OEBPS/js/%s.js' % cid] = chapter.data_js(entry).encode('utf-8')
        items.append('<item id="%s" href="text/%s.xhtml" media-type="application/xhtml+xml" properties="scripted"/>' % (cid, cid))
        items.append('<item id="js-%s" href="js/%s.js" media-type="application/javascript"/>' % (cid, cid))
        spine.append('<itemref idref="%s"/>' % cid)
        words += chapter.words
        glossary_words += chapter.glossary
        note_count += chapter.note_count
        for n in chapter.unmatched:
            unmatched_notes.append((cid, n['anchor']))

    files['OEBPS/css/reader.css'] = (EPUB_DIR / 'reader.css').read_bytes()
    files['OEBPS/js/reader.js'] = (EPUB_DIR / 'reader.js').read_bytes()
    files['OEBPS/js/data.js'] = data_js.encode('utf-8')
    front_html = FRONT.replace('<span class="zh">', '<span class="zh" lang="zh-Hans">').replace('<p class="sub">', '<p class="sub" lang="zh-Hans">')
    files['OEBPS/text/title.xhtml'] = page('The Complete Yes Minister', title_page(), UP).encode('utf-8')
    files['OEBPS/text/front.xhtml'] = page('How to use this edition', front_html, UP).encode('utf-8')
    files['OEBPS/text/editors.xhtml'] = page('Editors’ Note', editors_note(), UP).encode('utf-8')
    files['OEBPS/nav.xhtml'] = nav_page(entries).encode('utf-8')

    cover = APP / 'img' / 'cover.jpg'
    if cover.is_file():
        files['OEBPS/img/cover.jpg'] = cover.read_bytes()
        items.append('<item id="cover" href="img/cover.jpg" media-type="image/jpeg" properties="cover-image"/>')
    ids = {item.split('"')[1] for item in items}
    for src in sorted(images):
        iid = 'img-' + re.sub(r'[^A-Za-z0-9]+', '-', src).strip('-')
        if iid in ids:
            raise SystemExit('two pictures would share the manifest id %s' % iid)
        ids.add(iid)
        files['OEBPS/' + src] = (APP / src).read_bytes()
        items.append('<item id="%s" href="%s" media-type="%s"/>' % (
            iid, src, 'image/jpeg' if src.endswith(('.jpg', '.jpeg')) else 'image/png'))

    book = manifest['book']
    modified = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    opf = '\n'.join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">',
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">',
        '<dc:identifier id="bookid">urn:uuid:%s</dc:identifier>' % BOOK_ID,
        '<dc:title>%s: %s</dc:title>' % (esc(book['title']), esc(book['subtitle'])),
        '<dc:creator>%s</dc:creator>' % esc(book['author']),
        '<dc:contributor>%s</dc:contributor>' % esc(book['editors']),
        '<dc:language>en</dc:language>',
        '<dc:description>An interactive study edition: tap any word for its meaning in the sentence, with notes on the humour, the culture and the wordplay of British political comedy.</dc:description>',
        '<meta property="dcterms:modified">%s</meta>' % modified,
        '</metadata>',
        '<manifest>',
        *items,
        '</manifest>',
        '<spine>',
        *spine,
        '</spine>',
        '</package>',
        '',
    ])
    files['OEBPS/package.opf'] = opf.encode('utf-8')

    stats = {'chapters': len(entries), 'words': words, 'glossary': glossary_words,
             'images': len(images) + (1 if cover.is_file() else 0), 'notes': note_count,
             'unmatched_notes': unmatched_notes}
    return files, stats


def write_epub(path, files):
    stamp = time.localtime()[:6]
    with zipfile.ZipFile(path, 'w') as z:
        info = zipfile.ZipInfo('mimetype', stamp)
        info.compress_type = zipfile.ZIP_STORED
        z.writestr(info, 'application/epub+zip')
        for name, data in files.items():
            info = zipfile.ZipInfo(name, stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data, compresslevel=9)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--debug', action='store_true',
                    help='build the diagnostic edition, which writes what it finds on the screen into each chapter')
    ap.add_argument('--out', help='the file to write (default: yes-minister.epub, or yes-minister-debug.epub with --debug)')
    ap.add_argument('--unzipped', help='also write the files unpacked into this folder')
    args = ap.parse_args()

    files, stats = build(args.debug)
    out = Path(args.out) if args.out else ROOT / ('yes-minister-debug.epub' if args.debug else 'yes-minister.epub')
    write_epub(out, files)
    if args.unzipped:
        target = Path(args.unzipped)
        if target.exists():
            shutil.rmtree(target)
        for name, data in files.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (target / 'mimetype').write_text('application/epub+zip')

    print('%s: %.1f MB, %d chapters, %d words (%d with a glossary note), %d pictures'
          % (out.name, out.stat().st_size / 1e6, stats['chapters'], stats['words'],
             stats['glossary'], stats['images']))
    if stats['notes']:
        print('%d notes on the humour, the culture and the wordplay' % stats['notes'])
    if stats['unmatched_notes']:
        print('notes whose anchor matches no sentence: %d' % len(stats['unmatched_notes']))
        for cid, anchor in stats['unmatched_notes'][:20]:
            print('  %s: %s' % (cid, anchor[:70]))

    import epub_check
    problems, checked = epub_check.check(out)
    for problem in problems[:40]:
        print('PROBLEM: ' + problem)
    print('checked %d word spans against the chapter data: %s' % (checked, 'no problems' if not problems else '%d problems' % len(problems)))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
