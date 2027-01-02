(function () {
  "use strict";

  window.HP_RUNS = (window.HP_RUNS || 0) + 1;
  if (window.HP_READER) return;
  window.HP_READER = true;

  /* The reader inside the EPUB. The text is already in the page as plain HTML, with
     every word in a <span class="w" data-k="sentence:word">, the Chinese under it, and a
     badge after a sentence that has a note; this file only adds the cards on top. Without
     it the book still reads.

     The cards are ordinary elements of the page, not modal dialogs. A dialog is painted in the
     top layer, above everything the page draws — but Apple Books on iOS 18.6 paints no
     background in that layer at all: a card there has no colour, and a picture drawn as a
     background has no picture. An ordinary element is painted the way the rest of the book is,
     and the words of the page that a card covers are put out of sight while it is open, so
     nothing can be drawn over the card. */

  // Apple Books turns text white in its dark themes unless the container has this class.
  var KEEP_COLORS = "ibooks-dark-theme-use-custom-text-color";
  var doc = document;

  var data = window.HP_CHDATA || null;
  var V = (data && data.V) || [];
  var maps = (window.HP_MAPS && window.HP_MAPS.maps) || [];

  function $(id) { return doc.getElementById(id); }

  function el(tag, cls, text) {
    var node = doc.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  // A string of the chapter's table, or nothing for the -1 of an empty field.
  function str(i) { return i >= 0 && V[i] !== undefined ? V[i] : ""; }

  var DIFF_ZH = {
    omission: "中文未译出", addition: "中文多出", sense: "译法有出入",
    term: "专名/术语不同", edition: "英美版异文", style: "语气/文体处理"
  };

  /* ---------- the card ---------- */

  var pop, popBody, active = null, mapEl = null;

  function row(dl, label, value) {
    if (!value) return;
    var r = el("div", "card-row");
    r.appendChild(el("dt", null, label));
    r.appendChild(el("dd", null, value));
    dl.appendChild(r);
  }

  // The near-synonym group of a word: its picture, then the words of the group, the one that
  // was tapped marked.
  function buildDisc(key, word) {
    var g = data.g[key];
    var sec = el("section", "card-sec disc");
    sec.appendChild(el("h3", null, "辨析"));
    sec.appendChild(el("p", "title", str(g.t)));
    var pic = $("pic-disc-" + key);
    if (pic && pic.getAttribute("src")) {
      // The picture is drawn as the background of a box of its own. A picture element that
      // the script moves into a card is not drawn by every reading app; a background is.
      var fig = el("figure"), box = el("div", "disc-pic");
      box.style.backgroundImage = 'url("' + pic.getAttribute("src") + '")';
      var size = function () {
        if (pic.naturalWidth) box.style.paddingTop = (pic.naturalHeight / pic.naturalWidth * 100) + "%";
      };
      size();
      if (!pic.complete) pic.addEventListener("load", size);
      fig.appendChild(box);
      sec.appendChild(fig);
    }
    var ul = el("ul", "compare");
    var me = word.toLowerCase();
    g.w.forEach(function (pair) {
      var w = str(pair[0]);
      var li = el("li", w.toLowerCase() === me ? "me" : null);
      li.appendChild(el("b", null, w));
      li.appendChild(el("span", null, str(pair[1])));
      ul.appendChild(li);
    });
    sec.appendChild(ul);
    return sec;
  }

  function buildWordCard(box, span, tok, placeId) {
    var word = span.textContent;
    var lemma = str(tok[0]);
    var head = el("div", "card-head");
    head.appendChild(el("span", "card-word", word));
    if (lemma && lemma.toLowerCase() !== word.toLowerCase()) head.appendChild(el("span", "card-lemma", "词元 " + lemma));
    head.appendChild(el("span", "card-pos", str(tok[1])));
    box.appendChild(head);
    var dl = el("dl", "card-rows");
    row(dl, "通行译名", str(tok[6]));
    var usage = str(tok[2]), note = str(tok[4]);
    if (note) usage = usage ? usage + "；" + note : note;
    row(dl, "作用", usage);
    row(dl, (tok[5] === 1 || tok[5] === 2) ? "语境义" : "词典义", str(tok[3]));
    if (dl.childNodes.length) box.appendChild(dl);
    var disc = str(tok[7]);
    if (disc && data.g && data.g[disc]) box.appendChild(buildDisc(disc, lemma || word));
    var place = placeId ? placeById(placeId) : null;
    if (place) box.appendChild(buildPlace(place));
  }

  function buildNoteCard(box, note) {
    box.appendChild(el("p", "note-kind", note[0] === 0 ? "幽默" : "英美文化"));
    box.appendChild(el("h3", "note-title", str(note[1])));
    box.appendChild(el("p", "note-text", str(note[2])));
  }

  function buildDiffCard(box, diffs) {
    var ul = el("ul", "diff-list");
    diffs.forEach(function (d) {
      var li = el("li", "diff-item");
      li.appendChild(el("div", "diff-type", DIFF_ZH[str(d[0])] || str(d[0])));
      li.appendChild(el("p", "diff-note", str(d[3])));
      if (str(d[1])) {
        var p = el("p", "diff-span");
        p.appendChild(el("b", null, "英文 "));
        p.appendChild(doc.createTextNode(str(d[1])));
        li.appendChild(p);
      }
      if (str(d[2])) {
        var p2 = el("p", "diff-span");
        p2.appendChild(el("b", null, "中文 "));
        p2.appendChild(doc.createTextNode(str(d[2])));
        li.appendChild(p2);
      }
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }

  function tokenOf(span) {
    var k = span.getAttribute("data-k").split(":");
    var list = data && data.s && data.s[k[0]];
    return list ? list[+k[1]] : null;
  }

  /* ---------- the anchor: the card sits in a wrapper around what opened it ---------- */

  var anchor = null, wrapped = null;

  function anchorOn(node) {
    anchor = doc.createElement("span");
    anchor.className = "pop-anchor";
    node.parentNode.insertBefore(anchor, node);
    anchor.appendChild(node);
    wrapped = node;
  }

  function anchorOff() {
    if (!anchor) return;
    if (pop && pop.parentNode === anchor) anchor.removeChild(pop);
    if (wrapped && wrapped.parentNode === anchor && anchor.parentNode) anchor.parentNode.insertBefore(wrapped, anchor);
    if (anchor.parentNode) anchor.parentNode.removeChild(anchor);
    anchor = null;
    wrapped = null;
  }

  function show(el) { el.hidden = false; syncPanel(); }

  function hide(el) { el.hidden = true; }

  function shown(el) { return !!el && !el.hidden; }

  function isOpen() { return shown(pop) || shown(mapEl); }

  // While a card is open the page's text is put out of sight where the card covers it, and
  // nowhere else. A reading app may paint the text of the page over anything that is merely
  // positioned above it; with the words under the card gone, nothing can be drawn over the
  // card, and the rest of the page is left as it is. Every word of the text is its own
  // element, so this is done word by word.
  function syncPanel() {
    var root = doc.documentElement;
    if (!root) return;
    if (isOpen()) root.setAttribute("data-panel", "on"); else root.removeAttribute("data-panel");
  }

  var covered = [], coveredFor = null;

  function uncoverText() {
    for (var i = 0; i < covered.length; i++) covered[i].classList.remove("under");
    covered = [];
    coveredFor = null;
  }

  function coverText() {
    var panel = shown(pop) ? pop : shown(mapEl) ? mapEl : null;
    if (!panel) { uncoverText(); return; }
    var r = panel.getBoundingClientRect();
    if (!r.width || !r.height) { uncoverText(); return; }
    var key = Math.round(r.left) + "," + Math.round(r.top) + "," + Math.round(r.width) + "," + Math.round(r.height);
    if (key === coveredFor) return;          // the card has not moved: the same words are still under it
    uncoverText();
    coveredFor = key;
    var all = doc.querySelectorAll("body *"), i, n, b;
    for (i = 0; i < all.length; i++) {
      n = all[i];
      if (panel.contains(n) || n.contains(panel)) continue;
      if (!drawsOwn(n)) continue;              // a box that only holds other boxes hides nothing of its own
      b = n.getBoundingClientRect();
      if (!b.width || !b.height) continue;
      if (b.right > r.left && b.left < r.right && b.bottom > r.top && b.top < r.bottom) {
        n.classList.add("under");
        covered.push(n);
      }
    }
  }

  // Does this element draw something of its own — its own text, or a picture — with nothing
  // that a child of it draws? Only such an element is put out of sight: a paragraph whose
  // words are under the card is left to its words, so that the words of it which lie outside
  // the card stay where they are.
  function drawsOwn(n) {
    var name = n.nodeName;
    if (name === "IMG" || name === "CANVAS" || name === "VIDEO" || name === "svg" || name === "SVG") return true;
    var own = false;
    for (var c = n.firstChild; c; c = c.nextSibling) {
      if (c.nodeType === 3) { if (/\S/.test(c.nodeValue)) own = true; }
      else if (c.nodeType === 1 && drawsOwn(c)) return false;
    }
    return own;
  }

  function closeAll() {
    if (pop) hide(pop);
    if (mapEl) hide(mapEl);
    if (active) { active.classList.remove("on"); active = null; }
    anchorOff();
    syncPanel();
    uncoverText();
  }

  // The mark that says the script runs sits on the element that stays when a reading app
  // rebuilds the page.
  function ensureJs() {
    var root = doc.documentElement;
    if (root && root.getAttribute("data-js") !== "on") root.setAttribute("data-js", "on");
  }

  // The card follows the reader's theme, which is reported through this query.
  function theme() {
    var dark = !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    if (pop) pop.classList.toggle("dark", dark);
    if (mapEl) mapEl.classList.toggle("dark", dark);
  }

  /* ---------- what the screen says: only the diagnostic build has a line to write it on ---------- */

  var diagEl = null, lastEvent = "", coverProbe = "";

  // What became of the pictures that cover the map: how many are in the page, how many of
  // those the reading app has loaded, and whether one asked for now arrives.
  function coverReport() {
    var m = maps && maps[0];
    if (!m || !m.veil || !m.veil.length) return "";
    var inPage = 0, loaded = 0;
    m.veil.forEach(function (v, i) {
      var pic = $("pic-veil-" + m.id + "-" + (i < 10 ? "0" + i : i));
      if (pic) { inPage++; if (pic.complete && pic.naturalWidth) loaded++; }
    });
    return "遮盖图 " + m.veil.length + " 处，页面内 " + inPage + " 张，已载入 " + loaded + " 张" +
      (coverProbe ? "，" + coverProbe : "");
  }

  function probeCovers(m) {
    if (!diagEl || !m || !m.veil || !m.veil.length) return;
    var im = new Image();
    im.onload = function () { coverProbe = "新载入成功 " + im.naturalWidth + "×" + im.naturalHeight; diagSoon(); };
    im.onerror = function () { coverProbe = "新载入失败"; diagSoon(); };
    im.src = veilSrc(m, 0, m.veil[0]);
  }

  function diag() {
    if (!diagEl) return;
    try {
      var out = ["脚本第 " + window.HP_RUNS + " 次运行", "视口 " + window.innerWidth + "×" + window.innerHeight,
        "主题 " + (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "深" : "浅")];
      if (lastEvent) out.push(lastEvent);
      var cov = coverReport();
      if (cov) out.push(cov);
      if (shown(pop)) {
        var r = pop.getBoundingClientRect(), pc = getComputedStyle(pop);
        var x = pop.querySelector(".x-close");
        var hit = doc.elementFromPoint(r.left + r.width / 2, r.top + Math.min(24, r.height / 2));
        out.push("卡片 底色 " + pc.backgroundColor + " " + Math.round(r.width) + "×" + Math.round(r.height) +
          " 位于 " + Math.round(r.left) + "," + Math.round(r.top) + (hit && pop.contains(hit) ? " 在最上层" : " 被盖住"));
        if (x) {
          var xr = x.getBoundingClientRect(), xh = doc.elementFromPoint(xr.left + xr.width / 2, xr.top + xr.height / 2);
          out.push("✕ " + (xh === x ? "可点" : "被 " + (xh ? describe(xh) : "无") + " 盖住"));
        }
        out.push("隐去 " + covered.length + " 处");
      }
      diagEl.textContent = out.join(" · ");
    } catch (e) {
      diagEl.textContent = "diag: " + e.message;
    }
  }

  function diagSoon() {
    window.setTimeout(diag, 60);
    window.setTimeout(diag, 600);
    window.setTimeout(diag, 1600);
  }

  function describe(node) {
    return node.nodeName.toLowerCase() + (node.id ? "#" + node.id : node.className ? "." + String(node.className).split(" ")[0] : "");
  }

  /* ---------- placing the card ---------- */

  function viewport() {
    var de = doc.documentElement;
    return { w: window.innerWidth || de.clientWidth, h: window.innerHeight || de.clientHeight };
  }

  // A card is placed against the wrapper, but what matters is where it ends up on the page:
  // measure it once and correct for whatever the reading app's layout makes of the offsets.
  function settle(el, left, top) {
    var r = el.getBoundingClientRect();
    var dx = left - r.left, dy = top - r.top;
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
      el.style.left = (parseFloat(el.style.left) + dx) + "px";
      el.style.top = (parseFloat(el.style.top) + dy) + "px";
    }
  }

  // The wrapper around a word can break over two lines, so offsets start at its first piece.
  function anchorBox() {
    var rects = anchor.getClientRects();
    if (!rects.length) {
      var b = anchor.getBoundingClientRect();
      return { left: b.left, top: b.top, bottom: b.bottom };
    }
    return { left: rects[0].left, top: rects[0].top, bottom: rects[rects.length - 1].bottom };
  }

  // The card goes under the word, or over it when there is little room below. A card with a
  // picture in it is taller than the room under the word: it is given the height it needs and
  // kept on the screen, over the word if there is no other way.
  function placePop() {
    if (!pop || !shown(pop)) return;
    var a = anchor ? anchor.getBoundingClientRect() : null;
    if (!a) return;
    var box = anchorBox(), v = viewport();
    var gap = 8, w = Math.max(200, Math.min(360, v.w - 24));
    var below = v.h - a.bottom - gap - 4, above = a.top - gap - 4;
    var limit = Math.round(v.h * 0.86);
    var up = below < Math.min(limit, 220) && above > below;
    var room = up ? above : below;
    var need = popBody ? popBody.scrollHeight + 2 : 0;
    var left = Math.max(12, Math.min(a.left, v.w - w - 12));
    pop.style.width = Math.round(w) + "px";
    pop.style.maxHeight = Math.max(120, Math.round(Math.min(limit, Math.max(room, need)))) + "px";
    var h = pop.offsetHeight;
    var top = up ? a.top - gap - h : a.bottom + gap;
    top = Math.max(8, Math.min(top, v.h - h - 8));
    pop.style.bottom = "";
    pop.style.left = Math.round(left - box.left) + "px";
    pop.style.top = Math.round(top - box.top) + "px";
    settle(pop, left, top);
    coverText();
  }

  var openedAt = 0, openScroll = [0, 0];

  // A card is not closed by whatever arrives right after it opened.
  function justOpened() { return Date.now() - openedAt < 400; }

  function openAt(node, build) {
    ensureJs();
    theme();
    closeAll();
    anchorOn(node);
    active = node;
    node.classList.add("on");
    clear(popBody);
    build(popBody);
    anchor.appendChild(pop);
    show(pop);
    openedAt = Date.now();
    openScroll = [window.pageXOffset, window.pageYOffset];
    placePop();
    fitMini();
    popBody.scrollTop = 0;
    diagSoon();
    // The card is measured and placed again shortly after it opens: a picture that has not
    // loaded yet, or the diagnostic line that is written a moment later, can make the card
    // taller than the room it was first placed in, and a card that grows past the bottom of
    // the screen is a card whose picture cannot be seen.
    [80, 700, 1700].forEach(function (ms) {
      window.setTimeout(function () { placePop(); fitMini(); }, ms);
    });
  }

  /* ---------- the map ---------- */

  var places = (window.HP_MAPS && window.HP_MAPS.places) || [];
  var ZOOMS = [1, 2, 3, 4];
  var mapView = { mapId: null, sel: null, zoom: 1, tx: null, ty: null, fw: 0, fh: 0 };

  function placeById(id) {
    for (var i = 0; i < places.length; i++) if (places[i].id === id) return places[i];
    return null;
  }

  function mapById(id) {
    for (var i = 0; i < maps.length; i++) if (maps[i].id === id) return maps[i];
    return maps[0];
  }

  // The picture of a map as the page knows it: the chapter brings its pictures with it (the
  // .pics block at the top of the chapter), and their addresses are relative to the page.
  function mapSrc(m) {
    var pic = $("pic-map-" + m.id);
    return (pic && pic.getAttribute("src")) || m.src;
  }

  // The covers are in the page as well (the .pics block), so that the reading app loads
  // them with it: their addresses are taken from there, as the map's is.
  function veilSrc(m, i, v) {
    var pic = $("pic-veil-" + m.id + "-" + (i < 10 ? "0" + i : i));
    return (pic && pic.getAttribute("src")) || v.src;
  }

  // The parts of a map that belong to later books are covered up with pictures made from
  // the map itself, so that a reader of this book sees only what this book has. The colour
  // under the picture is the picture's own mean: nothing shows through while it loads.
  function buildVeils(m, host) {
    (m.veil || []).forEach(function (v, i) {
      var d = el("div", "veil");
      d.style.left = v.x + "%";
      d.style.top = v.y + "%";
      d.style.width = v.w + "%";
      d.style.height = v.h + "%";
      d.style.backgroundColor = v.color;
      d.style.backgroundImage = 'url("' + veilSrc(m, i, v) + '")';
      d.style.backgroundSize = "100% 100%";
      host.appendChild(d);
    });
  }

  // A small window on the map, centred on the place, for the word card.
  function miniMap(p) {
    var m = mapById(p.map);
    if (!m) return null;
    var k = 3.2, ratio = m.h / m.w, win = 16 / 10;
    var hx = 100 / k / 2, hy = 100 / (2 * k * ratio * win);
    var fx = Math.max(hx, Math.min(100 - hx, p.x));
    var fy = Math.max(hy, Math.min(100 - hy, p.y));
    var wrap = el("figure", "mini");
    wrap.setAttribute("data-fit", [k, fx, fy, p.x, p.y, ratio].join(" "));
    var view = el("div", "mini-view");
    view.style.backgroundImage = 'url("' + mapSrc(m) + '")';
    view.appendChild(el("div", "veil-layer"));
    buildVeils(m, view.lastElementChild);
    view.appendChild(el("i", "mini-pin"));
    wrap.appendChild(view);
    var btn = el("button", "btn", "Show on the map");
    btn.type = "button";
    btn.addEventListener("click", function () { openMap(p.id); });
    wrap.appendChild(btn);
    return wrap;
  }

  // The window is sized from its own box and the picture drawn into it as a background, so a
  // reading app that clamps every picture to its container cannot push the map out of sight.
  function fitMini() {
    if (!pop) return;
    var figs = pop.querySelectorAll("figure.mini");
    for (var i = 0; i < figs.length; i++) {
      var a = (figs[i].getAttribute("data-fit") || "").split(" ");
      var view = figs[i].querySelector(".mini-view");
      var pin = view ? view.querySelector(".mini-pin") : null;
      if (!view || a.length < 6) continue;
      var cw = view.clientWidth, ch = view.clientHeight;
      if (!cw || !ch) continue;
      var k = +a[0], fx = +a[1], fy = +a[2], px = +a[3], py = +a[4], ratio = +a[5];
      var iw = cw * k, ih = iw * ratio;
      view.style.backgroundSize = iw + "px " + ih + "px";
      view.style.backgroundPosition = (cw / 2 - iw * fx / 100) + "px " + (ch / 2 - ih * fy / 100) + "px";
      var layer = view.querySelector(".veil-layer");
      if (layer) {
        layer.style.width = iw + "px";
        layer.style.height = ih + "px";
        layer.style.left = (cw / 2 - iw * fx / 100) + "px";
        layer.style.top = (ch / 2 - ih * fy / 100) + "px";
      }
      if (pin) {
        pin.style.left = (cw / 2 + iw * (px - fx) / 100) + "px";
        pin.style.top = (ch / 2 + ih * (py - fy) / 100) + "px";
      }
    }
  }

  function buildPlace(p) {
    var sec = el("section", "card-sec place");
    sec.appendChild(el("h3", null, "地点"));
    sec.appendChild(el("p", "title", p.en));
    if (p.zh) sec.appendChild(el("p", "title zh", p.zh));
    if (p.note) sec.appendChild(el("p", null, p.note));
    var wrap = miniMap(p);
    if (wrap) sec.appendChild(wrap);
    return sec;
  }

  function buildMapEl() {
    mapEl = el("div", "map-overlay hold " + KEEP_COLORS + " layered");
    mapEl.hidden = true;
    mapEl.appendChild(el("div", "map-inner"));
    theme();
    mapEl.addEventListener("click", function (ev) {
      if (!tapFromTouch && ev.target === mapEl && !justOpened()) closeAll();
    });
  }

  // The map is laid out to fit the stage at zoom 1: a tall map is fitted to the stage's
  // height, a wide one to its width. A tall map laid out by width alone runs off the bottom.
  function fitMap() {
    var stage = $("mapStage");
    if (!stage) return;
    var canvas = stage.firstElementChild;
    var m = mapById(mapView.mapId);
    if (!canvas || !m) return;
    var availW = stage.clientWidth - 32, availH = stage.clientHeight - 32;
    if (availW <= 0 || availH <= 0) return;
    var ratio = m.h / m.w;
    var width = availW;
    if (width * ratio > availH) width = availH / ratio;
    canvas.style.width = Math.round((width + 32) * mapView.zoom) + "px";
  }

  // The picture is moved by dragging: mapView.tx / ty are its shift in pixels.
  function stageBox() {
    var stage = $("mapStage");
    if (!stage) return null;
    var fig = stage.querySelector(".map-fig");
    return {
      stage: stage, fig: fig, canvas: stage.firstElementChild,
      w: stage.clientWidth, h: stage.clientHeight,
      fw: fig.offsetWidth, fh: fig.offsetHeight, pad: fig.offsetLeft
    };
  }

  function panAxis(size, fig, pad, t) {
    var lo = size - fig - pad, hi = -pad;
    if (lo > hi) return Math.round((size - fig) / 2 - pad);
    return Math.round(Math.min(hi, Math.max(lo, t)));
  }

  function applyPan(b) {
    b = b || stageBox();
    if (!b) return;
    if (!b.fw || !b.fh) { mapView.tx = mapView.ty = null; b.canvas.style.transform = ""; return; }
    if (mapView.tx === null || mapView.ty === null) {
      var sel = b.fig.querySelector(".pin.on");
      var u = sel ? (sel.offsetLeft + sel.offsetWidth / 2) / b.fw : 0.5;
      var v = sel ? (sel.offsetTop + sel.offsetHeight / 2) / b.fh : 0.5;
      mapView.tx = b.w / 2 - b.pad - u * b.fw;
      mapView.ty = b.h / 2 - b.pad - v * b.fh;
    }
    mapView.tx = panAxis(b.w, b.fw, b.pad, mapView.tx);
    mapView.ty = panAxis(b.h, b.fh, b.pad, mapView.ty);
    mapView.fw = b.fw;
    mapView.fh = b.fh;
    b.canvas.style.transform = "translate(" + mapView.tx + "px," + mapView.ty + "px)";
  }

  function zoomTo(z) {
    var b = stageBox();
    if (!b) return;
    var keep = mapView.tx !== null && mapView.ty !== null && b.fw && b.fh;
    var u = keep ? (b.w / 2 - b.pad - mapView.tx) / b.fw : 0.5;
    var v = keep ? (b.h / 2 - b.pad - mapView.ty) / b.fh : 0.5;
    mapView.zoom = z;
    renderMap();
    var c = stageBox();
    if (!keep) return;
    mapView.tx = c.w / 2 - c.pad - u * c.fw;
    mapView.ty = c.h / 2 - c.pad - v * c.fh;
    applyPan();
  }

  function bindPan(stage) {
    var drag = null, moved = false;
    stage.addEventListener("click", function (ev) {
      if (!moved) return;
      moved = false;
      ev.stopPropagation();
      ev.preventDefault();
    }, true);
    stage.addEventListener("dragstart", function (ev) { ev.preventDefault(); });
    stage.addEventListener("pointerdown", function (ev) {
      if (drag || (ev.pointerType === "mouse" && ev.button !== 0)) return;
      var b = stageBox();
      if (!b) return;
      applyPan(b);
      if (mapView.tx === null) return;
      drag = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, tx: mapView.tx, ty: mapView.ty, moved: false, box: b };
      function move(e) {
        if (e.pointerId !== drag.id) return;
        var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 6) return;
        drag.moved = true;
        stage.classList.add("dragging");
        mapView.tx = drag.tx + dx;
        mapView.ty = drag.ty + dy;
        applyPan(drag.box);
      }
      function end(e) {
        if (e.pointerId !== drag.id) return;
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", end);
        window.removeEventListener("pointercancel", end);
        stage.classList.remove("dragging");
        if (drag.moved) {
          moved = true;
          window.setTimeout(function () { moved = false; }, 350);
        }
        drag = null;
      }
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", end);
      window.addEventListener("pointercancel", end);
    });
    stage.addEventListener("wheel", function (ev) {
      ev.preventDefault();
      var unit = ev.deltaMode === 1 ? 16 : 1;
      mapView.tx -= ev.deltaX * unit;
      mapView.ty -= ev.deltaY * unit;
      applyPan();
    }, { passive: false });
  }

  // The map covers the page the button is on, and leaves the page edges free.
  function placeMap() {
    if (!mapEl || !shown(mapEl)) return;
    var box = anchorBox(), v = viewport(), m = 16;
    // A reading app can report a page far larger than the screen it shows it on. The panel is
    // never larger than the screen: a panel larger than the screen puts its own contents, which
    // are centred in it, outside the screen.
    var s = window.screen, sw = (s && s.width) || v.w, sh = (s && s.height) || v.h;
    mapEl.style.width = Math.max(200, Math.min(v.w, sw) - 2 * m) + "px";
    mapEl.style.height = Math.max(200, Math.min(v.h, sh)) + "px";
    mapEl.style.left = Math.round(m - box.left) + "px";
    mapEl.style.top = Math.round(-box.top) + "px";
    settle(mapEl, m, 0);
    coverText();
  }

  function placeCard(p) {
    var card = el("div", "place-card");
    card.appendChild(el("h3", null, p.en));
    if (p.zh) card.appendChild(el("p", "title zh", p.zh));
    if (p.note) card.appendChild(el("p", null, p.note));
    return card;
  }

  function renderMap() {
    var inner = mapEl.firstElementChild;
    clear(inner);
    var m = mapById(mapView.mapId);
    var head = el("div", "map-head");
    head.appendChild(el("p", "sheet-title", "Maps"));
    if (maps.length > 1) {
      var tabs = el("div", "seg map-tabs");
      maps.forEach(function (mm) {
        var b = el("button", null, mm.title);
        b.type = "button";
        b.setAttribute("aria-pressed", String(mm.id === m.id));
        b.addEventListener("click", function () {
          mapView.mapId = mm.id; mapView.sel = null; mapView.zoom = 1; mapView.tx = mapView.ty = null;
          renderMap();
        });
        tabs.appendChild(b);
      });
      head.appendChild(tabs);
    }
    var close = el("button", "x-close", "\u2715");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.addEventListener("click", closeAll);
    head.appendChild(close);
    inner.appendChild(head);

    var stage = el("div", "map-stage");
    stage.id = "mapStage";
    var canvas = el("div", "map-canvas");

    var fig = el("div", "map-fig");
    fig.style.paddingTop = (m.h / m.w * 100) + "%";
    fig.style.backgroundImage = 'url("' + mapSrc(m) + '")';
    buildVeils(m, fig);
    places.forEach(function (p) {
      if (p.map !== m.id) return;
      var b = el("button", "pin");
      b.type = "button";
      b.style.left = p.x + "%";
      b.style.top = p.y + "%";
      b.setAttribute("aria-label", p.en);
      b.setAttribute("data-label", p.zh || p.en);
      b.setAttribute("data-id", p.id);
      if (p.id === mapView.sel) {
        b.classList.add("on");
        if (p.x > 72) b.classList.add("left");
      }
      b.addEventListener("click", function () {
        mapView.sel = p.id; mapView.tx = mapView.ty = null;
        renderMap();
      });
      fig.appendChild(b);
    });
    canvas.appendChild(fig);
    stage.appendChild(canvas);
    bindPan(stage);
    inner.appendChild(stage);

    var tools = el("div", "map-tools");
    var minus = el("button", "btn", "\u2212"), plus = el("button", "btn", "+");
    minus.type = plus.type = "button";
    minus.disabled = mapView.zoom <= ZOOMS[0];
    plus.disabled = mapView.zoom >= ZOOMS[ZOOMS.length - 1];
    minus.setAttribute("aria-label", "Zoom out");
    plus.setAttribute("aria-label", "Zoom in");
    minus.addEventListener("click", function () { zoomTo(ZOOMS[ZOOMS.indexOf(mapView.zoom) - 1]); });
    plus.addEventListener("click", function () { zoomTo(ZOOMS[ZOOMS.indexOf(mapView.zoom) + 1]); });
    tools.appendChild(minus);
    tools.appendChild(plus);
    tools.appendChild(el("span", "map-count", places.length + " places on this map"));
    inner.appendChild(tools);

    var below = el("div", "map-below");
    var sel = mapView.sel ? placeById(mapView.sel) : null;
    if (sel) below.appendChild(placeCard(sel));
    else below.appendChild(el("p", "map-none", "Tap a pin for its note."));
    if (m.by) below.appendChild(el("p", "map-credit", "Map by " + m.by));
    inner.appendChild(below);
    fitMap();
    applyPan();
  }

  function openMap(id) {
    if (!maps.length) return;
    var trigger = $("mapsBtn");
    if (!trigger) return;
    ensureJs();
    theme();
    closeAll();
    anchorOn(trigger);
    var p = id ? placeById(id) : null;
    mapView.mapId = p ? p.map : (mapView.mapId || maps[0].id);
    mapView.sel = p ? p.id : null;
    mapView.zoom = p ? 3 : 1;
    mapView.tx = mapView.ty = null;
    if (!mapEl) buildMapEl();
    anchor.appendChild(mapEl);
    show(mapEl);
    openedAt = Date.now();
    openScroll = [window.pageXOffset, window.pageYOffset];
    placeMap();
    renderMap();
    probeCovers(mapById(mapView.mapId));
    diagSoon();
    [80, 700, 1700].forEach(function (ms) { window.setTimeout(placeMap, ms); });
  }

  function openWord(span) {
    var tok = tokenOf(span);
    if (!tok) return;
    var place = span.getAttribute("data-p");
    openAt(span, function (box) { buildWordCard(box, span, tok, place); });
  }

  function openNote(badge) {
    var list = data && data.n && data.n[badge.getAttribute("data-sid")];
    var note = list && list[+badge.getAttribute("data-ni")];
    if (!note) return;
    openAt(badge, function (box) { buildNoteCard(box, note); });
  }

  function openDiffs(badge) {
    var list = data && data.d && data.d[badge.getAttribute("data-lid")];
    if (!list || !list.length) return;
    openAt(badge, function (box) { buildDiffCard(box, list); });
  }

  /* ---------- touch ---------- */

  // The card scrolls with the finger itself: the reading app must not page the book under it.
  function dragScroll(box) {
    var drag = null;
    box.addEventListener("pointerdown", function (ev) {
      drag = { id: ev.pointerId, y: ev.clientY, top: box.scrollTop };
    });
    box.addEventListener("pointermove", function (ev) {
      if (!drag || ev.pointerId !== drag.id) return;
      box.scrollTop = drag.top - (ev.clientY - drag.y);
    });
    function end(ev) { if (drag && ev.pointerId === drag.id) drag = null; }
    box.addEventListener("pointerup", end);
    box.addEventListener("pointercancel", end);
    box.addEventListener("wheel", function (ev) { box.scrollTop += ev.deltaY; ev.preventDefault(); }, { passive: false });
  }

  var touch = null, lastTap = 0, heldNow = false, tapFromTouch = false;
  var LONG_PRESS = 500;             // ms; longer than this is the reader's own selection

  // Turning the page moves the text, and with it the card that is anchored to a word of it:
  // close the card rather than let it drift off the screen.
  function onScroll() {
    if (!isOpen()) return;
    var x = window.pageXOffset, y = window.pageYOffset;
    if (Date.now() - openedAt < 600) { openScroll = [x, y]; return; }
    if (Math.abs(x - openScroll[0]) + Math.abs(y - openScroll[1]) > 4) closeAll();
  }

  function onTouchStart(ev) {
    var t = ev.touches[0];
    var held = ev.target.closest ? ev.target.closest(".hold") : null;
    heldNow = !!held;
    if (ev.touches.length > 1) { touch = null; return; }
    touch = { x: t.clientX, y: t.clientY, moved: false, held: !!held, t0: Date.now(), target: ev.target };
  }

  function onTouchMove(ev) {
    if (heldNow) ev.preventDefault();
    if (!touch) return;
    var t = ev.touches[0];
    if (Math.abs(t.clientX - touch.x) + Math.abs(t.clientY - touch.y) > 10) touch.moved = true;
  }

  function onTouchEnd(ev) {
    heldNow = false;
    if (!touch) return;
    var t = touch;
    touch = null;
    if (t.moved) return;
    var target = t.target || ev.target;      // what the finger went down on, whatever the page did since
    if (t.held) {
      // Inside a card a tap never reaches the reading app: buttons are pressed here.
      ev.preventDefault();
      var b = target.closest ? target.closest("button, summary") : null;
      if (b) {
        tapFromTouch = true;
        try { b.click(); } finally { tapFromTouch = false; }
      } else if (target === mapEl && !justOpened()) closeAll();
      lastEvent = "点了面板内";
      diagSoon();
      return;
    }
    if (Date.now() - t.t0 > LONG_PRESS) {      // a long press selects text: the reader's own menu
      lastTap = Date.now();
      lastEvent = "长按，交给阅读器";
      diagSoon();
      return;
    }
    if (openFrom(target, true)) { ev.preventDefault(); lastTap = Date.now(); lastEvent = "点了页面里的词或标记"; diagSoon(); return; }
    if (isOpen()) { ev.preventDefault(); lastTap = Date.now(); closeAll(); }
    lastEvent = "点了页面";
    diagSoon();
  }

  // What a tap on the page itself opens, if anything: a word, a note badge, a translation badge.
  function openFrom(target, quiet) {
    if (!target || !target.closest) return false;
    var w = target.closest(".w");
    if (w) { openWord(w); return true; }
    var nb = target.closest(".note-badge");
    if (nb) { openNote(nb); return true; }
    var db = target.closest(".diff-badge");
    if (db) { openDiffs(db); return true; }
    if (target.closest("#mapsBtn")) { openMap(); return true; }
    return false;
  }

  // Which part of an open card lies under a point of the screen? This is worked out from the
  // boxes of the card's own elements, not from the reading app's hit test: a reading app may
  // report the page behind a card, or a box of the card that covers its buttons.
  function panelAt(x, y) {
    var scope = shown(pop) ? pop : shown(mapEl) ? mapEl : null;
    if (!scope || typeof x !== "number" || typeof y !== "number" || !isFinite(x) || !isFinite(y)) return null;
    var list = scope.querySelectorAll("button, summary");
    for (var i = 0; i < list.length; i++) {
      var r = list[i].getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return { button: list[i] };
    }
    var b = scope.getBoundingClientRect();
    if (b.width > 0 && b.height > 0 && x >= b.left && x <= b.right && y >= b.top && y <= b.bottom) return { button: null };
    return null;
  }

  // Where a click began. A card's own buttons rebuild nothing, but a reading app may still
  // report the page behind a card; what the click started on is remembered here, in the capture
  // phase, before any of them runs.
  var clickFrom = null;

  function onClick(ev) {
    ensureJs();
    var t = ev.target, from = clickFrom;
    clickFrom = null;
    var inPanel = !!from;
    var under = isOpen() ? panelAt(ev.clientX, ev.clientY) : null;
    lastEvent = "点击 " + (t && t.nodeName ? describe(t) : "?") + " @" + Math.round(ev.clientX) + "," + Math.round(ev.clientY) +
      (inPanel ? " 始于面板内" : under ? " 面板内" + (under.button ? " " + describe(under.button) : " 无按钮") : "");
    if (!t || !t.closest) { diagSoon(); return; }
    if (inPanel) {
      // The click began inside the card: it belongs to the card. Nothing here closes it or
      // opens another, and nothing is prevented.
      diagSoon();
      return;
    }
    if (under) {
      // A click the reading app sent to the page behind the card, or to a box that covers its
      // buttons, still belongs to whatever of the card is under the tap.
      ev.preventDefault();
      if (under.button && under.button !== t) under.button.click();
      diagSoon();
      return;
    }
    if (Date.now() - lastTap < 700) { diagSoon(); return; }
    if (openFrom(t, false)) { ev.preventDefault(); diagSoon(); return; }
    if (isOpen() && !justOpened()) { ev.preventDefault(); closeAll(); }
    diagSoon();
  }

  function onResize() {
    if (shown(mapEl)) { placeMap(); fitMap(); applyPan(); }
    else if (shown(pop)) placePop();
    theme();
    diagSoon();
  }

  function init() {
    if (!data) return;               // the chapter data did not load: the book stays plain
    ensureJs();

    pop = el("div", "pop hold " + KEEP_COLORS + " layered");
    pop.hidden = true;
    var close = el("button", "x-close", "\u2715");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    popBody = el("div", "pop-body");
    pop.appendChild(close);
    pop.appendChild(popBody);
    close.addEventListener("click", closeAll);
    dragScroll(popBody);

    doc.addEventListener("touchstart", onTouchStart, { passive: false });
    doc.addEventListener("touchmove", onTouchMove, { passive: false });
    doc.addEventListener("touchend", onTouchEnd, { passive: false });
    doc.addEventListener("touchcancel", function () { touch = null; heldNow = false; }, { passive: true });
    doc.addEventListener("click", function (ev) {
      clickFrom = ev.target && ev.target.closest ? ev.target.closest(".hold") : null;
    }, true);
    doc.addEventListener("click", onClick);
    doc.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") closeAll();
    });
    window.addEventListener("resize", onResize);
    window.addEventListener("scroll", onScroll, { passive: true });

    theme();
    // The pictures the cards can show sit at the top of the page as a strip of small
    // thumbnails until the reading app has loaded them; then the strip is put out of sight.
    var strip = doc.querySelector(".pics");
    if (strip) {
      var waiting = strip.querySelectorAll("img").length;
      var putAway = function () { strip.className = "pics done"; };
      var one = function () { if (--waiting <= 0) putAway(); };
      Array.prototype.forEach.call(strip.querySelectorAll("img"), function (img) {
        if (img.complete) one();
        else { img.addEventListener("load", one); img.addEventListener("error", one); }
      });
      if (waiting <= 0) putAway();
      window.setTimeout(putAway, 4000);
    }
    diagEl = $("diag");
    if (window.matchMedia) {
      var mq = window.matchMedia("(prefers-color-scheme: dark)");
      if (mq.addEventListener) mq.addEventListener("change", theme);
      else if (mq.addListener) mq.addListener(theme);
    }
    diag();
  }

  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", init);
  else init();
})();
