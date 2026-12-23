// Rewrites the open page the way Gmail rewrites an email. Returns one page, or several when it isn't
// certain what Gmail does; text only counts if it can be read in all of them.
//
// Sources: Google, "CSS support in HTML emails" (developers.google.com/workspace/gmail/design/css, 24 Nov 2026);
// caniemail.com for tags; and two tests in real Gmail on 23 Dec 2026 (results/gmail.json, results/gmail-round2.json).
([nonce, source, label]) => {
  /*NUMBER*/
  const KEPT = new Set(`background background-blend-mode background-clip background-color background-image background-origin
    background-position background-repeat background-size color isolation mix-blend-mode opacity border border-bottom
    border-bottom-color border-bottom-left-radius border-bottom-right-radius border-bottom-style border-bottom-width border-color
    border-left border-left-color border-left-style border-left-width border-radius border-right border-right-color
    border-right-style border-right-width border-style border-top border-top-color border-top-left-radius border-top-right-radius
    border-top-style border-top-width border-width outline outline-color outline-style outline-width box-sizing clear display
    float height margin margin-bottom margin-left margin-right margin-top max-height max-width min-height min-width overflow
    overflow-x overflow-y padding padding-bottom padding-left padding-right padding-top width font font-family
    font-feature-settings font-kerning font-size font-size-adjust font-stretch font-style font-synthesis font-variant
    font-variant-alternates font-variant-caps font-variant-east-asian font-variant-ligatures font-variant-numeric font-weight
    letter-spacing line-height quotes direction line-break text-align text-align-last text-autospace text-combine-upright
    text-decoration text-decoration-color text-decoration-line text-decoration-skip text-decoration-style text-emphasis
    text-emphasis-color text-emphasis-style text-indent text-justify text-orientation text-overflow text-transform
    text-underline-position unicode-bidi vertical-align white-space word-break word-spacing word-wrap writing-mode
    border-collapse border-spacing caption-side empty-cells list-style list-style-position list-style-type marker-offset
    table-layout break-after break-before break-inside column-count column-fill column-gap column-rule column-rule-color
    column-rule-style column-rule-width column-span column-width columns page-break-after page-break-before page-break-inside
    image-orientation image-resolution object-fit object-position zoom`.split(/\s+/));
  const TAGS = new Set(`A ABBR ACRONYM ADDRESS AREA ARTICLE ASIDE B BDO BIG BLOCKQUOTE BR BUTTON CAPTION CENTER CITE CODE COL COLGROUP
    DD DEL DFN DIR DIV DL DT EM FIELDSET FIGCAPTION FIGURE FONT FOOTER FORM H1 H2 H3 H4 H5 H6 HEADER HR I IMG INPUT INS KBD LABEL
    LEGEND LI MAP MENU OL OPTGROUP OPTION P PRE Q S SAMP SECTION SELECT SMALL SPAN STRIKE STRONG SUB SUP TABLE TBODY TD TEXTAREA
    TFOOT TH THEAD TR TT U UL VAR WBR`.split(/\s+/));
  const GONE = new Set(['SCRIPT', 'STYLE', 'TITLE', 'META', 'LINK', 'BASE', 'IFRAME', 'EMBED', 'NOEMBED', 'NOFRAMES', 'SOURCE', 'TRACK', 'PARAM', 'OBJECT']);
  // Tags on neither list are removed but their text stays. For these, nobody has checked.
  const DOUBTFUL = new Set(['MATH', 'APPLET', 'AUDIO', 'PROGRESS', 'METER']);
  const ATTRS = new Set(`align valign bgcolor color face size width height border cellpadding cellspacing rowspan colspan dir lang nowrap
    type value alt title start hspace vspace rules frame noshade clear span rows cols checked selected disabled placeholder multiple
    char charoff compact label for name`.split(/\s+/));
  const SHEET_LIMIT = 16384;

  let doubt = false;   // set when this rewrite met something Gmail may treat differently
  const ours = url => url.startsWith('data:') && url.includes(`;ps=${label};`);   // a picture attached to the email itself

  // Splits on a separator, but not inside brackets or quotes.
  const split = (text, sep) => {
    const out = []; let depth = 0, quote = '', from = 0;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quote) { if (c === quote) quote = ''; }
      else if (c === '"' || c === "'") quote = c;
      else if (c === '(') depth++;
      else if (c === ')') depth--;
      else if (c === sep && depth <= 0) { out.push(text.slice(from, i)); from = i + 1; }
    }
    out.push(text.slice(from));
    return {parts: out, closed: !quote && depth === 0};
  };

  const MODERN = /(^|[^\w-])(oklch|oklab|lab|lch|hwb|color|color-mix|cross-fade)\(/i;
  const spaced = v => [...v.matchAll(/(?:rgb|hsl)a?\(([^()]*(?:\([^()]*\)[^()]*)*)\)/gi)].some(m => !m[1].includes(',') && !/var\(/i.test(m[1]));

  // One list of declarations. null: Gmail throws the whole list away. sure is false if it might.
  const declarations = text => {
    let sure = !/\\|<|>|[{}]/.test(text);
    text = text.replace(/\/\*[\s\S]*?\*\//g, ' ');   // a comment splits a word, so dis/**/play isn't display
    if (text.includes('/*')) sure = false;
    const {parts, closed} = split(text, ';');
    if (!closed) sure = false;
    const out = [];
    for (const part of parts) {
      if (!part.trim()) continue;
      const m = /^\s*(-{0,2}[a-z][a-z0-9-]*)\s*:\s*([\s\S]+?)\s*$/i.exec(part);
      if (!m || part.includes('\\')) { sure = false; continue; }
      let [, name, value] = m;
      name = name.toLowerCase();
      const bare = value.replace(/url\([^)]*\)|"[^"]*"|'[^']*'/gi, '');
      if (/[=:]/.test(bare)) sure = false;
      if (MODERN.test(bare) || spaced(bare)) return {css: '', sure: false, thrown: true};
      if (!KEPT.has(name)) continue;
      if (/!\s*important/i.test(value) && !/!\s*important/.test(value)) { sure = false; continue; }   // Gmail only takes it in lower case
      if (/^(margin|text-indent)/.test(name) && value.includes('-')) continue;
      if (/conic-gradient\(|light-dark\(|(^|[\s,])(image|element)\(|[\s(]type\(/i.test(bare)) continue;
      if (name === 'font-style' && !/^(normal|italic|oblique|inherit)\s*(!\s*important)?$/i.test(value)) continue;
      if (name === 'white-space') value = value.replace(/^pre(?=\s|!|$)/i, 'pre-wrap');
      if (/url\(|image-set\(/i.test(value)) {
        if (name !== 'background' && name !== 'background-image') continue;
        value = value.replace(/url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)/gi, (all, a, b, c) => {
          const url = (a ?? b ?? c ?? '').trim();
          return /^(https?:)?\/\//i.test(url) || ours(url) ? all : 'none';   // Gmail writes url(''), which draws nothing
        });
      }
      out.push(`${name}:${value}`);
    }
    return {css: out.join(';'), sure, thrown: false};
  };

  const media = text => split(text, ',').parts.map(q => q.trim()).filter(q => {
    const bits = q.split(/\s+and\s+/);
    return bits.every((b, i) => i === 0 && /^(only\s+)?(all|screen)$/.test(b)
      || /^\(\s*((min-|max-)?(device-)?width|orientation|(min-|max-)?resolution)\s*:\s*[^()<>=]+\)$/.test(b));
  }).join(', ');

  const selectors = text => {
    let sure = !/:(is|where|not|has|matches)\(|\\|\bi\s*\]|[{}<;@!&]/i.test(text);
    const kept = [];
    for (let s of split(text, ',').parts) {
      s = s.trim();
      if (!s) { sure = false; continue; }
      if (s.includes(':') || /\[(?!\s*class\s*~=)/i.test(s)) continue;
      if (!/^[\w\s.#>+~*\-[\]="']+$/.test(s)) { sure = false; continue; }
      if (/(^|[\s>+~])(html|body)(?![\w-])/i.test(s)) continue;   // Gmail turns <body> into a <div>, so these match nothing
      kept.push(s);
    }
    return {kept, sure};
  };

  // Reads a style sheet into rules. sure is false if Gmail might find a mistake in it and drop all of it.
  const sheet = text => {
    let sure = true;
    const rules = [];
    let css = text.replace(/\/\*[\s\S]*?\*\//g, ' ');
    if (/\/\*|<!--|-->/.test(css)) { sure = false; css = css.replace(/<!--|-->/g, ' '); }
    const read = (s, query) => {
      let i = 0;
      while (i < s.length) {
        const open = s.indexOf('{', i), semi = s.indexOf(';', i), start = s.slice(i).trimStart();
        if (start[0] === '@' && semi >= 0 && (open < 0 || semi < open)) { i = semi + 1; continue; }
        if (open < 0) { if (s.slice(i).trim()) sure = false; return; }
        let depth = 1, j = open + 1;
        for (; j < s.length && depth; j++) depth += s[j] === '{' ? 1 : s[j] === '}' ? -1 : 0;
        if (depth) sure = false;
        const lead = s.slice(i, open).trim(), inside = s.slice(open + 1, depth ? j : j - 1);
        i = j;
        if (lead.startsWith('@')) {
          const m = /^@media\b([\s\S]*)$/i.exec(lead);
          if (!m) continue;
          if (/[<>]|\([^:()]*=/.test(m[1])) sure = false;
          const q = media(m[1]);
          if (query !== null) sure = false;
          if (q) read(inside, q); else read(inside, false);
          continue;
        }
        if (inside.includes('{')) { sure = false; continue; }
        const sel = selectors(lead), dec = declarations(inside);
        if (!sel.sure || !dec.sure) sure = false;
        if (sel.kept.length && dec.css && query !== false) {
          rules.push(query ? `@media ${query}{${sel.kept.join(',')}{${dec.css}}}` : `${sel.kept.join(',')}{${dec.css}}`);
        }
      }
    };
    read(css, null);
    return {rules, sure};
  };

  // Only sheets written inside a real <head> count.
  const from = source.search(/<head[\s>]/i);
  const close = from < 0 ? -1 : source.slice(from).search(/<\/head\b|<body[\s>]/i);
  const head = from < 0 ? '' : source.slice(from, close < 0 ? undefined : from + close);
  const blocks = [];
  let total = 0;
  for (const el of head ? document.head.querySelectorAll('style') : []) {
    const text = el.textContent, found = head.includes(text);
    total += text.length;
    if (total > SHEET_LIMIT * 2) break;
    const b = sheet(text);
    b.sure &&= found && total < SHEET_LIMIT * 0.9 && !el.hasAttribute('media');
    blocks.push(b);
  }

  const numbers = numberAll(document.body);
  const build = (useDoubtful, use) => {
    const doc = document.implementation.createHTMLDocument('');
    const mark = (n, into) => { if (numbers.has(n)) into.append(doc.createComment(`${nonce}:${numbers.get(n)}`)); };
    const style = (el, out) => {
      const raw = el.getAttribute('style');
      if (!raw) return;
      const d = declarations(raw);
      if (!d.sure && !d.thrown) { doubt = true; if (!useDoubtful) return; }
      if (d.css) out.setAttribute('style', d.css);
    };
    const copy = (parent, into) => {
      for (const n of (parent.tagName === 'TEMPLATE' ? parent.content : parent).childNodes) {
        if (n.nodeType === 3) { mark(n, into); into.append(doc.createTextNode(n.data)); continue; }
        if (n.nodeType !== 1) continue;
        const tag = n.tagName.toUpperCase();
        if (GONE.has(tag)) continue;
        if (DOUBTFUL.has(tag)) { doubt = true; if (!useDoubtful) continue; }
        if (!TAGS.has(tag) || n.namespaceURI !== 'http://www.w3.org/1999/xhtml') {
          into.append(doc.createElement('u')); copy(n, into); into.append(doc.createElement('u'));
          continue;
        }
        const out = doc.createElement(tag);
        for (const {name, value} of n.attributes) {
          if (ATTRS.has(name) || name === 'class' || name === 'id') out.setAttribute(name, value);
          else if (name === 'href' && /^(https?:|mailto:|tel:)/i.test(value)) out.setAttribute(name, value);
          else if (name === 'background' && (/^(https?:)?\/\//i.test(value) || ours(value))) out.setAttribute(name, value);
          else if (name === 'src') out.setAttribute(name, /^(https?:)?\/\//i.test(value) || ours(value) ? value : '');
        }
        style(n, out);
        mark(n, into);
        into.append(out);
        if (tag === 'TEXTAREA') out.textContent = n.value; else copy(n, out);
      }
    };
    const body = doc.createElement('div'), old = document.body;
    if (old) {
      body.className = old.className;
      if (old.id) body.id = old.id;
      if (old.dir) body.dir = old.dir;
      style(old, body);
      // Colours given as attributes of <body> do nothing on a <div>, and Gmail doesn't show them.
      copy(old, body);
    }
    const rules = blocks.filter((b, i) => use.includes(i)).flatMap(b => b.rules);
    const css = rules.join('\n').replace(/<\/?style/gi, '');
    return `<!DOCTYPE html><html><head><style>${css}</style></head><body style="margin:0"><div style="font:small/1.5 Arial,Helvetica,sans-serif;color:#222;`
      + `background:#fff;padding:8px;word-wrap:break-word"><u></u>${body.outerHTML}</div></body></html>`;
  };

  const all = blocks.map((_, i) => i), certain = all.filter(i => blocks[i].sure), unsure = all.filter(i => !blocks[i].sure);
  const pages = [build(true, all)];
  if (doubt || unsure.length) pages.push(build(false, certain));
  if (unsure.length > 1) for (const i of unsure.slice(0, 4)) pages.push(build(true, [...certain, i].sort((a, b) => a - b)));
  // Opened in full after being cut off, a long message loses its style sheets.
  if (source.length > 90000 && certain.length) pages.push(build(false, []));
  return [...new Set(pages)];
}
