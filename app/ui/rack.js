'use strict';
// ---------- Song rack: the open song's 4x4 pads, and each stem's Live settings ----------
// Andy 2026-12-16 03:09-04:34 (thread "Export each song as a Drum Rack", mockup export-panel-v21, "ok build this"):
// - The right panel's bottom half is the open song's rack: 16 exact-square pads in Live's order (bottom left = pad 1).
// - Each song has its own layout; songs without one follow the Default (Preferences > Song rack: Use this song's pad layout for all songs / Put this song back on the shared layout).
// - Drag a part from the waveform's part strip onto a pad. A pad holds up to 4 slots: a part name ("Chorus" = every
//   Chorus), one repeat ("Chorus 2") or "Fills". Right-click a pad to move, remove or add slots.
// - The corner "1/3 ›" steps through the pad's repeats (only when it has more than one).
// - Click a pad to play its part, click again to stop (like Space, for that part); a key (z x c v ...) plays while held.
//   Z X C V / A S D F / · W E R play the bottom three rows too; Q is the warp key (Andy Jan 2 2027), so pad 9 is click only (not while learning: Learn keeps its own keys).
// - Right-click a stem icon: Volume, High-pass, Warp, Play (Gate/Trigger) and Priority stem for that stem in Live.
//   The exported racks get a section knob (more than 1 repeat) and a Stems knob. No knobs on screen: Push 2 turns them
//   (Andy 2026-12-17: the pads on the Push with the two knobs as in Live), and pads play through them (Stems 0 = Full).
// The server writes the racks (app/rack.py).
const RK_SLOTS = 4;
const RK_KEYS = ['z', 'x', 'c', 'v', 'a', 's', 'd', 'f', '', 'w', 'e', 'r'];
const RK_STEMS = ['ful', 'drm', 'ton', 'vox'];
const RK_WARP = ['Beats', 'Tones', 'Texture', 'Re-Pitch', 'Complex', 'Complex Pro'];
const RK_COL = Object.assign({}, PARTC, { Fills: padColour('Fills') });  // the same colours as the parts bar (was grey Intro/Outro, red Fills: walkthrough Dec 24 #4)
S.rk = null; S.rkView = 'song'; S.rkCyc = {}; S.rkKnob = {}; S.rkPick = null;

async function rkLoad(force) {
  const rel = S.song || null;
  if (!rel) { S.rk = null; return rkRender(); }
  if (!force && S.rk && S.rk.rel === rel) return rkRender();
  try { const r = await api('/api/rack', { rel }); if ((S.song || null) !== rel) return; S.rk = Object.assign(r, { rel }); rkKeepGood(); S.rkCyc = {}; S.rkKnob = {}; S.rkPick = null; if (r.export) S.rkExp = r.export; }
  catch (x) { S.rk = null; }
  rkRender();
}
const rkCur = () => (S.rk ? (S.rkView === 'default' ? S.rk.default : S.rk.rack) : null);
// this song's parts in song order, named as the part strip names them, then its fills
function rkParts() {
  if (!S.info) return [];
  const ps = partsNow().filter((p) => p.name), labs = partLabels(ps), out = ps.map((p, i) => ({ lb: labs[i], nm: p.name, b: p.b }));
  const fs = (typeof fillsNow === 'function' ? fillsNow() : []).filter((f) => !f.removed && f.t).sort((a, b) => a.t[0] - b.t[0]);
  fs.forEach((f, i) => out.push({ lb: 'Fill ' + (i + 1), nm: 'Fills', b: S.warp ? beatAt(+f.t[0]) : null }));
  return out;
}
function rkResolve(slots, parts) {  // a pad's repeats in this song (same rules as rack.py)
  const names = new Set(parts.map((p) => p.nm)), got = [];
  for (const s of slots || []) for (const p of names.has(s) ? parts.filter((q) => q.nm === s) : parts.filter((q) => q.lb === s)) if (!got.includes(p)) got.push(p);
  return got;
}
const rkType = (lb) => String(lb).replace(/ \d+$/, '');
function rkTitle(slots, reps) { const t = []; for (const x of reps.length ? reps.map((r) => r.lb) : slots) { const k = rkType(x); if (!t.includes(k)) t.push(k); } return t.join(' / '); }

function rkRender() {
  const el = $('#rpbot'); if (!el) return;
  const rack = rkCur(), parts = rkParts(), def = S.rkView === 'default';
  // Andy 16:43 Dec 17: no "Song rack" label and no ⋯ here: the song's save icon and name sit on the left of the joined
  // bar (shell.js sbIntoRack), the pad-layout choices moved to Preferences > Song rack
  const head = `<div class="rkhd"><span id="rksong"></span>${RES.switchHtml()}</div>`;  // Waveform | Results at the pads header's right end (Andy 17:19 Dec 17)
  if (!rack) { const h = head + `<div class="rkempty">${S.song ? 'Loading…' : 'Open a song to build its rack'}</div>`; if (el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; } return; }
  const order = [12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3];
  const pads = order.map((i) => {
    const slots = rack.pads[i] || [], reps = rkResolve(slots, parts), n = reps.length, c = Math.min(S.rkCyc[i] || 0, Math.max(0, n - 1));
    const title = rkTitle(slots, reps), col = RK_COL[rkType(reps.length ? reps[0].lb : slots[0] || '')] || '#9a9a9a';
    const cls = !slots.length ? 'off' : !n ? 'miss' : '', on = S.rkLit === i && S.playing ? ' lit' : '', key = RK_KEYS[i] ? RK_KEYS[i].toUpperCase() : '';
    const tip = !slots.length ? `Pad ${i + 1}: empty\nDrag a part here from the part strip` : !n ? `${title}: not in this song\nRight-click: change it` : `${reps.map((r) => r.lb).join(', ')} pad\nClick: play or stop${key ? ` (hold ${key})` : ''}\nRight-click: change it`;
    const vs = n ? rkVsScan(reps) : null, vc = vs ? ` sc${vs.s}` : '', vt = vs ? ` · ${vs.tip}` : '';
    return `<div class="rkpad ${cls}${on}${vc}" data-pad="${i}" title="${esc(tip + vt)}" style="${n ? `background:${col}` : ''}">${vs && vs.s === 'fix' ? `<small class="rkscan">Scan: ${esc(vs.scan)}</small>` : ''}${n > 1 ? `<button class="rkcy" data-cy="${i}" title="Repeat: ${esc(reps[c].lb)}\nClick: next repeat">${c + 1}/${n} ›</button>` : ''}<b>${esc(rkShort(n ? (n > 1 ? reps[c].lb : title) : title))}</b></div>`;
  }).join('');
  const h = head + `<div class="rkwrap"><div class="rkgrid">${pads}</div></div>`;
  if (el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; }
  rkFit(); if (typeof PUSH !== 'undefined') PUSH.leds();
}
// Andy 17:22 Dec 17 (card): on Results (Tests) the pads keep his parts, marked against Scan's guess at the same spot:
// orange edge + "Scan: Chorus" where Scan guessed another part (or none), green edge where Scan was right.
// Only for songs whose parts he set; fills aren't marked.
function rkVsScan(reps) {  // reads the Parts boxes the server judged (partscore.py), so pads, Results and Scores agree
  if (!RES.marking()) return null;
  let ok = 0, fix = null;
  for (const x of reps) { if (x.b == null || x.nm === 'Fills') continue; const bx = RES.box(2, x.b); if (!bx) continue;
    if (bx.s === 'ok') ok++; else if (bx.s === 'fix' && bx.kind !== 'extra' && !fix) fix = { r: x, scan: bx.kind === 'renamed' ? (bx.scan || 'a blank') : 'nothing here' }; }
  if (fix) return { s: 'fix', scan: fix.scan, tip: `${fix.r.lb}: Scan guessed ${fix.scan}` };
  return ok ? { s: 'ok', tip: 'Scan was right' } : null;
}
function rkFit() {  // exact squares, as big as the panel allows
  const w = $('#rpbot .rkwrap'), g = $('#rpbot .rkgrid'); if (!w || !g) return;
  const cs = getComputedStyle(w), pw = w.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), ph = w.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const gap = 8, s = Math.max(30, Math.floor(Math.min(pw - 3 * gap, ph - 3 * gap) / 4));
  g.style.gridTemplateColumns = `repeat(4,${s}px)`; g.style.gridAutoRows = s + 'px';
}
addEventListener('resize', () => setTimeout(rkFit, 80));
/* Andy 06:39 Dec 16: the lower panel (waveform + Song rack) hugs the 4x4 pads at their full-width size, with little padding */
function rkLowH() { const rp = $('#rpanel'); if (!rp || !rp.clientWidth) return 0; const hd = $('#rpbot .rkhd'), s = Math.max(30, Math.floor((rp.clientWidth - 24 - 24) / 4));
  return (hd ? hd.offsetHeight : 42) + 4 * s + 3 * 8 + 4 + 12; }

let rkSaveT = null;
// the song's pads as last saved, so a failed save can put them back (Andy 01:42 Dec 25: shows at once, saved behind, put back with a pop-up)
const rkClone = (x) => (x ? JSON.parse(JSON.stringify(x)) : x);
function rkKeepGood() { if (S.rk) S.rkGood = { rel: S.rk.rel, rack: rkClone(S.rk.rack), default: rkClone(S.rk.default), own: S.rk.own }; }
function rkPutBack(rel) { const g = S.rkGood; if (!S.rk || S.rk.rel !== rel || !g || g.rel !== rel) return; S.rk.rack = rkClone(g.rack); S.rk.default = rkClone(g.default); S.rk.own = g.own; rkRender(); }
function rkSave() {
  const rack = rkCur(); if (!S.rk || !rack) return; const rel = S.rk.rel, def = S.rkView === 'default';
  if (!def) S.rk.own = true; else if (!S.rk.own) S.rk.rack = JSON.parse(JSON.stringify(rack));
  OPT_SEQ.set('rack:' + rel, (OPT_SEQ.get('rack:' + rel) || 0) + 1);  // a save still waiting here is newer than one already sent
  clearTimeout(rkSaveT); rkSaveT = setTimeout(async () => {
    const res = await optimistic('rack:' + rel, 'That pad change', () => {}, () => api0('/api/rack/save', def ? { rel, rack, default: true } : { rel, rack }), () => rkPutBack(rel));
    const r = res.r; if (res.ok && res.latest && S.rk && S.rk.rel === rel) { if (r && r.default) { S.rk.default = r.default; if (!def) S.rk.own = r.own; } rkKeepGood(); } }, 250);
  rkRender();
}
function rkAddSlot(i, lb) {
  const rack = rkCur(); if (!rack) return false; const sl = rack.pads[i] = rack.pads[i] || [];
  if (sl.includes(lb)) return toast(`${lb} is already on that pad.`, 1400), false;
  if (sl.length >= RK_SLOTS) return toast(`A pad holds up to ${RK_SLOTS} parts`, 2200, 'Right-click it to make room.'), false;
  sl.push(lb); rkSave(); toast(`${lb} → pad ${i + 1}${S.rkView === 'default' ? ' (Default)' : ''}`, 1200); return true;
}

// ----- drag a part from the part strip (core.js partBodyDrag calls these) -----
function rkPadAt(m) { const el = document.elementsFromPoint(m.clientX, m.clientY).map((t) => t.closest && t.closest('#rpbot .rkpad')).find(Boolean); return el || null; }
function rkDragHover(m) { document.body.classList.add('rkdrag'); const p = rkPadAt(m); document.querySelectorAll('#rpbot .rkpad.dropok').forEach((x) => { if (x !== p) x.classList.remove('dropok'); }); if (p) p.classList.add('dropok'); return !!p; }
function rkDropAt(m, lb) { document.body.classList.remove('rkdrag'); const p = rkPadAt(m); document.querySelectorAll('#rpbot .rkpad.dropok').forEach((x) => x.classList.remove('dropok')); if (!p) return false; rkAddSlot(+p.dataset.pad, lb); return true; }

// ----- play a pad (gate) -----
function rkPlay(i) {
  const rack = rkCur(); if (!rack || !S.full || !S.warp) return;
  const reps = rkResolve(rack.pads[i], rkParts()); if (!reps.length) return;
  const r = reps[Math.min(S.rkCyc[i] || 0, reps.length - 1)]; if (r.b == null) return;
  S.rkLit = i; S.rkPick = i; S.cursor = r.b; play(null, Math.max(0, secAt(r.b)), null, 0, rkMixFor(i)); rkRender();
}

// ----- the pad's knobs, as in the exported rack (rack.py): knob 1 picks the repeat (named by the part, only when the
// pad has more than one), the last knob is Stems. Each pad has its own knobs; both start at 0 like the export
// (Stems 0 = Full). Push 2 turns the last-hit pad's knobs, as Live's Push does with a Drum Rack pad's macros.
const RK_FADE = 18;
function rkZones(stems) {  // the Stems knob's zone per file, Full Drums Tonal Vocal left to right (rack.py zones)
  const w = RK_STEMS.map((t) => (stems[t] && stems[t].prio ? 1.5 : 1)), tot = w.reduce((a, b) => a + b, 0), e = [0];
  w.forEach((x) => e.push(e[e.length - 1] + 128 * x / tot)); const E = e.map((x) => Math.round(x)), out = {};
  RK_STEMS.forEach((t, i) => { const lo = E[i], hi = E[i + 1] - 1, pr = (k) => !!(stems[RK_STEMS[k]] || {}).prio;
    const fi = i > 0 && !pr(i) && !pr(i - 1) ? RK_FADE / 2 : 0, fo = i < 3 && !pr(i) && !pr(i + 1) ? RK_FADE / 2 : 0;
    const mn = Math.max(0, lo - fi), mx = Math.min(127, hi + fo); out[t] = [mn, mx, Math.min(mx, lo + fi), Math.max(mn, hi - fo)]; });
  return out;
}
function rkLevels(v) {  // Stems knob value -> each file's level (0..1), Live's chain fade: up across Min..CrossfadeMin, down across CrossfadeMax..Max
  const rack = rkCur(), st = (rack && rack.stems) || {}, z = rkZones(st), out = {};
  for (const t of RK_STEMS) { const [mn, mx, cmn, cmx] = z[t]; let g = v < mn || v > mx ? 0 : v < cmn ? (v - mn + 1) / (cmn - mn + 1) : v > cmx ? (mx - v + 1) / (mx - cmx + 1) : 1;
    out[t] = { g: g * Math.pow(10, (((st[t] || {}).vol ?? -12) + 12) / 20), hp: +((st[t] || {}).hp || 0) }; }  // levels relative to the rack's -12 dB default
  return out;
}
const rkK = (i) => (S.rkKnob[i] = S.rkKnob[i] || { rep: 0, stems: 0 });
const rkMixFor = (i) => rkLevels(rkK(i).stems);
function rkStemsName(v) {  // what the Stems knob is on: "Drums", or "Drums > Tonal" in a crossfade
  const lv = rkLevels(v), nm = { ful: 'Full', drm: 'Drums', ton: 'Tonal', vox: 'Vocals' }, on = RK_STEMS.filter((t) => lv[t].g > 0.001);
  return on.map((t) => nm[t]).join(' > ') || 'Off';
}
function rkKnobs(i) {  // the pad's knob names, as Live shows them
  const rack = rkCur(); if (!rack) return []; const slots = rack.pads[i] || [], reps = rkResolve(slots, rkParts());
  if (!reps.length) return []; return reps.length > 1 ? [rkTitle(slots, reps), 'Stems'] : ['Stems'];
}
function rkTurn(n, d) {  // a Push knob turned (n = 0 for knob 1), d = steps (+ right)
  if (!S.rk) return toast('Open a song first.');
  const i = S.rkPick != null ? S.rkPick : null; if (i == null) return toast('Hit a rack pad first', 1800, 'The knobs follow the last pad hit.');
  const names = rkKnobs(i), nm = names[n]; if (!nm) return;
  const k = rkK(i), reps = rkResolve(rkCur().pads[i], rkParts());
  if (nm === 'Stems') { k.stems = Math.max(0, Math.min(127, k.stems + d)); if (S.rkLit === i && S.playing) mixLevels(rkMixFor(i));
    return toast(`Pad ${i + 1} · Stems ${k.stems}: ${rkStemsName(k.stems)}`, 1200); }
  const n2 = reps.length; k.rep = Math.max(0, Math.min(127, k.rep + d)); const c = Math.min(n2 - 1, Math.floor(k.rep * n2 / 128));
  if (c !== (S.rkCyc[i] || 0)) { S.rkCyc[i] = c; rkRender(); }
  toast(`Pad ${i + 1} · ${nm}: ${reps[c].lb} (${c + 1} of ${n2})`, 1200, 'Plays on the next hit');
}
function rkRelease(i) { if (S.rkLit !== i) return; S.rkLit = null; if (S.playing) stop(); rkRender(); if (typeof draw === 'function' && S.full) draw(); }
document.addEventListener('pointerdown', (e) => {
  const cy = e.target.closest && e.target.closest('#rpbot .rkcy'); if (cy) return;
  const p = e.target.closest && e.target.closest('#rpbot .rkpad'); if (!p || e.button !== 0) return; e.preventDefault();
  // Andy 05:08 Dec 16: a mouse/trackpad click TOGGLES the pad (like Space, but for that part); keys still play while held
  const i = +p.dataset.pad; if (S.rkLit === i && S.playing) rkRelease(i); else rkPlay(i);
});
document.addEventListener('click', (e) => {
  const cy = e.target.closest && e.target.closest('#rpbot .rkcy'); if (cy) { const i = +cy.dataset.cy, n = rkResolve(rkCur().pads[i], rkParts()).length; S.rkCyc[i] = ((S.rkCyc[i] || 0) + 1) % Math.max(1, n); rkK(i).rep = Math.ceil(S.rkCyc[i] * 128 / Math.max(1, n)); return rkRender(); }
  const a = e.target.closest && e.target.closest('[data-rk]'); if (!a || !S.rk || a.disabled) return;
  if (a.dataset.rk === 'setdef') return rkSetDefault();
  if (a.dataset.rk === 'reset') return rkResetOwn();
});
function rkSetDefault() { if (!S.rk || !S.rk.rack) return; const rel = S.rk.rel, rack = rkClone(S.rk.rack);
  optimistic('rack:' + rel, 'Using this pad layout for all songs', () => { S.rk.default = rack; rkRender(); status('Pad layout used for all songs', 2500); },
    () => api0('/api/rack/save', { rel, rack, default: true }), () => rkPutBack(rel)).then((res) => { if (res.ok && res.latest && S.rk && S.rk.rel === rel) rkKeepGood(); }); }
function rkResetOwn() { if (!S.rk) return; const rel = S.rk.rel; askBox('Drop this song\'s own pad layout and stem settings?', 'Drop them', 'Enter', 'It goes back to the shared layout.').then((yes) => { if (!yes || !S.rk || S.rk.rel !== rel) return;
    api('/api/rack/save', { rel: S.rk.rel, reset: true }).then((r) => { if (S.rk && r.rack) { S.rk.rack = r.rack; S.rk.own = false; S.rkCyc = {}; rkRender(); if (typeof renderSettings === 'function') renderSettings(); } }).catch((x) => status(x.message, 4000)); }); }
document.addEventListener('contextmenu', (e) => {
  const p = e.target.closest && e.target.closest('#rpbot .rkpad'); if (!p) return; e.preventDefault();
  const i = +p.dataset.pad, rack = rkCur(); if (!rack) return; const sl = rack.pads[i] = rack.pads[i] || [], parts = rkParts();
  const items = [];
  sl.forEach((s, k) => {
    items.push([`<b>${k + 1}. ${esc(s)}</b>${rkResolve([s], parts).length ? '' : ' <span class="mut">(not in this song)</span>'}`, () => {}]);
    if (k > 0) items.push(['&nbsp;&nbsp;&nbsp;↑ Move up', () => { sl.splice(k - 1, 0, sl.splice(k, 1)[0]); rkSave(); }]);
    if (k < sl.length - 1) items.push(['&nbsp;&nbsp;&nbsp;↓ Move down', () => { sl.splice(k + 1, 0, sl.splice(k, 1)[0]); rkSave(); }]);
    items.push(['&nbsp;&nbsp;&nbsp;' + ic('trash', 12) + ' Remove', () => { sl.splice(k, 1); S.rkCyc[i] = 0; rkSave(); }]);
  });
  if (sl.length) items.push(null);
  if (sl.length < RK_SLOTS) {
    const names = [...new Set(parts.map((q) => q.nm))];
    for (const nm of names) if (!sl.includes(nm)) items.push([`+ Every ${esc(nm)}${nm === 'Fills' ? '' : ` (${parts.filter((q) => q.nm === nm).length})`}`, () => rkAddSlot(i, nm)]);
    for (const q of parts) if (!sl.includes(q.lb) && parts.filter((x) => x.nm === q.nm).length > 1) items.push([`+ ${esc(q.lb)} only`, () => rkAddSlot(i, q.lb)]);
  }
  if (sl.length) { items.push(null); items.push(['Clear pad', () => { rack.pads[i] = []; S.rkCyc[i] = 0; rkSave(); }]); }
  // the pad layout's two buttons moved here from Settings (Andy's grill Dec 23): they belong to the pads
  items.push(null);
  if (S.rk && S.rk.rack) items.push(['Use this pad layout for all songs', rkSetDefault]);
  if (S.rk && S.rk.own) items.push(['Put this song back on the shared layout', rkResetOwn]);
  showCtx(items, e);
});
// keys: Z X C V (pads 1-4), A S D F (5-8), W E R (10-12), Q warps (below); not while learning or typing
const rkHeld = new Set();
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.repeat || S.tab === 'learn' || !S.rk || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  const i = RK_KEYS.indexOf(e.key.toLowerCase()); if (i < 0) return; e.preventDefault(); e.stopImmediatePropagation(); rkHeld.add(e.key.toLowerCase()); rkPlay(i);
}, true);
addEventListener('keyup', (e) => { const k = e.key.toLowerCase(); if (!rkHeld.has(k)) return; rkHeld.delete(k); rkRelease(RK_KEYS.indexOf(k)); }, true);

// Q on any open song, not only on Check's last step (Andy 03:51 UTC Jan 2 2027: "why didnt the q work?": elsewhere it played a pad)
addEventListener('keydown', (e) => {
  if (e.key.toLowerCase() !== 'q' || e.metaKey || e.ctrlKey || e.altKey || !S.song || !S.info || S.infoRel !== S.song || !S.warp || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex' || (typeof railsOn === 'function' && railsOn())) return;
  e.preventDefault(); if (e.repeat) return; if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  quantizeWhole(e.shiftKey ? 'bar' : wholeKind());
});

// ----- right-click a stem icon: that stem's settings in Live -----
function rkStemMenu(tag, row) {
  const rack = rkCur(); if (!rack || !RK_STEMS.includes(tag)) return false;
  const st = rack.stems[tag], nm = { ful: 'Full song', drm: 'Drums', ton: 'Tonal', vox: 'Vocals' }[tag];
  let el = $('#rkstem'); if (!el) { el = document.createElement('div'); el.id = 'rkstem'; el.setAttribute('role', 'dialog'); document.body.append(el); }
  const hp = (v) => (+v ? `${v} Hz` : 'Off');
  el.dataset.tag = tag;
  el.innerHTML = `<div class="rsh" style="color:${TXTC[tag] || TAGC[tag]}">${nm}${S.rkView === 'default' ? ' <span class="mut">· Default</span>' : ''}</div>
    <label class="rsr"><span>Volume</span><input type="range" min="-40" max="6" step="0.5" value="${st.vol}" data-rs="vol"><i>${st.vol} dB</i></label>
    <label class="rsr"><span>High-pass</span><input type="range" min="0" max="1000" step="10" value="${st.hp}" data-rs="hp"><i>${hp(st.hp)}</i></label>
    <label class="rsr"><span>Warp</span><select data-rs="warp">${RK_WARP.map((w) => `<option ${st.warp === w ? 'selected' : ''}>${w}</option>`).join('')}</select></label>
    <label class="rsr"><span>Play</span><select data-rs="play">${['Gate', 'Trigger'].map((w) => `<option ${st.play === w ? 'selected' : ''}>${w}</option>`).join('')}</select></label>
    <label class="rsc"><input type="checkbox" data-rs="prio" ${st.prio ? 'checked' : ''}><span>Priority stem</span></label>`;
  const b = row.getBoundingClientRect(); el.style.display = 'block'; el.classList.remove('in'); void el.offsetWidth; el.classList.add('in');
  const w = el.offsetWidth; el.style.left = (b.right + 4 + w <= innerWidth - 8 ? b.right + 4 : Math.max(8, b.left - w - 4)) + 'px'; el.style.top = Math.max(8, Math.min(innerHeight - el.offsetHeight - 8, b.top)) + 'px';
  const set = (t) => { const k = t.dataset.rs; if (!k) return; st[k] = k === 'prio' ? t.checked : k === 'vol' || k === 'hp' ? +t.value : t.value;
    const i = t.parentElement.querySelector('i'); if (i) i.textContent = k === 'vol' ? `${st.vol} dB` : hp(st.hp); };
  el.oninput = (ev) => set(ev.target); el.onchange = (ev) => { set(ev.target); rkSave(); };
  return true;
}
function rkStemClose() { const el = $('#rkstem'); if (el) el.style.display = 'none'; }
document.addEventListener('contextmenu', (e) => {
  const row = e.target.closest && e.target.closest('#stemcol .stem:not(.gone)'); if (!row) return;
  if (rkStemMenu(row.dataset.clip, row)) { e.preventDefault(); e.stopPropagation(); }
}, true);
document.addEventListener('pointerdown', (e) => { if (!e.target.closest || !e.target.closest('#rkstem')) rkStemClose(); }, true);
addEventListener('keydown', (e) => { if (e.key === 'Escape') rkStemClose(); });

// audit pick 8 (Andy Dec 25): pads show each part type's short name (Instrumental -> Instr, from app/parttypes.py) and may
// take two lines ("Intro / Outro"), so a pad name is never cut to "Instrumen…"; the hover box keeps the full name
function rkShort(t) { return String(t || '').replace(/[A-Z][a-z]+/g, (w) => (PART_TYPES.find((p) => p.name === w) || {}).short || w); }
