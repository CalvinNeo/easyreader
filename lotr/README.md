# The Fellowship of the Ring — an interactive English reader

A phone-first web reader for J. R. R. Tolkien's *The Fellowship of the Ring*, built on the
same idea as the Harry Potter bilingual reader in the parent folder but in English only.

- **Tap any word** for its meaning, its part of speech and its part in the sentence.
- **Bilingual explanations**: every meaning, grammar note, lore note and nuance note is shown in
  English with a Chinese rendering underneath.
- **Lore notes** explain the people, places and things of Middle-earth (dotted underline).
- **Nuance notes** tell apart near-synonyms of movement, action, expression and adjective,
  each with a six-panel illustration (dashed underline).
- **Names and phrases are one unit**: a name of more than one word (Bag End, the Great East
  Road) and a fixed phrase or phrasal verb (of course, pick up, looked up) are each a single
  tap that explains the whole thing, not one tap per word.
- **Maps**: a place name opens on a sketch map of Middle-earth or of the Shire, with a pin
  on the place; the map button in the top bar shows every place of the chapter being read.
- **Chapters** load one at a time; the reading position, text size and theme are remembered.
- **Offline**: once served over HTTPS or from localhost, the app can store every chapter
  and illustration on the device.

## Reading it on an iPhone

The reader is a static web app and has to be served, because Safari will not run it from the
Files app. There are two ways to serve it.

1. **On your own Wi-Fi** (private). From this folder run

```
python3 -m http.server 8000 --bind 0.0.0.0 --directory app
```

   then open `http://<this Mac's Wi-Fi address>:8000/` in Safari on the iPhone
   (`ipconfig getifaddr en0` prints the address). Tap Share, then **Add to Home Screen**:
   the book opens full screen. The Mac has to stay on and on the same network, and without
   HTTPS there is no offline mode.

2. **On a public address**, which works anywhere and enables offline reading. The full text
   of the book would then be readable by anyone with the link.

## Names and phrases as one unit

`tools/annotate.py` joins the tokens of three kinds of span into one token, so the reader
shows one tap target and one explanation for each:

- a lore name of more than one word: the card shows the lore note (and the map, if the name
  is a place);
- a fixed phrase of the idiom list in `tools/annotate.py` (of course, at once, as soon as ...):
  the card shows the phrase's note;
- a phrasal verb, that is a verb followed by a particle that the parser marks as one
  (picked up, looked up, came out): the card shows the verb's own note when there is one, and
  otherwise the gloss from `data/phrases.json`.

Verb phrases are matched on lemmas, so inflected forms count. A particle that is separated
from its verb (picked it up) is not joined; the verb then keeps the note that names the
particle. Verb + preposition pairs (look at, wait for) are left as separate words.

`data/phrases.json` is merged from `tools/phrases/seed_*.py` by `tools/phrases_merge.py`.
The list of phrases and the book examples they were written against are in
`tools/phrases/kwic_*.json`.

## The maps

The reader uses two sketch maps drawn by Chiswick Chap and published on Wikimedia Commons
under CC BY-SA 4.0. They are rendered from the SVG files to PNG (`tools/map/render_maps.py`);
the reader shows the author and the licence under each map.

- `Sketch Map of Middle-earth` — <https://commons.wikimedia.org/wiki/File:Sketch_Map_of_Middle-earth.svg>
- `Sketch Map of The Shire` — <https://commons.wikimedia.org/wiki/File:Sketch_Map_of_The_Shire.svg>

A deletion request was open against the Shire file when it was downloaded (October 2026).
The licence already granted stays in force; the file is kept here so the reader does not
depend on the page staying up.

`data/places.json` holds the pin of every place, as percentages of the picture. It is written
by `tools/places_seed.py`, and the pins were placed from what the maps themselves draw: the
labels, the towns, the houses, the bridges, the hills and the rivers. `tools/map/` has the
scripts that read those positions out of the SVG files, and `verify_overlay.py`, which draws
the pins back on the maps for checking.

Things to know about the pins:

- A pin marked *approximate* is on a place the map does not draw (Bree-hill, the Prancing Pony,
  the Chetwood, the Midgewater Marshes, the Ettenmoors, Tharbad, the Green Dragon, the Ivy Bush
  and a few others); it was put where the book says the place is.
- A square pin on the edge of the map is a place that lies beyond it: Michel Delving, the White
  Downs, the Far Downs and the Westmarch are west of the Shire map; Longbottom is south of it;
  the Undying Lands and Númenor are west of the Middle-earth map.
- The Shire map shows the central and eastern Shire only.
- Beleriand, Doriath, Nargothrond, Gondolin and Angband are not on either map.

## What is in the folder

```
fellowship.epub        the book as a scripted EPUB 3 (tools/epub_build.py)
app/                  the reader (index.html, css, js, sw.js, manifest, icons)
  data/               manifest.js, lore.js, nuance.js, places.js and one file per chapter
  img/                figures and runes taken from the PDF; img/nuance/ the illustrations
  img/map/            the two sketch maps (PNG)
source/               the PDF the text was taken from
data/raw/             extracted chapters (JSON with structure, txt/ for reading)
data/lore.json        hand-written notes on people, places and things
data/nuance.json      the synonym groups and their notes (written by tools/nuance_seed.py)
data/places.json      where each place stands on the two maps (tools/places_seed.py)
data/phrases.json     glosses of the phrasal verbs (merged from tools/phrases/seed_*.py)
data/lore.zh.json     their Chinese renderings (merged from tools/zh_seed_*.py)
data/nuance.zh.json   their Chinese renderings (merged from tools/zh_nuance_*.py)
tools/                ingest.py, build.py and the helpers they use
tools/epub/           reader.js and reader.css: the script and the styles inside the EPUB
tools/epub_build.py   builds fellowship.epub from app/data and app/img, and checks it
tools/epub_check.py   checks an existing fellowship.epub
tools/nuance/         image requests and receipts for the illustrations
tools/lore_more.py    notes for the proper names an audit of the book found without one
tools/phrases/        the phrasal verb seeds and the examples they were written against
tools/map/            the map SVGs, the scripts that read them and draw the pins back on
tools/dev/            a page that shows the reader at iPhone size for checking the layout
```

## The Chinese layer

Word meanings use the Chinese column of ECDICT, chosen by part of speech. Grammar roles and
grammar notes are written in both languages in `tools/annotate.py`. The lore and nuance
notes were translated by M4; they live in `data/lore.zh.json` and `data/nuance.zh.json`, which are
merged from the seed files by `tools/zh_merge_lore.py` and `tools/zh_merge_nuance.py`.

`tools/translate.py` can regenerate them with the llm-call bridge, but that bridge needs a valid
`apiKey` in the MiniMax Code config; it is not used by the build.

## The EPUB

`fellowship.epub` is the same book as a scripted EPUB 3, for the Books app on an iPhone or any
other EPUB 3 reader. Each chapter is rendered to XHTML with one span per word, so a reader that
does not run scripts shows an ordinary book; `tools/epub/reader.js` adds the word cards and the
maps on top. The panels are modal dialogs, which a browser paints in its top layer, above everything
the page draws: Apple Books paints the text of a page over anything that lives in the text's own
layer. A card opens beside the word that was tapped and closes when the page is turned or when the
page around it is tapped; the map covers the page. Where dialogs are not available, the panel sits
in the text beside the word instead.

    python tools/epub_build.py     # writes fellowship.epub, then checks it
    python tools/epub_check.py     # checks an existing fellowship.epub
    python tools/epub_build.py --debug   # writes fellowship-debug.epub: a line of diagnostics and a test picture in each chapter

The panels carry the class `ibooks-dark-theme-use-custom-text-color`, without which Apple Books turns their
text white in its dark themes, and the page declares `color-scheme: light dark` so that the panels follow
the reader's theme. The two maps are shrunk to just under two million pixels for the book, as Apple Books
asks; `app/img/map/` keeps the full-size pictures for the web reader.

The pictures a card can show (the two maps and the synonym sheets of the chapter) are written into the chapter as a
block at its top that is drawn at one pixel and fully transparent, so that the reading app loads them with the page;
the script moves them into the card or the map.

The check is not EPUBCheck (that needs Java). It reads the package back and verifies the zip
layout, the XML of every document, the manifest and the spine, every link and picture, and that
each word span carries the token, the classes and the text the chapter data says it should.

The build reads `app/data` and `app/img` as they are and changes nothing in the web reader. Three
things are corrected for the book only, because they come from the data the two share:

- the heading that came out of the PDF in lower case (`note on the shire records`);
- the rune after Gandalf's signature, which the verse rows of the data carry no picture for;
- seven of the 54 role templates, which read wrong once the head word is filled in
  (`clause modifying of ...`); they come from `tools/annotate.py`.

## Rebuilding

```
python tools/ingest.py          # PDF -> data/raw (structure, verse, footnotes, figures)
python tools/places_seed.py     # data/places.json -> app/data/places.js (done by build.py too)
python tools/phrases_merge.py   # tools/phrases/seed_*.py -> data/phrases.json
python tools/lore_more.py       # names added after an audit -> data/lore.json, data/lore.zh.json
python tools/build.py           # annotate and write app/data
python tools/nuance_images.py   # only if data/nuance.json changed: redraw missing sheets
```

The scripts use the Python environment in the parent folder (`../.venv`), which has PyMuPDF
and spaCy with `en_core_web_sm`. The dictionary is the ECDICT CSV in `../data/dict/`.

## How the text was taken from the PDF

The PDF is a fixed-layout export of the 50th Anniversary Edition. `tools/ingest.py` follows
its geometry rather than trusting the text layer:

- prose lines are justified between x=44 and x=320; a paragraph's first line is indented;
- verse lines are indented further and never justified, and keep their line breaks;
- running heads and page numbers (above y=46) are dropped; footnotes are kept as notes;
- end-of-line hyphens are joined only when the joined word is a real word;
- ligatures and split accents are repaired (`Lu´thien` becomes `Lúthien`);
- the few lines whose text layer has no spaces at all are rebuilt from the glyph positions;
- inline runes and full-page plates are extracted as images.

The result was checked against the PDF's own text layer: for all 23 chapters the sequence of
letters is identical, and the only differences are the three lines that had to be rebuilt.

## Notes

- Front matter (Note on the Text, Foreword) and the book's own maps are not included; the two
  sketch maps above stand in for them.
- Word meanings come from ECDICT's English definitions (WordNet-style); where a dictionary
  sense is misleading for an archaic word, a short note replaces it.
- The illustrations in `app/img/nuance/` were drawn by the image model, one sheet per group;
  `tools/nuance/receipts/` keeps the generation receipts.
- Seven sheets are missing because the image service rate-limited the batch (stand, give,
  think, feel, difficulty, value, tired). The reader hides a sheet that is not there;
  `python tools/nuance_images.py` draws only the missing ones.
