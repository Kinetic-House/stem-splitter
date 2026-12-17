'use strict';
// The page is split into several script files (ui/*.js). Start-up work that needs functions from a later file waits for
// all of them with whenReady (a setTimeout 0 can run between two script files).
const whenReady = (fn) => (document.readyState === 'loading' ? addEventListener('DOMContentLoaded', fn) : setTimeout(fn, 0));
// Andy 2026-12-13: Steps back as their own labelled columns (Grid Split Drop Clips Name, like before); Tags sit last, far right
const STEPS = ['step'], STEP_COLS = ['124px'], STEPS_W = 124;  /* audit Dec 15: 96 px cut "Learn · 5 to check" */  // Andy 2026-12-15 03:34: one Step column replaces the 7 step columns  // Andy 23:03: the pipeline steps as columns
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// Andy 06:33 Dec 16: while something saves, the waveform greys out (clicks blocked) and says what's saving; a failure shows briefly
const SAVING = [];
function savingSet() { const ww = document.getElementById('wavewrap'); if (!ww) return; let o = document.getElementById('saveov');
  if (!SAVING.length) { if (o) o.remove(); return; } if (!o) { o = document.createElement('div'); o.id = 'saveov'; o.setAttribute('role', 'status'); ww.append(o); } o.textContent = SAVING[SAVING.length - 1]; }
async function withSaving(label, fn) { SAVING.push(label); savingSet();
  try { return await fn(); } catch (x) { toast(`${label.replace('…', '')} didn't work: ${x.message}`, 3000); throw x; } finally { SAVING.splice(SAVING.lastIndexOf(label), 1); savingSet(); } }
function savingWrap(name, label) { const f = globalThis[name]; if (typeof f !== 'function') return; globalThis[name] = function (...a) { const l = label(...a); return l ? withSaving(l, () => f.apply(this, a)) : f.apply(this, a); }; }
addEventListener('DOMContentLoaded', () => setTimeout(() => {
  savingWrap('saveSong', (silent, auto, noReload, draft) => (auto ? null : draft ? 'Saving this step…' : 'Saving the song…'));  // not the quiet auto-save
  savingWrap('saveGroove', () => (S.tgroove && S.tgDirty ? 'Saving the drum groove…' : null));
  savingWrap('tfKeep', () => (S.tf ? 'Saving tempo + feel, redrawing the grid…' : null));
  savingWrap('trainConfirm', () => 'Setting the song…'); }, 0));
const api = (path, body) => (body && path === '/api/song/key' ? withSaving('Saving key…', () => api0(path, body)) : api0(path, body));
const api0 = async (path, body) => {
  if (body !== undefined && body && body.rel && /^\/api\/song\/save/.test(path)) { if (rowInfo[body.rel]) rowInfo[body.rel].stale = true; delete pvInfo[body.rel]; }
  if (body !== undefined && !/^\/api\/(scan-rows|song\/save|questions\/answer|cut\/predict|sections|song\/key)/.test(path)) { for (const k in preInfo) delete preInfo[k]; for (const k in prePred) delete prePred[k]; for (const k in rowInfo) rowInfo[k].stale = true; for (const k in pvInfo) delete pvInfo[k]; } // a fix or setting may change other songs
  const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Stem-App': '1' }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: 'bad reply (' + r.status + ')' }));
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
};
let toastT = 0;
function toast(msg, ms = 4000) { if (S.partNo && !/^Intro is always/.test(msg)) return;  /* a refused part change: the caller toast stays quiet */ const t = $('#toast'); t.textContent = msg; t.style.display = 'block'; clearTimeout(toastT); ms = Math.min(ms, 3000);  /* Andy 2026-12-16: notes sit top right and fade sooner */ toastT = setTimeout(() => (t.style.display = 'none'), ms); }

// One colour table (DESIGN.md section 1): every stem, part and marker colour is a token in the :root block of app.css.
// The page uses them as var(--x); the canvas drawing and the Push LEDs read the same values here. Change a colour there, never here.
const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
const FONT = tok('font') || 'system-ui';  /* --font in app.css: the Mac's own font (Andy 2026-12-17) */
/* One look for every single-point Scan guess on the wave (Groove, Intro, Pickup, Restart, a part start, a question's other
   guess): a faint dashed ink line and the name beside it, no colour, no flag, no "?" (Andy 2026-12-17). on = the one picked. */
function guessLine(g, x, H, name, on, y0) { g.save(); g.strokeStyle = tok('ink') || '#1e1e1e'; g.lineWidth = 1; g.globalAlpha = on ? 1 : 0.6; g.setLineDash([3, 3]);
  g.beginPath(); g.moveTo(x, y0 || 0); g.lineTo(x, H); g.stroke(); g.setLineDash([]); g.globalAlpha = on ? 1 : 0.85; g.fillStyle = tok('ink') || '#1e1e1e';
  g.font = `600 10px ${FONT}`; g.fillText(name, x + 4, 37); g.restore(); }
const LABC = { drop: tok('mark-drop'), intro: tok('mark-intro'), pickup: tok('mark-pickup'), section: tok('mark-section') }; // warp marker label colours (Andy 2026-12-11)
// song parts (Andy 2026-12-13 18:23-18:58): every part start gets a named tab; the part after The One is the Section
const PART_NAMES = ['Intro', 'Verse', 'Pre', 'Chorus', 'Post', 'Bridge', 'Instrumental', 'Break'];  // Andy 2026-12-14: 8 types (old Post-chorus = Post, Build-up = Pre, Breakdown = Break, Groove A/B/C = Instrumental, Outro = Chorus)
const PARTC = Object.fromEntries(PART_NAMES.map((n) => [n, tok('part-' + n.toLowerCase())]));  /* Andy 07:23 Dec 15: neighbours far apart (Verse cyan / Pre violet, Chorus magenta / Post orange, Instrumental pale lavender / Break grey) */  // DESIGN.md §1 (ADR 0085): all read with black text, none next to a stem colour  /* Andy 08:13 Dec 16: Intro is tan (was white) so it never looks like the white picked edge */
const inkOn = (hex) => { const n = parseInt(String(hex || '#888').slice(1), 16), l = 0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255); return l < 110 ? '#fff' : '#111'; };
function partMenuItems(at) { // a part's menu: its name, move/remove its start, or start a new part on the nearest 1
  const ps = partsNow(), labs = partLabels(ps), bl = barLen(), b1 = Math.round(at / bl) * bl, items = [];
  const i = ps.reduce((acc, p, j) => (p.b <= at + 1e-6 ? j : acc), -1);
  const sw = (c) => `<span style="display:inline-block;width:9px;height:9px;margin:0 6px 0 2px;background:${c};border:1px solid #000;vertical-align:-1px"></span>`;
  if (i >= 0) { items.push([`<b>${esc(labs[i])}</b> is a…`, () => {}]);
    for (const nm of PART_NAMES) items.push([ic(ps[i].name === nm ? 'dot' : 'circle', 12) + ' ' + sw(PARTC[nm]) + nm, () => setParts(ps.map((p, j) => (j === i ? { ...p, name: nm, by: 'andy' } : p)))]);
    if (Math.abs(ps[i].b) > 0.01 || ps[i].name) items.push([ps[i].name ? `Remove ${esc(labs[i])} (leaves a blank space)` : 'Join this blank space to the part before', () => { S.sel = 'part'; S.selPart = i; removePicked(); }]);
    if (ps[i].name === 'Intro' && ps[i].b < -0.01 && introOff()) items.push(['↔ Put the Intro on a 1 (⌘Z undoes)', introFix]);  // Andy 03:00 Dec 15
    items.push(null); }
  if (!ps.some((p) => Math.abs(p.b - b1) < 0.01)) { items.push([`Start a new part here (${fmtBeat(b1)})`, () => setParts(ps.concat([{ b: b1, name: (ps[i] || {}).name || 'Verse', by: 'andy' }]))]);
    if (i >= 0 && ps[i].b !== 0) items.push([`Move the start of ${esc(labs[i])} here (${fmtBeat(b1)})`, () => setParts(ps.map((p, j) => (j === i ? { ...p, b: b1, by: 'andy' } : p)))]); }
  if (i >= 0 && S.chords && S.chords.rel === S.song) { const c = chordOf(ps[i]);  // Andy 19:38 Dec 16: right-click a part to fix its chords
    items.push([`Chords: ${c && c.letters.length ? esc(c.letters.join(' ')) : 'none heard'}${c && c.by === 'andy' ? ' (yours)' : ''} · type to fix…`, () => chordBox(ps[i].b, labs[i])]); }
  items.push(null); return items;
}
// ---- chords on each part (Andy 19:34-19:38 Dec 16: letters in the app, a part in another key shows its key) ----
function loadChords(rel) { return api('/api/song/chords', { rel }).then((r) => { if (S.song !== rel) return; S.chords = Object.assign({ rel }, r); draw(); }).catch(() => {}); }
function chordOf(p) { return S.chords && S.chords.rel === S.song ? (S.chords.parts || []).find((q) => Math.abs(q.b - p.b) < 0.01) : null; }
function chordTxt(p) { const c = chordOf(p); if (!c || !c.letters.length) return '';
  const ls = c.letters.length > 6 ? c.letters.slice(0, 6).join(' ') + ' …' : c.letters.join(' ');
  return `<span class="pch">${c.key ? ` (${esc(c.key)})` : ''} · ${esc(ls)}</span>`; }
function chordBox(b, lab) { let el = $('#chordbox'); if (!el) { el = document.createElement('div'); el.id = 'chordbox'; document.body.appendChild(el); }
  const c = chordOf({ b }) || { letters: [] }, rel = S.song;
  el.innerHTML = `<label>Chords of ${esc(lab || 'this part')}<input type="text" spellcheck="false" placeholder="e.g. Am F C G" value="${esc(c.by === 'andy' ? c.letters.join(' ') : '')}"></label><small>Type them in order, one per change. Enter saves, Esc cancels. Empty + Enter goes back to the app's.</small>`;
  const r = $('#partsband').getBoundingClientRect(); el.style.display = 'block'; el.style.left = Math.max(8, Math.min(r.left + 40, innerWidth - 340)) + 'px'; el.style.top = (r.top + 30) + 'px';
  const inp = el.querySelector('input'); inp.focus(); inp.select();
  const close = () => { el.style.display = 'none'; document.removeEventListener('pointerdown', out, true); };
  const out = (e) => { if (!el.contains(e.target)) close(); };
  document.addEventListener('pointerdown', out, true);
  inp.onkeydown = (k) => { k.stopPropagation(); if (k.key === 'Escape') { k.preventDefault(); close(); }
    if (k.key === 'Enter') { k.preventDefault(); api('/api/song/part-chords', { rel, b, chords: inp.value }).then((r2) => { close(); if (S.song !== rel) return; S.chords = Object.assign({ rel }, r2); draw(); toast(inp.value.trim() ? 'Chords saved' : "Back to the app's chords", 1000); }).catch((x) => toast(x.message, 2000)); } }; }
// ---- the parts bar follows the picked stem (Andy 21:04-21:15 UTC Dec 16) ----
// Full: parts as always. Tonal: every chord where it changes. Drums: groove name + letter per part. Vocals: Male /
// Female / Group per part. Blocks take their part's colour; where the stem is silent there is no block.
const SB = { ton: null, busy: {} };
// Andy 21:55 Dec 16: in Learn a Lane fix is a draft until the step is saved; outside Learn it saves at once
const laneDraft = () => typeof railsOn === 'function' && railsOn();
function sbPut(k, rel, r) { SB[k] = { rel, v: r.blocks, names: r.names, ok: r.ok || [], sections: r.sections || [], draft: !!r.draft }; if (S.song === rel) { draw(); if (typeof rlLaneChanged === 'function') rlLaneChanged(k); if (typeof scoreTop === 'function') scoreTop(); } return SB[k]; }
function stemBarKind() { return S.warp && ['ton', 'drm', 'vox'].includes(S.clip) ? S.clip : null; }
function stemBarLoad(k, rel = S.song) { return api('/api/song/lane', { rel, stem: k }).then((r) => sbPut(k, rel, r)); }
function stemBarData(k) { const d = SB[k]; if (d && d.rel === S.song) return d.v;
  if (!SB.busy[k + S.song]) { const rel = S.song; SB.busy[k + rel] = 1; stemBarLoad(k, rel).catch(() => {}).finally(() => { delete SB.busy[k + rel]; }); }
  return null; }
const sbOk = (k, b0) => { const d = SB[k]; return !!(d && d.rel === S.song && (d.ok || []).some((o) => Math.abs(+o - b0) < 1e-6)); };
const sbSection = (k, b) => { const d = SB[k]; return d && d.rel === S.song ? (d.sections || []).find((p) => p.b0 <= b + 1e-6 && b < p.b1 - 1e-6) || null : null; };
function partAtBeat(ps, b) { let p = null; for (const q of ps) if (q.b <= b + 1e-6) p = q; return p; }
function stemBarDraw(W) { const pb = $('#partsband'), k = stemBarKind(); if (!pb) return; pb.classList.toggle('stembar', !!k); if (!k) return;
  pb.querySelectorAll('.pt').forEach((el) => el.remove()); const v = stemBarData(k), ps = partsNow(); if (!v) return;
  let h = ''; v.forEach((x, i) => { const a = beatToX(x.b0, W), z = beatToX(x.b1, W); if (z < 0 || a > W) return; const p = partAtBeat(ps, x.b0), w = Math.max(2, Math.round(z - a));
    const lab = k === 'ton' ? x.chord : x.label, guess = x.by !== 'andy'  /* chords too: every stem's Scan guesses share the one guess look (Andy 2026-12-17) */, sec = sbSection(k, x.b0), done = !!(sec && sbOk(k, sec.b0));
    h += `<span class="sb${x.by === 'andy' ? ' mine' : ''}${guess && !done ? ' guess' : ''}${done ? ' done' : ''}" data-i="${i}" title="${esc(lab)}${x.by === 'andy' ? ` (yours${x.app && x.app !== lab ? `, the Scan said ${esc(x.app)}` : ''})` : guess ? ' (the app\'s guess)' : ''}${done ? ' · section checked' : ''} · right-click to ${k === 'vox' ? 'switch Male / Female / Group' : 'change'}" style="left:${Math.round(a)}px;width:${w}px;background:${p && p.name ? PARTC[p.name] || '#ccc' : '#bbb'}">${w >= 14 ? esc(lab) : ''}</span>`; });
  pb.insertAdjacentHTML('afterbegin', h); }
function stemBarMenu(e) { const k = stemBarKind(); if (!k) return false; const el = e.target.closest('.sb'); if (!el) return true; const v = stemBarData(k); const x = v && v[+el.dataset.i]; if (!x) return true;
  const rel = S.song, draft = laneDraft(), sec = sbSection(k, x.b0);
  const secItem = () => (!draft && sec && !sbOk(k, sec.b0) ? [null, [`✓ ${esc(sec.name || 'This section')} is right`, () => api('/api/song/lane-section', { rel, stem: k, b0: sec.b0, draft: false }).then((r) => sbPut(k, rel, r)).catch((er) => toast(er.message, 2000))]] : []);
  if (k === 'ton') { const set = (c) => api('/api/song/chord-block', { rel, b0: x.b0, b1: x.b1, chord: c, draft }).then((r) => sbPut('ton', rel, r)).catch((er) => toast(er.message, 2000));
    const items = [[`<b>${esc(x.chord)}</b> at ${fmtBeat(x.b0)} is a…`, () => {}]].concat(x.guesses.map((c) => [ic(c === x.chord ? 'dot' : 'circle', 12) + ' ' + esc(c), () => set(c)]));
    items.push([`Type another chord…`, () => { const c = prompt('Chord (e.g. Am7, F#, Bbmaj7):', x.chord); if (c && c.trim()) set(c.trim()); }]);
    if (x.by === 'andy') items.push(null, ["Back to the app's chord", () => set(null)]);
    showCtx(items.concat(secItem()), e); }
  if (k === 'drm') { const set = (n) => api('/api/song/lane-fix', { rel, stem: 'drm', b0: x.b0, name: n, draft }).then((r) => sbPut('drm', rel, r)).catch((er) => toast(er.message, 2000));
    const items = [[`<b>${esc(x.label)}</b> is a… <span class="mut">(parts with the same beat change too)</span>`, () => {}]].concat((SB.drm.names || []).map((n) => [ic(n === x.name ? 'dot' : 'circle', 12) + ' ' + esc(n), () => set(n)]));
    if (x.by === 'andy') items.push(null, ["Back to the app's guess", () => set(null)]);
    showCtx(items.concat(secItem()), e); }
  if (k === 'vox') { api('/api/song/lane-fix', { rel, stem: 'vox', b0: x.b0, draft }).then((r) => { sbPut('vox', rel, r); const y = r.blocks.find((q) => q.b0 === x.b0); if (y) toast(y.label, 700); }).catch((er) => toast(er.message, 2000)); }
  return true; }
function showCtx(items, e) { while (items.length && !items[items.length - 1]) items.pop(); const mnu = $('#ctx'); mnu.innerHTML = items.map((it, i) => it ? `<button data-i="${i}">${it[0]}</button>` : '<hr>').join('');
  mnu.style.display = 'block'; mnu.style.left = Math.min(e.clientX, innerWidth - 240) + 'px'; mnu.style.top = Math.max(4, Math.min(e.clientY, innerHeight - mnu.offsetHeight - 8)) + 'px';
  mnu.onclick = (ev) => { const b = ev.target.closest('button'); if (!b) return; mnu.style.display = 'none'; items[+b.dataset.i][1](); }; }
function partsNow() { const p = (S.edit && S.edit.parts) || (S.info && S.info.mark && S.info.mark.parts) || []; return p.slice().sort((a, b) => a.b - b.b); }
// Andy 2026-12-13 18:00 local: no separate Intro marker; the Intro PART's start is the Intro (clip "From: Intro", grid pin,
// Intro? question). An Intro part before The One sets it; no such part = no Intro.
function syncIntro(ps) { return;  // Andy 07:36 Dec 16: the Intro part no longer writes an Intro mark (clips start from sections; old intro_time stays as training data)
  if (!S.warp) return; const ip = ps.find((p) => p.name === 'Intro' && p.b < 0.01), m = M();  // Andy 06:34 Dec 16: an Intro ON the Groove counts (a part that starts on the beat)
  if (ip) { const t = +secAt(ip.b).toFixed(4); if (m.intro_time == null || m.intro === 'none' || m.intro === 'pickup' || Math.abs(+m.intro_time - t) > 0.005) { S.edit.intro = 'downbeat'; S.edit.intro_time = t; } }
  else if (m.intro && m.intro !== 'none' && m.intro !== 'pickup' && m.intro_time != null) { S.edit.intro = 'none'; S.edit.intro_time = null; } }
/* Andy 21:15: stem icons on each part: lit = that stem starts at this part; click to tick/untick (replaces the Start/End rows) */
/* DESIGN.md §5: stem icons (waveform, drum, keyboard, mic), see-through, at the right edge of parts / loops / fills blocks */
const STEM_SVG = { ful: IC.ful, drm: IC.drm, ton: IC.ton, vox: IC.vox };  // Lucide: audio-lines, snare with sticks, music, mic (Andy 2026-12-17: simpler)
function stemIcon(t, cls, title, data) { return `<i class="si ${cls}" ${data || ''} title="${esc(title || t)}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${STEM_SVG[t] || ''}</svg></i>`; }
function stemIcons(lit, mk) { const tags = ['ful', 'drm', 'ton', 'vox'].filter((t) => clipTags().includes(t)); return '<span class="sis">' + tags.map((t) => { const on = lit.has(t), d = mk(t, on); return d === null ? '' : stemIcon(t, on ? 'on' : 'ghost', d.title, d.data); }).join('') + '</span>'; }
function partAt(b) { const ps = partsNow(); let k = -1; ps.forEach((p, i) => { if (p.b <= b + 0.01) k = i; }); return k; }
function partAfter(b) { const ps = partsNow(); return ps.findIndex((p) => p.b >= b - 0.01); }
/* loops with the same start and length are one block; the icons say which stems it is cut from */
function bandItems() { const ps = partsNow(), labs = partLabels(ps), out = { loops: [], fills: [] }, col = (k) => (k >= 0 ? PARTC[ps[k].name] : null) || '#a0a0a0';
  const bl = barLen(), groups = {};
  loopsNow().forEach((l, i) => { const k = l.b + ':' + (+l.bars || 8); (groups[k] = groups[k] || { kind: 'loop', idx: [], b0: +l.b, b1: +l.b + bl * (+l.bars || 8), stems: new Set(), part: l.part }).idx.push(i); groups[k].stems.add(l.stem || 'ful'); });
  const secs = []; for (const g of Object.values(groups)) { const k = partAt(g.b0); g.c = col(k); g.label = g.part || (k >= 0 ? labs[k] : 'Loop'); g.id = 'L' + g.idx[0]; out.loops.push(g); }
  for (const rg of regions()) { if (rg.id === 'secA' || rg.id === 'secB') { const k = partAt(rg.b0); secs.push({ kind: 'sec', id: rg.id, b0: rg.b0, b1: rg.b1, stems: new Set(['ton']), c: col(k), label: (k >= 0 ? labs[k] : 'Loop') + (rg.id === 'secA' ? ' · loop1' : ' · loop2'), guess: rg.guess }); }
    else if (rg.id[0] === 'f') { const k = partAfter(rg.b1); out.fills.push({ kind: 'fill', id: rg.id, b0: rg.b0, b1: rg.b1, stems: new Set(['drm']), c: col(k), label: 'Fill → ' + (k >= 0 ? labs[k] : 'end'), guess: rg.guess }); } }
  out.loops = secs.concat(out.loops);  // old loop1/loop2 sit under the part loops
  for (const k of ['loops', 'fills']) out[k] = out[k].filter((g) => g.b0 != null && g.b1 != null && isFinite(g.b0) && isFinite(g.b1));
  return out; }
/* Andy 22:13: stem icons show only where the full name fits beside them; otherwise only on hover */
const iconsFar = () => S.span > barLen() * 16;  // Andy 22:15 (card): more than 16 bars on screen = no stem icons at all; zoom in to see and tick them
const nameW = (t) => { const c = nameW.c || (nameW.c = document.createElement('canvas').getContext('2d')); c.font = `600 12px ${FONT}`; return c.measureText(t).width; };
function renderBands(W) { const lb = $('#loopband'), fb = $('#fillband'); if (!lb || !fb) return;
  const it = S.warp && S.info ? bandItems() : { loops: [], fills: [] }; S.bandItems = it;
  const blk = (g, k) => { const a = beatToX(g.b0, W), z = beatToX(g.b1, W); if (z < 0 || a > W) return '';
    const icons = stemIcons(g.stems, (t, on) => g.kind !== 'loop' ? (on ? { title: g.kind === 'fill' ? 'Fills are cut from the drums' : 'loop1/loop2 are cut from ton' } : null)
      : { title: on ? `Cut from ${t} · click to drop ${t}` : `Click: also cut this loop from ${t}`, data: `data-st="${t}"` });
    const wd = Math.max(4, Math.round(z - a)), ni = g.kind === 'loop' ? Math.max(g.stems.size, 1) : 1, vis = Math.min(z, W) - Math.max(a, 0), showI = vis > nameW(g.label) + 14 + ni * 18, padL = Math.max(4, Math.round(-a) + 4);  /* name and icons stay in view when a block runs off either side */
    return `<span class="pt${S.selRegion === g.id ? ' picked' : ''}${g.guess ? ' guess' : ''}${iconsFar() ? ' far' : showI ? '' : ' tight'}" data-k="${k}" style="left:${Math.round(a)}px;width:${wd}px;top:${g.lane * 22}px;height:22px;bottom:auto;padding-left:${padL}px;padding-right:${(showI && !iconsFar() ? ni * 18 + 6 : 4) + Math.max(0, Math.round(z) - W)}px;background:${g.c}" title="${esc(g.label)} · ${fmtBeat(g.b0)}. Click: play it. Drag: move. Edges: resize. Right-click: note or remove."><b class="fl">${esc(g.kind === 'sec' && vis < nameW(g.label) + 14 ? g.label.split(' · ').pop() : g.label)}</b>${icons.replace('<span class="sis"', `<span class="sis" style="right:${Math.max(0, Math.round(z) - W) + 3}px"`)}</span>`; };
  /* blocks that overlap (loops of different stems, or old loop1/loop2 under a part loop) stack into extra rows; the band grows to fit */
  const lanes = (list) => { const ends = []; for (const g of list.slice().sort((p, q) => p.b0 - q.b0)) { let l = ends.findIndex((e) => e <= g.b0 + 1e-6); if (l < 0) { l = ends.length; ends.push(0); } ends[l] = g.b1; g.lane = l; } return Math.max(1, ends.length); };
  lb.style.height = lanes(it.loops) * 22 + 'px'; lanes(it.fills);  // the fill band's size is set in draw (full wave height)
  const put = (el, h) => { if (el._h !== h) { el._h = h; el.innerHTML = h; } };  // only when it changed, so a block under the mouse isn't swapped mid-click
  put(lb, it.loops.map(blk).join('')); put(fb, it.fills.map(blk).join('')); }
function bandHit(e) { const el = e.target.closest('.pt'), it = S.bandItems; if (!el || !it) return null; const g = (e.currentTarget.id === 'loopband' ? it.loops : it.fills)[+el.dataset.k]; return g ? [g, el] : null; }
function bandEdge(e, el) { const r = el.getBoundingClientRect(); return e.clientX - r.left < 6 ? 0 : r.right - e.clientX < 6 ? 1 : 2; }
function moveItem(g, b0, b1) { if (g.kind === 'loop') { g.idx.forEach((i) => setRegion('L' + i, b0, b1)); return g.id; } return setRegion(g.id, b0, b1); }
function onBandDown(e) { if (e.button !== 0) return; const hit = bandHit(e); if (!hit) return; const [g, el] = hit, host = e.currentTarget, ic = e.target.closest('.si[data-st]');
  e.preventDefault(); if (ic) return toggleLoopStem(g, ic.dataset.st);
  const edge = bandEdge(e, el), loop = g.kind !== 'fill', bl = barLen(), start = xToBeat(e.clientX, host);
  // Andy 01:49: a loop must be able to start on a part that starts mid-bar: loops snap to the nearest bar line OR part start (⌘ = the grid)
  const snLoop = (b) => { if (e.metaKey || e.ctrlKey) return snapGrid(b); const c = [Math.round(b / bl) * bl, ...partsNow().filter((p) => p.name).map((p) => p.b)]; return c.reduce((x, y) => (Math.abs(y - b) < Math.abs(x - b) ? y : x)); };
  const sn = (b) => loop ? snLoop(b) : (e.metaKey || e.ctrlKey ? b : snapGrid(b)), minLen = loop ? bl : 0.25, wb = (n) => Math.max(1, Math.round(n / bl)) * bl;
  S.sel = 'rg'; S.selRegion = g.id; host.setPointerCapture(e.pointerId); let moved = false, id = g.id;
  const mv = (m) => { if (moved) creepDrag(m, mv); const b = xToBeat(m.clientX, host); let n = [g.b0, g.b1];
    if (loop) { if (edge === 0) { const a = sn(b); n = [a, a + wb(g.b1 - a)]; } else if (edge === 1) n[1] = g.b0 + wb(b - g.b0); else { const a = sn(g.b0 + b - start); n = [a, a + (g.b1 - g.b0)]; } }  // loops stay whole bars long
    else if (edge === 0) n[0] = Math.min(sn(b), g.b1 - minLen); else if (edge === 1) n[1] = Math.max(sn(b), g.b0 + minLen); else { const d = snapGrid(b - start); n = [g.b0 + d, g.b1 + d]; }
    if (Math.abs(m.clientX - e.clientX) < 3 && !moved) return; moved = true;
    id = moveItem(Object.assign({}, g, { id }), n[0], n[1]); S.selRegion = id; S.selRange = null; draw(); updateHdr(); };
  const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up);
    if (!moved) { S.selRange = [g.b0, g.b1]; S.cursor = g.b0; draw(); updateHdr(); play(null, secAt(g.b0)); } };  // a click plays just it, cycling
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); draw(); updateHdr(); }
function onBandHover(e) { if (e.buttons) return; const hit = bandHit(e); e.currentTarget.style.cursor = !hit || e.target.closest('.si') ? '' : bandEdge(e, hit[1]) < 2 ? 'ew-resize' : 'grab'; }
function toggleLoopStem(g, t) { if (g.kind !== 'loop') return; const ls = loopsNow().slice(), have = g.idx.find((i) => (ls[i].stem || 'ful') === t);
  if (have != null) { ls.splice(have, 1); setLoops(ls); if (g.idx.length === 1) S.selRegion = null; else S.selRegion = 'L' + g.idx.filter((i) => i !== have).map((i) => (i > have ? i - 1 : i))[0]; toast(`${g.label}: no ${t} loop now`, 1500); }
  else { ls.push(Object.assign({}, ls[g.idx[0]], { stem: t, by: 'andy' })); if (setLoops(ls, ls.length - 1) === false) return; toast(`${g.label}: also cut from ${t}`, 1500); }
  draw(); updateHdr(); }
// Andy 2026-12-14 06:10 (cards): move a part's start by dragging the line between two parts (snaps to the grid, ⌘ = any spot),
// or click a part to pick it and nudge with ← → (PART_NUDGE_SHIFT_BAR: plain = bar, ⇧ = beat, like the Push). Double-click the band = a new
// part on the nearest grid line with a row of names to click (or type the first letters). The first part and The One's part don't move here.
const PART_NUDGE_SHIFT_BAR = false;  // false: plain ← → = 1 bar, ⇧ = 1 beat (the Push's hold part + ◀ ▶ way)
function partUndo() { if (S.info) { const n = snapNow(); if (S.undo[S.undo.length - 1] !== n) S.undo.push(n); S.redo = []; } }  // the pointer/key auto-undo may record the same state: keep one step
// Andy 05:30-05:37 Dec 15: no parts band. The waveform is washed in each part's colour (the app's unchecked guesses much fainter, name + "?"),
// the name sits top-left, a start moves by dragging its colour line in the bottom half (or highlight + its number), double-click picks a part.
const partGuess = (p) => !!p && !(S.info && S.info.mark && S.info.mark.parts_by_andy) && p.by !== 'andy' && !(typeof isSet === 'function' && isSet());
const partEndX = (W) => (soundBeats() ? beatToX(soundBeats()[3], W) : W + 20);  // the last part ends where the sound ends
// Andy 07:45-07:51 Dec 16: each set part gets a 2 px border in its own colour around the whole part, growing inward, running up over
// the warp strip and the bar numbers. Where two parts meet there is ONE shared line: the colour of the picked part, else the part
// that's playing, else the part that starts there.
function partEdges(W) { if (!S.info || !S.warp) return []; const ps = partsNow(), set = (k) => k >= 0 && k < ps.length && ps[k].name && !partGuess(ps[k]);
  let act = S.sel === 'part' && S.selPart != null ? S.selPart : -1;
  if (act < 0 && S.playing && S.playBeat != null) ps.forEach((p, k) => { if (p.b <= S.playBeat + 1e-6) act = k; });
  const col = (k) => PARTC[ps[k].name] || '#ccc', out = [];
  ps.forEach((p, i) => { if (!set(i)) return; const a = beatToX(p.b, W), z = i + 1 < ps.length ? beatToX(ps[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return;
    const L = Math.round(a), R = Math.round(z), shared = set(i + 1);
    out.push({ L, R, c: col(i), picked: S.sel === 'part' && S.selPart === i, nextJoin: shared, join: set(i - 1), left: set(i - 1) && act === i - 1 ? col(i - 1) : col(i), right: shared ? null : col(i) }); });
  return out; }
function partBorders(g, W, H) { const es = partEdges(W); if (!es.length) return; g.save();
  for (const e of es) { g.fillStyle = e.c; g.fillRect(e.L, H - 2, e.R - e.L, 2); if (e.right) { g.fillStyle = e.right; g.fillRect(e.R - 2, 0, 2, H); } }
  for (const e of es) { g.fillStyle = e.left; g.fillRect(e.L - (e.join ? 1 : 0), 0, 2, H); }  // a shared line sits centred on the join (Andy 07:56)
  for (const e of es) if (e.picked) { const k = pickedBox(e);  /* Andy 07:59 Dec 16: picked part = white outline down its whole height, its colour line just inside */
    g.fillStyle = '#ffffff'; g.fillRect(k.l, 0, 2, H); g.fillRect(k.r, 0, 2, H); g.fillRect(k.l, H - 2, k.r - k.l + 2, 2);
    g.fillStyle = e.c; g.fillRect(k.l + 2, 0, 2, H - 2); g.fillRect(k.r - 2, 0, 2, H - 2); g.fillRect(k.l + 2, H - 4, k.r - k.l - 2, 2); }
  g.restore(); }
function pickedBox(e) { return { l: e.L - (e.join ? 1 : 0), r: e.nextJoin ? e.R - 1 : e.R - 2 }; }
function partRulerEdges(W) { let h = '', top = ''; for (const e of partEdges(W)) { h += `<i style="position:absolute;top:0;bottom:0;left:${e.L - (e.join ? 1 : 0)}px;width:2px;background:${e.left}"></i>`; if (e.right) h += `<i style="position:absolute;top:0;bottom:0;left:${e.R - 2}px;width:2px;background:${e.right}"></i>`;
    if (e.picked) { const k = pickedBox(e); for (const [x, c] of [[k.l, '#fff'], [k.r, '#fff'], [k.l + 2, e.c], [k.r - 2, e.c]]) top += `<i style="position:absolute;top:0;bottom:0;left:${x}px;width:2px;background:${c}"></i>`; } } return h + top; }  // picked outline last, on top
function partTints(g, W, H) { if (!S.info || !S.warp) return; const ps = partsNow(); g.save();
  ps.forEach((p, i) => { if (!p.name) return; const gs = partGuess(p); if (gs) return;  /* Andy 08:02 Dec 15: the app's guesses are only a small label under the warp strip, no wash */ const a = beatToX(p.b, W), z = i + 1 < ps.length ? beatToX(ps[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return;
    g.globalAlpha = gs ? 0.09 : S.sel === 'part' && S.selPart === i ? 0.3 : (typeof viewFar === 'function' && viewFar(W) ? 0.16 : 0.1);  /* Andy 08:06 Dec 16: the picked part is a stronger wash of its own colour (no lines in the waveform) */  /* Andy 2026-12-15 15:58: a faint wash (full colour lives in the strip with the part's name); zoomed out it's a little stronger (was solid, Andy 07:02) */ g.fillStyle = PARTC[p.name] || '#ccc'; g.fillRect(Math.max(0, a), WARP_LANE, Math.min(W, z) - Math.max(0, a), H - WARP_LANE);
    });  /* Andy 07:42 Dec 16: a part's start line is 2 px in the part's own colour (was 3 px near-black, too dark on a warp marker) */
  g.restore(); }
// Andy 06:28 Dec 15: each part's length, large, in a box in the bottom half of the part (just the number, Andy 06:29)
function partLens(g, W, H) { if (!S.info || !S.warp) return; const ps = partsNow(), endB = S.full ? beatAt(S.full.dur) : S.p0 + S.span; g.save();
  ps.forEach((p, i) => { if (!p.name) return; const gs = partGuess(p); if (gs) return; const e = i + 1 < ps.length ? ps[i + 1].b : endB, a = beatToX(p.b, W), z = beatToX(e, W);
    const l = Math.max(0, a), r = Math.min(W, z); if (z - a < 50) return; const n = barsBeats(e - p.b).split(' ')[0];
    /* Andy 2026-12-15 15:59 (thread "Grill the app's balance and layout"): small, at the bottom edge of the part, so the middle of the wave stays clear */
    const fs = 16, y = H - 4 - fs * 0.65;  /* Andy 08:12 Dec 16: larger bar count (was 11) */ g.font = `600 ${fs}px ${FONT}`; g.textBaseline = 'middle'; g.textAlign = 'left';  // measured in the font it's drawn in (Andy 06:53: number clipped by its box)
    const nw = g.measureText(n).width, pad = 4, bw = nw + pad * 2, tot = bw;  // Andy 06:29: just the number
    const x = Math.max(l, a) + 6; if (x + tot > r - 2 || x > W) return; g.globalAlpha = gs ? 0.35 : 1;
    g.fillStyle = 'rgba(20,20,20,.7)'; g.strokeStyle = 'rgba(255,255,255,.35)'; g.lineWidth = 1; g.beginPath(); g.roundRect(x, y - fs * 0.65, bw, fs * 1.3, 3); g.fill(); g.stroke();
    g.fillStyle = '#fff'; g.font = `600 ${fs}px ${FONT}`; g.textBaseline = 'alphabetic'; g.fillText(n, x + pad, y + fs * 0.36); });
  g.restore(); }
function pickPartAt(b) { const ps = partsNow(); let i = -1; ps.forEach((p, k) => { if (p.b <= b + 0.001) i = k; }); if (i < 0) return;
  S.sel = 'part'; S.selPart = i; S.cursor = ps[i].b;  /* Andy 08:17 Dec 15: while playing, picking a part only selects it; playback carries on */ draw(); updateHdr(); }
function partEdgeAt(e) { const el = e.target.closest('.pt'); if (!el || e.target.closest('.si[data-st]')) return -1; const r = el.getBoundingClientRect(), i = +el.dataset.pi, ps = partsNow();
  const k = e.clientX - r.left < 7 ? i : r.right - e.clientX < 7 ? i + 1 : -1;
  if (k === ps.length && ps[k - 1] && ps[k - 1].name) return k;  // Andy 06:16 Dec 16: the last part's right edge drags from its name block too
  return k >= 0 && ps[k] && Math.abs(ps[k].b) > 0.01 ? k : -1; }
/* Andy 06:16 Dec 16: a part's name block resizes from either edge (start = moves where it starts, end = moves where the next
   one starts). The edge shows a resize cursor and a white bar on that side of the block. */
function onPartsHover(e) { if (e.buttons) return; const k = S.warp && !S.locked ? partEdgeAt(e) : -1, lab = e.target.closest('.pt>b'), el = e.target.closest('.pt');
  e.currentTarget.style.cursor = k >= 0 ? 'ew-resize' : '';
  document.querySelectorAll('#partsband .pt>b.edgeL,#partsband .pt>b.edgeR').forEach((b) => { b.classList.remove('edgeL', 'edgeR'); b.style.cursor = ''; });
  if (lab && k >= 0) { lab.style.cursor = 'ew-resize'; lab.classList.add(k === +el.dataset.pi ? 'edgeL' : 'edgeR'); } }
function onPartsDown(e) { if (e.button !== 0 || !S.warp || S.locked) return; const ed = e.target.closest('.pedge'), i = ed ? +ed.dataset.pi : partEdgeAt(e); if (i < 0) return partBodyDrag(e);
  if (i >= partsNow().length) return lastEdgeDrag(e);
  const host = e.currentTarget, ps0 = partsNow(), lo = i > 0 ? ps0[i - 1].b : -1e9, hi = i + 1 < ps0.length ? ps0[i + 1].b : Infinity, lab = partLabels(ps0)[i];
  e.preventDefault(); e.stopPropagation(); host.setPointerCapture(e.pointerId); let moved = false, nb = ps0[i].b;
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 3) return; if (!moved) { partUndo(); moved = true; } else creepDrag(m, mv); S.ptDragAt = Date.now();
    const raw = xToBeat(m.clientX, host), free = m.metaKey || m.ctrlKey || (lab === 'Intro' && m.altKey), b = free ? Math.round(raw * 1000) / 1000 : ps0[i].name === 'Intro' ? Math.round(raw * 2) / 2 : snapGrid(raw);  // Andy 02:45 Dec 15: the Intro locks to a beat or &, ⌥ = fine if (b <= lo + 0.01 || b >= hi - 0.01 || Math.abs(b - nb) < 0.001) return;
    nb = b; const ps = partsNow(); setParts(ps.map((p, j) => (j === i ? { ...p, b, by: 'andy' } : p))); S.sel = 'part'; S.selPart = i; draw(); updateHdr(); };
  const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); if (moved) { S.ptDragAt = Date.now(); toast(`${lab} now starts at ${fmtBeat(nb)}`, 1200); } };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }
/* Andy 08:53 Dec 15: drag the last part's right edge: a blank space starts there (what's after it doesn't count, like any blank);
   dragged back to the end of the sound, the blank goes again */
function lastEdgeDrag(e) { const host = e.currentTarget, ps0 = partsNow().filter((p) => p.name || p !== partsNow()[partsNow().length - 1]), last = ps0[ps0.length - 1], sb = soundBeats(), endB = sb ? sb[3] : Infinity;
  e.preventDefault(); e.stopPropagation(); host.setPointerCapture(e.pointerId); let moved = false, nb = null;
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 3) return; if (!moved) { partUndo(); moved = true; } S.ptDragAt = Date.now();
    const b = snapGrid(xToBeat(m.clientX, host)); if (!last || b <= last.b + 0.01 || b === nb) return; nb = b;
    setParts(b >= endB - 0.25 ? ps0 : ps0.concat([{ b, name: '', by: 'andy' }])); S.sel = 'part'; S.selPart = ps0.length - 1; draw(); updateHdr(); };
  const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); if (moved && nb != null) { S.ptDragAt = Date.now(); toast(nb >= endB - 0.25 ? `${partLabels(ps0)[ps0.length - 1]} runs to the end` : `${partLabels(ps0)[ps0.length - 1]} now ends at ${fmtBeat(nb)}`, 1200); } };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }
// Andy 01:29-01:31: drag any part block onto another space. The spaces keep their starts and lengths; only names move.
// Onto a blank: the part moves there and leaves a blank. Onto another part: the two swap. ⌥ copies instead (the dragged part stays).
function partBodyDrag(e) { const el = e.target.closest('.pt'); if (!el || el.classList.contains('blank')) return; const i = +el.dataset.pi, host = e.currentTarget;
  let moved = false, over = null; const hl = (t) => { if (over) over.classList.remove('dropok'); over = t; if (over) over.classList.add('dropok'); };
  const under = (m) => { const b = document.elementsFromPoint(m.clientX, m.clientY).map((t) => t.closest && t.closest('#partsband .pt')).find(Boolean); return b && +b.dataset.pi !== i ? b : null; };
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 6) return; if (!moved) { moved = true; host.setPointerCapture(e.pointerId); host.style.cursor = 'grabbing'; } if (typeof rkDragHover === 'function' && rkDragHover(m)) return hl(null); hl(under(m)); };  // Andy 2026-12-16: or onto a Song rack pad
  const up = (m) => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); host.style.cursor = ''; if (!moved) return; S.ptDragAt = Date.now(); if (typeof rkDropAt === 'function' && rkDropAt(m, partLabels(partsNow())[i])) return hl(null); const t = under(m); hl(null);
    if (!t) return; const j = +t.dataset.pi, ps = partsNow(), nm = ps[i].name, was = ps[j].name, copy = m.altKey; if (nm === was) return;
    partUndo(); if (setParts(ps.map((p, k) => (k === j ? { ...p, name: nm, by: 'andy' } : k === i && !copy ? { ...p, name: was, by: 'andy' } : p))) === false) return;
    S.sel = 'part'; S.selPart = j; S.cursor = ps[j].b; draw(); updateHdr();
    toast(copy ? `${nm} copied to ${fmtBeat(ps[j].b)}` : was ? `${nm} and ${was} swapped` : `${nm} moved to ${fmtBeat(ps[j].b)} (old spot left blank)`, 1800); };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }
function nudgePart(i, d) { const ps = partsNow(), p = ps[i]; if (!p || !S.warp) return false; if (S.locked) return toast(VER_MSG, 3000), true;
  if (Math.abs(p.b) < 0.01) return toast("Groove's part moves with the Groove."), true;  const b = Math.round((p.b + d) * 1000) / 1000, lo = i > 0 ? ps[i - 1].b : -1e9, hi = i + 1 < ps.length ? ps[i + 1].b : Infinity;
  if (b <= lo + 0.01 || b >= hi - 0.01) return toast(`${partLabels(ps)[i]} can't pass the next part.`, 1200), true;
  partUndo(); setParts(ps.map((q, j) => (j === i ? { ...q, b, by: 'andy' } : q))); S.cursor = b; if (S.playing) play(null, secAt(b)); draw(); updateHdr(); toast(`${partLabels(partsNow())[i]} now starts at ${fmtBeat(b)}`, 900); return true; }
function onPartsDbl(e) { if (!S.warp || e.target.closest('.si[data-st]')) return; e.preventDefault(); if (S.locked) return toast(VER_MSG, 3000);
  const host = $('#partsband'), raw = xToBeat(e.clientX, host), b = e.metaKey || e.ctrlKey ? Math.round(raw * 1000) / 1000 : snapGrid(raw), ps = partsNow();
  if (ps.some((p) => Math.abs(p.b - b) < 0.01)) { const k = ps.findIndex((p) => Math.abs(p.b - b) < 0.01); S.sel = 'part'; S.selPart = k; draw(); return nameRow(b, e.clientX, host.getBoundingClientRect().bottom); }
  partUndo(); const prev = ps.filter((p) => p.b < b).pop(); setParts(ps.concat([{ b, name: (prev || {}).name || 'Verse', by: 'andy' }]));
  S.sel = 'part'; S.selPart = partsNow().findIndex((p) => Math.abs(p.b - b) < 0.01); S.cursor = b; draw(); updateHdr(); nameRow(b, e.clientX, host.getBoundingClientRect().bottom); }
function nameRow(b, x, y) { let el = $('#namerow'); if (!el) { el = document.createElement('div'); el.id = 'namerow'; document.body.appendChild(el); }
  const cur = (partsNow().find((p) => Math.abs(p.b - b) < 0.01) || {}).name; let typed = '', hi = -1, tmo = 0;
  el.innerHTML = PART_NAMES.map((n, i) => `<button data-i="${i}" class="${n === cur ? 'on' : ''}" style="border-left:4px solid ${PARTC[n] || '#ccc'}">${esc(n)}</button>`).join('');
  el.style.display = 'flex'; el.style.left = Math.max(8, Math.min(x - 20, innerWidth - el.offsetWidth - 8)) + 'px'; el.style.top = (y + 4) + 'px';
  const close = () => { el.style.display = 'none'; document.removeEventListener('keydown', key, true); document.removeEventListener('pointerdown', out, true); };
  const pick = (n) => { close(); const ps = partsNow(), k = ps.findIndex((p) => Math.abs(p.b - b) < 0.01); if (k < 0) return;
    setParts(ps.map((p, j) => (j === k ? { ...p, name: n, by: 'andy' } : p))); S.sel = 'part'; S.selPart = k; draw(); updateHdr(); toast(`${n} starts at ${fmtBeat(b)}`, 1200); };
  const show = () => el.querySelectorAll('button').forEach((bt, i) => bt.classList.toggle('hi', i === hi));
  const key = (k) => { if (k.key === 'Escape') { k.preventDefault(); k.stopImmediatePropagation(); return close(); }
    if (k.key === 'Enter') { k.preventDefault(); k.stopImmediatePropagation(); return hi >= 0 ? pick(PART_NAMES[hi]) : close(); }
    if (k.key.length === 1 && /[a-z -]/i.test(k.key) && !k.metaKey && !k.ctrlKey) { k.preventDefault(); k.stopImmediatePropagation(); clearTimeout(tmo); typed += k.key.toLowerCase(); tmo = setTimeout(() => { typed = ''; }, 1200);
      const m = PART_NAMES.map((n, i) => [n, i]).filter(([n]) => n.toLowerCase().startsWith(typed)); if (m.length === 1) return pick(m[0][0]); hi = m.length ? m[0][1] : hi; show(); return; }
    close(); };
  const out = (p) => { if (!el.contains(p.target)) close(); };
  el.onclick = (c) => { const bt = c.target.closest('button[data-i]'); if (bt) pick(PART_NAMES[+bt.dataset.i]); };
  setTimeout(() => { document.addEventListener('keydown', key, true); document.addEventListener('pointerdown', out, true); }, 0); }
// Andy 2026-12-14 00:27-00:29 local (cards): number keys 1-8 = the part types in name-row order (4 = Chorus).
// With a selection: the selection becomes that part (its start AND end; the part after it starts at the selection's end
// with the name it had there). Otherwise it works at the play line: renames a part starting there, else starts one there.
// The question's guesses moved to the A / B keys (Andy 00:30; while a question is up, A no longer plays the loop1 pad).
function selToPart(a, b, nm) {
  /* Andy 08:35 Dec 15: highlight the intro and press ` : the highlight is the Intro, and where it ends is the Groove.
     So a highlight ending after the Groove moves the Groove to its end (as 1 does), then the Intro fills the highlight. */
  if (nm === 'Intro' && b > 0.01) { if (typeof tTake !== 'function') return; const ta = secAt(a), tb = secAt(b); partUndo(); tTake({ k: 'drop', t: tb });
    a = Math.round(beatAt(ta) * 2) / 2; b = 0; if (a > -0.01) return toast('Highlight from where the intro starts.'); }
  const ps0 = partsNow(), bl = barLen();
  if (a < -0.01 && b > 0.01) return toast("A part can't cover the Groove: start the selection at the Groove or end it there.");
  const atEnd = ps0.filter((p) => p.b <= b + 0.01).pop(), keep = ps0.filter((p) => (p.b < a - 0.01 && nm !== 'Intro') || p.b > b + 0.01 || Math.abs(p.b) < 0.01 && Math.abs(a) > 0.01 && Math.abs(b) > 0.01);  // the Intro is first: parts before it go
  const out = keep.filter((p) => Math.abs(p.b - a) > 0.01 && Math.abs(p.b - b) > 0.01).concat([{ b: a, name: nm, by: 'andy' }]);
  const endP = ps0.find((p) => Math.abs(p.b - b) < 0.01);
  if (endP) out.push(endP); else if (atEnd && b < beatAt(S.full.dur) - bl / 2) out.push({ b, name: atEnd.name, by: 'andy' });
  partUndo(); setParts(out); S.selRange = null; S.sel = 'part'; S.selPart = partsNow().findIndex((p) => Math.abs(p.b - a) < 0.01);
  const L = Math.round((b - a) / bl * 10) / 10; draw(); updateHdr(); toast(`${nm}: ${fmtBeat(a)} to ${fmtBeat(b)} (${L} bar${L === 1 ? '' : 's'})`, 1500); }
/* Andy 06:10 Dec 16: click the waveform while it plays, then a number = that part starts where you CLICKED (playback
   carries on). The click spot holds for 2 bars of play; after that, or with no click, a key lands at the playhead. */
function tapSpot() { const c = S.tapClick; if (S.playing && S.playBeat != null) return c != null && S.playBeat >= c - 0.25 && S.playBeat < c + 2 * barLen() ? { b: c, click: true } : { b: S.playBeat };
  return S.cursor == null ? null : { b: S.cursor }; }
addEventListener('keydown', () => { S.ptLastClick = null; }, true);  // a key between two clicks means they weren't a double-click
addEventListener('keydown', (e) => {
  if (!/^[1-9`]$/.test(e.key) || e.metaKey || e.ctrlKey || e.altKey || !S.info || !S.warp || S.pv || S.libActive || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  if (typeof trainOn === 'function' && trainOn() && S.tstep === 1 && /^[1-5]$/.test(e.key)) return;  // the Drums step keeps 1-5 for its rows
  // Andy 05:41 Dec 15: ` = Intro, 1 = The One (on the play line), 2-8 = Verse, Pre, Chorus, Post, Bridge, Instrumental, Break (9 spare)
  if (e.key === '1') { e.preventDefault(); e.stopImmediatePropagation(); if (S.locked) return toast(VER_MSG, 3000);
    const ts = tapSpot(); if (!ts) return toast('Set the play line first.'); const at = ts.b; return tTake({ k: 'drop', t: Math.max(0, secAt(at)) }); }
  const nm = PART_NAMES[e.key === '`' ? 0 : +e.key - 1], sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange : null; if (!nm) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (S.locked) return toast(VER_MSG, 3000);
  if (sr) return selToPart(sr[0], sr[1], nm);
  // Andy 00:42: a number always works at the PLAY LINE (a part starting there is renamed, else a new part starts there).
  // Clicking a part parks the line on its start, so click + number still renames it; while playing it's where you are now.
  const ts = tapSpot(); if (!ts) return toast('Set the play line or select bars first.');
  const b = S.playing && !ts.click ? Math.round(ts.b) : ts.click ? ts.b : snapGrid(ts.b), ps = partsNow().filter((p) => nm !== 'Intro' || p.name !== 'Intro' || Math.abs(p.b - b) < 0.01), k = ps.findIndex((p) => Math.abs(p.b - b) < 0.01); partUndo();  // ` moves the one Intro to the line, like 1 moves the Groove
  if (setParts(k >= 0 ? ps.map((p, j) => (j === k ? { ...p, name: nm, by: 'andy' } : p)) : ps.concat([{ b, name: nm, by: 'andy' }])) === false) return;
  const i = partsNow().findIndex((p) => Math.abs(p.b - b) < 0.01); S.sel = 'part'; S.selPart = i; draw(); updateHdr();
  toast(k >= 0 ? `${partLabels(partsNow())[i]}` : `${nm} starts at ${fmtBeat(b)}`, 1200);
}, true);
/* Andy 08:00 Dec 15: F sets a drum fill the way the number keys set parts: a highlight + F = that fill (a picked fill is
   re-set to the highlight); no highlight = a fill from the play line to the next bar's 1 (playing: where you are now). */
addEventListener('keydown', (e) => {
  if ((e.key !== 'f' && e.key !== 'F') || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || !S.info || !S.warp || S.pv || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  e.preventDefault(); e.stopImmediatePropagation(); if (isLocked()) return toast(VER_MSG, 3000);
  const bl = barLen(), sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange : null, picked = S.sel === 'rg' && S.selRegion && S.selRegion[0] === 'f' ? S.selRegion : null;
  let a0, a1; if (sr) { a0 = sr[0]; a1 = sr[1]; } else { const at = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (at == null) return toast('Highlight the fill (drag on the waveform) or set the play line, then F.'); a0 = snapGrid(at); a1 = (Math.floor(a0 / bl + 1e-6) + 1) * bl; }
  partUndo(); const nid = setRegion(picked || 'fnew', a0, a1); S.sel = 'rg'; S.selRegion = nid; S.selRange = null; draw(); updateHdr();
  toast(`${picked ? 'Fill moved' : 'Fill'}: ${fmtBeat(a0)} to ${fmtBeat(a1)}`, 1400);
}, true);
// Andy 2026-12-14 00:43 local: click a part, loop or fill in the bands, then Delete (or right-click > Remove) takes it out.
function removePicked() { if (!S.warp) return false; if (S.locked) { toast(VER_MSG, 3000); return true; }
  if (S.sel === 'part' && S.selPart != null) { const ps = partsNow(), p = ps[S.selPart]; if (!p) return false;
    if (Math.abs(p.b) < 0.01 && !p.name) { toast("Groove's part can't be joined away: name it with ` or 2-8, or move the Groove."); return true; }  // Andy 00:48: it can be blanked, though
    const lab = partLabels(ps)[S.selPart]; partUndo();
    if (p.name) { setParts(ps.map((q, j) => (j === S.selPart ? { ...q, name: '', by: 'andy' } : q))); draw(); updateHdr(); toast(`Removed ${lab}: \` or 2-8 names the gap, Delete joins it`, 3000); return true; }  // Andy 00:44: a removed part leaves a blank space
    setParts(ps.filter((_, j) => j !== S.selPart)); S.selPart = null; S.sel = 'cursor'; draw(); updateHdr(); toast('Blank space joined to the part before', 1500); return true; }
  if (S.sel === 'rg' && S.selRegion && S.selRegion[0] === 'L') { const g = ((S.bandItems || {}).loops || []).find((x) => x.id === S.selRegion && x.idx);
    if (!g) return false; partUndo(); setLoops(loopsNow().filter((_, i) => !g.idx.includes(i))); S.selRegion = null; S.selRange = null; S.sel = 'cursor'; unloopPlay(); draw(); updateHdr(); toast(`Removed ${g.label} loop${g.idx.length > 1 ? 's' : ''}`, 1200); return true; }
  return false; }
function onBandMenu(e) { e.preventDefault(); if (!S.info || !S.warp) return; const hit = bandHit(e), isLoop = e.currentTarget.id === 'loopband';
  if (hit) { const g = hit[0], rm = () => { if (g.kind === 'loop') setLoops(loopsNow().filter((_, i) => !g.idx.includes(i))); else setRegion(g.id, null); S.selRegion = null; S.selRange = null; unloopPlay(); draw(); updateHdr(); };
    return notePanel(g.id, 'Note on ' + g.label, g.kind === 'fill' ? FILL_TAGS : LOOP_TAGS.concat(LOOP_WHY), e.clientX, e.clientY, [[`Remove ${g.label}`, rm]]); }
  const ps = partsNow(), labs = partLabels(ps), b = xToBeat(e.clientX, e.currentTarget), bl = barLen(), items = [];
  if (isLoop) { const k = partAt(b); if (k >= 0) { const end = k + 1 < ps.length ? ps[k + 1].b : beatAt(S.full.dur), len = (end - ps[k].b) / bl, bars = len >= 8 ? 8 : len >= 4 ? 4 : Math.max(1, Math.round(len)), st = S.clip || 'ful';
      items.push([`Add a ${st} loop on ${labs[k]} (${bars} bar${bars === 1 ? '' : 's'})`, () => { const ls = loopsNow().concat([{ b: ps[k].b, bars, stem: st, part: labs[k], by: 'andy' }]); if (setLoops(ls, ls.length - 1) === false) return; draw(); updateHdr(); }]); } }
  else { const k = partAfter(b); if (k > 0) { const a1 = ps[k].b, a0 = a1 - bl; items.push([`Add a fill into ${labs[k]} (last bar before it)`, () => { S.selRegion = setRegion('fnew', a0, a1); S.sel = 'rg'; draw(); updateHdr(); }]); } }
  if (!items.length) items.push([isLoop ? 'Set Groove and parts first' : 'No part after this point', () => {}]);
  showCtx(items, e); }
function toggleStemStart(t, lab) { if (isLocked()) return toast(VER_MSG, 3000); const ps = partsNow(), labs = partLabels(ps), i = labs.indexOf(lab); if (i < 0) return;
  const on = Math.abs(clipStart(t) - ps[i].b) < 0.01,  /* the page's pointer undo already records this click */ fr = Object.assign({}, M().from || {}), st = Object.assign({}, M().starts || {});
  if (on) { delete fr[t]; delete st[t]; toast(`${t} back to its default start`, 1500); } else { fr[t] = 'part:' + lab; st[t] = ps[i].b; toast(`${t} starts at ${lab}`, 1500); }
  S.edit.from = fr; S.edit.starts = st; S.dirty = true; draw(); renderStemCol(); updateHdr(); }
function partLabels(ps) { const n = {}; return ps.map((p) => { if (!p.name) return ''; n[p.name] = (n[p.name] || 0) + 1; return p.name === 'Intro' ? p.name : `${p.name} ${n[p.name]}`; }); }
function setParts(ps) { ps = ps.slice().sort((a, b) => a.b - b.b);
  { const b0 = S.warp && S.full ? beatAt(0) : null; if (b0 != null) ps = ps.map((p, i) => (i === 0 && p.b < b0 - 0.001 ? { ...p, b: Math.ceil(b0 * 2 - 1e-6) / 2 } : p)); }  // Dec 15: no part (the Intro) starts before the file does
  ps = ps.reduce((o, p) => { const q = o[o.length - 1]; if (q && Math.abs(q.b - p.b) < 0.01) { if (!!p.name >= !!q.name) o[o.length - 1] = p; } else o.push(p); return o; }, []);  // Dec 15: one part per beat (a blank left on a named start stacked up), named wins
  if (ps.some((p, i) => p.name === 'Intro' && i > 0)) { toast('The Intro is always the first part.', 2200); S.partNo = true; setTimeout(() => { S.partNo = false; }, 0); if (S.undo && S.undo.length) S.undo.pop(); return false; }  // Andy 2026-12-14 00:34 local
  S.edit.parts = ps; delete S.edit.parts_follow; S.dirty = true; syncIntro(ps);
  const nx = ps.find((p) => p.b > 0); if (nx && S.warp) { const cur = M().section; if (!cur || Math.abs(+cur[0] - nx.b) > 0.01) S.edit.section = [nx.b, secAt(nx.b)]; }  // the part after the Groove pins the grid (old Section)
  draw(); updateHdr(); }
const COLORS = { ful: tok('ful-ink'), drm: tok('drm'), ton: tok('ton'), vox: tok('vox'), fill: tok('drm') }; // vox green (Andy 2026-12-11)
const TXTC = { ful: tok('ful-text'), drm: tok('drm-text') }; // text tints of the stem colours, 4.5:1 on the dark greys (Impeccable check 2026-12-12)
const TAGC = { ful: tok('ful'), drm: tok('drm'), ton: tok('ton'), vox: tok('vox') }; // saturated so they read against the greys (Andy 2026-12-11) // stem colours for flags and labels: ful blue, drm red, ton yellow, vox green
const S = {
  tree: [], folder: localStorage.getItem('folder') || '', files: [], picked: [], anchor: null,
  tray: [], job: {}, unsureOnly: false, settings: {}, settingsOpen: false,
  song: null, info: null, audio: {}, view: 'Layers', p0: 0, span: 30, sel: 'drop', playing: false,
  edit: {}, warp: null, dirty: false,
};

