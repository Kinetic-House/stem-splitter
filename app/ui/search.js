'use strict';
// ---------- search (ADR 0096, Andy's grill Dec 25 2026, thread "Make song search robust and extensive") ----------
// Works like Live 12's browser: type words, or click tags in the Filters box. Words Search knows (a groove, an
// instrument, a tempo, a key, "-horns") turn into chips in the box; other words stay as text. Every word and chip must
// match. The same matcher serves the Library, Downloads and Exports (ADR 0080's tab rules are unchanged).
// - "90" = 88-92 BPM, "90-100" = that range (Andy 01:56)
// - "Am" = A minor and C major, any spelling: Bbm = A#m (Andy 01:57)
// - one wrong, missing or extra letter is forgiven in words of 5+ letters; apostrophes, commas, dots and "&" don't
//   matter, so "dangelo" finds D'Angelo (Andy 01:58)
// - "-horns" leaves songs with horns out; only the minus sign, so titles with "no" are safe (Andy 02:00)
// - Filters: an icon in the box opens one fixed-size box centred under it, groups left, the group's tags right,
//   scrolling inside (Andy 02:02-02:09)
const fold = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
// one spelling for matching: no accents, apostrophes or dots; & = and; anything else that isn't a letter, digit or # is a gap
const srNorm = (t) => fold(t).replace(/['\u2018\u2019`\u00b4.]/g, '').replace(/&/g, ' and ').replace(/[^a-z0-9#]+/g, ' ').trim();
const SR_GROUPS = ['Genre', 'Era', 'Key', 'Tempo', 'Drums', 'Instrument', 'Vocals', 'Mood', 'Version'];
const SR_CUT = { live: 'Live version', alt: 'Alternate cut' };  // "?" = a guess (app/cuts.py)
const SR_NOTE = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const SR_KEY_RX = /^[A-Ga-g][#b]?m?$/;
const srTempoBox = (lo, hi) => (lo === hi ? String(lo) : `${lo}\u2013${hi}`);
// a key and its relative major/minor (same notes), both in keyFold's spelling: "am" -> ["am", "c"]
function srKeys(w) { const k = keyFold(w), m = /^([a-g]#?)(m?)$/.exec(k); if (!m) return [k];
  const pc = SR_NOTE.findIndex((n) => n.toLowerCase() === m[1]); if (pc < 0) return [k];
  return [k, m[2] ? SR_NOTE[(pc + 3) % 12].toLowerCase() : SR_NOTE[(pc + 9) % 12].toLowerCase() + 'm']; }
const srKeyName = (k) => { const m = /^([a-g]#?)(m?)$/.exec(k); return m ? m[1].toUpperCase() + m[2] : k; };
// at most one letter wrong, missing or extra (a word against a whole word, or the start of one while still typing)
function srNear(a, b) { if (a === b) return true; const la = a.length, lb = b.length; if (Math.abs(la - lb) > 1) return false;
  let i = 0, j = 0, d = 0;
  while (i < la && j < lb) { if (a[i] === b[j]) { i++; j++; continue; } if (++d > 1) return false; if (la > lb) i++; else if (lb > la) j++; else { i++; j++; } }
  return d + (la - i) + (lb - j) <= 1; }

// ---- what a song can be found by (kept per Library row until the row changes) ----
const SR_ENT = new WeakMap();
function srGroupsOf(d, rel) { const x = typeof trayOf === 'function' && rel ? trayOf(rel) : null, g = {};
  const add = (k, v) => { if (v == null || v === '') return; (g[k] = g[k] || []).push(String(v)); };
  if (rel) { add('Genre', typeof libGenre === 'function' ? libGenre(rel) : ''); add('Era', (typeof libEra === 'function' && libEra(rel)) || (d && d.era)); }
  if (d) { if (d.key) add('Key', d.key); add('Drums', d.drums); (d.inst || []).forEach((v) => add('Instrument', v)); (d.inst_all || []).forEach((v) => { if (!(g.Instrument || []).includes(v)) add('Instrument', v); });
    String(d.vocals || '').split(/\s*,\s*/).forEach((v) => add('Vocals', v)); (d.mood || []).forEach((v) => add('Mood', v));
    if (d.cut) add('Version', SR_CUT[d.cut.kind] + (d.cut.sure ? '' : '?')); }
  return g; }
function srEntry(d, extra) {
  const hit = d && !extra ? SR_ENT.get(d) : null; if (hit) return hit;
  const rel = (d && d.rel) || (extra && extra.rel) || '', x = typeof trayOf === 'function' && rel ? trayOf(rel) : null;
  const groups = srGroupsOf(d, rel), texts = [rel.replace(/\.[a-z0-9]+$/i, '')].concat((extra && extra.texts) || []);
  if (d) texts.push(d.artist, d.title, (d.tags || []).join(' '), d.chords, d.family, (d.cparts || []).map((p) => p.c).join(' '),
    d.drums, d.vocals, d.era, (d.mood || []).join(' '), (d.inst || []).join(' '), (d.inst_all || []).join(' '), x && FEELS[x.feel], x && x.time, typeof libStatus === 'function' ? libStatus(d) : '', d.unsure && !d.locked ? 'unsure' : '', d.cut && SR_CUT[d.cut.kind]);
  const hay = ' ' + srNorm(texts.filter(Boolean).join(' ')) + ' ', toks = [...new Set(hay.trim().split(' '))].filter(Boolean);
  const keys = new Set([d && d.key].concat((d && d.keys) || []).filter(Boolean).map((k) => keyFold(fold(k))));
  const gn = {}; for (const k in groups) gn[k] = groups[k].map(srNorm);
  const e = { hay, toks, keys, bpm: d && +d.bpm ? Math.round(+d.bpm) : null, groups, gn };
  if (d && !extra) SR_ENT.set(d, e); return e; }

// ---- one word or chip against one song ----
function srWord(e, w, fuzzy) { // w: one normalised word
  if (/^\d{2,3}$/.test(w) && +w >= 40 && +w <= 250 && e.bpm != null && Math.abs(e.bpm - +w) <= 2) return true;
  if (SR_KEY_RX.test(w) || /^[a-g]#m?$/.test(w)) { if (srKeys(w).some((k) => e.keys.has(k))) return true; return e.toks.includes(w); }  // keys never stand for part of a word: "am" isn't Amy
  if (/^\d+$/.test(w)) return e.toks.includes(w);  // other numbers: a whole word (a year, "99 Problems")
  if (e.hay.includes(' ' + w) || (w.length >= 3 && e.hay.includes(w))) return true;
  if (!fuzzy || w.length < 5) return false;
  return e.toks.some((t) => t.length >= w.length - 1 && (srNear(w, t) || srNear(w, t.slice(0, w.length)) || srNear(w, t.slice(0, w.length + 1)))); }
function srText(e, raw, fuzzy) { // a typed word as the person typed it (may hold a range, or punctuation)
  const r = /^(\d{2,3})\s*[-\u2013]\s*(\d{2,3})$/.exec(raw); if (r) { const lo = Math.min(+r[1], +r[2]), hi = Math.max(+r[1], +r[2]); return e.bpm != null && e.bpm >= lo && e.bpm <= hi; }
  const ws = srNorm(raw).split(' ').filter(Boolean); return ws.every((w) => srWord(e, w, fuzzy)); }
function srChip(e, c) {
  let ok;
  if (c.g === 'Tempo') ok = e.bpm != null && e.bpm >= c.lo && e.bpm <= c.hi;
  else if (c.g === 'Key') ok = srKeys(c.k).some((k) => e.keys.has(k));
  else if (c.g) ok = (e.gn[c.g] || []).includes(srNorm(c.v));
  else ok = srText(e, c.v, !c.not);
  return c.not ? !ok : ok; }

// ---- what's in the box ----
S.lchips = S.lchips || [];
const srWords = () => String(S.lq || '').trim().split(/\s+/).filter(Boolean);
function srActive() { return !!(srWords().length || S.lchips.length); }
function srMatch(d, extra) { // d: a Library row (or null); extra: { rel, texts } for Downloads/Exports rows
  const words = srWords(); if (!words.length && !S.lchips.length) return true;
  const e = srEntry(d, extra);
  if (!S.lchips.every((c) => srChip(e, c))) return false;
  return words.every((w) => w === '-' || (/^-./.test(w) ? !srText(e, w.slice(1), false) : srText(e, w, true))); }
// the search in plain words, for "No songs match …"
function srLabel() { return S.lchips.map(srChipText).concat(srWords()).join(' '); }
function srChipText(c) { return (c.not ? 'Not ' : '') + (c.g === 'Key' ? srKeys(c.k).map(srKeyName).join(' \u00b7 ') : c.g === 'Tempo' ? srTempoBox(c.lo, c.hi) : c.v); }
const srChipKey = (c) => JSON.stringify([c.g || '', c.k || c.v || '', c.lo || 0, c.hi || 0, !!c.not]);

// ---- the tags Search knows: every value of every group in the songs of this tab ----
function srBase() { if (S.panel !== 'downloads' && S.panel !== 'export' && typeof libBase === 'function') return libBase(); return S.lib || []; }
function srVocab() { const c = S.srVocab, lib = S.lib; if (c && c.lib === lib && c.panel === S.panel && c.tray === S.tray) return c;
  const v = {}; for (const g of SR_GROUPS) v[g] = new Map();
  for (const d of srBase()) { const gr = srEntry(d).groups;
    for (const g in gr) for (const x of gr[g]) v[g].set(x, (v[g].get(x) || 0) + 1);
    if (d.bpm) { const lo = Math.floor(Math.round(+d.bpm) / 10) * 10, k = `${lo}\u2013${lo + 9}`; v.Tempo.set(k, (v.Tempo.get(k) || 0) + 1); } }
  const out = { lib, panel: S.panel, tray: S.tray, groups: {} };
  for (const g of SR_GROUPS) out.groups[g] = [...v[g]].sort((a, b) => g === 'Tempo' ? parseInt(a[0]) - parseInt(b[0]) : b[1] - a[1] || String(a[0]).localeCompare(b[0]));
  const phrase = new Map(); for (const g of SR_GROUPS) if (g !== 'Tempo' && g !== 'Key') for (const [x] of out.groups[g]) { const n = srNorm(x); if (!n) continue; (phrase.get(n) || phrase.set(n, new Set()).get(n)).add(g + '\u0000' + x); }
  out.phrase = phrase; S.srVocab = out; return out; }
// a typed word (or few) as a chip, or null if it should stay text
function srToChip(words) { const raw = words.join(' '), not = /^-./.test(words[0]), w0 = not ? raw.slice(1) : raw;
  if (words.length === 1) {
    const r = /^(\d{2,3})\s*[-\u2013]\s*(\d{2,3})$/.exec(w0); if (r) { const lo = Math.min(+r[1], +r[2]), hi = Math.max(+r[1], +r[2]); return { g: 'Tempo', lo, hi, not }; }
    if (/^\d{2,3}$/.test(w0) && +w0 >= 40 && +w0 <= 250) return { g: 'Tempo', lo: +w0 - 2, hi: +w0 + 2, not };
    if (SR_KEY_RX.test(w0) && /^[A-G]/.test(w0)) return { g: 'Key', k: keyFold(w0), not };  // a capital letter: "Am" is a key, "am" stays a word
  }
  const hits = srVocab().phrase.get(srNorm(w0)); if (!hits) return not ? { g: null, v: w0, not } : null;
  const list = [...hits].map((h) => h.split('\u0000')), g = new Set(list.map((h) => h[0]));
  return g.size === 1 ? { g: list[0][0], v: list[0][1], not } : { g: null, v: list[0][1], not }; }  // a word in two groups (Funk genre and Funk drums) finds either
// turn the finished words in the box into chips; longest known phrase first ("four on the floor", "synth bass")
function srChipify(all) { const q = SEARCH.querySelector('input'), val = q.value, tail = all || /\s$/.test(val) ? '' : (val.match(/\S+$/) || [''])[0];
  const words = val.slice(0, val.length - tail.length).trim().split(/\s+/).filter(Boolean), keep = []; let made = false;
  for (let i = 0; i < words.length;) { let took = 0;
    if (!words[i].startsWith('#')) for (let n = Math.min(4, words.length - i); n >= 1; n--) { const c = srToChip(words.slice(i, i + n)); if (c) { srAdd(c, true); took = n; made = true; break; } }
    if (!took) { keep.push(words[i]); took = 1; } i += took; }
  if (!made) return false;
  q.value = keep.join(' ') + (keep.length && tail ? ' ' : '') + tail; return true; }
function srAdd(c, quiet) { const k = srChipKey(c); if (!S.lchips.some((x) => srChipKey(x) === k)) S.lchips = S.lchips.concat([c]); if (!quiet) srChanged(); }
function srDrop(i) { S.lchips = S.lchips.filter((_, j) => j !== i); srChanged(); }

// ---- the box ----
const SEARCH = (() => { const w = document.createElement('span'); w.id = 'lsearch';
  w.innerHTML = `${ic('search', 12)}<span id="lschips"></span><input id="lsq" type="search" placeholder="Search…" aria-label="Search this folder (⌘F)" title="Search (⌘F)\nArtist, title, album, tempo, key or any tag · -word leaves it out · Esc: clear" autocomplete="off" spellcheck="false">`
    + `<button id="lsf" aria-label="Filters" aria-expanded="false" title="Filters">${ic('filter', 14)}</button><button id="lsx" aria-label="Clear search" title="Clear (Esc)">✕</button>`;
  const q = w.querySelector('input'), x = w.querySelector('#lsx'), chips = w.querySelector('#lschips'), f = w.querySelector('#lsf');
  q.addEventListener('input', () => { srChipify(false); srChanged(); srSuggest(); });
  x.addEventListener('click', () => { q.value = ''; S.lchips = []; srChanged(); srClose(); q.focus(); });
  f.addEventListener('mousedown', (e) => e.preventDefault());
  f.addEventListener('click', (e) => { e.stopPropagation(); if (S.srOpen === 'filters') srClose(); else srOpenFilters(); });
  chips.addEventListener('mousedown', (e) => e.preventDefault());
  chips.addEventListener('click', (e) => { const b = e.target.closest('[data-chipx]'); if (b) { e.stopPropagation(); srDrop(+b.dataset.chipx); q.focus(); } });
  q.addEventListener('keydown', (e) => { e.stopPropagation();
    if (S.srOpen === 'suggest' && srSuggestKey(e)) return;
    if (e.key === 'Escape') { e.preventDefault(); if (S.srOpen) srClose(); else if (q.value) { q.value = ''; srChanged(); } else if (S.lchips.length) { S.lchips = []; srChanged(); } else q.blur(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); const r = listRels()[0]; q.blur(); srClose(); if (r) { setPanel($('#lib')); setLibSel(r); } }
    else if (e.key === 'Enter') { e.preventDefault(); if (srChipify(true)) srChanged(); }
    else if (e.key === 'Backspace' && !q.value && S.lchips.length && q.selectionStart === 0) { e.preventDefault(); srDrop(S.lchips.length - 1); } });
  return w; })();
addEventListener('keydown', (e) => { if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && (e.key === 'f' || e.key === 'F')) { const q = SEARCH.querySelector('input'); if (!q.isConnected) return; e.preventDefault(); e.stopImmediatePropagation(); q.focus(); q.select(); } }, true);
function srDraw() { const c = SEARCH.querySelector('#lschips');
  c.innerHTML = S.lchips.map((x, i) => `<span class="lschip${x.not ? ' not' : ''}" title="${esc(srChipTip(x))}">${x.not ? '<i>Not</i>' : x.g ? `<i>${esc(x.g)}</i>` : ''}<b>${musicHtml(srChipText(Object.assign({}, x, { not: false })))}</b><button data-chipx="${i}" aria-label="Remove ${esc(srChipText(x))}">✕</button></span>`).join('');
  c.scrollLeft = c.scrollWidth;
  SEARCH.querySelector('#lsx').style.visibility = SEARCH.querySelector('input').value || S.lchips.length ? 'visible' : 'hidden';
  SEARCH.classList.toggle('haschips', S.lchips.length > 0); if (typeof alignSearchSoon === 'function') alignSearchSoon(); }
function srChipTip(c) { const what = c.g === 'Tempo' ? `Tempo ${srTempoBox(c.lo, c.hi)} BPM` : c.g === 'Key' ? `Key ${srKeys(c.k).map(srKeyName).join(' or ')} (same notes)` : c.g ? `${c.g}: ${c.v}` : `"${c.v}" anywhere`;
  return (c.not ? 'Leaves out ' : 'Only ') + what + '\nClick ✕ or Backspace to remove'; }
function srChanged() { S.lq = SEARCH.querySelector('input').value; S.lchipsKey = S.lchips.map(srChipKey).join('|'); srDraw();
  renderTray(); if (S.panel === 'downloads' && typeof dlRender === 'function') dlRender(); if (S.panel === 'export' && typeof xvRender === 'function') xvRender();  // the search box searches the tab you're on (Dec 23)
  if (S.srOpen === 'filters') srDrawFilters(); }

// ---- the pop-up under the box: Filters, or tag suggestions after "#" ----
let SRPOP = null;
function srPop() { if (!SRPOP) { SRPOP = document.createElement('div'); SRPOP.id = 'lsfbox'; SRPOP.hidden = true; document.body.appendChild(SRPOP);
    SRPOP.addEventListener('mousedown', (e) => e.preventDefault());
    SRPOP.addEventListener('click', srPopClick);
    addEventListener('pointerdown', (e) => { if (S.srOpen && !SRPOP.contains(e.target) && !SEARCH.contains(e.target)) srClose(); }, true); }
  return SRPOP; }
function srPlace() { const p = srPop(), b = SEARCH.getBoundingClientRect(); p.hidden = false;
  const W = p.offsetWidth, x = Math.max(8, Math.min(innerWidth - W - 8, b.left + b.width / 2 - W / 2)); p.style.left = Math.round(x) + 'px'; p.style.top = Math.round(b.bottom + 6) + 'px'; }
function srClose() { if (SRPOP) SRPOP.hidden = true; S.srOpen = null; const f = SEARCH.querySelector('#lsf'); f.classList.remove('on'); f.setAttribute('aria-expanded', 'false'); }
function srOpenFilters() { S.srOpen = 'filters'; S.srGroup = S.srGroup || 'Genre'; const f = SEARCH.querySelector('#lsf'); f.classList.add('on'); f.setAttribute('aria-expanded', 'true'); srDrawFilters(); }
const srPicked = (g) => S.lchips.filter((c) => c.g === g && !c.not);
function srTagOn(g, v) { return S.lchips.findIndex((c) => !c.not && c.g === g && (g === 'Tempo' ? srTempoBox(c.lo, c.hi) === v : g === 'Key' ? c.k === keyFold(v) : srNorm(c.v) === srNorm(v))); }
function srDrawFilters() { const p = srPop(), V = srVocab().groups, G = S.srGroup;
  p.className = 'filters'; p.setAttribute('role', 'dialog'); p.setAttribute('aria-label', 'Filters');
  const left = SR_GROUPS.map((g) => { const on = srPicked(g); return `<button class="sfg${g === G ? ' cur' : ''}" data-sfg="${g}"><span>${g}</span><em>${esc(on.length ? on.map(srChipText).join(', ') : '')}</em></button>`; }).join('');
  const vals = V[G] || [], right = vals.length ? vals.map(([v, n]) => `<button class="sfv${srTagOn(G, v) >= 0 ? ' on' : ''}" data-sfv="${esc(v)}"><span>${G === 'Key' ? musicHtml(v) : esc(v)}</span><em>${n}</em></button>`).join('')
    : `<div class="sfnone">No ${G.toLowerCase()} tags in these songs yet</div>`;
  const keep = p.querySelector('.sfvals'), top = keep && keep.dataset.g === G ? keep.scrollTop : 0;
  p.innerHTML = `<div class="sfgroups">${left}</div><div class="sfvals" data-g="${G}">${right}</div>`;
  p.querySelector('.sfvals').scrollTop = top; srPlace(); }
function srPopClick(e) { const g = e.target.closest('[data-sfg]'), v = e.target.closest('[data-sfv]'), s = e.target.closest('[data-sug]');
  if (g) { S.srGroup = g.dataset.sfg; srDrawFilters(); return; }
  if (v) { const G = S.srGroup, val = v.dataset.sfv, i = srTagOn(G, val);
    if (i >= 0) { S.lchips = S.lchips.filter((_, j) => j !== i); srChanged(); return; }
    if (G === 'Tempo') { const m = /^(\d+)\D+(\d+)$/.exec(val); srAdd({ g: 'Tempo', lo: +m[1], hi: +m[2] }); }
    else if (G === 'Key') srAdd({ g: 'Key', k: keyFold(val) }); else srAdd({ g: G, v: val });
    return; }
  if (s) srPickSuggest(+s.dataset.sug); }
// "#" + letters: the tags that start with them (Live's # search), ↑ ↓ Enter or click
function srSuggest() { const q = SEARCH.querySelector('input'), m = /(^|\s)#(\S*)$/.exec(q.value);
  if (!m) { if (S.srOpen === 'suggest') srClose(); return; }
  const t = srNorm(m[2]), V = srVocab().groups, out = [];
  for (const g of SR_GROUPS) for (const [v, n] of V[g]) { const nv = srNorm(v); if (!t || nv.startsWith(t) || nv.includes(' ' + t)) out.push({ g, v, n }); }
  out.sort((a, b) => b.n - a.n); S.srSug = out.slice(0, 12); S.srSugI = 0; S.srOpen = 'suggest'; srDrawSuggest(); }
function srDrawSuggest() { const p = srPop(); p.className = 'suggest'; p.removeAttribute('aria-label');
  p.innerHTML = S.srSug.length ? S.srSug.map((x, i) => `<button class="sfv${i === S.srSugI ? ' cur' : ''}" data-sug="${i}"><span>${x.g === 'Key' ? musicHtml(x.v) : esc(x.v)}</span><em>${esc(x.g)} · ${x.n}</em></button>`).join('') : '<div class="sfnone">No tags start with that</div>';
  srPlace(); }
function srSuggestKey(e) { if (!S.srSug || !S.srSug.length) return false;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); S.srSugI = (S.srSugI + (e.key === 'ArrowDown' ? 1 : -1) + S.srSug.length) % S.srSug.length; srDrawSuggest(); return true; }
  if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); srPickSuggest(S.srSugI); return true; }
  return false; }
function srPickSuggest(i) { const x = (S.srSug || [])[i]; if (!x) return; const q = SEARCH.querySelector('input'); q.value = q.value.replace(/(^|\s)#\S*$/, '$1').trimEnd(); if (q.value) q.value += ' ';
  srClose(); if (x.g === 'Tempo') { const m = /^(\d+)\D+(\d+)$/.exec(x.v); srAdd({ g: 'Tempo', lo: +m[1], hi: +m[2] }); } else if (x.g === 'Key') srAdd({ g: 'Key', k: keyFold(x.v) }); else srAdd({ g: x.g, v: x.v }); q.focus(); }
addEventListener('resize', () => { if (S.srOpen && SRPOP && !SRPOP.hidden) srPlace(); });
