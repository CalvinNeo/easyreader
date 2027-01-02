(function () {
  "use strict";

  window.LOTR_RUNS = (window.LOTR_RUNS || 0) + 1;      // how often the script was started in this window
  if (window.LOTR_READER) return;      // one reader for each document, however often the script is run
  window.LOTR_READER = true;

  /* The reader inside the EPUB. The text is already in the page as plain HTML,
     with every word in a <span class="w" data-k="run:sentence:token">; this file
     only adds the cards and the maps on top. Without it the book still reads.

     The card and the map are not position: fixed: a reading app that paginates
     the text treats fixed boxes differently from a browser. Each panel is put
     inside a wrapper around the word (or the button) that opened it and placed
     against it, so the panel is on the same page as the word. */

  var W = 10;                       // integers per token in the chapter data
  var ZOOMS = [1, 2, 3, 4];
  var LONG_PRESS = 500;             // ms; longer than this is the reader's own selection
  var EDGE = { N: "north", S: "south", E: "east", W: "west" };
  // Apple Books turns text white in its dark themes unless the container has this class.
  var KEEP_COLORS = "ibooks-dark-theme-use-custom-text-color";
  var doc = document;

  // The panels are ordinary elements of the page, not modal dialogs. A dialog is painted in the
  // top layer, above everything the page draws — but Apple Books on iOS 18.6 paints no background
  // in that layer at all: a card there has no colour, and a map drawn as a background has no
  // picture. An ordinary element is painted the way the rest of the book is, and the page's text
  // is put out of sight while a panel is open (the data-panel rule in the stylesheet), so
  // nothing can be drawn over the panel.
  var DIALOG = false, ORIGIN = { left: 0, top: 0 };

  var data = window.LOTR_CHDATA || null;
  var D = window.LOTR_DATA || {};
  var T = (data && data.T) || { l: [], d: [], dz: [], n: [], nz: [] };
  var runs = (data && data.r) || [];
  var chapterLore = (data && data.lore) || [];
  var lore = D.lore || [], loreById = {};
  var nuance = D.nuance || { groups: [], index: {} };
  var places = D.places || { maps: [], places: {} };
  var roles = D.roles || [], rolesZh = D.roles_zh || [], posNames = D.pos || [];
  lore.forEach(function (item) { loreById[item[0]] = item; });

  function $(id) { return doc.getElementById(id); }

  function el(tag, cls, text) {
    var node = doc.createElement(tag);
    if (cls) {
      node.className = cls;
      if (cls.split(" ").indexOf("zh") >= 0) node.setAttribute("lang", "zh-Hans");
    }
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  /* ---------- words ---------- */

  function tokenOf(span) {
    var k = span.getAttribute("data-k").split(":");
    var sent = runs[+k[0]] && runs[+k[0]][+k[1]];
    return sent ? sent[2].slice(+k[2] * W, +k[2] * W + W) : null;
  }

  // The text of another token of the same sentence, by its index.
  function wordAt(key, idx) {
    if (idx < 0) return "";
    var nodes = doc.querySelectorAll('[data-k="' + key + ":" + idx + '"]');
    var out = "";
    for (var i = 0; i < nodes.length; i++) out += nodes[i].textContent;
    return out;
  }

  function nuanceFor(lemma, pos) {
    var hits = nuance.index[lemma];
    if (!hits) return null;
    var out = [];
    for (var i = 0; i < hits.length && out.length < 2; i++) {
      var mask = hits[i][1];
      if (!mask || (mask >> pos) & 1) out.push(nuance.groups[hits[i][0]]);
    }
    return out.length ? out : null;
  }

  function roleText(tpl, head, obj, zh) {
    if (zh) {
      var word = function (w) { return w ? "\u201c" + w + "\u201d" : "\u8be5\u8bcd"; };
      return tpl.replace("{h}", word(head)).replace("{H}", word(head))
        .replace("{m}", word(head)).replace("{o}", word(obj));
    }
    return tpl
      .replace("{h}", head ? " of \u201c" + head + "\u201d" : "")
      .replace("{H}", head ? " whose verb is \u201c" + head + "\u201d" : "")
      .replace("{m}", head ? " \u201c" + head + "\u201d" : "")
      .replace("{o}", obj ? " introducing \u201c" + obj + "\u201d" : "");
  }

  /* ---------- places ---------- */

  var mapView = { mapId: null, sel: null, zoom: 1, tx: null, ty: null, fw: 0, fh: 0 };

  function placeOf(id) { return places.places[id] || null; }

  function mapById(id) {
    for (var i = 0; i < places.maps.length; i++) if (places.maps[i].id === id) return places.maps[i];
    return null;
  }

  function pinsOn(mapId) {
    var out = [], p = places.places;
    Object.keys(p).forEach(function (id) {
      p[id].loc.forEach(function (loc, k) {
        if (loc[0] === mapId) out.push({ id: id, x: loc[1], y: loc[2], first: k === 0 });
      });
    });
    return out;
  }

  function titleOf(id) { return (loreById[id] || [id, id])[1]; }

  // The address of a map picture. The data of the book carries it relative to the page, and the
  // picture itself is fetched when a panel asks for it: nothing is loaded with the chapter.
  function mapSrc(id, m) {
    return m.src;
  }

  function chapterPlaces() {
    return chapterLore.filter(function (id) { return !!placeOf(id); });
  }

  function placeNotes(e) {
    var out = [];
    if (e.approx) out.push("Approximate position: the map does not mark the place itself.");
    if (e.edge) out.push("Beyond the " + EDGE[e.edge] + " edge of this map.");
    return out.join(" ");
  }

  function chip(text, pressed, onClick) {
    var b = el("button", "chip", text);
    b.type = "button";
    if (pressed !== null) b.setAttribute("aria-pressed", String(pressed));
    b.addEventListener("click", onClick);
    return b;
  }

  // A small window on the map, centred on the place, for the word card.
  function miniMap(id) {
    var e = placeOf(id);
    if (!e) return null;
    var loc = e.loc[0], m = mapById(loc[0]);
    var k = 3.2, ratio = m.h / m.w, win = 16 / 10;
    var hx = 100 / k / 2, hy = 100 / (2 * k * ratio * win);
    var fx = Math.max(hx, Math.min(100 - hx, loc[1]));
    var fy = Math.max(hy, Math.min(100 - hy, loc[2]));
    var wrap = el("figure", "mini");
    wrap.setAttribute("data-fit", [k, fx, fy, loc[1], loc[2], ratio].join(" "));
    var view = el("div", "mini-view");
    view.style.backgroundImage = "url(\"" + mapSrc(loc[0], m) + "\")";
    view.appendChild(el("i", "mini-pin"));
    wrap.appendChild(view);
    var cap = el("figcaption");
    cap.appendChild(doc.createTextNode("On the map of " + m.title));
    cap.appendChild(el("span", "zh", m.zh));
    var note = placeNotes(e);
    if (note) cap.appendChild(el("span", "approx", note));
    wrap.appendChild(cap);
    var btn = el("button", "btn", "Show on the map");
    btn.type = "button";
    btn.addEventListener("click", function () { openMap(id); });
    wrap.appendChild(btn);
    return wrap;
  }

  // The small map is laid out at the width of its window, whatever size the reading app gives
  // the picture, and is then moved with a transform so that the place is in the middle. A
  // reading app that clamps every picture to its container (Apple Books does) cannot push it
  // out of sight.
  function fitMini() {
    if (!pop) return;
    var figs = pop.querySelectorAll("figure.mini");
    for (var i = 0; i < figs.length; i++) {
      var a = (figs[i].getAttribute("data-fit") || "").split(" ");
      var view = figs[i].querySelector(".mini-view");
      var pin = view ? view.querySelector(".mini-pin") : null;
      if (!view || a.length < 6) continue;
      var cw = view.clientWidth, ch = view.clientHeight;
      if (!cw || !ch) continue;                  // not laid out yet: tried again shortly
      var k = +a[0], fx = +a[1], fy = +a[2], px = +a[3], py = +a[4], ratio = +a[5];
      var iw = cw * k, ih = iw * ratio;          // the whole map at this zoom, in pixels
      view.style.backgroundSize = iw + "px " + ih + "px";
      view.style.backgroundPosition = (cw / 2 - iw * fx / 100) + "px " + (ch / 2 - ih * fy / 100) + "px";
      if (pin) {
        pin.style.left = (cw / 2 + iw * (px - fx) / 100) + "px";
        pin.style.top = (ch / 2 + ih * (py - fy) / 100) + "px";
      }
    }
  }

  /* ---------- the card ---------- */

  var pop, popBody, active = null;

  // A block that has just been opened inside the card is brought into view. It usually lies
  // below the fold of the card, and a block that opens out of sight looks like one that did
  // not open at all. Only the card's own body is scrolled: scrolling the page would close
  // the card.
  function reveal(node) {
    var body = popBody;
    if (!body || !node) return;
    var b = node.getBoundingClientRect(), r = body.getBoundingClientRect();
    if (!b.height || !r.height) return;
    if (b.top >= r.top && b.bottom <= r.bottom) return;
    body.scrollTop += (b.height > r.height || b.top < r.top) ? b.top - r.top - 8 : b.bottom - r.bottom + 8;
  }

  function buildWordCard(box, span, tok) {
    var key = span.getAttribute("data-k"), parts = key.split(":");
    var word = span.textContent;
    if (diagEl) box.appendChild(el("p", "diag diag-here"));
    var lemma = tok[2] >= 0 ? T.l[tok[2]] : "";
    var pos = posNames[tok[3]] || "";
    var def = tok[4] >= 0 ? T.d[tok[4]] : "";
    var defZh = tok[4] >= 0 && T.dz ? T.dz[tok[4]] : "";
    var headWord = wordAt(parts[0] + ":" + parts[1], tok[6]);
    var objWord = wordAt(parts[0] + ":" + parts[1], tok[7]);
    var role = roleText(roles[tok[5]] || "", headWord, objWord, false);
    var roleZh = rolesZh.length ? roleText(rolesZh[tok[5]] || "", headWord, objWord, true) : "";
    var note = tok[9] >= 0 ? T.n[tok[9]] : "";
    var noteZh = tok[9] >= 0 && T.nz ? T.nz[tok[9]] : "";
    var item = tok[8] >= 0 ? lore[tok[8]] : null;

    var head = el("div", "card-head");
    head.appendChild(el("span", "card-word", word));
    if (lemma && lemma !== word.toLowerCase()) head.appendChild(el("span", "card-lemma", lemma));
    head.appendChild(el("span", "card-pos", pos));
    box.appendChild(head);
    if (def) box.appendChild(el("p", "card-def", def));
    if (defZh) box.appendChild(el("p", "card-def zh", defZh));

    var dl = el("dl", "card-rows");
    function row(label, value, valueZh) {
      if (!value && !valueZh) return;
      var r = el("div", "card-row");
      r.appendChild(el("dt", null, label));
      var dd = el("dd", null, value);
      if (valueZh) dd.appendChild(el("span", "zh", valueZh));
      r.appendChild(dd);
      dl.appendChild(r);
    }
    row("In the sentence", role, roleZh);
    row("Note", note, noteZh);
    if (dl.childNodes.length) box.appendChild(dl);

    var groups = nuanceFor(lemma, tok[3]);
    (groups || []).forEach(function (g) {
      var sec = el("section", "card-sec nuance");
      sec.appendChild(el("h3", null, "Nuance"));
      sec.appendChild(el("p", "title", g.title));
      if (g.title_zh) sec.appendChild(el("p", "title zh", g.title_zh));
      if (g.img) {
        var fig = el("figure");
        // not called "box": that is the card's own body, the parameter of this function
        var picBox = el("div", "nuance-pic");
        picBox.style.backgroundImage = "url(\"" + g.img + "\")";
        picBox.style.paddingTop = "62%";
        // The picture is fetched now, when the card asks for it, and its shape is taken from it.
        var probe = new Image();
        probe.onload = function () {
          if (probe.naturalWidth) picBox.style.paddingTop = (probe.naturalHeight / probe.naturalWidth * 100) + "%";
        };
        probe.onerror = function () { if (fig.parentNode) fig.remove(); };
        probe.src = g.img;
        fig.appendChild(picBox);
        if (g.cap) fig.appendChild(el("figcaption", null, g.cap));
        sec.appendChild(fig);
      }
      if (g.note) sec.appendChild(el("p", null, g.note));
      if (g.note_zh) sec.appendChild(el("p", "zh", g.note_zh));
      if (g.w[lemma]) {
        var line = el("p", "nuance-line");
        line.appendChild(el("b", null, lemma));
        line.appendChild(doc.createTextNode(" \u2014 " + g.w[lemma]));
        if (g.wz && g.wz[lemma]) line.appendChild(el("span", "zh", g.wz[lemma]));
        sec.appendChild(line);
      }
      var others = (g.panel || Object.keys(g.w)).concat(Object.keys(g.w))
        .filter(function (w, i, all) { return w !== lemma && all.indexOf(w) === i; });
      if (others.length) {
        var det = el("details", "more");
        det.appendChild(el("summary", null, "Compare " + others.length + " near-synonyms"));
        var ul = el("ul", "compare");
        others.forEach(function (w) {
          var li = el("li");
          li.appendChild(el("b", null, w));
          var body = el("span", null, g.w[w]);
          if (g.wz && g.wz[w]) body.appendChild(el("span", "zh", g.wz[w]));
          li.appendChild(body);
          ul.appendChild(li);
        });
        det.appendChild(ul);
        det.addEventListener("toggle", function () { if (det.open) reveal(det); });
        sec.appendChild(det);
      }
      box.appendChild(sec);
    });

    if (item) {
      var ls = el("section", "card-sec lore");
      ls.appendChild(el("h3", null, "Lore"));
      ls.appendChild(el("p", "title", item[1]));
      if (item[3]) ls.appendChild(el("p", "title zh", item[3]));
      ls.appendChild(el("p", null, item[2]));
      if (item[4]) ls.appendChild(el("p", "zh", item[4]));
      if (placeOf(item[0])) ls.appendChild(miniMap(item[0]));
      box.appendChild(ls);
    }
  }

  // A note on the culture or the humour of a sentence, opened by the small badge after it.
  function buildNoteCard(box, note) {
    box.appendChild(el("p", "note-kind", note[0] === 0 ? "幽默" : "文化"));
    box.appendChild(el("h3", "note-title", note[1]));
    box.appendChild(el("p", "note-text", note[2]));
  }

  function openNote(badge) {
    var list = (data.n || {})[badge.getAttribute("data-s")];
    var note = list && list[+badge.getAttribute("data-ni")];
    if (!note || !pop) return;
    ensureJs();
    theme();
    closeAll();
    if (!DIALOG) anchorOn(badge);
    hitRect = badge.getBoundingClientRect();
    active = badge;
    clear(popBody);
    buildNoteCard(popBody, note);
    if (!DIALOG) anchor.appendChild(pop);
    show(pop);
    openedAt = Date.now();
    openScroll = [window.pageXOffset, window.pageYOffset];
    placePop();
    popBody.scrollTop = 0;
    diagSoon();
  }

  /* ---------- the anchor: the panel sits in a wrapper around what opened it ---------- */

  var anchor = null, wrapped = null, hitRect = null, mapEl = null, tapFromTouch = false;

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
    if (mapEl && mapEl.parentNode === anchor) anchor.removeChild(mapEl);
    if (wrapped && wrapped.parentNode === anchor && anchor.parentNode) anchor.parentNode.insertBefore(wrapped, anchor);
    if (anchor.parentNode) anchor.parentNode.removeChild(anchor);
    anchor = null;
    wrapped = null;
  }

  function show(el) {
    if (!DIALOG) { el.hidden = false; syncPanel(); return; }
    if (!el.parentNode) doc.body.appendChild(el);
    if (!el.open) {
      try { el.showModal(); } catch (e) { el.setAttribute("open", ""); }
    }
    el.style.display = "";
  }

  function hide(el) {
    if (DIALOG) {
      if (el.open) el.close();
      el.style.display = "none";            // hidden outright, whatever the reading app makes of close()
    } else el.hidden = true;
  }

  function shown(el) { return !!el && (DIALOG ? el.open : !el.hidden); }

  // While a panel is open the page's text is put out of sight where the panel covers it, and
  // nowhere else. A reading app may paint the text of the page over anything that is merely
  // positioned above it; with the words under the panel gone, nothing can be drawn over the
  // panel, and the rest of the page is left as it is. Every word of the text is its own element,
  // so this is done word by word.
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
    if (key === coveredFor) return;          // the panel has not moved: the same words are still under it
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
  // that a child of it draws? Only such an element is put out of sight: a paragraph whose words
  // are under the panel is left to its words, so that the words of it which lie outside the
  // panel stay where they are.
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

  // The reading app can close a dialog itself (Escape): the rest follows. A
  // dialog we closed on the way to opening the other one reports later, when
  // that one is already open, and must not touch it.
  function onDialogClose() {
    if (isOpen()) return;
    if (active) { active.classList.remove("on"); active = null; }
    hitRect = null;
    anchorOff();
  }

  function isOpen() { return shown(pop) || shown(mapEl); }

  function closeAll() {
    if (pop) hide(pop);
    if (mapEl) hide(mapEl);
    if (active) { active.classList.remove("on"); active = null; }
    hitRect = null;
    anchorOff();
    syncPanel();
    uncoverText();
  }

  // The mark that says the script runs sits on the element that stays when a
  // reading app rebuilds the page.
  function ensureJs() {
    var root = doc.documentElement;
    if (root && root.getAttribute("data-js") !== "on") root.setAttribute("data-js", "on");
  }

  // The panels follow the reader's theme, which is reported through this query.
  function theme() {
    var dark = !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    if (pop) pop.classList.toggle("dark", dark);
    if (mapEl) mapEl.classList.toggle("dark", dark);
  }

  /* ---------- what the screen says: only the diagnostic build has a line to write it on ---------- */

  var diagEl = null, lastEvent = "", panNote = "";

  function diag() {
    if (!diagEl) return;
    try {
      var out = ["脚本第 " + window.LOTR_RUNS + " 次运行", "视口 " + window.innerWidth + "×" + window.innerHeight,
        "主题 " + (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "深" : "浅"),
        "正文色 " + (doc.body ? getComputedStyle(doc.body).color : "?")];
      var open = shown(pop) ? pop : shown(mapEl) ? mapEl : null;
      out.push(!DIALOG ? "面板贴在词旁" : !open ? "面板将进入顶层" : open.matches(":modal") ? "面板在顶层" : "面板未进入顶层");
      if (open) {
        var xb = open.querySelector(".x-close");
        if (xb) {
          var xr = xb.getBoundingClientRect(), xh = doc.elementFromPoint(xr.left + xr.width / 2, xr.top + xr.height / 2);
          out.push("✕ " + (xh === xb ? "可点" : "被 " + (xh ? describe(xh) : "无") + " 盖住"));
        }
      }
      if (lastEvent) out.push(lastEvent);
      if (shown(pop)) {
        var r = pop.getBoundingClientRect(), pc = getComputedStyle(pop);
        var hit = doc.elementFromPoint(r.left + r.width / 2, r.top + Math.min(24, r.height / 2));
        out.push("卡片 底色 " + pc.backgroundColor + " 字色 " + pc.color + " " + Math.round(r.width) + "×" + Math.round(r.height) +
          " 位于 " + Math.round(r.left) + "," + Math.round(r.top) + (hit && pop.contains(hit) ? " 在最上层" : " 被盖住"));
        var boxes = pop.querySelectorAll(".mini-view, .nuance-pic");
        for (var i = 0; i < boxes.length; i++) {
          var bx = boxes[i], br = bx.getBoundingClientRect();
          out.push("底图 " + (bx.style.backgroundImage || "无").slice(-30) + " 画 " + Math.round(br.width) + "×" + Math.round(br.height) +
            " 尺寸 " + (bx.style.backgroundSize || "自动") + " 位置 " + (bx.style.backgroundPosition || "自动"));
        }
      }
      if (shown(mapEl)) {
        var mr = mapEl.getBoundingClientRect(), stage = $("mapStage"), fig = stage && stage.querySelector(".map-fig");
        var mhit = doc.elementFromPoint(mr.left + mr.width / 2, mr.top + mr.height / 2);
        var innerEl = mapEl.querySelector(".map-inner"), inr = innerEl && innerEl.getBoundingClientRect();
        out.push("地图 面板 " + Math.round(mr.width) + "×" + Math.round(mr.height) + " @" + Math.round(mr.left) + "," + Math.round(mr.top) +
          " 内框 " + (inr ? Math.round(inr.width) + "×" + Math.round(inr.height) + " @" + Math.round(inr.left) + "," + Math.round(inr.top) : "无") +
          " " + getComputedStyle(mapEl).display + " 图钉 " + mapEl.querySelectorAll(".pin").length +
          " 底图 " + (fig ? (fig.style.backgroundImage || "无").slice(-40) : "无")          (fig ? " 框 " + fig.offsetWidth + "×" + fig.offsetHeight : "") + (stage ? " 位移 " + (stage.firstElementChild.style.transform || "无") : "") +
          " 拖动 " + (panNote || "未试") +
          (mhit && mapEl.contains(mhit) ? " 在最上层" : " 被盖住"));
      }
      diagEl.textContent = out.join(" · ");
      diagPics(pop);
      diagPics(mapEl);
    } catch (e) {
      diagEl.textContent = "diag: " + e.message;
    }
  }

  // The diagnostic build also writes a line into the card and the map, where the reader is looking.
  function diagPics(scope) {
    if (!scope) return;               // a panel that was never built has nothing to report
    var line = scope.querySelector(".diag-here");
    if (!line) return;
    try {
      var out = [], boxes = scope.querySelectorAll(".mini-view, .nuance-pic, .map-fig");
      for (var i = 0; i < boxes.length; i++) {
        var b = boxes[i], r = b.getBoundingClientRect(), cs = getComputedStyle(b);
        var pr = b.parentNode ? b.parentNode.getBoundingClientRect() : r;
        var x0 = Math.max(r.left, pr.left), x1 = Math.min(r.right, pr.right);
        var y0 = Math.max(r.top, pr.top), y1 = Math.min(r.bottom, pr.bottom);
        var mid = (x1 > x0 && y1 > y0) ? doc.elementFromPoint((x0 + x1) / 2, (y0 + y1) / 2) : null;
        out.push(String(b.className).split(" ")[0] + " 底图 " + (cs.backgroundImage === "none" ? "无" : cs.backgroundImage.slice(-34)) +
          " 画 " + Math.round(r.width) + "×" + Math.round(r.height) + " @" + Math.round(r.left) + "," + Math.round(r.top) +
          " 尺寸 " + cs.backgroundSize + " 位置 " + cs.backgroundPosition + " 重复 " + cs.backgroundRepeat +
          " " + cs.display + "/" + cs.visibility + " 透 " + cs.opacity +
          " 命中 " + (mid ? (mid === b ? "自己" : describe(mid)) : "无"));
      }
      line.textContent = "诊断：" + (!DIALOG ? "贴词" : scope.matches(":modal") ? "顶层" : "未进入顶层") + " · " + (lastEvent || "尚无点击") +
        (out.length ? " · " + out.join("；") : " · 这里没有底图");
    } catch (e) {
      line.textContent = "诊断：" + e.message;
    }
  }

  function diagSoon() {
    window.setTimeout(diag, 60);
    window.setTimeout(diag, 600);
    window.setTimeout(diag, 1600);
  }

  function viewport() {
    var de = doc.documentElement;
    return { w: window.innerWidth || de.clientWidth, h: window.innerHeight || de.clientHeight };
  }

  // A panel is placed against the wrapper, but what matters is where it ends
  // up on the page: measure it once and correct for whatever the reading app's
  // layout makes of the offsets.
  function settle(el, left, top) {
    var r = el.getBoundingClientRect();
    var dx = left - r.left, dy = top - r.top;
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
      el.style.left = (parseFloat(el.style.left) + dx) + "px";
      el.style.top = (parseFloat(el.style.top) + dy) + "px";
    }
  }

  // A name of several words can be broken over two lines, even over two pages:
  // the panel follows the piece that was tapped, not the box around all of it.
  function rectAt(node, x, y) {
    if (x === undefined || y === undefined) return null;
    var rects = node.getClientRects();
    for (var i = 0; i < rects.length; i++) {
      var r = rects[i];
      if (x >= r.left - 2 && x <= r.right + 2 && y >= r.top - 2 && y <= r.bottom + 2) return r;
    }
    return null;
  }

  // The panel is a child of the wrapper. A wrapper that breaks over two lines
  // has its box from the first piece to the last, so offsets start there and
  // not at the corner of the rectangle around all the pieces.
  function anchorBox() {
    var rects = anchor.getClientRects();
    if (!rects.length) {
      var b = anchor.getBoundingClientRect();
      return { left: b.left, top: b.top, bottom: b.bottom };
    }
    return { left: rects[0].left, top: rects[0].top, bottom: rects[rects.length - 1].bottom };
  }

  // Is the word broken over two columns of a paginated page? Inside a column
  // the lines only go down, so a piece that starts higher is in the next one.
  function runsOverColumns(node) {
    var rects = node.getClientRects();
    for (var i = 1; i < rects.length; i++) if (rects[i].top < rects[i - 1].top) return true;
    return false;
  }

  // A word broken over two columns cannot hold the panel on the page it was
  // tapped on, so the panel goes beside a word that lies whole on that page.
  function neighbour(span, hit) {
    var node = span, pass, rects;
    for (pass = 0; pass < 2; pass++) {
      while ((node = pass ? node.nextElementSibling : node.previousElementSibling)) {
        rects = node.getClientRects();
        if (node.classList.contains("w") && rects.length === 1 &&
            rects[0].top >= hit.top - 1 && rects[0].bottom <= hit.bottom + 1) return node;
      }
      node = span;
    }
    return null;
  }

  // The card goes under the word, or over it when there is little room below.
  function placePop() {
    if (!pop || !shown(pop)) return;
    var a = hitRect || (anchor ? anchor.getBoundingClientRect() : null);
    if (!a) return;
    var box = DIALOG ? ORIGIN : anchorBox(), v = viewport();
    var gap = 8, w = Math.max(200, Math.min(360, v.w - 24));
    var below = v.h - a.bottom - gap - 4, above = a.top - gap - 4;
    var limit = Math.round(v.h * 0.86);
    var up = below < Math.min(limit, 220) && above > below;
    var room = up ? above : below;
    // A card with a map in it is taller than the room under the word. It is given the height it
    // needs and kept on the screen, over the word if there is no other way: a map that is cut off
    // by the card's edge reads as a map that is not there.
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

  function openWord(span, x, y) {
    var tok = tokenOf(span);
    if (!tok || !pop) return;
    ensureJs();
    theme();
    var hit = rectAt(span, x, y);
    var host = hit && runsOverColumns(span) ? neighbour(span, hit) || span : span;
    closeAll();
    if (!DIALOG) anchorOn(host);
    hitRect = hit || (DIALOG ? span.getBoundingClientRect() : null);
    active = span;
    span.classList.add("on");
    clear(popBody);
    buildWordCard(popBody, span, tok);
    if (!DIALOG) anchor.appendChild(pop);
    show(pop);
    openedAt = Date.now();
    openScroll = [window.pageXOffset, window.pageYOffset];
    placePop();
    fitMini();
    popBody.scrollTop = 0;
    diagSoon();
    // The card is measured and placed again shortly after it opens: a picture that has not
    // loaded yet, or the diagnostic line that is written a moment later, can make the card
    // taller than the room it was first placed in, and a card that grows past the bottom of the
    // screen is a card whose map cannot be seen.
    [80, 700, 1700].forEach(function (ms) {
      window.setTimeout(function () { placePop(); fitMini(); }, ms);
    });
  }

  /* ---------- the map ---------- */

  function openMap(id) {
    if (!places.maps.length) return;
    var trigger = wrapped || $("mapsBtn");      // the word whose card asked, or the chapter's button
    if (!trigger) return;
    ensureJs();
    theme();
    closeAll();
    if (!DIALOG) anchorOn(trigger);
    var e = id ? placeOf(id) : null;
    if (e) {
      mapView.mapId = e.loc[0][0];
      mapView.sel = id;
      mapView.zoom = 3;
    } else {
      var counts = {};
      chapterPlaces().forEach(function (pid) {
        placeOf(pid).loc.forEach(function (l) { counts[l[0]] = (counts[l[0]] || 0) + 1; });
      });
      places.maps.forEach(function (m) {
        if ((counts[m.id] || 0) > (counts[mapView.mapId] || 0)) mapView.mapId = m.id;
      });
      if (!mapView.mapId) mapView.mapId = places.maps[0].id;
      mapView.sel = null;
      mapView.zoom = 1;
    }
    mapView.tx = mapView.ty = null;
    if (!mapEl) buildMapEl();
    if (!DIALOG) anchor.appendChild(mapEl);
    show(mapEl);
    openedAt = Date.now();
    openScroll = [window.pageXOffset, window.pageYOffset];
    placeMap();                          // the panel has its size before the map is laid out in it
    renderMap();
    diagSoon();
  }

  function showOn(mapId, id) {
    mapView.mapId = mapId;
    mapView.sel = id;
    mapView.zoom = id ? Math.max(mapView.zoom, 3) : 1;
    mapView.tx = mapView.ty = null;
    renderMap();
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
    if (!keep) return;                    // the first placement puts it in the middle
    mapView.tx = c.w / 2 - c.pad - u * c.fw;
    mapView.ty = c.h / 2 - c.pad - v * c.fh;
    applyPan();
  }

  // The map panel covers the page the anchor is on, and leaves the page edges free.
  function placeMap() {
    if (!mapEl || !shown(mapEl)) return;
    var box = DIALOG ? ORIGIN : anchorBox(), v = viewport(), m = 16;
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

  function buildMapEl() {
    mapEl = el(DIALOG ? "dialog" : "div", "map-overlay hold " + KEEP_COLORS + (DIALOG ? "" : " layered"));
    if (!DIALOG) mapEl.hidden = true;
    mapEl.appendChild(el("div", "map-inner"));
    theme();
    mapEl.addEventListener("click", function (ev) {
      // nothing is prevented here: a click inside the panel keeps its own effect
      if (!tapFromTouch && ev.target === mapEl && !justOpened()) closeAll();
    });
    if (DIALOG) {
      mapEl.addEventListener("close", onDialogClose);
      doc.body.appendChild(mapEl);
    }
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
    if (!b.fw || !b.fh) {                 // the picture has no size yet: it is placed when it has one
      mapView.tx = mapView.ty = null;
      b.canvas.style.transform = "";
      return;
    }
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
      if (mapView.tx === null) return;      // no picture to move yet
      drag = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, tx: mapView.tx, ty: mapView.ty, moved: false, box: b };
      panNote = "已按下 " + ev.pointerType;
      function move(e) {
        if (e.pointerId !== drag.id) return;
        var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 6) return;
        drag.moved = true;
        panNote = "已拖动 " + Math.round(Math.abs(dx) + Math.abs(dy)) + "px " + e.pointerType;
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
        if (e.type === "pointercancel") panNote += " 被取消";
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

  function placeCard(id) {
    var item = loreById[id], e = placeOf(id), mine = e.loc[0];
    var card = el("div", "place-card");
    card.appendChild(el("h3", null, item[1]));
    if (item[3]) card.appendChild(el("p", "title zh", item[3]));
    card.appendChild(el("p", null, item[2]));
    if (item[4]) card.appendChild(el("p", "zh", item[4]));
    var note = placeNotes(e);
    if (note) card.appendChild(el("p", "place-note", note));
    var row = el("div", "place-links");
    Object.keys(places.places).forEach(function (other) {
      if (other === id) return;
      var o = placeOf(other).loc[0];
      if (o[0] !== mine[0] || Math.abs(o[1] - mine[1]) > 0.05 || Math.abs(o[2] - mine[2]) > 0.05) return;
      row.appendChild(chip(titleOf(other), null, function () { showOn(mine[0], other); }));
    });
    if (e.loc.length > 1) {
      var other = mapById(e.loc[1][0]);
      row.appendChild(chip("On the map of " + other.title, null, function () { showOn(other.id, id); }));
    }
    if (row.childNodes.length) card.appendChild(row);
    return card;
  }

  function renderMap() {
    var inner = mapEl.firstElementChild;
    clear(inner);
    if (diagEl) inner.appendChild(el("p", "diag diag-here"));
    var m = mapById(mapView.mapId);
    var head = el("div", "map-head");
    head.appendChild(el("p", "sheet-title", "Maps"));
    var tabs = el("div", "seg map-tabs");
    places.maps.forEach(function (mm) {
      var b = el("button", null, mm.title);
      b.type = "button";
      b.setAttribute("aria-pressed", String(mm.id === m.id));
      b.addEventListener("click", function () { showOn(mm.id, null); });
      tabs.appendChild(b);
    });
    head.appendChild(tabs);
    var close = el("button", "x-close", "\u2715");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.addEventListener("click", closeAll);
    head.appendChild(close);
    inner.appendChild(head);

    var pins = pinsOn(m.id), here = chapterPlaces();
    var stage = el("div", "map-stage");
    stage.id = "mapStage";
    var canvas = el("div", "map-canvas");
    canvas.style.width = (mapView.zoom * 100) + "%";
    var fig = el("div", "map-fig");
    fig.style.paddingTop = (m.h / m.w * 100) + "%";
    // The map is drawn as the frame's own background. A picture element that the script moves
    // into a panel is not drawn by every reading app; the background of a box always is.
    fig.style.backgroundImage = "url(\"" + mapSrc(m.id, m) + "\")";
    pins.forEach(function (p) {
      var e = placeOf(p.id), b = el("button", "pin");
      b.type = "button";
      b.style.left = p.x + "%";
      b.style.top = p.y + "%";
      b.setAttribute("aria-label", titleOf(p.id));
      b.setAttribute("data-label", titleOf(p.id));
      b.setAttribute("data-id", p.id);
      if (here.indexOf(p.id) >= 0) b.classList.add("here");
      if (!p.first) b.classList.add("alt");
      if (e.approx) b.classList.add("approx");
      if (e.edge) b.classList.add("edge");
      if (p.id === mapView.sel) {
        b.classList.add("on");
        if (p.x > 72) b.classList.add("left");
      }
      b.addEventListener("click", function () { showOn(m.id, p.id); });
      fig.appendChild(b);
    });
    // In a crowd of pins the nearest one wins, not the one drawn on top.
    fig.addEventListener("click", function (ev) {
      if (!ev.detail && !tapFromTouch) return;
      var r = fig.getBoundingClientRect(), px = ev.clientX - r.left, py = ev.clientY - r.top;
      var best = null, bestD = Infinity;
      pins.forEach(function (p) {
        var dx = p.x / 100 * r.width - px, dy = p.y / 100 * r.height - py, d = dx * dx + dy * dy;
        if (d < bestD) { bestD = d; best = p; }
      });
      var hit = ev.target.closest ? ev.target.closest(".pin") : null;
      if (best && (!hit || hit.getAttribute("data-id") !== best.id)) {
        ev.stopPropagation();
        showOn(m.id, best.id);
      }
    }, true);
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
    tools.appendChild(el("span", "map-count", pins.length + " places on this map"));
    inner.appendChild(tools);

    var below = el("div", "map-below");
    if (mapView.sel) below.appendChild(placeCard(mapView.sel));
    var onThis = here.filter(function (id) {
      return placeOf(id).loc.some(function (l) { return l[0] === m.id; });
    });
    below.appendChild(el("p", "map-label", "In this chapter"));
    if (onThis.length) {
      var chips = el("div", "chips");
      onThis.forEach(function (id) {
        chips.appendChild(chip(titleOf(id), id === mapView.sel, function () { showOn(m.id, id); }));
      });
      below.appendChild(chips);
    } else {
      below.appendChild(el("p", "map-none", "No place of this chapter is on this map."));
    }
    var credit = el("p", "map-credit");
    credit.appendChild(doc.createTextNode("\u201c" + m.work + "\u201d by " + m.by + ", " + m.licence + ", via Wikimedia Commons. The picture is rendered from the SVG."));
    below.appendChild(credit);
    inner.appendChild(below);
    applyPan();
    dragScroll(below);
  }

  /* ---------- touch ---------- */

  // The card and the map scroll with the finger themselves: the reading app
  // must not page or zoom the book underneath them.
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

  var touch = null, lastTap = 0, openedAt = 0, openScroll = [0, 0], heldNow = false;

  // A panel is not closed by whatever arrives right after it opened.
  function justOpened() { return Date.now() - openedAt < 400; }

  // Turning the page moves the text, and with it the panel that is anchored to a word of it:
  // close the panel rather than let it drift off the screen.
  function onScroll() {
    if (!isOpen()) return;
    var x = window.pageXOffset, y = window.pageYOffset;
    if (Date.now() - openedAt < 600) { openScroll = [x, y]; return; }
    if (Math.abs(x - openScroll[0]) + Math.abs(y - openScroll[1]) > 4) closeAll();
  }

  function onTouchStart(ev) {
    var t = ev.touches[0];
    var held = ev.target.closest ? ev.target.closest(".hold") : null;
    // The page around a card is not held: the reader can still turn the page there.
    if (DIALOG && held === pop && ev.target === pop) held = null;
    heldNow = !!held;
    if (ev.touches.length > 1) { touch = null; return; }
    touch = { x: t.clientX, y: t.clientY, moved: false, held: !!held, t0: Date.now(), target: ev.target };
    // Nothing is prevented here: the reading app would not deliver the click that a tap
    // makes, and the buttons of a panel live on that click.
  }

  function onTouchMove(ev) {
    // A drag inside a panel moves the panel, not the book.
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
      // Inside a panel a tap never reaches the reading app: buttons are pressed here.
      ev.preventDefault();
      var b = target.closest ? target.closest("button, summary") : null;
      if (b) {
        tapFromTouch = true;
        try { b.click(); } finally { tapFromTouch = false; }
      } else if (target === mapEl || (DIALOG && target === pop)) {
        if (!justOpened()) closeAll();
      }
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
    var nb = target.closest ? target.closest(".note-badge") : null;
    if (nb) {
      ev.preventDefault();
      lastTap = Date.now();
      openNote(nb);
      lastEvent = "点了注解";
      diagSoon();
      return;
    }
    var w = target.closest ? target.closest(".w") : null;
    var where = w ? "word" : (target.closest && target.closest("#mapsBtn")) ? "maps button" : "page";
    if (w) {
      ev.preventDefault();           // the tap belongs to the book, not to the reader's menu
      lastTap = Date.now();
      openWord(w, t.x, t.y);
    } else if (target.closest && target.closest("#mapsBtn")) {
      ev.preventDefault();
      lastTap = Date.now();
      openMap(null);
    } else if (isOpen()) {
      ev.preventDefault();
      lastTap = Date.now();
      closeAll();
    }
    lastEvent = "点了" + (where === "word" ? "词" : where === "maps button" ? "Maps 按钮" : "页面") + (ev.defaultPrevented ? "，已拦截" : "");
    diagSoon();
  }

  function describe(node) {
    return node.nodeName.toLowerCase() + (node.id ? "#" + node.id : node.className ? "." + String(node.className).split(" ")[0] : "");
  }

  // Which part of an open panel lies under a point of the screen? This is worked out from the
  // boxes of the panel's own elements, not from the reading app's hit test: a reading app may
  // report the page behind a panel, or a box of the panel that covers its buttons.
  function panelAt(x, y) {
    var scope = shown(pop) ? pop : shown(mapEl) ? mapEl : null;
    if (!scope || typeof x !== "number" || typeof y !== "number" || !isFinite(x) || !isFinite(y)) return null;
    var list = scope.querySelectorAll("button, summary");
    for (var i = 0; i < list.length; i++) {
      var r = list[i].getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return { panel: scope, button: list[i] };
    }
    var b = scope.getBoundingClientRect();
    if (b.width > 0 && b.height > 0 && x >= b.left && x <= b.right && y >= b.top && y <= b.bottom) return { panel: scope, button: null };
    return null;
  }

  // Where a click began. A panel's own buttons rebuild the panel when they are pressed, so by the
  // time the click reaches the handler below the element it started on can be gone from the page.
  // What it was is remembered here, in the capture phase, before any of them runs.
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
      // The click began inside a panel: it belongs to the panel, whatever the panel's own buttons
      // did to the page behind it. Nothing here closes the panel or opens another, and nothing
      // is prevented: a summary inside the panel opens its details by the click's own effect.
      diagSoon();
      return;
    }
    if (under) {
      // A click the reading app sent to the page behind the panel, or to a box that covers its
      // buttons, still belongs to whatever of the panel is under the tap.
      ev.preventDefault();
      if (under.button && under.button !== t) under.button.click();
      diagSoon();
      return;
    }
    if (Date.now() - lastTap < 700) { diagSoon(); return; }
    var nb = t.closest(".note-badge");
    if (nb) { ev.preventDefault(); openNote(nb); diagSoon(); return; }
    var w = t.closest(".w");
    if (w) { ev.preventDefault(); openWord(w, ev.clientX, ev.clientY); }
    else if (t.closest("#mapsBtn")) { ev.preventDefault(); openMap(null); }
    else if (isOpen() && !justOpened()) { ev.preventDefault(); closeAll(); }
    diagSoon();
  }

  function onResize() {
    hitRect = null;
    if (shown(mapEl)) { placeMap(); applyPan(); }
    else if (shown(pop)) { placePop(); fitMini(); }
    theme();
    diagSoon();
  }

  function init() {
    if (!data) return;               // the chapter data did not load: the book stays plain
    ensureJs();

    pop = el(DIALOG ? "dialog" : "div", "pop hold " + KEEP_COLORS + (DIALOG ? "" : " layered"));
    if (!DIALOG) pop.hidden = true;
    var close = el("button", "x-close", "\u2715");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    popBody = el("div", "pop-body");
    pop.appendChild(close);
    pop.appendChild(popBody);
    pop.addEventListener("click", function (ev) {
      // nothing is prevented here: a click inside the panel keeps its own effect — a summary
      // opens the details it belongs to
      if (DIALOG && !tapFromTouch && ev.target === pop && !justOpened()) closeAll();      // a click on the dimmed page around the card
    });
    close.addEventListener("click", closeAll);
    dragScroll(popBody);
    if (DIALOG) {
      pop.addEventListener("close", onDialogClose);
      doc.body.appendChild(pop);
    }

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
