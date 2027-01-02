#!/usr/bin/env python3
"""Build fellowship.epub: the reader's text as a scripted EPUB 3.

Every chapter is rendered to XHTML here, with each word in its own span, so the
book reads as an ordinary EPUB in a reading app that does not run scripts. The
script (tools/epub/reader.js) only adds the word cards and the maps on top.

    python tools/epub_build.py                         # writes fellowship.epub
    python tools/epub_build.py --unzipped build/epub   # and leaves it unpacked
    python tools/epub_build.py --debug             # writes fellowship-debug.epub, with a line of diagnostics in each chapter
"""
import argparse
import datetime
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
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
NOTE_KIND = {'humor': 0, 'culture': 1}
KIND_ZH = {0: '幽默', 1: '文化'}
NOTES_DIR = ROOT / 'data' / 'notes'
IMG = '\ufffc'             # stands in for an inline image
XHTML = '{http://www.w3.org/1999/xhtml}'
BOOK_ID = uuid.uuid5(uuid.NAMESPACE_URL, 'https://lotr-reader.local/fellowship')
MAX_PIXELS = 2_000_000      # what Apple Books asks of the pictures in a book
TARGET_PIXELS = 1_950_000

# A verse or quote row keeps its indent where a paragraph keeps its pictures,
# so the one row of the book that has a rune in it names its picture here.
ROW_IMAGES = {'GANDALF.' + IMG: ['img/p251-1.png']}

# One heading came out of the PDF in lower case.
HEADINGS = {'note on the shire records': 'Note on the Shire Records'}

# Seven of the role templates read wrong once the head word is filled in
# ("clause modifying of ..."): they take the bare word, not "of ...". The web
# reader still has the old strings; they are corrected here for the book.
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
<li><b>A dotted underline</b> marks a name or a place that has a note on the world of the story. <b>A dashed underline</b> marks a word that has near-synonyms to compare, with a picture.
<span class="zh">点状下划线是设定注释（人名、地名、物件）；虚线下划线是近义词辨析，配插图。</span></li>
<li><b>A small badge after a sentence</b> — 文化 or 幽默 — opens a note on the culture or the humour of the passage: what a reader who does not know the background would miss, or what makes the sentence funny.
<span class="zh">句子后面的小标记（文化 / 幽默）点开是一条注解：这句话里的文化背景，或它好笑在哪。</span></li>
<li><b>A name or a phrase is one unit.</b> A name of more than one word, a fixed phrase and a phrasal verb open as a whole, not word by word.
<span class="zh">多词专名、固定搭配和短语动词是一个整体，点一下解释整个短语。</span></li>
<li><b>Maps</b> at the top of a chapter opens the map. Drag to move it, − and + to zoom, tap a pin for the note.
<span class="zh">章首的 Maps 按钮打开地图：拖动平移，− 和 + 缩放，点图钉看注释。</span></li>
<li><b>A longer press still selects text</b>, so the reader's own dictionary and translation stay available.
<span class="zh">长按仍然可以选中文字，阅读器自带的词典和翻译照常可用。</span></li>
</ul>
<p>In a reading app that does not run the book's scripts, the text reads as an ordinary book.
<span class="zh">在不运行脚本的阅读应用里，本书就是一本普通的书。</span></p>
<h2>Maps</h2>
<p>“Sketch Map of Middle-earth” and “Sketch Map of The Shire” by Chiswick Chap, CC BY-SA 4.0, via Wikimedia Commons. The pictures are rendered from the SVG files.
<span class="zh">两张地图由 Chiswick Chap 绘制，CC BY-SA 4.0，来源 Wikimedia Commons；图片由 SVG 文件渲染而成。</span></p>
</section>'''
FRONT = FRONT.replace('<span class="zh">', '<span class="zh" lang="zh-Hans">').replace('<p class="sub">', '<p class="sub" lang="zh-Hans">')


def load(path):
    text = Path(path).read_text(encoding='utf-8')
    return json.loads(text[text.index('=') + 1:].strip().rstrip(';'))


def norm(text):
    return re.sub(r'\s+', ' ', text.lower().replace('\u201c', '"').replace('\u201d', '"')
                  .replace('\u2019', "'")).strip()


def load_notes(cid):
    """The hand-written notes on the culture and the humour of a chapter."""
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


def load_chapter(cid):
    text = (APP / 'data' / (cid + '.js')).read_text(encoding='utf-8')
    key = 'window.LOTR_CH["%s"] = ' % cid
    return json.loads(text[text.index(key) + len(key):].strip().rstrip(';'))


def esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def png_size(data):
    return struct.unpack('>II', data[16:24]) if data[:8] == b'\x89PNG\r\n\x1a\n' else (0, 0)


def picture(src):
    """The bytes of a picture, and its new size when it had to be made smaller.

    Apple Books asks for pictures of less than two million pixels. The two maps
    are larger, and are shrunk for the book only.
    """
    path = APP / src
    data = path.read_bytes()
    width, height = png_size(data)
    if not width or width * height <= MAX_PIXELS or not shutil.which('sips'):
        return data, None
    k = (TARGET_PIXELS / (width * height)) ** 0.5
    new = (int(width * k), int(height * k))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / path.name
        subprocess.run(['sips', '-z', str(new[1]), str(new[0]), str(path), '--out', str(out)],
                       check=True, capture_output=True)
        return out.read_bytes(), new


class Nuance:
    """The synonym groups a word belongs to, as the reader script works them out."""

    def __init__(self, data):
        self.groups = data['groups']
        self.index = data['index']

    def for_token(self, lemma, pos):
        out = []
        for gi, mask in self.index.get(lemma) or []:
            if not mask or (mask >> pos) & 1:
                out.append(self.groups[gi])
                if len(out) == 2:
                    break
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


PLAIN = re.compile('[\ufffc\n*]')


def plain(frag, imgs, counter, images):
    """Text that is not a word: a rune picture, a line break, a footnote star."""
    out, last = [], 0
    for m in PLAIN.finditer(frag):
        if m.start() > last:
            out.append(esc(frag[last:m.start()]))
        ch = m.group(0)
        if ch == IMG:
            src = imgs[counter] if counter < len(imgs) else ''
            counter += 1
            if src:
                images.add(src)
                out.append('<img class="rune" src="%s" alt=""/>' % (UP + src))
        elif ch == '\n':
            out.append('<br/>')
        else:
            out.append('<sup class="fn">*</sup>')
        last = m.start() + 1
    if last < len(frag):
        out.append(esc(frag[last:]))
    return ''.join(out), counter


class Chapter:
    def __init__(self, ch, nuance, images, maps, cnotes=None):
        self.ch = ch
        self.lemmas = ch['T']['l']
        self.nuance = nuance
        self.groups = {g['id']: g for g in nuance.groups}
        self.maps = maps
        self.images = images
        self.pics = set()         # the synonym groups whose picture this chapter can show
        self.runs = []            # the sentences of every run, in the order they are printed
        self.sections = []
        self.cnotes = cnotes or []          # the notes on the culture and the humour of this chapter
        self.n = {}                        # sentence key -> its notes
        self.note_count = 0
        self.unmatched = list(self.cnotes)
        self.words = self.lore = self.nuance_words = 0

    def plain(self, text, a, b, em, imgs, counter):
        out = []
        for x, y, inside in cuts(text, a, b, em):
            html, counter = plain(text[x:y], imgs, counter, self.images)
            out.append('<em>%s</em>' % html if inside and html.strip() else html)
        return ''.join(out), counter

    def token(self, text, s, e, em, tok, key):
        cls = 'w'
        if tok[8] >= 0:
            cls += ' lore'
            self.lore += 1
        groups = self.nuance.for_token(self.lemmas[tok[2]], tok[3]) if tok[2] >= 0 else []
        if groups:
            cls += ' nuance'
            self.nuance_words += 1
            self.pics.update(g['id'] for g in groups)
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

    def run(self, run, imgs):
        text, em, sents = run[0], run[1] or [], run[2] or []
        if '\r' in text:
            raise SystemExit('a carriage return in the text would move every word after it: %r' % text[:60])
        ri = len(self.runs)
        self.runs.append(sents)
        out, pos, counter = [], 0, 0
        for si, sent in enumerate(sents):
            rows = sent[2]
            for ti in range(len(rows) // W):
                s, e = rows[ti * W], rows[ti * W + 1]
                if s > pos:
                    html, counter = self.plain(text, pos, s, em, imgs, counter)
                    out.append(html)
                if IMG in text[s:e]:
                    html, counter = self.plain(text, s, e, em, imgs, counter)
                else:
                    html = self.token(text, s, e, em, rows[ti * W:ti * W + W], '%d:%d:%d' % (ri, si, ti))
                out.append(html)
                pos = e
            notes = self.notes_for(text[sent[0]:sent[1]])
            if notes:
                key = '%d:%d' % (ri, si)
                self.n[key] = notes
                self.note_count += len(notes)
                for i, n in enumerate(notes):
                    out.append('<button class="note-badge" type="button" data-s="%s" data-ni="%d">%s</button>'
                               % (key, i, KIND_ZH[n[0]]))
        if pos < len(text):
            html, counter = self.plain(text, pos, len(text), em, imgs, counter)
            out.append(html)
        return ''.join(out)

    def body(self):
        out = []
        for blk in self.ch['b']:
            if 'p' in blk:
                run = blk['p']
                out.append('<p>%s</p>' % self.run(run, run[3] if len(run) > 3 else []))
            elif 'v' in blk or 'q' in blk:
                rows = blk['v'] if 'v' in blk else blk['q']
                lines = []
                for row in rows:
                    imgs = row[5] if len(row) > 5 else ROW_IMAGES.get(row[0])
                    if IMG in row[0] and imgs is None:
                        raise SystemExit('no picture is named for the rune in %r' % row[0])
                    indent = row[3] if len(row) > 3 else 0
                    style = ' style="padding-left:%.2fem"' % (indent * 1.6) if indent else ''
                    lines.append('<span class="ln%s"%s>%s</span>' % (
                        ' brk' if len(row) > 4 and row[4] else '', style, self.run(row, imgs or [])))
                out.append('<div class="%s">%s</div>' % ('verse' if 'v' in blk else 'quote', '\n'.join(lines)))
            elif 'h' in blk:
                title = HEADINGS.get(blk['h'], blk['h'])
                self.sections.append(title)
                out.append('<h2 id="s%d">%s</h2>' % (len(self.sections), esc(title)))
            elif 'x' in blk:
                out.append('<p class="note"><span class="star">*</span>%s</p>' % esc(re.sub(r'^\*\s*', '', blk['x'])))
            elif 'z' in blk:
                out.append('<p class="break">* * *</p>')
            elif 'f' in blk:
                src = blk['f'][0]
                self.images.add(src)
                out.append('<figure><img src="%s" alt="Illustration"/></figure>' % (UP + src))
            else:
                raise SystemExit('a block this build does not know: %r' % blk)
        return '\n'.join(out)

    def xhtml(self, entry, debug=False):
        kicker = ' · '.join(x for x in (entry['book'], entry['label']) if x)
        head = '\n'.join([
            '<header class="chapter-head">',
            '<p class="kicker">%s</p>' % esc(kicker),
            '<h1>%s</h1>' % esc(entry['title']),
            '<p class="chapter-stats">About %d minutes</p>' % entry['stats']['minutes'],
            '<button id="mapsBtn" type="button">Maps</button>',
            *(['<p id="diag" class="diag">诊断：脚本尚未运行</p>',
               '<figure class="diag-pic"><img src="%s" alt=""/><figcaption>诊断图：这张图看得见吗？</figcaption></figure>' % self.maps[0]['src']]
              if debug else []),
            '</header>',
        ])
        body = self.body()
        # No picture is loaded with the chapter. A card or the map fetches the one it shows when
        # it opens: loading forty full-size pictures with every chapter made turning the page
        # slow, and the panels have not needed them loaded for a long time.
        section = ('<section epub:type="chapter" id="%s">\n%s\n%s\n</section>'
                   % (entry['id'], head, body))
        return page('%s · %s' % (entry['label'], entry['title']), section, UP, ('data', entry['id'], 'reader'))

    def data_js(self, entry):
        payload = {'T': self.ch['T'], 'r': self.runs, 'lore': entry['lore'], 'n': self.n}
        return 'window.LOTR_CHDATA=' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + ';\n'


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
    lines += ['<script type="text/javascript" src="%sjs/%s.js"></script>' % (base, name) for name in scripts]
    lines += ['</body>', '</html>', '']
    return '\n'.join(lines)


def nav_page(entries, sections):
    items = ['<li><a href="text/front.xhtml">How to use this edition</a></li>']
    for entry in entries:
        href = 'text/%s.xhtml' % entry['id']
        sub = ''
        if sections.get(entry['id']):
            sub = '<ol>' + ''.join(
                '<li><a href="%s#s%d">%s</a></li>' % (href, i + 1, esc(title))
                for i, title in enumerate(sections[entry['id']])) + '</ol>'
        items.append('<li><a href="%s">%s</a>%s</li>' % (href, esc('%s · %s' % (entry['label'], entry['title'])), sub))
    body = '\n'.join([
        '<nav epub:type="toc" id="toc">',
        '<h1>Contents</h1>',
        '<ol>',
        *items,
        '</ol>',
        '</nav>',
        '<nav epub:type="landmarks" hidden="hidden">',
        '<h2>Guide</h2>',
        '<ol><li><a epub:type="bodymatter" href="text/ch00.xhtml">Start of the book</a></li></ol>',
        '</nav>',
    ])
    return page('Contents', body, '')


def build(debug=False):
    manifest = load(APP / 'data' / 'manifest.js')
    lore = load(APP / 'data' / 'lore.js')
    nuance = load(APP / 'data' / 'nuance.js')
    places = load(APP / 'data' / 'places.js')
    entries = manifest['chapters']
    notes = Nuance(nuance)
    images = set()
    missing = []

    for group in nuance['groups']:
        src = group.get('img') or ''
        if src and (APP / src).is_file():
            group['img'] = UP + src
            images.add(src)
        else:
            if src:
                missing.append(group['id'])
            group['img'] = ''
    pictures = {}
    for m in places['maps']:
        src = m['src']
        images.add(src)
        m['src'] = UP + src
        pictures[src], size = picture(src)
        if size:
            m['w'], m['h'] = size

    data_js = 'window.LOTR_DATA=' + json.dumps({
        'lore': lore,
        'nuance': nuance,
        'places': places,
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
        '<item id="front" href="text/front.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine = ['<itemref idref="front"/>']
    sections = {}
    words = lore_words = nuance_words = 0
    note_count = 0
    unmatched_notes = []

    for entry in entries:
        cid = entry['id']
        chapter = Chapter(load_chapter(cid), notes, images, places['maps'], load_notes(cid))
        xhtml = chapter.xhtml(entry, debug)
        ET.fromstring(xhtml)                      # fails here rather than in the reading app
        files['OEBPS/text/%s.xhtml' % cid] = xhtml.encode('utf-8')
        files['OEBPS/js/%s.js' % cid] = chapter.data_js(entry).encode('utf-8')
        sections[cid] = chapter.sections
        items.append('<item id="%s" href="text/%s.xhtml" media-type="application/xhtml+xml" properties="scripted"/>' % (cid, cid))
        items.append('<item id="js-%s" href="js/%s.js" media-type="application/javascript"/>' % (cid, cid))
        spine.append('<itemref idref="%s"/>' % cid)
        words += chapter.words
        lore_words += chapter.lore
        nuance_words += chapter.nuance_words
        note_count += chapter.note_count
        for n in chapter.unmatched:
            unmatched_notes.append((cid, n['anchor']))

    files['OEBPS/css/reader.css'] = (EPUB_DIR / 'reader.css').read_bytes()
    files['OEBPS/js/reader.js'] = (EPUB_DIR / 'reader.js').read_bytes()
    files['OEBPS/js/data.js'] = data_js.encode('utf-8')
    files['OEBPS/text/front.xhtml'] = page('How to use this edition', FRONT, UP).encode('utf-8')
    files['OEBPS/nav.xhtml'] = nav_page(entries, sections).encode('utf-8')

    files['OEBPS/img/cover.png'] = (APP / 'icons' / 'icon-512.png').read_bytes()
    items.append('<item id="cover" href="img/cover.png" media-type="image/png" properties="cover-image"/>')
    ids = {item.split('"')[1] for item in items}
    for src in sorted(images):
        iid = 'img-' + re.sub(r'[^A-Za-z0-9]+', '-', src).strip('-')
        if iid in ids:
            raise SystemExit('two pictures would share the manifest id %s' % iid)
        ids.add(iid)
        files['OEBPS/' + src] = pictures.get(src) or (APP / src).read_bytes()
        items.append('<item id="%s" href="%s" media-type="%s"/>' % (
            iid, src, 'image/jpeg' if src.endswith('.jpg') else 'image/png'))

    book = manifest['book']
    modified = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    opf = '\n'.join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">',
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">',
        '<dc:identifier id="bookid">urn:uuid:%s</dc:identifier>' % BOOK_ID,
        '<dc:title>%s</dc:title>' % esc(book['title']),
        '<dc:creator>%s</dc:creator>' % esc(book['author']),
        '<dc:language>en</dc:language>',
        '<dc:description>An interactive study edition: tap any word for its meaning in the sentence, with notes on the world of the story, near-synonym comparisons and maps.</dc:description>',
        '<meta property="belongs-to-collection" id="lotr">The Lord of the Rings</meta>',
        '<meta refines="#lotr" property="collection-type">series</meta>',
        '<meta refines="#lotr" property="group-position">1</meta>',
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

    stats = {'chapters': len(entries), 'words': words, 'lore': lore_words, 'nuance': nuance_words,
             'images': len(images) + 1, 'missing': missing, 'notes': note_count,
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
    ap.add_argument('--out', help='the file to write (default: fellowship.epub, or fellowship-debug.epub with --debug)')
    ap.add_argument('--unzipped', help='also write the files unpacked into this folder')
    args = ap.parse_args()

    files, stats = build(args.debug)
    out = Path(args.out) if args.out else ROOT / ('fellowship-debug.epub' if args.debug else 'fellowship.epub')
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

    print('%s: %.1f MB, %d chapters, %d words (%d with a lore note, %d with a nuance note), %d pictures'
          % (out.name, out.stat().st_size / 1e6, stats['chapters'], stats['words'], stats['lore'],
             stats['nuance'], stats['images']))
    if stats['missing']:
        print('no illustration for: ' + ', '.join(stats['missing']))
    if stats['notes']:
        print('%d notes on the culture and the humour' % stats['notes'])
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
