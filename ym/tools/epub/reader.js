(function () {
  "use strict";

  window.YM_RUNS = (window.YM_RUNS || 0) + 1;      // how often the script was started in this window
  if (window.YM_READER) return;        // one reader for each document, however often the script is run
  window.YM_READER = true;

  /* The reader inside the EPUB. The text is already in the page as plain HTML, with every
     word in a <span class="w" data-k="run:sentence:token">; this file only adds the word cards
     and the sentence notes on top. Without it the book still reads. */

  var W = 10;                       // integers per token in the chapter data
  var LONG_PRESS = 500;             // ms; longer than this is the reader's own selection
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

  var data = window.YM_CHDATA || null;
  var D = window.YM_DATA || {};
  var T = (data && data.T) || { l: [], d: [], dz: [], n: [], nz: [] };
  var runs = (data && data.r) || [];
  var chapterGlossary = (data && data.g) || [];
  var glossary = D.glossary || [];
  var roles = D.roles || [], rolesZh = D.roles_zh || [], posNames = D.pos || [];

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
    var item = tok[8] >= 0 ? glossary[tok[8]] : null;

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

    if (item) {
      var ls = el("section", "card-sec lore");
      ls.appendChild(el("h3", null, "Background"));
      ls.appendChild(el("p", "title", item[1]));
      if (item[3]) ls.appendChild(el("p", "title zh", item[3]));
      if (item[2]) ls.appendChild(el("p", null, item[2]));
      if (item[4]) ls.appendChild(el("p", "zh", item[4]));
      box.appendChild(ls);
    }
  }

  // A note on the culture or the humour of a sentence, opened by the small badge after it.
  var NOTE_KINDS = ["幽默", "文化", "双关"];

  function buildNoteCard(box, note) {
    box.appendChild(el("p", "note-kind k" + note[0], NOTE_KINDS[note[0]] || "注解"));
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

  var anchor = null, wrapped = null, hitRect = null, tapFromTouch = false;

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
    var panel = shown(pop) ? pop : null;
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

  function isOpen() { return shown(pop); }

  function closeAll() {
    if (pop) hide(pop);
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
  }

  /* ---------- what the screen says: only the diagnostic build has a line to write it on ---------- */

  var diagEl = null, lastEvent = "";

  function diag() {
    if (!diagEl) return;
    try {
      var out = ["脚本第 " + window.YM_RUNS + " 次运行", "视口 " + window.innerWidth + "×" + window.innerHeight,
        "主题 " + (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "深" : "浅"),
        "正文色 " + (doc.body ? getComputedStyle(doc.body).color : "?")];
      if (shown(pop)) {
        var xb = pop.querySelector(".x-close"), xr = xb.getBoundingClientRect();
        var xh = doc.elementFromPoint(xr.left + xr.width / 2, xr.top + xr.height / 2);
        out.push("✕ " + (xh === xb ? "可点" : "被 " + (xh ? describe(xh) : "无") + " 盖住"));
        var r = pop.getBoundingClientRect(), pc = getComputedStyle(pop);
        var hit = doc.elementFromPoint(r.left + r.width / 2, r.top + Math.min(24, r.height / 2));
        out.push("卡片 底色 " + pc.backgroundColor + " 字色 " + pc.color + " " + Math.round(r.width) + "×" + Math.round(r.height) +
          " 位于 " + Math.round(r.left) + "," + Math.round(r.top) + (hit && pop.contains(hit) ? " 在最上层" : " 被盖住"));
      }
      if (lastEvent) out.push(lastEvent);
      diagEl.textContent = out.join(" · ");
      var line = pop && shown(pop) ? pop.querySelector(".diag-here") : null;
      if (line) line.textContent = "诊断：" + (lastEvent || "尚无点击");
    } catch (e) {
      diagEl.textContent = "diag: " + e.message;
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
    // A card taller than the room under the word is given the height it needs and kept on the
    // screen, over the word if there is no other way.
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
    popBody.scrollTop = 0;
    diagSoon();
    // The card is measured and placed again shortly after it opens: the diagnostic line that
    // is written a moment later can make the card taller than the room it was first placed in.
    [80, 700, 1700].forEach(function (ms) {
      window.setTimeout(placePop, ms);
    });
  }

  /* ---------- touch ---------- */

  // The card scrolls with the finger itself: the reading app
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
      } else if (DIALOG && target === pop) {
        if (!justOpened()) closeAll();
      }
      // Remember the touch: the reading app still sends the click a tap makes, and if the
      // button has just closed the card that click lands on the word underneath it.
      lastTap = Date.now();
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
    var where = w ? "word" : "page";
    if (w) {
      ev.preventDefault();           // the tap belongs to the book, not to the reader's menu
      lastTap = Date.now();
      openWord(w, t.x, t.y);
    } else if (isOpen()) {
      ev.preventDefault();
      lastTap = Date.now();
      closeAll();
    }
    lastEvent = "点了" + (where === "word" ? "词" : "页面") + (ev.defaultPrevented ? "，已拦截" : "");
    diagSoon();
  }

  function describe(node) {
    return node.nodeName.toLowerCase() + (node.id ? "#" + node.id : node.className ? "." + String(node.className).split(" ")[0] : "");
  }

  // Which part of an open panel lies under a point of the screen? This is worked out from the
  // boxes of the panel's own elements, not from the reading app's hit test: a reading app may
  // report the page behind a panel, or a box of the panel that covers its buttons.
  function panelAt(x, y) {
    var scope = shown(pop) ? pop : null;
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
    else if (isOpen() && !justOpened()) { ev.preventDefault(); closeAll(); }
    diagSoon();
  }

  function onResize() {
    hitRect = null;
    if (shown(pop)) placePop();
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
