'use strict';
// ---- every stem's bar works like Full's parts bar (Andy 07:15-07:23 UTC Dec 17, thread "Make the parts bar work the
// same for every stem") ----
// Drums, Tonal and Vocals each get their OWN starts: click a block to pick it (plays from its start with Space), drag
// its edge to move where it starts, double-click to start a new one, drag it onto another block to swap (⌥ copies),
// ← → nudges (⇧ = a beat), Delete leaves a blank (Delete again joins the blank to the block before), right-click
// renames. Moving a song part on Full never moves these (Andy 07:21). Blocks wear their stem's colour (Andy 07:23).
// The list is saved as a whole (POST /api/song/lane-cuts); in Check it's a draft until the step is saved.
const SBCOL = { drm: 'var(--drm-soft)', ton: 'var(--ton)', vox: 'var(--vox)' };
const SBU = { undo: [], key: '' };  // undo for the stem bars: one list per song + stem

function sbBlocks(k) { const d = SB[k]; return d && d.rel === S.song ? d.v || [] : []; }
function sbLab(k, x) { return k === 'ton' ? x.chord : x.label; }
// his list of starts, or one made from what the bar shows now
function sbCuts(k) { const d = SB[k]; if (d && d.rel === S.song && d.cuts) return d.cuts.map((c) => ({ ...c }));
  const out = []; sbBlocks(k).forEach((x, i, v) => { const n = k === 'drm' ? x.name : sbLab(k, x), c = { b: x.b0, n, by: x.by === 'andy' ? 'andy' : 'app' }; if (k === 'drm') c.l = x.letter || 'A';
    if (out.length && out[out.length - 1].b > x.b0 - 1e-6) out[out.length - 1] = c; else out.push(c);
    const nx = v[i + 1]; if (!nx || nx.b0 > x.b1 + 1e-6) out.push({ b: x.b1, n: '', by: 'andy' }); });
  return out; }
function sbEnd(k) { const v = sbBlocks(k); return v.length ? v[v.length - 1].b1 : (soundBeats() || [0, 0, 0, 16])[3]; }
// blocks from a list of starts, for drawing while a drag is still going (the server's answer replaces them)
function sbFromCuts(k, cuts) { const old = sbBlocks(k), out = [];
  cuts.forEach((c, i) => { if (!c.n) return; const b1 = i + 1 < cuts.length ? cuts[i + 1].b : Math.max(sbEnd(k), c.b + 4); if (b1 <= c.b) return;
    const u = old.find((x) => x.b0 - 1e-6 <= c.b && c.b < x.b1 - 1e-6) || {}, y = { b0: c.b, b1, by: c.by, app: u.app };
    if (k === 'drm') Object.assign(y, { name: c.n, letter: c.l || 'A', label: `${c.n} ${c.l || 'A'}` }); else if (k === 'vox') y.label = c.n; else Object.assign(y, { chord: c.n, guesses: u.guesses || [c.n] });
    out.push(y); });
  return out; }
function sbLocal(k, cuts) { const d = SB[k]; if (!d || d.rel !== S.song) return; d.cuts = cuts; d.v = sbFromCuts(k, cuts); draw(); }
function sbUndoPush(k) { const key = S.song + '|' + k; if (SBU.key !== key) { SBU.key = key; SBU.undo = []; } SBU.undo.push(sbCuts(k)); if (SBU.undo.length > 50) SBU.undo.shift(); }
function sbSave(k, cuts, undo = true) { const rel = S.song; if (undo) sbUndoPush(k); sbLocal(k, cuts);
  return api('/api/song/lane-cuts', { rel, stem: k, cuts, draft: laneDraft() }).then((r) => sbPut(k, rel, r)).catch((er) => { toast('Not saved: ' + er.message, 2500); stemBarLoad(k, rel).catch(() => {}); }); }
function sbUndo() { const k = stemBarKind(); if (!k || SBU.key !== S.song + '|' + k || !SBU.undo.length) return false; sbSave(k, SBU.undo.pop(), false); toast('Undone', 700); return true; }
function sbLocked() { if (S.locked) { toast(VER_MSG, 3000); return true; } return false; }
const sbPicked = () => (S.sel === 'sb' && S.sbPick && S.sbPick.rel === S.song && S.sbPick.k === stemBarKind() ? S.sbPick : null);
function sbPick(k, b) { const x = sbBlocks(k).find((y) => Math.abs(y.b0 - b) < 1e-3); S.sel = 'sb'; S.sbPick = { k, b, rel: S.song }; S.selPart = null;
  if (x) { S.cursor = x.b0; S.selRange = [x.b0, x.b1]; } draw(); updateHdr(); }
function sbSpan() { const p = sbPicked(); if (!p) return null; const x = sbBlocks(p.k).find((y) => Math.abs(y.b0 - p.b) < 1e-3); return x ? { a: x.b0, z: x.b1, lab: sbLab(p.k, x) } : null; }
const sbWord = { drm: 'groove', ton: 'chord', vox: 'voice' };
function sbCutAt(cuts, b) { return cuts.findIndex((c) => Math.abs(c.b - b) < 1e-3); }
function sbEdgeAt(e) { const el = e.target.closest('.sb'); if (!el) return null; const r = el.getBoundingClientRect(), x = sbBlocks(stemBarKind())[+el.dataset.i]; if (!x) return null;
  return e.clientX - r.left < 7 ? { b: x.b0 } : r.right - e.clientX < 7 ? { b: x.b1 } : null; }

// ---- mouse ----
function sbHover(e) { if (e.buttons) return; const ed = !S.locked && sbEdgeAt(e); e.currentTarget.style.cursor = ed ? 'ew-resize' : e.target.closest('.sb') ? 'grab' : ''; }
function sbDown(e) { const k = stemBarKind(); if (!k || e.button !== 0 || !S.warp) return; const ed = sbEdgeAt(e); if (!e.target.closest('.sb')) return;
  e.preventDefault(); e.stopPropagation(); if (S.locked) return;
  return ed ? sbEdgeDrag(e, k, ed.b) : sbBodyDrag(e, k); }
function sbEdgeDrag(e, k, b0) { const host = e.currentTarget, cuts0 = sbCuts(k); let j = sbCutAt(cuts0, b0);
  if (j < 0) { cuts0.push({ b: b0, n: '', by: 'andy' }); cuts0.sort((a, b) => a.b - b.b); j = sbCutAt(cuts0, b0); }
  const lo = j > 0 ? cuts0[j - 1].b : -1e9, hi = j + 1 < cuts0.length ? cuts0[j + 1].b : Infinity;
  host.setPointerCapture(e.pointerId); let moved = false, nb = b0, saved = false;
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 3) return; if (!moved) { moved = true; sbUndoPush(k); } else creepDrag(m, mv); S.ptDragAt = Date.now();
    const raw = xToBeat(m.clientX, host), b = m.metaKey || m.ctrlKey ? Math.round(raw * 1000) / 1000 : snapGrid(raw); if (b <= lo + 0.01 || b >= hi - 0.01 || Math.abs(b - nb) < 0.001) return;
    nb = b; sbLocal(k, cuts0.map((c, i) => (i === j ? { ...c, b, by: 'andy' } : c))); if (S.sbPick && Math.abs(S.sbPick.b - b0) < 1e-3) S.sbPick.b = b; updateHdr(); };
  const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); if (!moved || saved) return; saved = true; S.ptDragAt = Date.now();
    sbSave(k, cuts0.map((c, i) => (i === j ? { ...c, b: nb, by: 'andy' } : c)), false); toast(`Now ${j > 0 && cuts0[j].n ? `${cuts0[j].n} starts` : 'the block before ends'} at ${fmtBeat(nb)}`, 1200); };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }
function sbBodyDrag(e, k) { const el = e.target.closest('.sb'), host = e.currentTarget, x = sbBlocks(k)[+el.dataset.i]; if (!x) return;
  let moved = false, over = null; const hl = (t) => { if (over) over.classList.remove('dropok'); over = t; if (over) over.classList.add('dropok'); };
  const under = (m) => { const b = document.elementsFromPoint(m.clientX, m.clientY).map((t) => t.closest && t.closest('#partsband .sb')).find(Boolean); return b && b !== el ? b : null; };
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 6) return; if (!moved) { moved = true; host.setPointerCapture(e.pointerId); host.style.cursor = 'grabbing'; } hl(under(m)); };
  const up = (m) => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); host.style.cursor = '';
    if (!moved) { const lc = S.sbLastClick, now = Date.now(); S.sbLastClick = { t: now, x: m.clientX };  // the click re-renders the bar, so the browser never sends click/dblclick: count here
      if (lc && now - lc.t < 400 && Math.abs(m.clientX - lc.x) < 6) { S.sbLastClick = null; return sbDbl(m); }
      return sbPick(k, x.b0); }  // a click picks it (and parks the play line on its start, like a part)
    S.ptDragAt = Date.now(); const t = under(m); hl(null); if (!t) return; const y = sbBlocks(k)[+t.dataset.i]; if (!y) return;
    const cuts = sbCuts(k), i = sbCutAt(cuts, x.b0), j = sbCutAt(cuts, y.b0); if (i < 0 || j < 0) return; const a = { ...cuts[i] }, b = { ...cuts[j] };
    cuts[j] = { ...cuts[j], n: a.n, l: a.l, by: 'andy' }; if (!m.altKey) cuts[i] = { ...cuts[i], n: b.n, l: b.l, by: 'andy' };
    sbSave(k, cuts); sbPick(k, y.b0); toast(m.altKey ? `${sbLab(k, x)} copied to ${fmtBeat(y.b0)}` : `${sbLab(k, x)} and ${sbLab(k, y)} swapped`, 1500); };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }
// double-click: a new block starts on the nearest grid line, with the name of the one it splits, then its names to pick
function sbDbl(e) { const k = stemBarKind(); if (!k || !S.warp) return false; e.preventDefault(); if (sbLocked()) return true;
  const host = $('#partsband'), raw = xToBeat(e.clientX, host), b = e.metaKey || e.ctrlKey ? Math.round(raw * 1000) / 1000 : snapGrid(raw), cuts = sbCuts(k);
  if (sbCutAt(cuts, b) < 0) { const prev = cuts.filter((c) => c.b < b).pop(), nx = { b, n: (prev && prev.n) || sbNames(k)[0] || '', by: 'andy' }; if (k === 'drm') nx.l = (prev && prev.l) || 'A';
    if (!prev || (!prev.n && !cuts.some((c) => c.b > b))) cuts.push({ b: b + barLen() * 4, n: '', by: 'andy' });  // in empty space: a 4-bar block
    cuts.push(nx); cuts.sort((p, q) => p.b - q.b); sbSave(k, cuts); }
  sbPick(k, b); sbNameRow(k, b, e.clientX, host.getBoundingClientRect().bottom); return true; }
function sbNames(k) { if (k === 'drm') return (SB.drm && SB.drm.names) || []; if (k === 'vox') return ['Male', 'Female', 'Group'];
  const x = sbBlocks('ton').find((y) => S.sbPick && Math.abs(y.b0 - S.sbPick.b) < 1e-3); return (x && x.guesses) || []; }
// rename the block starting at b. Drums: every block with the same groove and letter changes too (Andy 21:39 Dec 16)
function sbRename(k, b, n, l) { if (sbLocked()) return; const cuts = sbCuts(k), i = sbCutAt(cuts, b); if (i < 0) return; const was = cuts[i];
  const same = (c) => k === 'drm' && was.n && c.n === was.n && (c.l || 'A') === (was.l || 'A');
  sbSave(k, cuts.map((c, j) => (j === i || (l === undefined && same(c)) ? { ...c, n, by: 'andy', ...(k === 'drm' ? { l: l || c.l || 'A' } : {}) } : c))); }
function sbNameRow(k, b, x, y) { let el = $('#namerow'); if (!el) { el = document.createElement('div'); el.id = 'namerow'; document.body.appendChild(el); }
  const ns = sbNames(k), cur = (sbCuts(k)[sbCutAt(sbCuts(k), b)] || {}).n;
  el.innerHTML = ns.map((n, i) => `<button data-i="${i}" class="${n === cur ? 'on' : ''}" style="border-left:4px solid ${SBCOL[k]}">${esc(n)}</button>`).join('') + (k === 'ton' ? '<button data-i="t">Type…</button>' : '');
  el.style.display = 'flex'; el.style.left = Math.max(8, Math.min(x - 20, innerWidth - el.offsetWidth - 8)) + 'px'; el.style.top = (y + 4) + 'px';
  const close = () => { el.style.display = 'none'; document.removeEventListener('keydown', key, true); document.removeEventListener('pointerdown', out, true); };
  const key = (q) => { if (q.key === 'Escape' || q.key === 'Enter') { q.preventDefault(); q.stopImmediatePropagation(); close(); } };
  const out = (p) => { if (!el.contains(p.target)) close(); };
  el.onclick = (c) => { const bt = c.target.closest('button[data-i]'); if (!bt) return; close();
    if (bt.dataset.i === 't') { const v = prompt('Chord (e.g. Am7, F#, Bbmaj7):', cur || ''); if (v && v.trim()) sbRename(k, b, v.trim()); return; }
    sbRename(k, b, ns[+bt.dataset.i], k === 'drm' ? undefined : undefined); };
  setTimeout(() => { document.addEventListener('keydown', key, true); document.addEventListener('pointerdown', out, true); }, 0); }

// ---- keys: ← → nudge, Delete, ⌘Z ----
function sbNudge(d) { const p = sbPicked(); if (!p || sbLocked()) return true; const cuts = sbCuts(p.k), i = sbCutAt(cuts, p.b); if (i < 0) return true;
  const b = Math.round((p.b + d) * 1000) / 1000, lo = i > 0 ? cuts[i - 1].b : -1e9, hi = i + 1 < cuts.length ? cuts[i + 1].b : Infinity;
  if (b <= lo + 0.01 || b >= hi - 0.01) { toast("It can't pass the next start.", 1200); return true; }
  sbSave(p.k, cuts.map((c, j) => (j === i ? { ...c, b, by: 'andy' } : c))); S.sbPick.b = b; S.cursor = b; if (S.playing) play(null, secAt(b)); updateHdr(); toast(`Now starts at ${fmtBeat(b)}`, 900); return true; }
function sbRemove() { const p = sbPicked(); if (!p) return false; if (sbLocked()) return true; const cuts = sbCuts(p.k), i = sbCutAt(cuts, p.b); if (i < 0) return true;
  if (cuts[i].n) { const lab = cuts[i].n; sbSave(p.k, cuts.map((c, j) => (j === i ? { ...c, n: '', by: 'andy' } : c))); S.sel = 'cursor'; S.sbPick = null; S.selRange = null; updateHdr(); toast(`Removed ${lab}: nothing set there now`, 2000); return true; }
  return true; }
addEventListener('keydown', (e) => { if (!S.info || e.target.matches('input,select,textarea')) return;
  if ((e.metaKey || e.ctrlKey) && (e.key === 'z' || e.key === 'Z') && !e.shiftKey && stemBarKind() && sbUndo()) { e.preventDefault(); e.stopImmediatePropagation(); return; }
  if (!sbPicked()) return;
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); e.stopImmediatePropagation(); sbNudge((e.key === 'ArrowLeft' ? -1 : 1) * (e.shiftKey ? 1 : barLen())); }
  else if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); e.stopImmediatePropagation(); sbRemove(); }
}, true);

// ---- right-click: names, start a new one here, remove, back to Scan's ----
function sbMenu(e, k) { const el = e.target.closest('.sb'), host = $('#partsband'), at = snapGrid(xToBeat(e.clientX, host)), v = sbBlocks(k), x = el ? v[+el.dataset.i] : null;
  const rel = S.song, draft = laneDraft(), sec = x ? sbSection(k, x.b0) : null, items = [];
  const newHere = ['Start a new one here', () => sbDbl({ preventDefault() {}, clientX: e.clientX, metaKey: false, ctrlKey: false })];
  const reset = SB[k] && SB[k].cuts ? [null, ["Back to Scan's blocks", () => { if (sbLocked()) return; sbUndoPush(k); api('/api/song/lane-cuts', { rel, stem: k, cuts: null, draft }).then((r) => { if (SB[k]) SB[k].cuts = null; sbPut(k, rel, r); }).catch((er) => toast(er.message, 2000)); }]] : [];
  if (!x) { showCtx([newHere].concat(reset), e); return true; }
  sbPick(k, x.b0);
  if (k === 'ton') { items.push([`<b>${esc(x.chord)}</b> at ${fmtBeat(x.b0)} is a…`, () => {}]); (x.guesses || []).forEach((c) => items.push([ic(c === x.chord ? 'dot' : 'circle', 12) + ' ' + esc(c), () => sbRename(k, x.b0, c)]));
    items.push(['Type another chord…', () => { const c = prompt('Chord (e.g. Am7, F#, Bbmaj7):', x.chord); if (c && c.trim()) sbRename(k, x.b0, c.trim()); }]); }
  if (k === 'drm') { items.push([`<b>${esc(x.label)}</b> is a… <span class="mut">(blocks with the same groove change too)</span>`, () => {}]); sbNames(k).forEach((n) => items.push([ic(n === x.name ? 'dot' : 'circle', 12) + ' ' + esc(n), () => sbRename(k, x.b0, n)]));
    items.push(null, ['Letter: ' + ['A', 'B', 'C', 'D'].map((l) => (l === x.letter ? `<b>${l}</b>` : l)).join(' '), () => {}]); ['A', 'B', 'C', 'D'].filter((l) => l !== x.letter).forEach((l) => items.push([`${esc(x.name)} ${l} <span class="mut">(only this block)</span>`, () => sbRename(k, x.b0, x.name, l)])); }
  if (k === 'vox') { items.push([`<b>${esc(x.label)}</b> is…`, () => {}]); sbNames(k).forEach((n) => items.push([ic(n === x.label ? 'dot' : 'circle', 12) + ' ' + esc(n), () => sbRename(k, x.b0, n)])); }
  items.push(null, newHere, [`Remove ${esc(sbLab(k, x))}`, () => { sbPick(k, x.b0); sbRemove(); }]);
  if (!draft && sec && !sbOk(k, sec.b0)) items.push(null, [`✓ ${esc(sec.name || 'This section')} is right`, () => api('/api/song/lane-section', { rel, stem: k, b0: sec.b0, draft: false }).then((r) => sbPut(k, rel, r)).catch((er) => toast(er.message, 2000))]);
  showCtx(items.concat(reset), e); return true; }
