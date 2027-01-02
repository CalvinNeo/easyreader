#!/usr/bin/env python3
"""Build chamber-of-secrets.epub: the reader's text as a scripted EPUB 3.

Every chapter is rendered to XHTML here, with each word in its own span and the
Chinese translation under it, so the book reads as an ordinary EPUB in a reading
app that does not run scripts. The script (tools/epub/reader.js) only adds the
word cards, the notes on the culture and the humour, the near-synonym groups
and the notes on the translation on top.

    python tools/epub_build.py                         # writes chamber-of-secrets.epub
    python tools/epub_build.py --unzipped build/epub   # and leaves it unpacked
    python tools/epub_build.py --debug                 # writes chamber-of-secrets-debug.epub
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
BOOK_ID = uuid.uuid5(uuid.NAMESPACE_URL, 'https://hp-reader.local/chamber-of-secrets')
BOOK_NUMBER = 2            # places of books 1..BOOK_NUMBER go into the book
MAX_PIXELS = 2_000_000     # what Apple Books asks of the pictures in a book
TARGET_PIXELS = 1_950_000

SRC = {'rule': 0, 'ctx': 1, 'llm': 2}
NOTE_KIND = {'humor': 0, 'culture': 1}
KIND_ZH = {0: '幽默', 1: '文化'}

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
<li><b>Tap a word</b> to see what it means in this sentence: the part it plays, the dictionary meaning, the accepted Chinese rendering of a name, and a note where the grammar or the idiom is worth a look.
<span class="zh">点一个词，看它在句中的意思：它在句子里充当什么成分、词典义、专名的通行译名，需要时再给一条语法或习语提示。</span></li>
<li><b>A small badge after a sentence</b> opens a note on the culture or the humour of the passage.
<span class="zh">句子后面的小标记是文化或幽默注释。</span></li>
<li><b>A dashed underline</b> marks a word that has near-synonyms to compare, with a picture.
<span class="zh">虚线下划线是近义词辨析，配插图。</span></li>
<li><b>A marked sentence</b> carries a note on where the Chinese translation differs from the English original.
<span class="zh">带标记的句子，注明中译本与英文原版有出入的地方。</span></li>
<li><b>A longer press still selects text</b>, so the reader's own dictionary and translation stay available.
<span class="zh">长按仍然可以选中文字，阅读器自带的词典和翻译照常可用。</span></li>
</ul>
<p>In a reading app that does not run the book's scripts, the text reads as an ordinary book.
<span class="zh">在不运行脚本的阅读应用里，本书就是一本普通的书。</span></p>
</section>'''
FRONT = FRONT.replace('<span class="zh">', '<span class="zh" lang="zh-Hans">').replace('<p class="sub">', '<p class="sub" lang="zh-Hans">')


def load(path):
    text = Path(path).read_text(encoding='utf-8')
    return json.loads(text[text.index('=') + 1:].strip().rstrip(';'))


def load_chapter(cid):
    text = (APP / 'data' / (cid + '.js')).read_text(encoding='utf-8')
    key = 'window.HP_DATA["%s"] = ' % cid
    return json.loads(text[text.index(key) + len(key):].strip().rstrip(';'))


def esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def jpeg_size(data):
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack('>HH', data[i + 5:i + 9])
            return width, height
        if marker == 0xD8 or marker == 0x01 or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
    return 0, 0


def picture(src, target=TARGET_PIXELS):
    """The bytes of a picture, and its new size when it had to be made smaller.

    Apple Books asks for pictures of less than two million pixels.
    """
    path = APP / src
    data = path.read_bytes()
    width, height = jpeg_size(data)
    if not width or width * height <= MAX_PIXELS or not shutil.which('sips'):
        return data, None
    k = (target / (width * height)) ** 0.5
    new = (int(width * k), int(height * k))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / path.name
        subprocess.run(['sips', '-z', str(new[1]), str(new[0]), str(path), '--out', str(out)],
                       check=True, capture_output=True)
        return out.read_bytes(), new


class Strings:
    """The words of a chapter that repeat: every gloss, role and note is stored once."""

    def __init__(self):
        self.items = []
        self.index = {}

    def add(self, text):
        if not text:
            return -1
        i = self.index.get(text)
        if i is None:
            i = len(self.items)
            self.index[text] = i
            self.items.append(text)
        return i


def place_marks(text, forms, index):
    """The character ranges of a sentence that name a place, by the way the book writes it.

    A form can be limited to certain chapters: the words "front door" and "boat" are used of
    other doors and other boats in this book.
    """
    out = []
    for form, pid, chapters in forms:
        if chapters and index not in chapters:
            continue
        for m in re.finditer(r'\b' + re.escape(form) + r'\b', text, re.I):
            out.append((m.start(), m.end(), pid))
    # The longest match wins: "Hogwarts Express" is the train, not the castle.
    out.sort(key=lambda m: m[0] - m[1])
    return out


class Chapter:
    def __init__(self, ch, images, maps, places, forms, scenes=()):
        self.ch = ch
        self.images = images
        self.maps = maps
        self.places = places
        self.forms = forms
        self.index = ch.get('index') or 0
        self.place_words = 0
        self.scenes = list(scenes)
        self.placed = []
        self.V = Strings()
        self.s = {}              # sentence id -> its words
        self.n = {}              # sentence id -> its notes on the culture and the humour
        self.d = {}              # link id -> its notes on the translation
        self.g = {}              # the near-synonym groups this chapter's words belong to
        self.pics = set()        # the groups whose picture this chapter can show
        self.words = self.notes = self.diff_links = self.disc_words = 0

    def token(self, text, tok, sid, ti, place=None):
        disc = tok.get('disc') or ''
        cls = 'w'
        if place:
            cls += ' place'
            self.place_words += 1
        if disc and disc in self.ch.get('groups', {}):
            cls += ' disc'
            self.disc_words += 1
            group = self.ch['groups'][disc]
            self.g[disc] = {'t': self.V.add(group['title']),
                            'w': [[self.V.add(word), self.V.add(zh)] for word, zh in group['words']]}
            if group.get('img'):
                self.pics.add(disc)
        self.words += 1
        self.s.setdefault(sid, []).append([
            self.V.add(tok.get('lemma') or ''),
            self.V.add(tok.get('pos_zh') or tok.get('pos') or ''),
            self.V.add(tok.get('role') or ''),
            self.V.add(tok.get('gloss') or ''),
            self.V.add(tok.get('note') or ''),
            SRC.get(tok.get('src'), 0),
            self.V.add(tok.get('zh_name') or ''),
            self.V.add(disc),
        ])
        mark = ' data-p="%s"' % place if place else ''
        return '<span class="%s" data-k="%s:%d"%s>%s</span>' % (cls, sid, ti, mark, esc(text[tok['s']:tok['e']]))

    def sentence(self, sent, link, shown):
        out = ['<span class="sent%s" data-lid="%s">' % (' has-diff' if shown else '', esc(link['lid']))]
        text, pos = sent['text'], 0
        marks = place_marks(text, self.forms, self.index)
        for ti, tok in enumerate(sent.get('tokens') or []):
            if tok['s'] > pos:
                out.append(esc(text[pos:tok['s']]))
            place = None
            for a, b, pid in marks:
                if tok['s'] < b and tok['e'] > a:
                    place = pid
                    break
            out.append(self.token(text, tok, sent['sid'], ti, place))
            pos = tok['e']
        if pos < len(text):
            out.append(esc(text[pos:]))
        out.append('</span>')
        notes = sent.get('culture') or []
        if notes:
            self.n[sent['sid']] = [[NOTE_KIND.get(n.get('kind'), 1), self.V.add(n.get('title') or ''),
                                    self.V.add(n.get('text') or '')] for n in notes]
            self.notes += len(notes)
            for i, n in enumerate(notes):
                out.append('<button class="note-badge" type="button" data-sid="%s" data-ni="%d">%s</button>'
                           % (esc(sent['sid']), i, KIND_ZH[NOTE_KIND.get(n.get('kind'), 1)]))
        return ''.join(out)

    def body(self):
        out = []
        for block in self.ch['blocks']:
            en, zh = [], []
            for link in block['links']:
                diffs = [d for d in (link.get('diffs') or [])
                         if d.get('confidence') == 'high' or d.get('verified')]
                if diffs:
                    self.diff_links += 1
                    self.d[link['lid']] = [[self.V.add(d.get('type') or ''), self.V.add(d.get('en_span') or ''),
                                            self.V.add(d.get('zh_span') or ''), self.V.add(d.get('note') or '')]
                                           for d in diffs]
                sentences = link.get('en') or []
                for i, sent in enumerate(sentences):
                    en.append(self.sentence(sent, link, diffs))
                    if diffs and i == len(sentences) - 1:
                        en.append('<button class="diff-badge" type="button" data-lid="%s">差异 %d</button>'
                                  % (esc(link['lid']), len(diffs)))
                    en.append(' ')
                for sent in link.get('zh') or []:
                    zh.append('<span class="sent%s" data-lid="%s">%s</span>%s'
                              % (' has-diff' if diffs else '', esc(link['lid']), esc(sent['text']), ' '))
            if not en:
                continue
            out.append('<div class="para">')
            out.append('<p class="en">%s</p>' % ''.join(en).rstrip())
            if zh:
                out.append('<p class="zh" lang="zh-Hans">%s</p>' % ''.join(zh).rstrip())
            out.append('</div>')
            # An illustration of a scene goes after the paragraph that holds its sentence.
            text = ' '.join(sent['text'] for link in block['links'] for sent in (link.get('en') or [])).lower()
            for scene in self.scenes:
                if scene['id'] not in self.placed and scene['after'].lower() in text:
                    src = 'img/scene/scene-%s.jpg' % scene['id']
                    self.images.add(src)
                    self.placed.append(scene['id'])
                    out.append('<figure class="scene"><img src="%s%s" alt="%s"/><figcaption>%s</figcaption></figure>'
                               % (UP, src, esc(scene['caption']), esc(scene['caption'])))
        if self.ch.get('notes'):
            out.append('<section class="notes"><h2>译注</h2><ul>%s</ul></section>'
                       % ''.join('<li>%s</li>' % esc(n) for n in self.ch['notes']))
        return '\n'.join(out)

    def xhtml(self, entry, debug=False):
        stats = entry.get('stats') or {}
        kicker = ' · '.join(x for x in (entry['book'], entry['label']) if x)
        parts = []
        if stats.get('tokens'):
            parts.append('%d words to tap' % stats['tokens'])
        if self.notes:
            parts.append('%d notes' % self.notes)
        if self.diff_links:
            parts.append('%d sentences with a translation note' % self.diff_links)
        head = '\n'.join([
            '<header class="chapter-head">',
            '<p class="kicker">%s</p>' % esc(kicker),
            '<h1>%s <span class="zh" lang="zh-Hans">%s</span></h1>' % (esc(entry['title_en']), esc(entry['title_zh'])),
            '<p class="chapter-stats">%s</p>' % esc(' · '.join(parts)),
            '<button id="mapsBtn" type="button">Maps</button>',
            *(['<p id="diag" class="diag">诊断：脚本尚未运行</p>'] if debug else []),
            '</header>',
        ])
        body = self.body()
        # The pictures a card of this chapter can show are part of the page, at its top, so that
        # the reading app loads them with it. The script never moves them: it draws the picture
        # of a card as the background of a box of its own.
        pics = ['<img id="pic-map-%s" src="%s" width="%d" height="%d" alt=""/>' % (m['id'], m['src'], m['w'], m['h'])
                for m in self.maps]
        pics += ['<img id="pic-disc-%s" src="%s%s" alt=""/>' % (k, UP, self.ch['groups'][k]['img'])
                 for k in sorted(self.pics)]
        pics += ['<img id="pic-veil-%s-%02d" class="veilpic" src="%s" alt=""/>' % (m['id'], i, v['src'])
                 for m in self.maps for i, v in enumerate(m.get('veil') or [])]
        section = ('<section epub:type="chapter" id="%s">\n%s\n<div class="pics">\n%s\n</div>\n%s\n</section>'
                   % (entry['id'], head, '\n'.join(pics), body))
        return page('%s · %s' % (entry['label'], entry['title_en']), section, UP, ('data', entry['id'], 'reader'))

    def data_js(self):
        payload = {'V': self.V.items, 's': self.s, 'n': self.n, 'd': self.d, 'g': self.g}
        return 'window.HP_CHDATA=' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + ';\n'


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


def nav_page(entries):
    items = ['<li><a href="text/front.xhtml">How to use this edition</a></li>']
    for entry in entries:
        items.append('<li><a href="text/%s.xhtml">%s</a></li>'
                     % (entry['id'], esc('%s · %s · %s' % (entry['label'], entry['title_en'], entry['title_zh']))))
    body = '\n'.join([
        '<nav epub:type="toc" id="toc">',
        '<h1>Contents</h1>',
        '<ol>',
        *items,
        '</ol>',
        '</nav>',
        '<nav epub:type="landmarks" hidden="hidden">',
        '<h2>Guide</h2>',
        '<ol><li><a epub:type="bodymatter" href="text/ch01.xhtml">Start of the book</a></li></ol>',
        '</nav>',
    ])
    return page('Contents', body, '')


def build(debug=False):
    manifest = load(APP / 'data' / 'manifest.js')
    book = manifest['book']
    images = set()
    pictures = {}
    missing = []

    maps = json.loads((EPUB_DIR / 'maps.json').read_text(encoding='utf-8'))['maps']
    covers = json.loads((EPUB_DIR / 'veils.json').read_text(encoding='utf-8'))
    # Every place the map names is in places.json with the book it first appears in; only the
    # places of this book are written into the book, so that nothing of a later one is in it.
    scenes = json.loads((EPUB_DIR / 'scenes.json').read_text(encoding='utf-8'))['scenes']
    for scene in scenes:
        src = 'img/scene/scene-%s.jpg' % scene['id']
        if not (APP / src).is_file():
            raise SystemExit('no picture for the scene %s: %s' % (scene['id'], src))
        images.add(src)
        pictures[src], _ = picture(src, target=1_000_000)
    all_places = json.loads((EPUB_DIR / 'places.json').read_text(encoding='utf-8'))['places']
    places = [p for p in all_places if 1 <= p.get('book', 99) <= BOOK_NUMBER and p.get('map') == maps[0]['id']]
    # A form is a plain string, which counts in every chapter, or {"t": ..., "chapters": [...]},
    # which counts only in those chapters.
    forms = []
    for p in places:
        for f in (p.get('forms') or []):
            if isinstance(f, str):
                forms.append((f, p['id'], p.get('chapters')))
            else:
                forms.append((f['t'], p['id'], f.get('chapters') or p.get('chapters')))
    for m in maps:
        src = m['src']
        images.add(src)
        data, size = picture(src)
        width, height = size or jpeg_size(data)
        m['w'], m['h'] = width, height
        m['src'] = UP + src
        pictures[src] = data
        # The parts of the map that belong to later books are covered with pictures made
        # from the map itself (tools/veil_make.py); the map is left as it was given.
        veils = []
        for v in covers.get(m['id'], []):
            vsrc = v['src']
            if not (APP / vsrc).is_file():
                raise SystemExit('no cover for the map %s: %s (run tools/veil_make.py)' % (m['id'], vsrc))
            images.add(vsrc)
            pictures[vsrc], _ = picture(vsrc)
            veils.append({'x': v['x'], 'y': v['y'], 'w': v['w'], 'h': v['h'], 'color': v['color'], 'src': UP + vsrc})
        m['veil'] = veils

    entries = []
    for c in manifest['chapters']:
        entries.append({'id': c['id'], 'label': 'Chapter %d' % c['index'], 'book': book['en'],
                        'title_en': c['title_en'], 'title_zh': c['title_zh'], 'stats': c.get('stats') or {}})

    files = {'META-INF/container.xml': CONTAINER.encode('utf-8')}
    items = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="css" href="css/reader.css" media-type="text/css"/>',
        '<item id="js-data" href="js/data.js" media-type="application/javascript"/>',
        '<item id="js-reader" href="js/reader.js" media-type="application/javascript"/>',
        '<item id="front" href="text/front.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine = ['<itemref idref="front"/>']
    words = notes = diffs = disc = place_words = 0
    placed = []

    for entry in entries:
        cid = entry['id']
        chapter = Chapter(load_chapter(cid), images, maps, places, forms,
                            [x for x in scenes if x['chapter'] == cid])
        xhtml = chapter.xhtml(entry, debug)
        ET.fromstring(xhtml)                      # fails here rather than in the reading app
        files['OEBPS/text/%s.xhtml' % cid] = xhtml.encode('utf-8')
        files['OEBPS/js/%s.js' % cid] = chapter.data_js().encode('utf-8')
        items.append('<item id="%s" href="text/%s.xhtml" media-type="application/xhtml+xml" properties="scripted"/>' % (cid, cid))
        items.append('<item id="js-%s" href="js/%s.js" media-type="application/javascript"/>' % (cid, cid))
        spine.append('<itemref idref="%s"/>' % cid)
        words += chapter.words
        notes += chapter.notes
        diffs += chapter.diff_links
        disc += chapter.disc_words
        place_words += chapter.place_words
        placed.extend(chapter.placed)
        for k in chapter.pics:
            src = chapter.ch['groups'][k]['img']
            if not (APP / src).is_file():
                missing.append(k)
            elif src not in pictures:
                images.add(src)
                pictures[src], size = picture(src)

    files['OEBPS/css/reader.css'] = (EPUB_DIR / 'reader.css').read_bytes()
    files['OEBPS/js/reader.js'] = (EPUB_DIR / 'reader.js').read_bytes()
    files['OEBPS/js/data.js'] = ('window.HP_MAPS=' + json.dumps({'maps': maps, 'places': places}, ensure_ascii=False, separators=(',', ':')) + ';\n').encode('utf-8')
    files['OEBPS/text/front.xhtml'] = page('How to use this edition', FRONT, UP).encode('utf-8')
    files['OEBPS/nav.xhtml'] = nav_page(entries).encode('utf-8')

    ids = {item.split('"')[1] for item in items}
    for src in sorted(images):
        iid = 'img-' + ''.join(c if c.isalnum() else '-' for c in src).strip('-')
        if iid in ids:
            raise SystemExit('two pictures would share the manifest id %s' % iid)
        ids.add(iid)
        files['OEBPS/' + src] = pictures[src]
        media = 'image/png' if src.lower().endswith('.png') else 'image/jpeg'
        items.append('<item id="%s" href="%s" media-type="%s"/>' % (iid, src, media))

    modified = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    opf = '\n'.join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">',
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">',
        '<dc:identifier id="bookid">urn:uuid:%s</dc:identifier>' % BOOK_ID,
        '<dc:title>%s</dc:title>' % esc(book['en']),
        '<dc:creator>J. K. Rowling</dc:creator>',
        '<dc:language>en</dc:language>',
        '<dc:description>An interactive bilingual study edition: tap any word for its meaning in the sentence, with notes on the culture and the humour, near-synonym comparisons and notes on the translation.</dc:description>',
        '<meta property="belongs-to-collection" id="hp">Harry Potter</meta>',
        '<meta refines="#hp" property="collection-type">series</meta>',
        '<meta refines="#hp" property="group-position">2</meta>',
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

    missing = [x['id'] for x in scenes if x['id'] not in placed]
    if missing:
        raise SystemExit('the anchor sentence of these scenes is not in their chapter: ' + ', '.join(missing))
    stats = {'chapters': len(entries), 'words': words, 'notes': notes, 'diffs': diffs,
             'disc': disc, 'places': place_words, 'images': len(images), 'missing': sorted(set(missing))}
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
    ap.add_argument('--out', help='the file to write (default: chamber-of-secrets.epub, or chamber-of-secrets-debug.epub with --debug)')
    ap.add_argument('--unzipped', help='also write the files unpacked into this folder')
    args = ap.parse_args()

    files, stats = build(args.debug)
    out = Path(args.out) if args.out else ROOT / ('chamber-of-secrets-debug.epub' if args.debug else 'chamber-of-secrets.epub')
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

    print('%s: %.1f MB, %d chapters, %d words to tap (%d in a synonym group, %d naming a place), %d notes, %d sentences with a translation note, %d pictures'
          % (out.name, out.stat().st_size / 1e6, stats['chapters'], stats['words'], stats['disc'],
             stats['places'], stats['notes'], stats['diffs'], stats['images']))
    if stats['missing']:
        print('no illustration for: ' + ', '.join(stats['missing']))

    import epub_check
    problems, checked = epub_check.check(out)
    for problem in problems[:40]:
        print('PROBLEM: ' + problem)
    print('checked %d word spans against the chapter data: %s' % (checked, 'no problems' if not problems else '%d problems' % len(problems)))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
