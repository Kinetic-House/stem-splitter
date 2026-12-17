'use strict';
// ---------- Song rack: the open song's 4x4 pads, and each stem's Live settings ----------
// Andy 2026-12-16 03:09-04:34 (thread "Export each song as a Drum Rack", mockup export-panel-v21, "ok build this"):
// - The right panel's bottom half is the open song's rack: 16 exact-square pads in Live's order (bottom left = pad 1).
// - This song | Default: each song has its own layout; songs without one follow the Default.
// - Drag a part from the waveform's part strip onto a pad. A pad holds up to 4 slots: a part name ("Chorus" = every
//   Chorus), one repeat ("Chorus 2") or "Fills". Right-click a pad to move, remove or add slots.
// - The corner "1/3 ›" steps through the pad's repeats (only when it has more than one).
// - Click a pad to play its part, click again to stop (like Space, for that part); a key (z x c v ...) plays while held.
//   Z X C V / A S D F / Q W E R play the bottom three rows too (not while learning: Learn keeps its own keys).
// - Right-click a stem icon: Volume, High-pass, Warp, Play (Gate/Trigger) and Priority stem for that stem in Live.
//   No knobs in the app; the exported racks get a section knob (more than 1 repeat) and a Stems knob.
// The server writes the racks (app/rack.py).
const RK_PADS = 16, RK_SLOTS = 4;
const RK_KEYS = ['z', 'x', 'c', 'v', 'a', 's', 'd', 'f', 'q', 'w', 'e', 'r'];
const RK_STEMS = ['ful', 'drm', 'ton', 'vox'];
const RK_WARP = ['Beats', 'Tones', 'Texture', 'Re-Pitch', 'Complex', 'Complex Pro'];
const RK_COL = Object.assign({}, typeof PARTC !== 'undefined' ? PARTC : {}, { Intro: '#a6a6a6', Outro: '#a6a6a6', Fills: '#f0474f', Break: '#8c8c8c' });
S.rk = null; S.rkView = 'song'; S.rkCyc = {};

async function rkLoad(force) {
  const rel = S.song || null;
  if (!rel) { S.rk = null; return rkRender(); }
  if (!force && S.rk && S.rk.rel === rel) return rkRender();
  try { const r = await api('/api/rack', { rel }); if ((S.song || null) !== rel) return; S.rk = Object.assign(r, { rel }); S.rkCyc = {}; if (r.export) S.rkExp = r.export; }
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
  const menu = !S.rk || def ? '' : rpMore([['setdef', 'Set as default', 'Songs without their own layout start from this one']].concat(S.rk.own ? [['reset', 'Reset to default', 'Drop this song\'s own layout: it follows the Default again']] : []), 'rk');
  const head = `<div class="rkhd"><span class="rkt">Song rack</span><span style="flex:1"></span>
    <span class="seg rkseg"><button data-rkv="song" class="${def ? '' : 'on'}" aria-pressed="${!def}">This song</button><button data-rkv="default" class="${def ? 'on' : ''}" aria-pressed="${def}" title="Songs without their own layout use the Default">Default</button></span>${menu}</div>`;
  if (!rack) { const h = head + `<div class="rkempty">${S.song ? 'Loading…' : 'Open a song to build its rack'}</div>`; if (el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; } return; }
  const order = [12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3];
  const pads = order.map((i) => {
    const slots = rack.pads[i] || [], reps = rkResolve(slots, parts), n = reps.length, c = Math.min(S.rkCyc[i] || 0, Math.max(0, n - 1));
    const title = rkTitle(slots, reps), col = RK_COL[rkType(reps.length ? reps[0].lb : slots[0] || '')] || '#9a9a9a';
    const cls = !slots.length ? 'off' : !n ? 'miss' : '', on = S.rkLit === i && S.playing ? ' lit' : '', key = RK_KEYS[i] ? RK_KEYS[i].toUpperCase() : '';
    const tip = !slots.length ? `Pad ${i + 1}: empty. Drag a part here from the part strip` : !n ? `${title}: not in this song (right-click to change)` : `${reps.map((r) => r.lb).join(', ')} · click to play/stop${key ? ` (hold ${key})` : ''} · right-click: change`;
    return `<div class="rkpad ${cls}${on}" data-pad="${i}" title="${esc(tip)}" style="${n ? `background:${col}` : ''}">${n > 1 ? `<button class="rkcy" data-cy="${i}" title="Next repeat (${esc(reps[c].lb)} now)">${c + 1}/${n} ›</button>` : ''}<b>${esc(n ? (n > 1 ? reps[c].lb : title) : title)}</b></div>`;
  }).join('');
  const h = head + `<div class="rkwrap"><div class="rkgrid">${pads}</div></div>`;
  if (el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; }
  rkFit();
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
function rkSave() {
  const rack = rkCur(); if (!S.rk || !rack) return; const rel = S.rk.rel, def = S.rkView === 'default';
  if (!def) S.rk.own = true; else if (!S.rk.own) S.rk.rack = JSON.parse(JSON.stringify(rack));
  clearTimeout(rkSaveT); rkSaveT = setTimeout(async () => {
    try { const r = await api('/api/rack/save', def ? { rel, rack, default: true } : { rel, rack }); if (S.rk && S.rk.rel === rel && r && r.default) { S.rk.default = r.default; if (!def) S.rk.own = r.own; } }
    catch (x) { toast('Rack not saved: ' + x.message, 4000); } }, 250);
  rkRender();
}
function rkAddSlot(i, lb) {
  const rack = rkCur(); if (!rack) return false; const sl = rack.pads[i] = rack.pads[i] || [];
  if (sl.includes(lb)) return toast(`${lb} is already on that pad.`, 1400), false;
  if (sl.length >= RK_SLOTS) return toast(`A pad holds up to ${RK_SLOTS} parts. Right-click it to make room.`, 2200), false;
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
  S.rkLit = i; S.cursor = r.b; play(null, Math.max(0, secAt(r.b))); rkRender();
}
function rkRelease(i) { if (S.rkLit !== i) return; S.rkLit = null; if (S.playing) stop(); rkRender(); if (typeof draw === 'function' && S.full) draw(); }
document.addEventListener('pointerdown', (e) => {
  const cy = e.target.closest && e.target.closest('#rpbot .rkcy'); if (cy) return;
  const p = e.target.closest && e.target.closest('#rpbot .rkpad'); if (!p || e.button !== 0) return; e.preventDefault();
  // Andy 05:08 Dec 16: a mouse/trackpad click TOGGLES the pad (like Space, but for that part); keys still play while held
  const i = +p.dataset.pad; if (S.rkLit === i && S.playing) rkRelease(i); else rkPlay(i);
});
document.addEventListener('click', (e) => {
  const cy = e.target.closest && e.target.closest('#rpbot .rkcy'); if (cy) { const i = +cy.dataset.cy, n = rkResolve(rkCur().pads[i], rkParts()).length; S.rkCyc[i] = ((S.rkCyc[i] || 0) + 1) % Math.max(1, n); return rkRender(); }
  const v = e.target.closest && e.target.closest('#rpbot [data-rkv]'); if (v) { S.rkView = v.dataset.rkv; S.rkCyc = {}; return rkRender(); }
  const a = e.target.closest && e.target.closest('#rpbot [data-rk]'); if (!a || !S.rk) return;
  if (a.dataset.rk === 'setdef') { S.rk.default = JSON.parse(JSON.stringify(S.rk.rack)); api('/api/rack/save', { rel: S.rk.rel, rack: S.rk.default, default: true }).then(() => toast('This layout is the Default now: songs without their own use it.', 2500)).catch((x) => toast(x.message, 4000)); return rkRender(); }
  if (a.dataset.rk === 'reset') { if (!confirm('Drop this song\'s own pad layout and stem settings? It follows the Default again.')) return;
    api('/api/rack/save', { rel: S.rk.rel, reset: true }).then((r) => { if (S.rk && r.rack) { S.rk.rack = r.rack; S.rk.own = false; S.rkCyc = {}; rkRender(); } }).catch((x) => toast(x.message, 4000)); }
});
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
  showCtx(items, e);
});
// keys: Z X C V (pads 1-4), A S D F (5-8), Q W E R (9-12); not while learning or typing
const rkHeld = new Set();
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.repeat || S.tab === 'learn' || !S.rk || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  const i = RK_KEYS.indexOf(e.key.toLowerCase()); if (i < 0) return; e.preventDefault(); e.stopImmediatePropagation(); rkHeld.add(e.key.toLowerCase()); rkPlay(i);
}, true);
addEventListener('keyup', (e) => { const k = e.key.toLowerCase(); if (!rkHeld.has(k)) return; rkHeld.delete(k); rkRelease(RK_KEYS.indexOf(k)); }, true);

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
  el.style.left = (b.right + 4) + 'px'; el.style.top = Math.max(8, Math.min(innerHeight - el.offsetHeight - 8, b.top)) + 'px';
  const set = (t) => { const k = t.dataset.rs; if (!k) return; st[k] = k === 'prio' ? t.checked : k === 'vol' || k === 'hp' ? +t.value : t.value;
    const i = t.parentElement.querySelector('i'); if (i) i.textContent = k === 'vol' ? `${st.vol} dB` : hp(st.hp); };
  el.oninput = (ev) => set(ev.target); el.onchange = (ev) => { set(ev.target); rkSave(); };
  return true;
}
function rkStemClose() { const el = $('#rkstem'); if (el) el.style.display = 'none'; }
document.addEventListener('contextmenu', (e) => {
  const row = e.target.closest && e.target.closest('#stemcol .stem'); if (!row) return;
  if (rkStemMenu(row.dataset.clip, row)) { e.preventDefault(); e.stopPropagation(); }
}, true);
document.addEventListener('pointerdown', (e) => { if (!e.target.closest || !e.target.closest('#rkstem')) rkStemClose(); }, true);
addEventListener('keydown', (e) => { if (e.key === 'Escape') rkStemClose(); });
