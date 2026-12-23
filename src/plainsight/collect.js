// Lists every word in the page with its position. Runs from outside the page; the page's own scripts are off.
nonce => {
  /*NUMBER*/
  const numbers = nonce ? null : numberAll(document.body);
  // In a rewritten page the number is in a comment just before the text.
  const numberOf = n => {
    if (!nonce) return numbers.get(n) ?? null;
    const c = n.previousSibling;
    return c && c.nodeType === 8 && c.data.startsWith(nonce + ':') ? +c.data.slice(nonce.length + 1) : null;
  };
  const SKIP = new Set(['SCRIPT', 'STYLE', 'TITLE', 'HEAD', 'META', 'LINK', 'IFRAME', 'OBJECT', 'EMBED', 'NOEMBED', 'NOFRAMES', 'CANVAS', 'VIDEO', 'AUDIO']);
  const NOSPACE = /[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]/;
  const NONE = 0, SPACE = 1, TAB = 2, LINE = 3;
  const seg = new Intl.Segmenter(undefined, {granularity: 'word'});
  const letters = new Intl.Segmenter(undefined, {granularity: 'grapheme'});
  const pen = new OffscreenCanvas(1, 1).getContext('2d');
  const remote = v => /url\(\s*(?!["']?(?:data:|#))/i.test(v);
  // Scrolling text can't be frozen at a chosen moment, so nothing in it or under it can be judged.
  const strips = [...document.querySelectorAll('marquee')].map(m => {
    const s = getComputedStyle(m), b = m.getBoundingClientRect();
    return /hidden|clip/.test(s.overflowX) && /hidden|clip/.test(s.overflowY) ? b : {left: -1e6, right: 1e6, top: -1e6, bottom: 1e6};
  });
  const words = [], nodes = [], els = [], elIndex = new Map(), styles = new Map(), behind = new Map(), backed = new Set();
  const styleOf = el => { let s = styles.get(el); if (!s) styles.set(el, s = getComputedStyle(el)); return s; };

  // Is the nearest thing painted behind this element a picture we didn't fetch?
  const overRemote = el => {
    if (!el) return false;
    if (behind.has(el)) return behind.get(el);
    const s = styleOf(el), solid = /^rgb\(/.test(s.backgroundColor) || /url\(\s*["']?data:/i.test(s.backgroundImage);
    const v = remote(s.backgroundImage) ? true : solid ? false : overRemote(el.parentElement);
    if (remote(s.backgroundImage)) backed.add(el);
    behind.set(el, v);
    return v;
  };
  const pictures = [...document.images].filter(i => !/^data:/i.test(i.currentSrc || i.src)).map(i => i.getBoundingClientRect())
    .filter(r => r.width > 20 && r.height > 10);
  const elementId = el => {
    if (elIndex.has(el)) return elIndex.get(el);
    const s = styleOf(el);
    let clip = null;
    for (let e = el; e && !clip; e = e.parentElement) {
      if (styleOf(e).backgroundClip.split(',').every(v => v.trim() === 'text')) clip = e;
    }
    const id = els.push({el, clip, svg: el.namespaceURI === 'http://www.w3.org/2000/svg', strip: !!el.closest('marquee')}) - 1;
    elIndex.set(el, id);
    pen.font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
    const m = pen.measureText('Hg');
    Object.assign(els[id], {
      font: pen.font, size: parseFloat(s.fontSize), line: m.fontBoundingBoxAscent + m.fontBoundingBoxDescent,
      masked: (s.webkitTextSecurity || 'none') !== 'none', special: s.textShadow !== 'none' || !!clip,
      upper: s.textTransform, unverified: overRemote(el), pre: /^(pre|break)/.test(s.whiteSpace),
    });
    return id;
  };

  let pending = NONE;
  const sep = v => { pending = Math.max(pending, v); };
  const range = document.createRange();
  const box = r => [r.left + scrollX, r.top + scrollY, r.right + scrollX, r.bottom + scrollY];

  const addWord = (node, id, start, text, off) => {
    const info = els[id], end = start + text.length, number = numberOf(node);
    const w = {key: number === null ? null : `${number}:${start}`, node: nodes.length - 1, start, end, text, sep: pending, el: id, rects: []};
    pending = NONE;
    words.push(w);
    if (off) return;
    range.setStart(node, start); range.setEnd(node, end);
    w.rects = [...range.getClientRects()].map(box);
    if (info.strip) w.strip = 'scrolling text';
    if (!w.rects.length) return;
    pen.font = info.font;
    w.natural = pen.measureText(text).width;
    const chars = Array.from(letters.segment(text), s => s.segment);
    range.setStart(node, start); range.setEnd(node, start + chars[0].length);
    const a = range.getBoundingClientRect();
    range.setStart(node, end - chars[chars.length - 1].length); range.setEnd(node, end);
    const b = range.getBoundingClientRect();
    // How far apart the letters are and how tall they are, compared with this font's normal.
    const grown = Math.max(a.width, a.height) / (info.line || 1);
    w.px = grown * info.size;
    if (chars.length > 1 && w.rects.length === 1) {
      const gap = Math.hypot(a.left + a.width / 2 - b.left - b.width / 2, a.top + a.height / 2 - b.top - b.height / 2);
      w.spread = gap / (chars.length - 1) / ((w.natural / chars.length) * grown || 1);
    }
    w.strip = info.strip ? 'scrolling text' : w.rects.some(([x0, y0, x1, y1]) => strips.some(p =>
      x0 - scrollX < p.right && x1 - scrollX > p.left && y0 - scrollY < p.bottom && y1 - scrollY > p.top)) ? 'under scrolling text' : null;
    w.sideways = Math.abs(a.top + a.bottom - b.top - b.bottom) > Math.abs(a.left + a.right - b.left - b.right);
    const cx = (a.left + a.right) / 2, cy = (a.top + a.bottom) / 2;
    w.unverified = info.unverified || pictures.some(p => cx > p.left && cx < p.right && cy > p.top && cy < p.bottom);
  };

  const addText = (node, off) => {
    const id = elementId(node.parentElement), info = els[id];
    nodes.push(node);
    let last = 0;
    for (const m of node.data.matchAll(/\S+/g)) {
      const gap = node.data.slice(last, m.index);
      if (gap) sep(info.pre && gap.includes('\n') ? LINE : SPACE);
      let at = m.index;
      const pieces = NOSPACE.test(m[0]) ? [...seg.segment(m[0])].map(s => s.segment) : [m[0]];
      for (const piece of pieces) {
        const chars = Array.from(letters.segment(piece), s => s.segment);
        // Long unbroken strings are judged in short pieces, so a visible start can't carry a hidden end.
        for (let i = 0; i < chars.length; i += 16) {
          const t = chars.slice(i, i + 16).join('');
          addWord(node, id, at, t, off);
          at += t.length;
        }
      }
      last = m.index + m[0].length;
    }
    if (last < node.data.length) sep(info.pre && node.data.slice(last).includes('\n') ? LINE : SPACE);
  };

  // The text a form field shows isn't ordinary page text, so the field is judged as one long word.
  const FIELD = {
    SELECT: e => e.selectedOptions[0] && !e.multiple && e.size < 2 ? e.selectedOptions[0].label : '',
    TEXTAREA: e => e.value || e.placeholder,
    IMG: e => e.complete && !e.naturalWidth ? e.alt : '',   // a picture that doesn't load shows its alt text
    INPUT: e => ['hidden', 'checkbox', 'radio', 'image', 'file', 'range', 'color'].includes(e.type) ? '' : e.value || e.placeholder,
  };
  const addField = (el, off) => {
    const text = (FIELD[el.tagName](el) || '').replace(/\s+/g, ' ').trim();
    if (!text) return;
    const id = elementId(el), info = els[id], r = el.getBoundingClientRect();
    pen.font = info.font;
    nodes.push(null);
    const number = numberOf(el);
    words.push({key: number === null ? null : `${number}:field`, node: nodes.length - 1, start: 0, end: 0, text, sep: Math.max(pending, SPACE), el: id, natural: pen.measureText(text).width,
      px: info.size * (el.offsetHeight ? r.height / el.offsetHeight : 0), sideways: false, unverified: info.unverified,
      rects: off || !r.width || !r.height ? [] : [box(r)], field: true});
    pending = SPACE;
  };

  const walk = (el, off) => {
    for (const n of el.childNodes) {
      if (n.nodeType === 3) { if (n.data.trim()) addText(n, off); else if (n.data) sep(SPACE); continue; }
      if (n.nodeType !== 1 || SKIP.has(n.tagName.toUpperCase())) continue;
      if (FIELD[n.tagName]) {
        addField(n, off || styleOf(n).display === 'none');
        if (n.tagName === 'SELECT') for (const o of n.options) if (o !== n.selectedOptions[0]) { const p = pending; walk(o, true); pending = p; }
        continue;
      }
      const d = off ? 'none' : styleOf(n).display;
      if (d === 'none') { const p = pending; walk(n, true); pending = p; continue; }
      if (n.tagName === 'BR') { sep(LINE); continue; }
      const v = d === 'table-cell' ? TAB : d.startsWith('inline-') ? SPACE : d === 'inline' || d === 'contents' || d.startsWith('ruby') ? NONE : LINE;
      sep(v); walk(n, off); sep(v);
    }
  };
  if (document.body) walk(document.body, styleOf(document.body).display === 'none');
  window.__ps = {nodes, els, words, backed: [...backed]};
  return words.map(({node, start, end, el, ...w}) => ({
      ...w, masked: els[el].masked, special: els[el].special, transform: els[el].upper,
  }));
}
