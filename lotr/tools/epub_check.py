#!/usr/bin/env python3
"""Check an EPUB this project builds: the package, its links, and every word.

    python tools/epub_check.py [fellowship.epub]

It is not EPUBCheck (that needs Java). It checks what this book can get wrong:
the zip layout, the XML of every document, the manifest and the spine, every
link, script and picture, and that each word span in every chapter carries the
token, the classes and the text that the chapter data says it should.
"""
import json
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

XHTML = '{http://www.w3.org/1999/xhtml}'
OPF = '{http://www.idpf.org/2007/opf}'
DC = '{http://purl.org/dc/elements/1.1/}'
CONTAINER = '{urn:oasis:names:tc:opendocument:xmlns:container}'
W = 10
TYPES = {
    '.xhtml': 'application/xhtml+xml',
    '.css': 'text/css',
    '.js': 'application/javascript',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
}


def text_of(node):
    """The text of a node, with a picture or a line break standing for one character."""
    out = [node.text or '']
    for child in node:
        if child.tag == XHTML + 'img':
            out.append('\ufffc')
        elif child.tag == XHTML + 'br':
            out.append('\n')
        elif child.tag == XHTML + 'button':
            pass                              # a note badge after a sentence is not part of the text
        else:
            out.append(text_of(child))
        out.append(child.tail or '')
    return ''.join(out)


def js_json(text):
    return json.loads(text[text.index('=') + 1:].strip().rstrip(';'))


def has_nuance(nuance, lemma, pos):
    for _, mask in nuance['index'].get(lemma) or []:
        if not mask or (mask >> pos) & 1:
            return True
    return False


def resolve(base, ref):
    return posixpath.normpath(posixpath.join(posixpath.dirname(base), ref.split('#')[0]))


class Check:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.names = self.z.namelist()
        self.problems = []
        self.words = 0
        self.ids = {}

    def bad(self, message):
        self.problems.append(message)

    def package(self):
        first = self.z.infolist()[0]
        if first.filename != 'mimetype' or first.compress_type != zipfile.ZIP_STORED:
            self.bad('mimetype is not the first, uncompressed entry')
        if self.z.read('mimetype') != b'application/epub+zip':
            self.bad('mimetype does not say application/epub+zip')

        container = ET.fromstring(self.z.read('META-INF/container.xml'))
        opf_name = container.find('.//' + CONTAINER + 'rootfile').get('full-path')
        opf = ET.fromstring(self.z.read(opf_name))
        base = posixpath.dirname(opf_name)
        items = {}
        for item in opf.find(OPF + 'manifest'):
            iid, href = item.get('id'), item.get('href')
            name = posixpath.normpath(posixpath.join(base, href))
            if iid in items:
                self.bad('two manifest items share the id %s' % iid)
            items[iid] = (name, item.get('media-type'), (item.get('properties') or '').split())
            if name not in self.names:
                self.bad('the manifest item %s is not in the package' % href)
            elif TYPES.get(posixpath.splitext(name)[1]) != item.get('media-type'):
                self.bad('%s is given the media type %s' % (href, item.get('media-type')))
        listed = {name for name, _, _ in items.values()}
        for name in self.names:
            if name not in listed and name not in ('mimetype', 'META-INF/container.xml', opf_name):
                self.bad('%s is in the package but not in the manifest' % name)

        spine = [ref.get('idref') for ref in opf.find(OPF + 'spine')]
        for iid in spine:
            if iid not in items:
                self.bad('the spine names the unknown item %s' % iid)
        props = [p for _, _, p in items.values()]
        if sum('nav' in p for p in props) != 1:
            self.bad('the manifest must have exactly one navigation document')
        if sum('cover-image' in p for p in props) != 1:
            self.bad('the manifest must have exactly one cover image')

        meta = opf.find(OPF + 'metadata')
        ident = meta.find(DC + 'identifier')
        if ident is None or ident.get('id') != opf.get('unique-identifier'):
            self.bad('unique-identifier does not name a dc:identifier')
        for tag in ('title', 'creator', 'language'):
            if meta.find(DC + tag) is None:
                self.bad('dc:%s is missing' % tag)
        modified = [m.text for m in meta if m.get('property') == 'dcterms:modified']
        if not modified or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', modified[0]):
            self.bad('dcterms:modified is missing or malformed')
        return items, spine

    def ids_of(self, name):
        if name not in self.ids:
            root = ET.fromstring(self.z.read(name))
            self.ids[name] = {node.get('id') for node in root.iter() if node.get('id')}
        return self.ids[name]

    def document(self, name):
        """Parse an XHTML document and check everything it refers to."""
        try:
            root = ET.fromstring(self.z.read(name))
        except ET.ParseError as err:
            self.bad('%s is not well-formed XML: %s' % (name, err))
            return None
        for node in root.iter():
            tag = node.tag
            if tag == XHTML + 'link' or tag == XHTML + 'a':
                ref = node.get('href')
            elif tag == XHTML + 'script' or tag == XHTML + 'img':
                ref = node.get('src')
            else:
                continue
            if not ref:
                continue
            if '://' in ref:
                self.bad('%s links outside the book: %s' % (name, ref))
                continue
            target = resolve(name, ref)
            if target not in self.names:
                self.bad('%s refers to %s, which is not in the package' % (name, ref))
            elif '#' in ref and ref.split('#')[1] and ref.split('#')[1] not in self.ids_of(target):
                self.bad('%s refers to #%s in %s, which has no such id' % (name, ref.split('#')[1], target))
        return root

    def chapter(self, name, root, data):
        cid = posixpath.splitext(posixpath.basename(name))[0]
        ch = js_json(self.z.read('OEBPS/js/%s.js' % cid).decode('utf-8'))
        nuance, lemmas, runs = data['nuance'], ch['T']['l'], ch['r']
        ri = -1
        for node in root.iter():
            cls = (node.get('class') or '').split()
            if not ((node.tag == XHTML + 'p' and not cls) or (node.tag == XHTML + 'span' and 'ln' in cls)):
                continue
            ri += 1
            text = text_of(node)
            spans = Counter(s.get('data-k') for s in node.iter(XHTML + 'span') if s.get('data-k'))
            expected = 0
            for si, sent in enumerate(runs[ri]):
                rows = sent[2]
                for ti in range(len(rows) // W):
                    tok = rows[ti * W:ti * W + W]
                    if '\ufffc' in text[tok[0]:tok[1]]:
                        continue                      # a token with a picture in it is plain text
                    expected += 1
                    key = '%d:%d:%d' % (ri, si, ti)
                    if spans[key] != 1:
                        self.bad('%s: %d spans carry data-k="%s"' % (name, spans[key], key))
                        continue
                    span = next(s for s in node.iter(XHTML + 'span') if s.get('data-k') == key)
                    if text_of(span) != text[tok[0]:tok[1]]:
                        self.bad('%s: the span %s does not hold its word' % (name, key))
                    classes = (span.get('class') or '').split()
                    lore = tok[8] >= 0
                    nuanced = tok[2] >= 0 and has_nuance(nuance, lemmas[tok[2]], tok[3])
                    if ('lore' in classes) != lore or ('nuance' in classes) != nuanced:
                        self.bad('%s: the span %s has the wrong classes' % (name, key))
                    self.words += 1
            for badge in node.iter(XHTML + 'button'):
                if 'note-badge' not in (badge.get('class') or '').split():
                    continue
                key, ni = badge.get('data-s'), badge.get('data-ni')
                notes = (ch.get('n') or {}).get(key) or []
                if ni is None or not ni.isdigit() or int(ni) >= len(notes):
                    self.bad('%s: a note badge points at no note (%s, %s)' % (name, key, ni))
            found = sum(1 for s in node.iter(XHTML + 'span') if 'w' in (s.get('class') or '').split())
            if found != expected:
                self.bad('%s: run %d has %d word spans, the data has %d' % (name, ri, found, expected))
        if ri + 1 != len(runs):
            self.bad('%s: %d runs in the page, %d in the data' % (name, ri + 1, len(runs)))

    def run(self):
        items, spine = self.package()
        data = js_json(self.z.read('OEBPS/js/data.js').decode('utf-8'))
        for iid in spine:
            name, _, props = items[iid]
            root = self.document(name)
            if root is None:
                continue
            scripted = any(n.tag == XHTML + 'script' for n in root.iter())
            if scripted != ('scripted' in props):
                self.bad('%s %s marked scripted' % (name, 'has a script but is not' if scripted else 'is'))
            if posixpath.basename(name).startswith('ch'):
                self.chapter(name, root, data)
        for name, _, props in items.values():
            if 'nav' in props:
                self.document(name)
        page = 'OEBPS/text/ch00.xhtml'
        for group in data['nuance']['groups']:
            if group.get('img') and resolve(page, group['img']) not in self.names:
                self.bad('the nuance picture %s is not in the package' % group['img'])
        for m in data['places']['maps']:
            if resolve(page, m['src']) not in self.names:
                self.bad('the map %s is not in the package' % m['src'])


def check(path):
    c = Check(path)
    try:
        c.run()
    except (KeyError, ET.ParseError, IndexError, ValueError) as err:
        c.bad('the package could not be read: %s: %s' % (type(err).__name__, err))
    return c.problems, c.words


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'fellowship.epub'
    problems, words = check(path)
    for problem in problems[:60]:
        print('PROBLEM: ' + problem)
    print('%s: %d word spans checked, %s' % (path.name, words, 'no problems' if not problems else '%d problems' % len(problems)))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
