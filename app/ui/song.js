'use strict';
// ---------- track view ----------
let actx = null;
const audioCache = {};
// only the open song (and the one loaded ahead) stay unpacked: each file is ~100 MB once decoded, and keeping every
// opened song made each next open slower (Andy 23:15)
var rowInfo = {}; // rel -> the library strip's outline + warp + markers (Andy 23:26)
var prePred = {}; // rel -> the next song's fill/loop guesses
var preInfo = {}; // rel -> the next song's quick details, fetched while Andy works on the current one
// When a song with a question opens, quietly load the next song that needs an answer once this one is unpacked (Andy 23:18)
async function preloadNext(cur) {
  if (S.song !== cur || !unsure(trayOf(cur))) return;
  if (!S.qs) await refreshQs().catch(() => {});
  const order = (S.qs && S.qs.order) || [], i = order.indexOf(cur);
  const nx = order.slice(i + 1).concat(order.slice(0, Math.max(0, i))).find((r) => r !== cur && unsure(trayOf(r)));
  if (!nx || S.song !== cur) return;
  try {
    const info = preInfo[nx] || (preInfo[nx] = await api('/api/song?fast=1&rel=' + encodeURIComponent(nx)));
    const files = [nx, ...info.stems.map((st) => st.rel)];
    for (const r of files) { if (S.song !== cur) return; audioKeep.add(r); await decode(r); }
    if (S.song === cur && !prePred[nx]) prePred[nx] = await api('/api/cut/predict', { rel: nx });
  } catch (x) { delete preInfo[nx]; }
}
const audioKeep = new Set();
function pruneAudio(keep) {
  audioKeep.clear(); for (const r of keep) audioKeep.add(r);
  for (const r of Object.keys(audioCache)) if (!audioKeep.has(r)) delete audioCache[r];
  for (const r of Object.keys(decodeBusy)) if (!audioKeep.has(r)) delete decodeBusy[r];
}
const decodeBusy = {};
function decode(rel) {
  if (audioCache[rel]) return Promise.resolve(audioCache[rel]);
  if (!decodeBusy[rel]) decodeBusy[rel] = decode1(rel).finally(() => { delete decodeBusy[rel]; });
  return decodeBusy[rel];
}
async function decode1(rel) {
  actx = actx || new AudioContext();
  const buf = await (await fetch('/audio?rel=' + encodeURIComponent(rel))).arrayBuffer();
  const ab = await actx.decodeAudioData(buf);
  const ch = ab.numberOfChannels, n = ab.length, data = [];
  for (let c = 0; c < ch; c++) data.push(ab.getChannelData(c));
  const B = 256, nb = Math.ceil(n / B), mn = new Float32Array(nb), mx = new Float32Array(nb);
  for (let i = 0; i < nb; i++) { let lo = 1, hi = -1; const a = i * B, z = Math.min(n, a + B); for (let c = 0; c < ch; c++) { const d = data[c]; for (let j = a; j < z; j++) { const v = d[j]; if (v < lo) lo = v; if (v > hi) hi = v; } } mn[i] = lo; mx[i] = hi; }
  const mnc = [], mxc = [];
  if (ch > 1) for (let c = 0; c < 2; c++) { const a0 = new Float32Array(nb), a1 = new Float32Array(nb), d = data[c]; for (let i = 0; i < nb; i++) { let lo = 1, hi = -1; const s0 = i * B, z = Math.min(n, s0 + B); for (let j = s0; j < z; j++) { const v = d[j]; if (v < lo) lo = v; if (v > hi) hi = v; } a0[i] = lo; a1[i] = hi; } mnc.push(a0); mxc.push(a1); }
  const r = { ab, sr: ab.sampleRate, n, data, B, mn, mx, mnc: ch > 1 ? mnc : null, mxc: ch > 1 ? mxc : null, dur: ab.duration };
  if (!audioKeep.size || audioKeep.has(rel)) audioCache[rel] = r; return r;
}
// Andy 00:33 Dec 15 (card): switching to a folder the open song isn't in closes the song (empty waveform)
function closeSong() { if (!S.song) return; stop(); if (S.pv) pvStop(); clearTimeout(S.tfT);
  S.song = null; S.info = null; S.full = null; S.warp = null; S.edit = {}; S.dirty = false; S.undo = []; S.redo = []; S.selRange = null; S.sel = null; S.cursor = null; S.version = null; S.pred = null; S.tg = null;
  pvlvPark(); $('#trhold').append(TR_A, TR_B); $('#track').classList.remove('loading'); $('#track').innerHTML = '<div class="empty">Click a song to see its waveform.</div>';
  renderFiles(); if (typeof PUSH !== 'undefined') PUSH.leds(); }
function songInFolder(song, folder) { return !folder || song === folder || song.startsWith(folder + '/'); }
// Andy 18:04: leaving a song with changes asks first: Select (Push) / Enter = Confirm it, Shift = leave without saving, Esc = stay
function leaveAsk(rel) { S.leave = { to: rel }; let el = $('#leaveask'); if (!el) { el = document.createElement('div'); el.id = 'leaveask'; document.body.appendChild(el); }
  const d = (S.lib || []).find((y) => y.rel === S.song), nm = d && d.artist ? `${d.artist} – ${d.title}` : qName(S.song).replace(/^[A-G][#b]?m? - [\d.]+ - /, "").replace(/^[\d.]+_[A-G#bmx]+ /, "");
  el.innerHTML = `<div class="la-box"><div class="la-q">Set your changes to <b>${esc(nm)}</b>?<div class="mut" style="font-size:12px;margin-top:4px">Set keeps them and locks the song.</div></div><div class="la-b"><button class="tb" id="la-yes">Set <span class="mut">(Select · ⌘Enter)</span></button><button class="tb" id="la-no">Throw them away <span class="mut">(Shift)</span></button><button class="tb on" id="la-stay">Stay <span class="mut">(Enter · Esc)</span></button></div></div>`;
  const w = ($('#track') || document.body).getBoundingClientRect(); Object.assign(el.style, { left: w.left + 'px', top: w.top + 'px', width: w.width + 'px', height: w.height + 'px', display: 'flex' }); /* Andy 18:05: over the whole waveform, blacked out */ if (typeof PUSH !== 'undefined') PUSH.leds(); }
function leaveDone() { S.leave = null; const el = $('#leaveask'); if (el) el.style.display = 'none'; if (typeof PUSH !== 'undefined') PUSH.leds(); }
async function leaveAnswer(k) { const L = S.leave; if (!L) return; leaveDone(); if (k === 'stay') return;
  const go = L.folder != null ? () => { closeSong(); openFolder(L.folder); } : () => openSong(L.to, false, true);  // Andy 00:33 Dec 15: a folder switch asks too
  if (k === 'yes') { const cur = S.song, save = isLocked() ? Promise.resolve(true) : saveSong(true, false, true); S.learnKey = null; learnTray(); go();
    if (!(await save)) toast(`${cur.split('/').pop()} was NOT saved. Open it and press Set again.`, 10000); else toast('✓ Set'); return; }
  S.dirty = false; go(); }
document.addEventListener('click', (e) => { const b = e.target.closest('#leaveask button'); if (b) leaveAnswer(b.id === 'la-yes' ? 'yes' : b.id === 'la-no' ? 'no' : 'stay'); });
addEventListener('keydown', (e) => { if (!S.leave) return; const k = e.key === 'Enter' ? ((e.metaKey || e.ctrlKey) ? 'yes' : 'stay') :  /* audit Dec 15: a plain Enter (often meant for Learn's next question) no longer confirms + locks */ e.key === 'Shift' ? 'no' : e.key === 'Escape' ? 'stay' : null; if (!k) return; e.preventDefault(); e.stopImmediatePropagation(); leaveAnswer(k); }, true);
// ---------- history (ADR 0089, Andy 08:50-08:59): every change to a song; an earlier version opens LOCKED to look at
// and hear; Use this version (or unlocking it) makes it the current one, Back to now goes back
const WHO_WORD = { andy: 'You', app: 'App', learner: 'Learner' };
async function showHistory() {
  const rel = S.song; if (!rel) return; let H;
  try { H = await api('/api/song/history?rel=' + encodeURIComponent(rel)); } catch (x) { return toast(x.message); }
  $('#histpop') && $('#histpop').remove();
  const el = document.createElement('div'); el.id = 'histpop'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'History');
  const rows = H.rows || [];
  el.innerHTML = `<div class="trsub" style="padding:2px 10px 6px">History${H.relearned ? ` · redone when Scan learned (#${H.relearned})` : ''} · click a line to open that version (locked)</div>`
    + (rows.length ? rows.map((r) => `<div class="hrow ${r.i === H.now ? 'now' : ''}" data-hi="${r.i}"><span class="hat">${esc((r.at || '').slice(5, 16))}</span><span class="hby">${esc(WHO_WORD[r.by] || r.by)}</span><span>${esc((r.what || []).join(', ') || 'changed')}${r.i === H.now ? ' · now' : ''}${S.version && S.version.i === r.i ? ' · open' : ''}</span></div>`).join('')
      : '<div class="trsub" style="padding:4px 10px">No changes yet.</div>');
  document.body.appendChild(el);
  const b = ($('#histbtn') && $('#histbtn').offsetParent ? $('#lockbtn') : $('#rksong .nm, #songbar .nm')).getBoundingClientRect(); Object.assign(el.style, { left: b.left + 'px', top: (b.bottom + 4) + 'px' });
}
async function openVersion(i) {
  const rel = S.song; let V;
  try { V = await api(`/api/song/version?rel=${encodeURIComponent(rel)}&i=${i}`); } catch (x) { return toast(x.message); }
  if (V.now) return backToNow();
  await openSong(rel, true, true); if (S.song !== rel) return;
  const nowDrop = S.warp ? secAt(0, S.warp) : null, m = V.mark || {};
  S.version = { i: V.i, at: V.at, by: V.by, rel };
  S.info.mark = m;
  const beats = (V.grid && V.grid.beats) || S.info.beats;
  if (m.drop != null && beats && beats.length > 2 && (V.grid || nowDrop == null || Math.abs(nowDrop - m.drop) > 0.02)) {  // its own One (and grid): counted from it
    let k = 0; for (let j = 0; j < beats.length; j++) if (Math.abs(beats[j] - m.drop) < Math.abs(beats[k] - m.drop)) k = j;
    S.warp = beats.map((t, j) => [j - k, t]);
  }
  buildTrack(); draw(); showLock(); verBar();
}
function verBar() {
  $('#verbar') && $('#verbar').remove(); if (!S.version) return;
  const v = S.version, el = document.createElement('div'); el.id = 'verbar';
  el.innerHTML = `<span>${ic('history', 12)} Earlier version · ${esc((v.at || '').slice(5, 16))} · ${esc(WHO_WORD[v.by] || v.by || '')}. Unlock to edit.</span><button class="tb" id="veruse">Use this version</button><button class="tb" id="vernow">Back to now</button>`;
  $('#track').prepend(el);
}
async function useVersion(unlock) {
  const v = S.version; if (!v) return;
  try { await api('/api/song/version/use', { rel: v.rel, i: v.i }); if (unlock) await api('/api/song/lock', { rel: v.rel, on: false }); }
  catch (x) { return toast(x.message); }
  S.version = null; await openSong(v.rel, true, true); refreshTray();
  toast(unlock ? 'That version is now current, not set. Set locks it.' : 'That version is now current (later ones stay in History).', 5000);
}
function backToNow() { const rel = S.version ? S.version.rel : S.song; S.version = null; openSong(rel, true, true); }
document.addEventListener('click', (e) => {
  if (e.target.closest('#histbtn')) { e.stopPropagation(); return $('#histpop') ? $('#histpop').remove() : showHistory(); }
  const h = e.target.closest('#histpop .hrow[data-hi]'); if (h && !h.classList.contains('now')) { $('#histpop').remove(); return openVersion(+h.dataset.hi); }
  if (e.target.closest('#veruse')) return useVersion(false);
  if (e.target.closest('#vernow')) return backToNow();
  if ($('#histpop') && !e.target.closest('#histpop')) $('#histpop').remove();
});
async function openSong(rel, keepView, force) {
  if (!force && S.dirty && S.song && rel !== S.song && S.info && !isLocked()) return leaveAsk(rel);
  stop(); if (S.pv) pvStop();  // a library preview never keeps playing under the opened song
  S.version = null; $('#histpop') && $('#histpop').remove();  // ADR 0089: an earlier version is only ever shown until the song is opened again
  clearTimeout(S.tfT); S.tf = null; S.tfOrig = null; S.tfTrip = null; S.tfMeter = null; S.song = rel; S.keyOpen = false; S.keyShut = false; S.selRange = null; S.edit = {}; S.wmulti = []; S.dispPts = null; S.clip = 'ful'; S.dirty = false; S.undo = []; S.redo = []; renderFiles(); renderTray();
  setLibSel(rel);  // audit 2026-12-13: the library selection follows the opened song, so L locks the song you see
  { const tr = $('#track'); if (tr.querySelector('#cv')) tr.classList.add('loading'); else tr.innerHTML = '<div class="empty">Loading the song…</div>'; }
  try {
    // the quick song details first (no beat finding), so the waveform shows as soon as it's decoded; the beats
    // (and a suggested Drop on a song the batch hasn't reached, ~5 s) follow and redraw (Andy 2026-12-12 02:40)
    audioKeep.add(rel);
    const pre = preInfo[rel]; delete preInfo[rel];
    const [info, full] = await Promise.all([pre ? Promise.resolve(pre) : api('/api/song?fast=1&rel=' + encodeURIComponent(rel)), decode(rel)]);
    if (S.song !== rel) return;
    S.info = info; S.infoRel = rel; S.full = full; S.stemAudio = {};
    if (!keepView) { const mk = info.mark || {}, x = trayOf(rel); S.triplet = mk.meter === '12/8' || mk.meter === '3' || ['slow128', 'in3'].includes(mk.feel) || !!(x && ['slow128', 'in3'].includes(x.feel)); }  // Andy 05:46 Dec 16: a Triplet-feel song shows (and snaps to) the triplet grid  // ADR 0078 item 3: a slow 12/8 opens on the triplet grid (⌘3 back)
    pruneAudio([rel, ...info.stems.map((st) => st.rel)]);
    S.warp = info.warp && info.warp.markers ? info.warp.markers.map((m) => [m[0], m[1]]) : null;
    S.sel = 'drop';
    if (!keepView) { S.p0 = -8; S.span = 40; } S.lastPlayed = null;
    buildTrack(); draw(); showLock(); loadQ(rel).then(() => reviewStart(rel, true));
    if (S.warp) api('/api/song/parts', { rel }).then((r) => { if (S.song !== rel || S.info !== info || S.version) return; info.mark = Object.assign(info.mark || {}, { parts: r.parts }); draw(); }).catch(() => {});  // Andy 18:26: parts, names as a guess
    S.chords = null; if (S.warp) loadChords(rel);  // Andy 19:34 Dec 16: chords on each part
    Promise.allSettled(info.stems.map((st) => decode(st.rel).then((a) => { if (S.song === rel) { S.stemAudio[st.tag] = a; draw(); } }))).then(() => preloadNext(rel));
    api('/api/song?rel=' + encodeURIComponent(rel)).then((i2) => { if (S.song !== rel || S.info !== info) return;
      for (const k of ['beats', 'downs', 'suggested', 'tempo_note', 'beats_error']) if (i2[k] !== undefined) info[k] = i2[k];
      if (pvInfo[rel] && i2.beats) pvFromBeats(pvInfo[rel], i2); draw(); }).catch(() => {});
  } catch (x) { pvlvPark(); $('#trhold').append(TR_A, TR_B); $('#track').classList.remove('loading'); $('#track').innerHTML = `<div class="empty">Couldn't open this song: ${esc(x.message)}</div>`; }
  $('#title').textContent = (S.info && S.info.name) || 'Stem app';
}
// beat <-> seconds: the full song's warp map when there is one, otherwise Beat This counted from the Drop
function mapPts() {
  if (S.dispPts) return S.dispPts; // a moved Groove keeps the view still until Save rebuilds the grid
  if (S.warp && S.warp.length >= 2) return S.warp;
  const b = (S.info && S.info.beats) || [];
  if (b.length < 2) { const bpm = (S.info && S.info.name_bpm) || 120; return [[0, 0], [4, +(240 / bpm).toFixed(4)]]; }  // no grid yet: the tempo in the song's name (was always 120)
  const d = dropTime(); let k = 0; for (let i = 0; i < b.length; i++) if (Math.abs(b[i] - d) < Math.abs(b[k] - d)) k = i;
  return b.map((t, i) => [i - k, t]);
}
function dropTime() {
  if (S.edit.drop !== undefined) return S.edit.drop;
  if (S.warp) return secAt(0, S.warp);
  const m = S.info.mark || {}; if (m.drop !== undefined) return m.drop;
  return S.info.suggested ? S.info.suggested.t : ((S.info.downs || [])[0] || 0);
}
function interp(x, pts, xi, yi) {
  if (pts.length < 2) return x;
  let k = 0; while (k < pts.length - 2 && pts[k + 1][xi] < x) k++;
  const a = pts[k], b = pts[k + 1]; return a[yi] + (x - a[xi]) * (b[yi] - a[yi]) / ((b[xi] - a[xi]) || 1e-9);
}
const secAt = (beat, pts = mapPts()) => interp(beat, pts, 0, 1);
const beatAt = (sec, pts = mapPts()) => interp(sec, pts, 1, 0);
function tempoNow() { let p = mapPts(); const g = p.findIndex((q) => q[0] >= 0); if (g > 0 && g < p.length - 1) p = p.slice(g);  // Andy 07:34 Dec 16: markers before the Groove never count
  return 60 * (p[p.length - 1][0] - p[0][0]) / ((p[p.length - 1][1] - p[0][1]) || 1); }
// ADR 0078 item 4: after a Restart (the 1 moved: a beat added or dropped) the count starts again on the new 1;
// the tempo stays steady, so only bar numbers and where the 1s fall change
const restartT = () => (S.rstDrag != null ? S.rstDrag : S.info && S.infoRel === S.song && ((S.info.mark || {}).restarts || [])[0]);
function rstBeat() { const t = restartT(); return t == null || !S.warp ? null : Math.round(beatAt(t)); }
function bpos(b) { const bl = barLen(), R = rstBeat(), o = R != null && b >= R - 1e-6 ? R : 0; return (((b - o) % bl) + bl) % bl; }
function barIdx(b) { const bl = barLen(), R = rstBeat(); return R == null || b < R - 1e-6 ? Math.floor(b / bl) : Math.floor((R - 1e-6) / bl) + 1 + Math.floor((b - R + 1e-6) / bl); }
function gridSteps(a, z, step) { // beats from a to z every step; after a Restart, counted from the new 1
  const R = step >= 1 ? rstBeat() : null, out = [];
  for (let n = Math.ceil(a / step); n * step < z && (R == null || n * step < R - 1e-6); n++) out.push(n * step);
  if (R != null) for (let n = Math.max(0, Math.ceil((a - R) / step)); R + n * step < z; n++) out.push(R + n * step);
  return out;
}
const onOne = (b) => { const p = bpos(b); return p < 1e-6 || barLen() - p < 1e-6; };
const barNo = (b) => { const n = barIdx(b); return n >= 0 ? n + 1 : n; };
// Andy 2026-12-16 05:56: the playhead / play-from readout counts from the start of the part it sits in ("3.2" in a part = bar 3, beat 2);
// outside any part it counts from the Groove (1.1.1), as before
const fmtBeat = (b) => { const bar = barNo(b), beat = Math.floor(bpos(b) + 1e-9) + 1, s16 = Math.floor((((b % 1) + 1) % 1) * 4) + 1; return `${bar}.${beat}.${s16}`; };
function buildTrack() {
  $('#track').classList.remove('loading');
  const i = S.info, m = M();
  const mk = i.mark || {}, kc = mk.key_check, keyAsk = kc && S.keyOpen; // ADR 0081: an unsure key is asked in the question strip like every other question; the pop-up only opens from the key button
  // Andy 2026-12-12: a small pop-up on the key button with just the choices (opens by itself when the key is unsure)
  const short = (l) => /^Mixed/i.test(l) ? 'MIK' : /runner/i.test(l) ? 'Keysh 2nd' : /^Keysh/i.test(l) ? 'Keysh' : /relative/i.test(l) ? 'relative' : l;
  const keypop = keyAsk && !S.keyShut ? `<div id="keypop" role="dialog" aria-label="Which key?"><div class="kh"><b>Which key?</b><button class="kx" id="keyshut" aria-label="Close">${ic('x')}</button></div>
    <div class="kopts">${(kc.options || []).map((o) => `<button class="kopt ${i.key === o.key ? 'on' : ''}" data-key="${esc(o.key)}" title="${esc(o.label)}"><b>${esc(o.key)}</b><small>${esc(short(o.label))}</small></button>`).join('')}</div>
    <div class="kf" title="${esc(kc.why)} · Keysh ${(+kc.conf).toFixed(2)} sure · ${Math.round(kc.share * 100)}% of the song · feels ${kc.major_p >= 0.5 ? 'major' : 'minor'} ${(+kc.major_p).toFixed(2)}">Space to listen · happy = major, sad = minor</div></div>` : '';
  const keybar = '';  // the song's question lives in the footer row (Andy 22:24: no empty strip, no jump)
  pvlvPark();
  $('#track').innerHTML = `${keybar}<div id="songbar">
    <span class="sbside left"><span style="position:relative;display:inline-flex"><button class="settag off" id="lockbtn"></button><div id="chglist"></div></span><button class="tb" id="histbtn" title="History: every change to this song (open an earlier version)" aria-label="History">${ic('history')}</button><span class="nm" title="${esc(i.name)} · right-click: History">${esc(songTitle(i.name).replace(/^.*? - /, ''))}</span><button class="tb" id="nextbtn" title="Set &amp; next: set this song (only this song) and open the next one (Enter)">Set ›</button><span id="trslot" class="grp"></span>
    <span class="grp">
      ${i.key ? `<span style="position:relative;display:inline-flex">${keypop}<button class="tb q ${keyAsk && !S.keyShut ? 'on' : ''}" id="keybtn" title="${kc ? 'Key used in names and tags. Click to see the key check and change it' : 'Key from Mixed In Key (no key check yet)'}" ${kc ? '' : 'disabled'}>${esc(i.key)}${mk.key_by_andy ? ' ✓' : ''}</button></span>` : ''}
      <span id="tempotxt" class="mut"></span>
      <span class="seg"><button class="tb q" id="tfprev" title="Previous tempo + feel option" aria-label="Previous option">${ic('left', 12)}</button><button class="tb q" id="tfbtn" title="Tempo: click for half, as is or double. A new pick is tried on (grid redraws in a moment); Set keeps it, Revert goes back">–</button><button class="tb q" id="feelbox" title="Feel: Straight, Shuffle or Triplet, and Live tempo. A new pick is tried on; Set keeps it, Revert goes back">–</button><button class="tb q" id="tfnext" title="Next tempo + feel option" aria-label="Next option">${ic('right', 12)}</button><button class="tb q" id="tftap" title="Tap the beat (or T, 4+ taps): the closest tempo is tried on">Tap</button></span>
      <span class="sep"></span>
      <span id="spantxt" class="mut"></span>
    </span>
    <span id="seltxt" class="mut" style="font-size:12px"></span></span>
    <span id="qzone"><span id="qstrip" class="${S.q && S.q.rel === i.rel ? (S.q.answered ? 'done' : 'ask') : isCheckSong(i.rel) ? 'ask' : ''}"><span id="qslot">${qBarHtml()}</span></span></span>
    <span class="sbside right"><span id="xname" class="mut"></span>
    <span class="grp">
      </span>
    ${i.beats_error ? `<span style="color:#ff9b9b">Beats: ${esc(i.beats_error)}</span>` : ''}</span>
    </div>
    <div id="tbody"><div id="stemcol"></div><div id="wavewrap"><div id="secrow" aria-hidden="true"></div><div id="ruler" title="Click to set the play point"></div><div id="partsband" title="Lane: shows what the picked stem does. Full: song parts (click a part to pick it; right-click to rename, move or remove its start, or start a new part). Tonal: every chord (right-click to change it). Drums: the groove. Vocals: who sings."></div><div id="loopband" data-name="Loops" title="Loops. Each block is a loop on a part; the icons say which stems it is cut from (hover to add one). Right-click an empty spot to add a loop."></div><div id="fillband" data-name="Fills" title="Drum fills. Each block leads into the part it names. Right-click an empty spot to add a fill."></div><div id="clipm" title="Each clip's Start ▷ and End ◁, one row per stem. Click a flag to show and play that stem; drag to move (whole beats)."></div><canvas id="cv" tabindex="0" aria-label="Waveform. Double-click in the marker lane at the top adds a warp marker; drag an orange tab to warp; Delete removes it."></canvas></div></div>`;
  $('#trslot').append(TR_A, TR_B); // the transport sits in the waveform header (Andy, 2026-12-11)
  { const mid = document.createElement('span'); mid.id = 'sbmid'; const kg = $('#keybtn') ? $('#keybtn').closest('.grp') : $('#tfbtn').closest('.grp');  // Andy 05:58 Dec 15: Confirm and the tools sit in the middle of the bar
    mid.append($('#nextbtn'), $('#trslot'), kg, $('#seltxt')); $('#songbar .sbside.right').before(mid); }
  pvlvHome();  // Andy 16:10 Dec 15: preview + click levels sit at the song bar's right end (no bottom row)
  $('#songbar').addEventListener('click', onSongbar);
  if ($('#followbtn')) $('#followbtn').addEventListener('click', async (e) => { const on = !followOn(), b = e.currentTarget; S.settings.follow = on ? 'On' : 'Off'; S.followPaused = false; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on);
    try { S.settings = await api('/api/settings', { follow: S.settings.follow }); } catch (x) {} });
  if ($('#zfit')) $('#zfit').addEventListener('pointerdown', (e) => { // Andy: click and drag the magnifier zooms around the playhead (up = in)
    const b = e.currentTarget, y0 = e.clientY, sp0 = S.span, at = S.playing && S.playBeat != null ? S.playBeat : (S.cursor ?? S.p0 + S.span / 2);
    const frac = Math.min(1, Math.max(0, (at - S.p0) / S.span)); let moved = false;
    b.setPointerCapture(e.pointerId);
    const mv = (m) => { const dy = m.clientY - y0; if (!moved && Math.abs(dy) < 3) return; if (!moved) S.zoomStack = (S.zoomStack || []).concat([[S.p0, sp0]]); moved = true;
      const sp = Math.max(0.125, Math.min(4000, sp0 * Math.exp(dy / 80))); zoomTo(at - frac * sp, sp); updateHdr(); };
    const up = () => { b.removeEventListener('pointermove', mv); b.removeEventListener('pointerup', up); S.zoomDragged = moved; };
    b.addEventListener('pointermove', mv); b.addEventListener('pointerup', up);
  });
  renderStemCol();
  const cv = $('#cv');
  cv.addEventListener('pointerdown', onWavePointer);
  cv.addEventListener('dblclick', onWaveDbl);
  cv.addEventListener('pointermove', onWaveHover);
  cv.addEventListener('pointerleave', () => { if (S.ghost || S.hoverWarp >= 0 || S.hoverRg) { S.ghost = null; S.hoverWarp = -1; S.hoverRg = null; draw(); } });
  cv.addEventListener('contextmenu', onWaveMenu);
  cv.addEventListener('wheel', onWheel, { passive: false });
  $('#partsband').addEventListener('contextmenu', (e) => { e.preventDefault(); if (!S.info || !S.warp) return; barMenu(barNow(), e); });  // one menu for every bar's blocks (bars.js)
  $('#partsband').addEventListener('click', (e) => { const sc = e.target.closest('.si[data-st]'); if (sc && Date.now() - (S.ptDragAt || 0) < 300) return; if (sc) { e.stopPropagation(); return; } /* Andy 07:43 Dec 16: no stem starts on parts */ const lc = S.ptLastClick, now = Date.now(); S.ptLastClick = { t: now, x: e.clientX };  // the first click re-renders the band, so Chrome never sends dblclick: count it here
    if (lc && now - lc.t < 400 && Math.abs(e.clientX - lc.x) < 6 && now - (S.ptDragAt || 0) > 400) { S.ptLastClick = null; if (stemBarKind()) return sbDbl(e); return onPartsDbl(e); }
    if (stemBarKind()) return;  /* Andy 07:15 Dec 17: a stem's bar handles its own clicks (stembar.js) */
    const el = e.target.closest('.pt'); if (!el || Date.now() - (S.ptDragAt || 0) < 300) return; const p = partsNow()[+el.dataset.pi]; if (!p) return;
    if (e.target.closest('.pt>b')) { const ps = partsNow(), i = +el.dataset.pi, sb = soundBeats(), end = i + 1 < ps.length ? ps[i + 1].b : sb ? sb[3] : p.b + barLen() * 8;  // Andy 07:27 Dec 15: clicking a part's name selects the whole part and puts the playhead on its start
      S.sel = 'part'; S.selPart = i; S.selRange = [p.b, end]; S.cursor = p.b; draw(); updateHdr(); return; }  /* Andy 08:17 Dec 15: while playing, only select; playback carries on */
    S.sel = 'part'; S.selPart = +el.dataset.pi; S.cursor = p.b;  /* Andy 08:17 Dec 15: while playing, a click only selects the part; playback carries on */ draw(); updateHdr(); });
  $('#partsband').addEventListener('pointerdown', (e) => (stemBarKind() ? sbDown(e) : onPartsDown(e))); $('#partsband').addEventListener('pointermove', (e) => (stemBarKind() ? sbHover(e) : onPartsHover(e))); $('#partsband').addEventListener('pointerleave', () => document.querySelectorAll('#partsband .pt>b.edgeL,#partsband .pt>b.edgeR').forEach((b) => { b.classList.remove('edgeL', 'edgeR'); b.style.cursor = ''; }));
  $('#ruler').addEventListener('contextmenu', (e) => { e.preventDefault(); if (!S.info) return;  // Andy 00:21 Dec 16: the grid lives here (was the Grid chip)
    showCtx([[`<span style="opacity:.6">Grid now: ${esc(gridLabel())} (follows zoom)</span>`, () => {}], null,
      [`${S.triplet ? ic('check', 12) + ' ' : ''}Triplet grid &nbsp;<span style="opacity:.6">⌘3</span>`, () => { S.triplet = !S.triplet; draw(); }],
      [`${S.snap !== false ? ic('check', 12) + ' ' : ''}Snap to grid &nbsp;<span style="opacity:.6">⌘4</span>`, () => { S.snap = S.snap === false; draw(); }]], e); });
  $('#ruler').addEventListener('pointerdown', (e) => {
    if (e.button === 0 && S.warp && e.target.closest && e.target.closest('[data-b1]')) return dragBar1(e);  // Andy 03:16 Dec 17: drag the 1 = move Bar 1
    const ru = $('#ruler'), r0 = ru.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY, p0 = S.p0, sp0 = S.span, f = (x0 - r0.left) / r0.width, anchor = p0 + f * sp0; let moved = false;
    ru.setPointerCapture(e.pointerId);
    const mv = (m) => { const dx = m.clientX - x0, dy = m.clientY - y0; if (!moved && Math.hypot(dx, dy) < 3) return; moved = true;
      const sp = Math.max(0.125, Math.min(4000, sp0 * Math.exp(-dy * 0.01))); // drag down = zoom in, as Live
      S.followPaused = true; zoomTo(anchor - f * sp - dx / r0.width * sp, sp); };
    const up = (m) => { ru.removeEventListener('pointermove', mv); ru.removeEventListener('pointerup', up);
      if (!moved) { S.sel = 'ruler'; S.cursor = m.metaKey || m.ctrlKey ? xToBeat(m.clientX, ru) : snapGrid(xToBeat(m.clientX, ru)); if (S.playing) play(); draw(); updateHdr(); } };
    ru.addEventListener('pointermove', mv); ru.addEventListener('pointerup', up);
  });
  for (const id of ['#loopband', '#fillband']) { const el = $(id); el.addEventListener('pointerdown', onBandDown); el.addEventListener('pointermove', onBandHover); el.addEventListener('contextmenu', onBandMenu); }
  $('#clipm').addEventListener('dblclick', onClipDbl);
  $('#clipm').addEventListener('contextmenu', onClipMenu);
  $('#clipm').addEventListener('pointerdown', onClipPointer);
  $('#clipm').addEventListener('pointermove', onClipHover);
  $('#clipm').addEventListener('pointerleave', () => { clearTimeout(cmHoverT); if (S.cmPlus) { S.cmPlus = null; draw(); } });
  new ResizeObserver(() => draw()).observe($('#wavewrap'));
}
/* DESIGN.md §9: the column lines up with the waveform. The corner names the bands beside it (Bars, Parts, Loops, Fills);
   below, the stems share the waveform's height in even boxes; when they don't fit, the picked stem stays open and the rest fold to a name line */
// Andy 2026-12-15 03:49: each stem's header sits beside the waveform itself, between the warp marker ticks (top lane)
// and the Loops bar, all the same height; its settings open from the button on the header
const WARP_LANE = 18;  // Andy 06:42 Dec 15: thinner warp strip (was 24)
function stemSummary(st, m, db) { const L = ((m.launch || {})[st.tag]) || ((S.settings.launch || {})[st.tag]) || ''; if (st.tag === 'ful') return [S.warp ? S.warp.length + ' warp markers' : 'no warp yet', L].filter(Boolean).join(' · ');
  if (st.tag === 'fill') return 'Starts ' + (st.start_beat != null ? fmtBeat(st.start_beat) : '–'); return [L].filter(Boolean).join(' · '); }  // Andy 07:43 Dec 16: no stem start
function placeStemSet() { const p = document.querySelector('#stembox .sset.open'); if (!p) return; const b = p.closest('.stem').getBoundingClientRect(), h = p.offsetHeight;
  const w = p.offsetWidth; p.style.left = (b.left - w - 6 >= 8 ? b.left - w - 6 : Math.min(innerWidth - w - 8, b.right + 6)) + 'px'; p.style.top = Math.max(8, Math.min(innerHeight - h - 8, b.top)) + 'px'; }
document.addEventListener('pointerdown', (e) => { if (!S.stemSet || !e.target.closest || e.target.closest('.sset,[data-sset]')) return; S.stemSet = null; if (S.info) renderStemCol(); }, true);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && S.stemSet) { S.stemSet = null; if (S.info) renderStemCol(); } });
function layoutStemCol() { const hd = $('#stemhd'), bx = $('#stembox'), cv = $('#cv'); if (!hd || !bx || !cv) return;
  for (const d of [...hd.children, ...(($('#stemft') || {}).children || [])]) { if (d.dataset.b === 'warplane') { d.style.height = WARP_LANE + 'px'; continue; } const el = document.getElementById(d.dataset.b), h = el && el.offsetParent ? el.offsetHeight : 0; d.style.height = h + 'px'; d.style.display = h ? '' : 'none'; }
  const sc = $('#stemcol'), tb = $('#tbody'); if (sc) sc.style.top = (cv.offsetTop + WARP_LANE) + 'px'; if (tb) tb.style.setProperty('--corner-h', (cv.offsetTop + WARP_LANE) + 'px');  // Andy 07:06 Dec 17: the column starts at the Full stem's top edge; the ruler, parts and warp lanes run on to the edge above it
  const avail = cv.offsetHeight, key = avail + ':' + S.clip + ':' + bx.children.length + ':' + S.view; if (S.colKey === key) return; S.colKey = key;
  bx.style.height = Math.max(0, avail - WARP_LANE) + 'px'; [...bx.children].forEach((b) => { b.classList.remove('fold'); b.style.flex = ''; }); bx.classList.remove('folded'); placeStemSet(); }
function renderStemCol() {
  const i = S.info, m = Object.assign({}, i.mark || {}, S.edit);
  const rows = [{ tag: 'ful', rel: i.rel }].concat(i.stems);
  $('#stemcol').innerHTML = '<div id="stemhd"><div data-b="ruler">Bars</div><div data-b="secrow" title="Song parts: click a name to pick the part">Parts</div><div data-b="warplane" title="The warp marker ticks along the top of the waveform">Warp</div></div><div id="stembox">' + rows.map((st) => {
    const show = st.tag === 'ful' ? S.view === 'Full' || S.view === 'Lanes' : S.view !== 'Full';
    const db = ((m.start_db || {})[st.tag] ?? (S.settings.startDb || {})[st.tag] ?? (st.tag === 'drm' ? -20 : -40));
    return `<div class="stem ${S.clip === st.tag ? 'on' : ''}" data-clip="${st.tag}" title="${({ ful: 'Full song', drm: 'Drums', ton: 'Tonal', vox: 'Vocals', fill: 'Fills' })[st.tag] || st.tag} · click: show and hear it · right-click: its settings" style="border-left-color:${TAGC[st.tag] || COLORS[st.tag]};opacity:${show ? 1 : .55}">
      <div class="h"><b style="color:${TXTC[st.tag] || TAGC[st.tag] || COLORS[st.tag]};display:inline-flex;align-items:center;gap:4px">${STEM_SVG[st.tag] ? `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="${TAGC[st.tag]}" stroke-width="1.5" stroke-linecap="square" stroke-linejoin="miter" style="color:${TAGC[st.tag]}">${STEM_SVG[st.tag]}</svg>` : ''}${st.tag}</b>${S.clip === st.tag && S.mix === 'solo' && st.tag !== 'ful' ? '<span class="flag" title="Only this stem plays · click it again: the others back at half">solo</span>' : ''}${st.silent ? '<span class="flag" title="Moved to Stem App/Silent stems">silent</span>' : ''}
      ${(i.flags || []).some((f) => f.startsWith(st.tag + ' low')) ? '<span class="flag">' + ic('warn', 12) + ' low</span>' : ''}
      <div style="flex:1"></div><button class="sgear ${S.stemSet === st.tag ? 'on' : ''}" data-sset="${st.tag}" title="${st.tag} settings" aria-label="${st.tag} settings" aria-expanded="${S.stemSet === st.tag}"><svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M2 4h8M13 4h1M2 8h2M7 8h7M2 12h6M11 12h3"/><circle cx="11.5" cy="4" r="1.5"/><circle cx="5.5" cy="8" r="1.5"/><circle cx="9.5" cy="12" r="1.5"/></svg></button></div>
      <div class="ssum">${esc(stemSummary(st, m, db))}</div>
      <div class="sset ${S.stemSet === st.tag ? 'open' : ''}" data-sfor="${st.tag}"><div class="ssh" style="color:${TXTC[st.tag] || TAGC[st.tag] || COLORS[st.tag]}">${st.tag} settings</div>
      ${launchSel(st.tag)}${st.tag === 'ful' ? songLaunchRows() : ''}
      ${st.tag === 'fill' ? `<div class="lr">Starts<span style="color:#ddd">${st.start_beat != null ? fmtBeat(st.start_beat) : '–'}</span></div>` : st.tag === 'ful' ? `<div class="lr">Warp<span style="color:#ddd">${S.warp ? S.warp.length + ' markers' : 'none yet'}</span></div>` : `
      `}
    </div></div>`;
  }).join('') + '</div><div id="stemft"></div>'; S.colKey = null; layoutStemCol(); placeStemSet();  // Andy 2026-12-15 03:43: Loops and Fills bars sit under the waveform
  $('#stemcol').onchange = (e) => {
    const t = e.target;
    if (t.dataset.db) { S.edit.start_db = Object.assign({}, (S.info.mark || {}).start_db || {}, S.edit.start_db || {}, { [t.dataset.db]: +t.value }); }
    if (t.dataset.pl === 'quant') S.edit.quant_all = t.value;
    if (t.dataset.pl === 'vel') S.edit.velocity = +t.value;
    if (t.dataset.launch) { S.edit.launch = Object.assign({}, (S.info.mark || {}).launch || {}, S.edit.launch || {}, { [t.dataset.launch]: t.value }); }
    if (t.dataset.from && t.value.startsWith('part:')) { // Andy 18:39: this stem starts at a named part (e.g. vocals at Chorus 1)
      const ps = partsNow(), labs = partLabels(ps), i = labs.indexOf(t.value.slice(5)), tag = t.dataset.from;
      if (i >= 0) { S.edit.from = Object.assign({}, M().from || {}, { [tag]: t.value }); S.edit.starts = Object.assign({}, M().starts || {}, { [tag]: ps[i].b }); draw(); renderStemCol(); }
    } else if (t.dataset.from) { // From places the Start marker again: drop any hand-moved Start for those stems
      if ((M().from || {})[t.dataset.from]) { const f = Object.assign({}, M().from || {}); delete f[t.dataset.from]; S.edit.from = f; }
      const tags = t.dataset.from === 'drm' || t.dataset.from === 'fill' ? ['drm'] : ['ton', 'vox'];
      if (tags[0] === 'drm') S.edit.drums_from = t.value; else S.edit.vt_from = t.value;
      const st = Object.assign({}, M().starts || {}); tags.forEach((k) => delete st[k]); S.edit.starts = st; draw(); renderStemCol();
    }
    S.dirty = true; updateHdr();
  };
  $('#stemcol').oncontextmenu = (e) => { const row = e.target.closest('.stem'); if (!row || e.target.closest('.sset')) return; e.preventDefault(); S.stemSet = row.dataset.clip; renderStemCol(); };  // Andy 05:46 Dec 15: icon-only column, settings on right-click
  $('#stemcol').onclick = (e) => {
    const g = e.target.closest('[data-sset]'); if (g) { S.stemSet = S.stemSet === g.dataset.sset ? null : g.dataset.sset; renderStemCol(); return; }  // Andy 2026-12-15 03:49: settings behind a button
    if (e.target.closest('.sset')) return;
    const row = e.target.closest('.stem');
    if (row && !e.target.closest('select,button,label') && row.dataset.clip !== 'fill') { mixClick(row.dataset.clip); S.sel = 'start'; renderStemCol(); draw(); if (S.playing) play(null, secAt(S.playBeat)); return; } // switching stems keeps playing from the same spot
  };
}
localStorage.removeItem('stemapp.hidden'); // the old eye (hide this waveform) button is gone (Andy 2026-12-12): clear what it saved
const LAUNCH = ['Trigger', 'Gate', 'Toggle', 'Repeat'];
const QUANT = ['Global', 'None', '8 Bars', '4 Bars', '2 Bars', '1 Bar', '1/2', '1/2T', '1/4', '1/4T', '1/8', '1/8T', '1/16', '1/16T', '1/32'];
const M = () => Object.assign({}, S.info.mark || {}, S.edit);
// ADR 0076: Fill, tonA and tonB are highlighted regions on the waveform itself, the same on every stem. The app's
// guesses are dashed; drag an edge (snaps like a warp marker), drag the name tab to move it, click to hear it looped,
// Delete removes it, right-click a selection to mark one. Every region showing is cut on Confirm.
const FILL_NAMES = { 1: 'fill1', 2: 'fill2', 3: 'fill3', 4: 'fill4', off: 'fill16' };
const fillTag = (k) => (S.info && S.info.fill_names || FILL_NAMES)[k] || 'fill';
const fillKind = (b0) => { const bl = barLen(), j = ((Math.round(bpos(b0) * 4) % (bl * 4)) + bl * 4) % (bl * 4); return j % 4 === 0 ? String(j / 4 + 1) : 'off'; };
function barLen() { return 4; }  // Andy 02:13 Dec 15: always 4/4, like Live (a waltz is one waltz bar per beat)
const fillsNew = () => !!(S.info && S.info.fill_names);  // a server without ADR 0076 keeps the one Fill box
function fillsNow() { const m = M(); if (!fillsNew()) return m.fill ? [{ kind: fillKind(beatAt(+m.fill[0])), t: m.fill, by: m.fill_how === 'fill finder' && !('fill' in S.edit) ? 'app' : 'andy' }] : []; if (m.fills) return m.fills; const p = S.pred && S.pred.rel === S.song ? S.pred.fills : null; return (p || []).map((f) => Object.assign({}, f, { by: 'app' })); }
function regions() {
  if (S.info && S.info.warp) loadPred();
  const m = M(), out = [], p = S.pred && S.pred.rel === S.song ? S.pred : {};
  { const fs = fillsNow(); fs.forEach((f, i) => { if (!f.removed) out.push({ id: fillId(fs, i), kind: f.kind, b0: beatAt(+f.t[0]), b1: beatAt(+f.t[1]), c: '#ff7aa2', label: fillTag(f.kind), guess: f.by !== 'andy' }); }); }
  loopsNow().forEach((l, i) => out.push({ id: 'L' + i, b0: +l.b, b1: +l.b + barLen() * (+l.bars || 8), c: TAGC[l.stem] || '#ccc', label: `${l.stem} ${l.part || 'loop'}` }));  // a loop per part per stem (Push 2 design)
  return out;
}
/* Andy 08:05 Dec 15: a song keeps every fill he marks (several of one type too); nothing is replaced unseen.
   A fill's id is "f" + its type, plus ".2", ".3" for later fills of that type ("f3", "f3.2"); "fnew" adds one. */
function fillId(fs, i) { const f = fs[i]; let c = 0; for (let j = 0; j <= i; j++) if (!fs[j].removed && String(fs[j].kind) === String(f.kind)) c++; return 'f' + f.kind + (c > 1 ? '.' + c : ''); }
function fillIdx(fs, key) { const [k, n] = String(key).split('.'); let c = 0; for (let i = 0; i < fs.length; i++) { if (fs[i].removed || String(fs[i].kind) !== k) continue; if (++c === (+n || 1)) return i; } return -1; }
function setFill(key, b0, b1) {
  if (!fillsNew()) { S.edit.fill = b0 == null ? null : [+secAt(b0).toFixed(4), +secAt(b1).toFixed(4)]; S.dirty = true; return b0 == null ? null : 'f' + fillKind(b0); }
  let fs = fillsNow().slice(); const i = key === 'new' ? -1 : fillIdx(fs, key), was = i >= 0 ? fs[i] : null, gone = (f) => ({ kind: f.kind, t: f.t, by: 'andy', removed: true });
  if (was) { fs.splice(i, 1); if (was.by !== 'andy') fs.push(gone(was)); }  // the app's guess is remembered as removed, so a re-find doesn't bring it back
  let nf = null;
  if (b0 != null) { const t = [+secAt(b0).toFixed(4), +secAt(b1).toFixed(4)];
    fs = fs.flatMap((f) => (!f.removed && f.by !== 'andy' && +f.t[0] < t[1] - 1e-3 && t[0] < +f.t[1] - 1e-3 ? [gone(f)] : [f]));  // an app guess under his new fill goes (he sees it go)
    nf = { kind: fillKind(b0), t, by: 'andy', many: 1, ...(was && was.note ? { note: was.note } : {}) }; fs.push(nf); }
  fs.sort((a, c) => a.t[0] - c.t[0]); S.edit.fills = fs; S.dirty = true; return nf ? fillId(fs, fs.indexOf(nf)) : null;
}
function loopsNow() { return (S.edit && S.edit.loops) || (S.info && S.info.mark && S.info.mark.loops) || []; }
/* Andy 21:07: loops never overlap. Only the loop being changed (i) is fitted: it can't start inside another loop of its stem,
   and it stops where the next one starts. Neighbours are never shrunk. Returns false (and changes nothing) if it can't fit. */
function fitLoop(ls, i) { const bl = barLen(), L = { ...ls[i] }, st = L.stem || 'ful', others = ls.filter((l, k) => k !== i && (l.stem || 'ful') === st);
  if (others.some((o) => L.b >= o.b - 1e-6 && L.b < o.b + bl * (+o.bars || 8) - 1e-6)) return null;
  const nx = others.filter((o) => o.b > L.b + 1e-6).sort((p, q) => p.b - q.b)[0]; if (nx) { const room = Math.round((nx.b - L.b) / bl); if ((+L.bars || 8) > room) { L.bars = Math.max(1, room); L.clamped = true; } } return L; }
function setLoops(ls, i) { let L = null; if (i != null && ls[i]) { L = fitLoop(ls, i); if (!L) { toast('Another loop is already there.', 1500); return false; } ls = ls.slice(); ls[i] = L; }
  S.edit.loops = ls.map(({ clamped, ...l }) => l); S.dirty = true; return L || true; }
function setRegion(id, b0, b1) { if (id[0] === 'f') return setFill(id.slice(1), b0, b1);
  if (id[0] === 'L') { const i = +id.slice(1), ls = loopsNow().slice(); if (!ls[i]) return id; if (b0 == null) { ls.splice(i, 1); setLoops(ls); return null; }
    const bl = barLen(), a = Math.round(b0 * 1000) / 1000; ls[i] = { ...ls[i], b: a, bars: Math.max(1, Math.round((b1 - b0) / bl)) }; setLoops(ls, i); return id; } S.edit[id] = b0 == null ? null : [b0, b1]; S.dirty = true; return id; }
/* rows for the bottom loop/fill bars: overlapping ones stack upward (same layout the drawing uses) */
/* Andy 21:07: two rows at the bottom: loops on the bottom row, fills on the row above. Loops of different stems share a part,
   so the loop row shows the selected stem's loops (loop1/loop2 with ful or ton), like the waveform shows the selected stem. */
function regionAtY() { return null; } // loops/fills are HTML bands now (DESIGN.md §5)
function launchOf(tag) { return (M().launch || {})[tag] || ((S.settings.launch || {})[tag]) || (tag === 'fill' ? 'Gate' : 'Trigger'); }
function launchSel(tag) { return `<label class="lr">Launch<select class="sel" data-launch="${tag}">${LAUNCH.map((v) => `<option ${launchOf(tag) === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label>`; }
function loopRange() { return S.info ? [clipStart(S.clip), clipEnd(S.clip)] : null; } // the loop is the selected stem's Start..End (Andy 2026-12-11)
function loopOn() { const m = M(); return 'loop_on' in m ? !!m.loop_on : (S.settings.loopOn || 'On') === 'On'; } // on by default (Andy 2026-12-12)
// the full song's row also holds the song-wide launch Quantize and Velocity (Andy 2026-12-11: out of the header)
function songLaunchRows() {
  const m = M(), q = m.quant_all || S.settings.quant || 'Global', v = m.velocity ?? S.settings.velocity ?? 0;
  return `<label class="lr" title="Launch quantize for every clip of this song">Quantize<select class="sel" data-pl="quant">${QUANT.map((x) => `<option ${q === x ? 'selected' : ''}>${x}</option>`).join('')}</select></label>
      <label class="lr" title="Velocity for every clip of this song">Velocity<select class="sel" data-pl="vel">${[0, 25, 50, 75, 100].map((x) => `<option value="${x}" ${+v === x ? 'selected' : ''}>${x}%</option>`).join('')}</select></label>`;
}
$('#track').addEventListener('click', async (e) => {
  const k = e.target.closest('[data-key]');
  if (k) { try { const m = await api('/api/song/key', { rel: S.song, key: k.dataset.key }); S.info.mark = m; S.info.key = m.key; S.info.flags = (S.info.flags || []).filter((f) => !f.startsWith('key:')); S.keyOpen = false; S.keyShut = true; buildTrack(); draw(); refreshTray(); toast(`Key set to ${m.key}: used in names and tags at Export.`); } catch (x) { toast(x.message); } }
});
async function onSongbar(e) {
  const b = e.target.closest('button'); if (!b) return;
  if (b.id === 'typebtn') return isLocked() ? toast(VER_MSG, 3000) : pickType(b);
  if (b.id === 'feelbtn') return pickFeel(b);
  if (b.id === 'introkbtn') return pickIntroKind(b);
  if (b.id === 'notesbtn') return pickNotes(b);
  if (b.id === 'keybtn') { const open = !!$('#keypop'); S.keyOpen = !open; S.keyShut = open; buildTrack(); draw(); return; }
  if (b.id === 'keyshut') { S.keyOpen = false; S.keyShut = true; buildTrack(); draw(); return; }
  if (b.id === 'zfit') { if (S.zoomDragged) { S.zoomDragged = false; return; } S.zoomStack = (S.zoomStack || []).concat([[S.p0, S.span]]);
    if (S.selRange) zoomTo(S.selRange[0], S.selRange[1] - S.selRange[0]); else zoomTo(-1e9, 1e9); }
  if (b.id === 'tfbtn') return tfMenuTempo(b);
  if (b.id === 'feelbox') return tfMenuFeel(b);
  if (b.id === 'tfprev') return tfStep(-1);
  if (b.id === 'tfnext') return tfStep(1);
  if (b.id === 'tftap') return tfTap();
}
function followOn() { return true; } // Andy 03:41: Follow is always on, no button // Live 12's Follow, on by default, remembered app-wide (ADR 0079)
/* Andy 01:14 Dec 15 (everywhere): zooming out stops at the sound (first to last sound, a hair of margin), and the view can't scroll past it */
function soundBeats() { if (!S.full) return null; const sp = soundSpan() || [0, S.full.dur]; let a = beatAt(sp[0]), z = beatAt(sp[1]); if (!(z > a)) { a = beatAt(0); z = beatAt(S.full.dur); } if (!(z > a)) return null; const m = Math.max(0.25, (z - a) * 0.01); return [a - m, z + m, a, z]; }
/* Andy 07:02 "zoomed out to 16-bar counting": a whole song fully zoomed out only counts every 4 bars, so the far look also
   comes on when the whole song is on screen (installer check 07:25) */
function viewFar(W) { const sb = soundBeats(); return rulerStep(W) >= barLen() * 16 || !!(sb && S.span >= (sb[1] - sb[0]) * 0.98); }
function clampView() { const sb = soundBeats(); if (!sb || !(S.span > 0)) return; const full = sb[1] - sb[0], room = typeof rlRoom === 'function' && typeof railsOn === 'function' && railsOn() ? rlRoom() : 1;  // Andy 06:30 Dec 16: in Learn the song ends left of the question box
  if (S.span * room >= full) { S.span = full / room; S.p0 = sb[0]; } else S.p0 = Math.max(sb[0], Math.min(sb[1] - S.span * room, S.p0)); }
function zoomTo(p0, span) { S.span = Math.max(0.125, Math.min(4000, span)); S.p0 = p0; draw(); }  /* draw() runs clampView */
// ADR 0079 (Andy, Magic Mouse): calm scrolling. Slower by default (App-wide > Scroll speed), tiny wobbles ignored,
// and no scrolling while a button is down or for 400 ms after a click or drag, so the song never slides under a marker you're setting.
let ptrDown = false, wheelHold = 0, wheelT = 0, wheelAcc = 0, wheelGo = false;
addEventListener('pointerdown', () => { ptrDown = true; }, true);
for (const ev of ['pointerup', 'pointercancel']) addEventListener(ev, () => { ptrDown = false; wheelHold = performance.now() + 400; stopCreep(); }, true);
const SCROLL_K = { Slow: 1 / 3, Medium: 0.6, Fast: 1 };
function onWheel(e) {
  e.preventDefault(); const r = $('#cv').getBoundingClientRect(), f = (e.clientX - r.left) / r.width, now = performance.now();
  if (ptrDown || now < wheelHold) return;
  const px = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? r.width : 1;
  if (e.ctrlKey || e.metaKey || e.altKey) { const sp = Math.max(0.125, Math.min(4000, S.span * Math.exp(e.deltaY * px * 0.01))); return zoomTo(S.p0 + f * S.span - f * sp, sp); }
  let d = (Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY) * px;
  if (now - wheelT > 120) { wheelAcc = 0; wheelGo = false; } wheelT = now;
  if (!wheelGo) { wheelAcc += d; if (Math.abs(wheelAcc) < 4) return; wheelGo = true; d = wheelAcc; }
  S.followPaused = true; // a manual scroll pauses Follow until the next Play (Live)
  zoomTo(S.p0 + (d * (SCROLL_K[(S.settings || {}).scrollSpeed] || SCROLL_K.Slow) / r.width) * S.span, S.span);
}
// ADR 0079 item 8: while dragging, the view stays still until the pointer is pushed to within 12 px of an edge, then slides
// (about a bar every 1/3 s, faster the further past the edge)
let creep = null;
function creepDrag(m, fn) {
  if (creep && creep.inside) return; const cv = $('#cv'); if (!cv) return; const r = cv.getBoundingClientRect();
  const dl = m.clientX - (r.left + 12), dr = m.clientX - (r.right - 12), dir = dl < 0 ? dl : dr > 0 ? dr : 0;
  if (!dir) return stopCreep();
  if (!creep) { creep = { last: performance.now() }; const step = (now) => { if (!creep) return; const dt = Math.min(0.1, (now - creep.last) / 1000); creep.last = now;
      const v = barLen() * 3 * (1 + Math.min(4, Math.abs(creep.dir) / 30)); S.p0 += Math.sign(creep.dir) * v * dt;
      creep.inside = true; try { creep.fn(creep.ev); } finally { if (creep) creep.inside = false; } draw(); if (creep) creep.raf = requestAnimationFrame(step); };
    creep.raf = requestAnimationFrame(step); }
  creep.ev = m; creep.fn = fn; creep.dir = dir;
}
function stopCreep() { if (creep) { cancelAnimationFrame(creep.raf); creep = null; } }
const xToBeat = (x, el = $('#cv')) => { const r = el.getBoundingClientRect(); return S.p0 + (x - r.left) / r.width * S.span; };
const beatToX = (b, w) => (b - S.p0) / S.span * w;
// Live's own clip markers: one Start and one End per clip (the full song and each stem share the warp map)
function lastBeat() { return S.warp ? S.warp[S.warp.length - 1][0] : Math.floor(beatAt(S.full.dur)); }
function clipStart(tag) { const o = (M().starts || {})[tag]; if (o != null) return o; if (tag === 'ful') return 0; const st = (S.info.stems || []).find((x) => x.tag === tag); return st && st.start_beat != null ? st.start_beat : 0; }
function clipEnd(tag) { const e = M().ends || {}; return e[tag] ?? e.ful ?? lastBeat(); }
// double-click the empty start bar: the selected clip starts there
function onClipDbl(e) {
  if (e.target.closest('.cm')) return;
  const row = e.target.closest('.cmrow'); if (row) S.clip = row.dataset.row; // double-click a stem's row: that stem starts there
  const b = snapGrid(xToBeat(e.clientX, $('#clipm'))); S.edit.starts = Object.assign({}, M().starts || {}, { [S.clip]: Math.min(b, clipEnd(S.clip) - 1) });
  S.sel = 'start'; S.dirty = true; renderStemCol(); draw(); updateHdr();
}
// right-click the start bar (or a Start): tick which stems start there
function onClipMenu(e) {
  e.preventDefault(); const el = e.target.closest('.cm[data-id=start]');
  const b = el ? clipStart(el.dataset.tags.split(',')[0]) : snapGrid(xToBeat(e.clientX, $('#clipm')));
  const mnu = $('#ctx');
  const render = () => {
    mnu.innerHTML = `<div style="padding:4px 14px;color:#999;font-size:12px">Start here (${fmtBeat(b)}):</div>` + clipTags().map((t) => `<button data-t="${t}">${ic(clipStart(t) === b ? 'checked' : 'box', 12)} ${t}</button>`).join('');
  };
  render(); mnu.style.display = 'block'; mnu.style.left = Math.min(e.clientX, innerWidth - 240) + 'px'; mnu.style.top = (e.clientY + 4) + 'px';
  mnu.onclick = (ev) => { const bt = ev.target.closest('button'); if (!bt) return; const t = bt.dataset.t, o = Object.assign({}, M().starts || {});
    if (clipStart(t) === b) delete o[t]; else o[t] = b; S.edit.starts = o; S.dirty = true; renderStemCol(); draw(); render(); };
}
// Andy 21:31-21:33 Dec 16: a stem's icon puts it UP FRONT (full volume and height; the other stems at 50% volume, drawn as one
// faint outline at half height). The same icon again = solo (only it plays); again = up front again. Full = everything loud.
function mixClick(tag) { if (S.clip !== tag) { S.clip = tag; S.mix = 'front'; } else if (tag !== 'ful') S.mix = S.mix === 'solo' ? 'front' : 'solo';
  if (tag !== 'ful') toast(S.mix === 'solo' ? `${({ drm: 'Drums', ton: 'Tonal', vox: 'Vocals' })[tag] || tag} alone · click again: the others back at half` : `${({ drm: 'Drums', ton: 'Tonal', vox: 'Vocals' })[tag] || tag} up front · click again: alone`, 1400); }
const mixFront = () => S.mix !== 'solo' && S.clip && S.clip !== 'ful';
function pickClip(tag) { // show and play this stem (as clicking it on the right)
  if (S.clip === tag) return; S.clip = tag;
  renderStemCol(); draw(); if (S.playing) play(null, secAt(S.playBeat));
}
// the play point line runs through the strips above the waveform (Andy 2026-12-11)
function ppl(W) { return S.cursor != null && S.info ? `<div class="ppl" style="left:${Math.round(beatToX(S.cursor, W))}px"></div>` : ''; }
// stopped: hovering a stem's row over the play point shows +▷ (set Start) and ◁+ (set End) there
// Andy 2026-12-11: resting on a row for a moment shows skeleton ◁ ▷ flags at the nearest grid beat (End left of it, Start right of it)
let cmHoverT = 0;
function onClipHover(e) {
  const cm = $('#clipm'), r = cm.getBoundingClientRect(), row = e.target.closest('.cmrow'), x = e.clientX - r.left;
  const set = (v) => { const k = (o) => (o ? o.t + '|' + o.b : ''); if (k(v) !== k(S.cmPlus)) { S.cmPlus = v; draw(); } };
  clearTimeout(cmHoverT);
  if (!row || e.buttons !== 0 || (e.target.closest('.cm') && !e.target.closest('.cmplus'))) return set(null);
  if (e.target.closest('.cmplus')) return; // over a skeleton flag: keep it still so it can be clicked
  const t = row.dataset.row;
  lastClipHover = { target: e.target, clientX: e.clientX, buttons: 0 };
  if (!(e.metaKey || e.ctrlKey)) return set(null); // Andy 2026-12-12: the ◁▷ set-here flags show only while ⌘ is held
  if (!S.playing && S.cursor != null && Math.abs(beatToX(S.cursor, r.width) - x) < 16) return set({ t, b: S.cursor });
  const b = e.altKey ? xToBeat(e.clientX, cm) : snapGrid(xToBeat(e.clientX, cm)); // ⌥ = no snap, as in Live
  set({ t, b });
}
let lastClipHover = null;
addEventListener('keydown', (e) => { if ((e.key === 'Meta' || e.key === 'Control') && lastClipHover && document.querySelector('#clipm:hover')) onClipHover(Object.assign({}, lastClipHover, { metaKey: true, altKey: e.altKey })); });
addEventListener('keyup', (e) => { if ((e.key === 'Meta' || e.key === 'Control') && S.cmPlus) { S.cmPlus = null; draw(); } });
addEventListener('blur', () => { if (S.cmPlus) { S.cmPlus = null; draw(); } });
function onClipPointer(e) {
  const pl = e.target.closest('[data-plus]');
  if (pl && e.button === 0) { e.preventDefault(); const t = pl.dataset.t, b = Math.round(+pl.dataset.b * 1000) / 1000;
    // a Start past the End pushes the End one bar later; an End before the Start pulls the Start one bar earlier (Andy 2026-12-11: no error)
    if (pl.dataset.plus === 'start') { if (b >= clipEnd(t)) S.edit.ends = Object.assign({}, M().ends || {}, { [t]: b + 4 }); S.edit.starts = Object.assign({}, M().starts || {}, { [t]: b }); }
    else { if (b <= clipStart(t)) S.edit.starts = Object.assign({}, M().starts || {}, { [t]: b - 4 }); S.edit.ends = Object.assign({}, M().ends || {}, { [t]: b }); }
    S.sel = pl.dataset.plus; S.cmPlus = null; S.dirty = true; pickClip(t); renderStemCol(); draw(); updateHdr(); return; }
  { const row = e.target.closest('.cmrow'); // Andy 2026-12-12: Shift-drag in a stem's row moves its whole Start..End range
    if (row && e.shiftKey && e.button === 0) { e.preventDefault(); const t = row.dataset.row, s0 = clipStart(t), e0 = clipEnd(t), b0 = xToBeat(e.clientX, $('#clipm')); pickClip(t); S.cmPlus = null;
      const mv = (m) => { const d = snapGrid(xToBeat(m.clientX, $('#clipm')) - b0); S.edit.starts = Object.assign({}, M().starts || {}, { [t]: s0 + d }); S.edit.ends = Object.assign({}, M().ends || {}, { [t]: e0 + d }); S.dirty = true; draw(); updateHdr(); };
      const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); $('#clipm').style.cursor = ''; renderStemCol(); };
      $('#clipm').style.cursor = 'grabbing'; addEventListener('pointermove', mv); addEventListener('pointerup', up); return; } }
  const el = e.target.closest('.cm');
  if (!el) { const row = e.target.closest('.cmrow'); if (row && e.button === 0) pickClip(row.dataset.row); return; } // clicking anywhere in a stem's row picks it
  if (e.metaKey || e.ctrlKey) { // back to the rule's own place
    const k = el.dataset.id === 'start' ? 'starts' : 'ends', o = Object.assign({}, M()[k] || {}); (el.dataset.tags ? el.dataset.tags.split(',') : [S.clip]).forEach((t) => delete o[t]); S.edit[k] = o; S.dirty = true; renderStemCol(); draw(); return;
  }
  if (e.button !== 0) return;
  const id = el.dataset.id, tag = el.dataset.tags || S.clip, tags = [tag]; S.sel = id; e.preventDefault();
  pickClip(tag); // clicking a stem's flag shows and plays that stem
  const mv = (m) => { creepDrag(m, mv);
    const b = snapGrid(xToBeat(m.clientX, $('#clipm')));
    if (id === 'start') { const o = Object.assign({}, M().starts || {}); tags.forEach((t) => { o[t] = Math.min(b, clipEnd(t) - 1); }); S.edit.starts = o; }
    else S.edit.ends = Object.assign({}, M().ends || {}, { [tag]: Math.max(b, clipStart(tag) + 1) });
    S.dirty = true; draw(); updateHdr();
  };
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); renderStemCol(); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up); draw(); updateHdr();
}
// Cmd-click (or Delete): remove a marker. The One stays: drag it, or double-click an Intro to make it The One.
function removeMarker(id) {
  if (id === 'drop') return toast('Bar 1 stays. Drag it, or make another marker Bar 1.');
  if (id === 'intro') { S.edit.intro = 'none'; S.edit.intro_time = null; }
  else if (id === 'fill') S.edit.fill = null;
  else if (id.startsWith('w')) {
    const k = +id.slice(1); if (S.warp.length <= 2 || S.warp[k][0] === 0) return toast('Bar 1 marker and the last two markers stay.');
    const ml = markLabel(k); if (ml === 'intro') { S.edit.intro = 'none'; S.edit.intro_time = null; }
    S.warp = S.warp.filter((_, i) => i !== k); S.edit.markers = true;
  }
  S.sel = 'drop'; S.dirty = true; buildTrack(); draw();
}
// Marker pads (Andy 22:43-22:51): a fixed 3x4 grid at the top of the right-hand column, one pad per marker, same
// spot on every song, keys laid out like the grid. A tap jumps the waveform there and plays; Fill/tonA/tonB play just
// that part, cycling. Each pad shows its name and bar in its waveform colour; missing ones are greyed.
const PADS = [['intro', 'Intro'], ['drop', 'Bar 1'], ['nextpart', 'Next part'], ['f1', 'fill1'], ['f2', 'fill2'], ['f3', 'fill3'], ['f4', 'fill4'], ['foff', 'fill16'], [null, '']];
function padTarget(id) {
  if (!id || !S.info) return null; const m = M();
  if (id === 'drop') return { b0: S.warp && !S.dispPts ? 0 : beatAt(dropTime()), c: LABC.drop };
  if (id === 'intro') return null;  // Andy 07:36 Dec 16: no Intro flag; the Intro part shows it  // ADR 0083: own slots
  if (id === 'nextpart') { const at = S.cursor ?? 0, p = partsNow().find((q) => q.b > at + 0.01) || partsNow().find((q) => q.b > 0); return p ? { b0: p.b, c: PARTC[p.name] || '#ccc' } : null; }  // UI audit item 7: the next part start after the play point
  const r = regions().find((g) => g.id === id); return r ? { b0: r.b0, b1: r.b1, c: r.c, region: true } : null;
}
function padHit(id) {
  const t = padTarget(id); if (!t) return;
  S.pad = id; zoomTo(t.b0 - S.span * 0.2, S.span);
  if (t.region) { S.sel = 'rg'; S.selRegion = id; S.selRange = [t.b0, t.b1]; } else { S.sel = 'cursor'; S.selRegion = null; S.selRange = null; }
  S.cursor = t.b0; draw(); updateHdr(); play(null, secAt(t.b0));
}
// ⌘⌥-click a pad sets that marker at the play point, or that loop/fill from the selection (Andy 23:12)
function padSet(id) {
  if (!id || !S.warp) return; const lab = PADS.find((p) => p[0] === id)[1], bl = barLen(), sr = S.selRange && S.selRange[1] > S.selRange[0] ? S.selRange : null;
  const at = S.playing && S.playBeat != null ? S.playBeat : (S.cursor ?? S.p0 + S.span / 2);
  if (id === 'nextpart') { const b = Math.round(at / bl) * bl, ps = partsNow(); if (ps.some((p) => Math.abs(p.b - b) < 0.01)) return toast(`A part already starts at ${fmtBeat(b)}.`);
    const prev = ps.filter((p) => p.b < b).pop(); setParts(ps.concat([{ b, name: (prev || {}).name || 'Verse', by: 'andy' }])); return toast(`New part starts at ${fmtBeat(b)}: right-click to name it`); }
  if (['intro', 'drop', 'section'].includes(id)) {
    let b = Math.round(at); if (id === 'section') b = Math.round(b / bl) * bl;
    let k = S.warp.findIndex((m) => Math.abs(m[0] - b) < 0.05); if (k < 0) { addWarpAt(b); k = S.warp.findIndex((m) => Math.abs(m[0] - b) < 0.05); } if (k < 0) return;
    if (id === 'drop') { set111(k); autoGrid(); } else if (id === 'section') labelSection(k); else labelMarker(k);
    return toast(`${lab} set at ${fmtBeat(id === 'drop' ? 0 : b)}`);
  }
  let a0, a1;
  if (sr) { a0 = sr[0]; a1 = sr[1]; }
  else if (id[0] === 'f') { const bar = Math.floor(at / bl) * bl, kind = id.slice(1); a0 = kind === 'off' ? (Math.abs(at * 2 - Math.round(at * 2)) < 1e-6 && at % 1 ? at : Math.floor(at) + 0.5) : bar + (+kind - 1); a1 = bar + bl; }
  else { a0 = Math.floor(at / bl) * bl; a1 = a0 + bl * (+((S.settings || {}).sectionBars) || 8); }
  if (id[0] !== 'f') { a0 = Math.round(a0 / bl) * bl; a1 = Math.max(a0 + bl, Math.round(a1 / bl) * bl); }
  const nid = id[0] === 'f' ? setRegion('fnew', a0, a1) : setRegion(id, a0, a1);
  S.sel = 'rg'; S.selRegion = nid; S.selRange = null; draw(); updateHdr();
  toast(`${id[0] === 'f' ? fillTag(fillKind(a0)) : lab} set from ${fmtBeat(a0)} to ${fmtBeat(a1)}`);
}
/* Andy 01:15 Dec 15: no ⌘⌥ pad keys any more; padSet stays for the pads' own menus */
// Andy 2026-12-13 23:19-23:23: the pads are their own pane, top-left outside the waveform: a Folders | Pads tab in the
// folder corner; the corner's edge drags to size it (remembered), the pads stay square and fill it.
S.padsOpen = localStorage.getItem('corner') === 'pads';
whenReady(() => setPadsOpen(S.padsOpen));
function setPadsOpen(on) { S.padsOpen = !!on; localStorage.setItem('corner', on ? 'pads' : 'folders');
  if (on && !sizes.padsSeen2) { sizes.padsSeen2 = true; sizes.padsW = Math.max(sizes.padsW || 0, 400); sizes.libH = Math.max(sizes.libH, Math.min(Math.round(innerHeight * 0.52), 520)); sizes.libFrac = sizes.libH / innerHeight; localStorage.setItem('sizes', JSON.stringify(sizes)); }
  document.querySelectorAll('#lctabs .lct').forEach((b) => { const me = (b.dataset.lc === 'pads') === S.padsOpen; b.classList.toggle('on', me); b.setAttribute('aria-selected', me); });
  applySizes(); renderPads(); if (S.full) draw(); }
document.addEventListener('click', (e) => { const t = e.target.closest('#lctabs .lct'); if (t) setPadsOpen(t.dataset.lc === 'pads'); });
function fitPads() { const el = $('#pads'), lc = el && el.parentElement; if (!el || !lc || !S.padsOpen) return; const hd = el.querySelector('.phd'), tb = $('#lctabs');
  const w = lc.clientWidth - 12, h = lc.clientHeight - (tb ? tb.offsetHeight : 0) - (hd ? hd.offsetHeight + 6 : 0) - 12, c = Math.max(18, Math.floor(Math.min((w - 7 * 3) / 8, (h - 7 * 3) / 8)));
  el.style.setProperty('--pc', c + 'px');
  requestAnimationFrame(() => el.querySelectorAll('.pc[data-pr]').forEach((b) => { b.style.fontSize = ''; let f = parseFloat(getComputedStyle(b).fontSize), n = 0;  // a long word shrinks until it fits its pad
    while (n++ < 12 && f > 6 && (b.scrollWidth > b.clientWidth || b.scrollHeight > b.clientHeight)) { f -= 0.5; b.style.fontSize = f + 'px'; } })); }
function renderPads() { const el = $('#pads'); if (!el) return typeof PUSH !== 'undefined' && PUSH.leds();  /* the pads pane is parked (Andy 03:38 Dec 15); a Push still gets its lights */ el.classList.toggle('open', !!S.padsOpen); fitPads(); const h = PUSH.html(); PUSH.leds(); if (el._h !== h) { el.innerHTML = h; el._h = h; fitPads(); } }
document.addEventListener('click', (e) => { const b = e.target.closest('.pad[data-pad]'); if (!b) return; if (e.metaKey && e.altKey) padSet(b.dataset.pad); else padHit(b.dataset.pad); });
function introBeat() { const ip = partsNow().find((p) => p.name === 'Intro'); return ip ? ip.b : null; }  // Andy 07:36 Dec 16: the Intro is just a part (before or after the Groove)
function markerList() {
  const out = [{ id: 'drop', label: 'Bar 1', at: S.warp && !S.dispPts ? 0 : beatAt(dropTime()), c: LABC.drop }];
  const fl = (Object.assign({}, S.info.mark || {}, S.edit)).fill; if (fl) out.push({ id: 'fill', label: 'Fill', at: beatAt(fl[0]), c: '#a3a3a3' });
  return out;
}
function clipTags() { return ['ful'].concat((S.info.stems || []).filter((s) => s.tag !== 'fill' && !s.silent).map((s) => s.tag)); }
function clipMarks() { return [{ id: 'start', label: `Start (${S.clip})`, at: clipStart(S.clip) }, { id: 'end', label: `End (${S.clip})`, at: clipEnd(S.clip) }];
}
function qFlags() { const q = S.q; if (!q || q.rel !== S.song || q.answered || !(q.topic === 'drop' || q.topic === 'section')) return [];
  const at = qMarkT(q); return q.opts.slice(0, 2).map((t, k) => ['ABC'[k], +t]).filter(([, t]) => Math.abs(t - at) > 0.05); }
function restartDrag(e) { // drag the pink Restart marker along the beats (Live-style); saved when let go
  if (isLocked()) return toast(VER_MSG, 3000);
  const cv = $('#cv'), mv = (ev) => { creepDrag(ev, mv); const r = cv.getBoundingClientRect(); S.rstDrag = secAt(Math.round(xToBeat(ev.clientX))); draw(); };
  const up = async () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); const t = S.rstDrag; if (t == null) return;
    try { await api('/api/song/restart', { rel: S.song, t }); S.info.mark.restarts = [Math.round(t * 1e4) / 1e4]; } catch (x) { toast(x.message, 4000); } S.rstDrag = null; draw(); updateHdr(); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
}
function onWavePointer(e) {
  const cv = $('#cv'), r = cv.getBoundingClientRect(), w = r.width, x = e.clientX - r.left, y = e.clientY - r.top;
  { const rt = restartT(); if (e.button === 0 && rt != null && y >= WARP_LANE && y <= WARP_LANE + 22 && Math.abs(x - beatToX(Math.round(beatAt(rt)), w) - 8) <= 10) { e.preventDefault(); return restartDrag(e); } }
  { const f = e.button === 0 && y >= WARP_LANE && y <= WARP_LANE + 22 && qFlags().find(([, t]) => x >= beatToX(beatAt(t), w) - 2 && x <= beatToX(beatAt(t), w) + 20);
    if (f) { e.preventDefault(); return reviewPlay(f[1]); } } // the faint other guess: a click hears it (drag the marker there to take it)
  const rh = regionAtY(x, w, y, r.height), nearWarp = S.warp && S.warp.some((m) => m[0] !== 0 && Math.abs(beatToX(m[0], w) - x) < 7 && y < WARP_LANE);
  if (rh && e.button === 0 && !nearWarp) { // an edge, or the name tab (moves it)
    const [g, edge] = rh, loop = g.id[0] !== 'f', bl = barLen(), start = xToBeat(e.clientX); let id = g.id;
    const sn = (b) => loop ? Math.round(b / bl) * bl : Math.round(b * 2) / 2, minLen = loop ? bl : 0.5;  // fills: half a beat (Andy 22:14 Dec 17)
    S.sel = 'rg'; S.selRegion = id; e.preventDefault(); cv.setPointerCapture(e.pointerId);
    const mv = (m) => { if (moved) creepDrag(m, mv); const b = xToBeat(m.clientX); let n = [g.b0, g.b1];
      if (edge === 0) n[0] = Math.min(sn(b), g.b1 - minLen); else if (edge === 1) n[1] = Math.max(sn(b), g.b0 + minLen); else { const d = loop ? Math.round((b - start) / bl) * bl : Math.round((b - start) * 2) / 2; n = [g.b0 + d, g.b1 + d]; }
      if (Math.abs(m.clientX - e.clientX) < 3 && !moved) return; moved = true;
      id = setRegion(id, n[0], n[1]); S.selRegion = id; draw(); updateHdr(); };
    let moved = false;
    const up = () => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up);
      if (!moved) { S.selRange = [g.b0, g.b1]; S.cursor = g.b0; draw(); updateHdr(); play(null, secAt(g.b0)); } }; // a click on its tab plays just it, cycling
    cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up); draw(); updateHdr(); return;
  }
  if (S.warp) {
    const k = S.warp.findIndex((m) => m[0] !== 0 && Math.abs(beatToX(m[0], w) - x) < 7 && y < WARP_LANE);  // Bar 1 has no tab: its handle is the 1 on the bar numbers (Andy 03:22 Dec 17)
    if (k >= 0 && (e.metaKey || e.ctrlKey)) { e.preventDefault(); wSelToggle(k); draw(); updateHdr(); return; }  // Andy 02:54 Dec 17 (Live): ⌘-click picks several markers (double-click or Delete removes)
    if (k < 0 || !wSelSet().has(k)) S.wmulti = [];  // a plain click on anything else drops the multi-pick
    if (k >= 0 && S.warp[k][0] !== 0) return dragWarp(e, k);
    if (k < 0 && S.ghost && e.button === 0) { // grab the hover marker: it becomes a warp marker and drags (Live)
      const nb = Math.round(beatAt(S.ghost.t) * 1000) / 1000;
      if (!S.warp.some((m) => Math.abs(m[0] - nb) < 0.01)) { S.warp = S.warp.concat([[nb, S.ghost.t]]).sort((a, c) => a[0] - c[0]); S.edit.markers = true; S.dirty = true; }
      if ((e.metaKey || e.ctrlKey) && !S.ghost.plus) wPinNeighbours(S.ghost.t);  // Andy 02:54 Dec 17 (Live): ⌘ also pins the hits either side, so only this hit moves
      S.ghost = null; S.madeAt = Date.now(); return dragWarp(e, S.warp.findIndex((m) => Math.abs(m[0] - nb) < 0.01));
    }
  }
  // click: play point; click-drag: select a section (snaps to the grid), as in Live. Cmd+L loops it.
  if (e.button !== 0) return;
  // Andy 2026-12-11: the play point snaps to the grid in use; hold Cmd to place it freely
  const sn = (b) => (e.metaKey || e.ctrlKey ? b : snapGrid(b));
  S.sel = 'cursor'; S.cursor = sn(xToBeat(e.clientX)); S.selRange = null; S.tapClick = S.playing ? S.cursor : null; draw(); updateHdr();
  if (S.playing) play();
  const x0 = e.clientX, b0 = Math.round(xToBeat(e.clientX)); cv.setPointerCapture(e.pointerId);  // Andy 22:14 Dec 17: a selection snaps only to beats
  const mv = (m) => { if (Math.abs(m.clientX - x0) < 4) return; creepDrag(m, mv); const b1 = Math.round(xToBeat(m.clientX)); S.selRange = b1 === b0 ? null : [Math.min(b0, b1), Math.max(b0, b1)]; if (S.selRange) S.cursor = S.selRange[0]; draw(); updateHdr(); };
  const up = (u) => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up);
    /* Andy 08:14 Dec 16: a click (no drag) in the bottom half of the waveform picks that part and puts the play-from line on its start, so Space plays it from the beginning */
    if (!S.selRange && Math.abs(u.clientX - x0) < 4 && !rh && y > WARP_LANE + (r.height - WARP_LANE) / 2 && S.warp) { const b = xToBeat(u.clientX), ps = partsNow(); let i = -1; ps.forEach((p, k) => { if (p.b <= b + 0.001) i = k; });
      if (i >= 0 && ps[i].name && !partGuess(ps[i])) { S.selRegion = null; return pickPartAt(b); } }
    if (!S.selRange && Math.abs(u.clientX - x0) < 4 && rh && rh[1] === 2 && !nearWarp) { // a click on a region plays just it, cycling (item 17)
      S.sel = 'rg'; S.selRegion = rh[0].id; S.selRange = [rh[0].b0, rh[0].b1]; S.cursor = rh[0].b0; draw(); updateHdr(); return play(null, secAt(rh[0].b0)); }
    S.selRegion = null; if (S.playing && S.selRange) play(null, secAt(S.selRange[0])); }; // dragging a selection loops it right away
  cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up);
}
/* Andy 03:16-03:22 Dec 17: the Groove is now "Bar 1", and its only handle is the outlined 1 on the bar numbers (no flag,
   no warp tab under it). Dragging the 1 is what dragging the flag was: it snaps to a hit, the grid rebuilds as it moves,
   Shift slides the audio under it instead. A click without a drag puts the play-from line on bar 1. */
function dragBar1(e) {
  const el = $('#ruler'), r = $('#cv').getBoundingClientRect(), w = r.width, k = S.warp.findIndex((m) => m[0] === 0); if (k < 0) return;
  if (isLocked()) return toast(VER_MSG, 3000);
  { const x0c = e.clientX; el.addEventListener('pointerup', function cl(u) { el.removeEventListener('pointerup', cl); if (Math.abs(u.clientX - x0c) < 3) { S.sel = 'w' + k; S.cursor = 0; S.selRange = null; if (S.playing) play(); draw(); updateHdr(); } }); }
  if (!e.shiftKey) { // Live: Groove moves over the still waveform (snapping to a hit); on release that hit becomes the Groove
      S.sel = 'w' + k; e.preventDefault(); el.setPointerCapture(e.pointerId); const x0 = e.clientX; S.drag111 = null;
      // Andy 03:21: fine control. A hit within 6 px wins, else the grid at this zoom (finer when zoomed in); ⌥ = no snap
      const hitNear = (cx, free) => { if (free) return Math.round(secAt(xToBeat(cx)) * 1000) / 1000; const px = cx - r.left; let best = 6, t = null;
        for (const h of (S.info.beats || []).concat(S.warp.filter((q, j) => j !== k).map((q) => q[1]))) { const d = Math.abs(beatToX(beatAt(h), w) - px); if (d < best) { best = d; t = h; } }
        if (t != null) return t;
        /* Andy 01:44 Dec 15: zoomed in past the finest grid (a grid step wider than 40 px), Groove moves freely, to the ms */
        if (S.snap === false || gridNow() * w / S.span > 40) return Math.round(secAt(xToBeat(cx)) * 1000) / 1000;
        return secAt(snapGrid(xToBeat(cx))); };
      /* Andy 20:52 Dec 16: while the Groove is held, the song shows as it would be with the Groove there: the grid,
         bar numbers, parts and Start renumbered from the held spot (the view follows, so the audio stays under the
         pointer). Nothing is kept until release; then the grid is rebuilt from it (autoGrid). */
      const keep = { warp: S.warp, edit: S.edit, dirty: S.dirty, wfSkip: S.wfSkip, p0: S.p0 }, back = () => Object.assign(S, keep);
      // a move under half a beat is a nudge (move111 moves the flag itself, no renumbering): no shift to show
      const shiftOf = (t) => { const d = beatAt(t); return Math.abs(d) < 0.5 ? 0 : Math.abs(d - Math.round(d)) < 0.05 ? Math.round(d) : d; };
      let lastD = 0;
      const mv = (m) => { if (Math.abs(m.clientX - x0) < 3 && !S.drag111) return; creepDrag(m, mv); keep.p0 += S.p0 - (keep.p0 - lastD); back();  // keeps a creepDrag scroll
        const t = hitNear(m.clientX, m.altKey), d = shiftOf(t); S.drag111 = { t }; lastD = d;
        if (d) { S.edit = { ...keep.edit }; renumberFrom(d, -1); S.p0 = keep.p0 - d; } draw(); };
      const up = () => { el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up); const dg = S.drag111; S.drag111 = null; keep.p0 += S.p0 - (keep.p0 - lastD); back();
        if (!dg || Math.abs(dg.t - S.warp[k][1]) < 0.0005) return draw(); const d = shiftOf(dg.t); move111(dg.t); S.p0 = keep.p0 - d; draw(); };
      el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up); draw(); return;
    }
  { // Shift-drag the Groove: its beat stays 0, the audio slides under it (Live's Shift-drag)
      S.sel = 'w' + k; e.preventDefault(); el.setPointerCapture(e.pointerId);
      const t0 = S.warp[k][1], x0 = e.clientX, secPerPx = (secAt(S.p0 + S.span) - secAt(S.p0)) / w;
      const lo = k > 0 ? S.warp[k - 1][1] + 0.01 : 0, hi = k < S.warp.length - 1 ? S.warp[k + 1][1] - 0.01 : S.full.dur;
      const base = S.warp.map((m) => [m[0], m[1]]);
      const mv = (m) => { const nw = base.map((q) => [q[0], q[1]]); nw[k][1] = Math.max(lo, Math.min(hi, t0 - (m.clientX - x0) * secPerPx)); S.warp = nw; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); };
      const up = () => { el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up); };
      el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up); draw(); return;
    }
}
// Live: a warp marker moves along the timeline and its audio comes with it (beat changes, time stays)
function dragWarp(e, k) {
  const cv = $('#cv'); { const ws = wSelSet(); if (ws.size > 1 && ws.has(k)) S.wmulti = [...ws].filter((i) => i !== k).map((i) => S.warp[i][1]); } S.sel = 'w' + k;  // grabbing one of several picked keeps them all picked e.preventDefault(); cv.setPointerCapture(e.pointerId);
  const base = S.warp.map((m) => [m[0], m[1]]), lo = k > 0 ? base[k - 1][0] + 0.05 : -1e9, hi = k < base.length - 1 ? base[k + 1][0] - 0.05 : 1e9;
  if (e.shiftKey) { // Live: Shift-drag moves the waveform under the marker (its beat stays)
    const t0 = base[k][1], x0 = e.clientX, w = cv.getBoundingClientRect().width, spp = (secAt(S.p0 + S.span) - secAt(S.p0)) / w;
    const tlo = k > 0 ? base[k - 1][1] + 0.01 : 0, thi = k < base.length - 1 ? base[k + 1][1] - 0.01 : S.full.dur;
    const mv2 = (m) => { const nw = base.map((q) => [q[0], q[1]]); nw[k][1] = Math.max(tlo, Math.min(thi, t0 - (m.clientX - x0) * spp)); S.warp = nw; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); };
    const up2 = () => { cv.removeEventListener('pointermove', mv2); cv.removeEventListener('pointerup', up2); autoGrid(); };
    cv.addEventListener('pointermove', mv2); cv.addEventListener('pointerup', up2); draw(); return;
  }
  S.dragWarpK = k;
  const grp = [...wSelSet()].filter((i) => base[i][0] !== 0);
  if (grp.length > 1 && grp.includes(k)) { // several picked (⌘-click): they all move by the same amount, the Groove stays (Live)
    const [dlo, dhi] = wGroupRange(base, grp), x0b = xToBeat(e.clientX);
    const mv = (m) => { creepDrag(m, mv); let d = (m.altKey ? xToBeat(m.clientX) : snapGrid(xToBeat(m.clientX))) - (m.altKey ? x0b : snapGrid(x0b)); d = Math.max(dlo, Math.min(dhi, d));
      const nw = base.map((q) => [q[0], q[1]]); for (const i of grp) nw[i][0] = Math.round((base[i][0] + d) * 1000) / 1000; S.warp = nw; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); };
    const up = () => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up); S.dragWarpK = null; autoGrid(); };
    cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up); draw(); updateHdr(); return;
  }
  const it0 = M().intro_time, isIntro = it0 != null && M().intro !== 'none' && Math.abs(base[k][1] - +it0) < 0.005;  // Andy 02:45 Dec 15: the Intro locks to a beat or & (half beat); ⌥ = fine, no snap
  const mv = (m) => { creepDrag(m, mv); const b = Math.max(lo, Math.min(hi, m.altKey ? xToBeat(m.clientX) : isIntro ? Math.round(xToBeat(m.clientX) * 2) / 2 : snapGrid(xToBeat(m.clientX)))); const nw = base.map((q) => [q[0], q[1]]); nw[k][0] = Math.round(b * 1000) / 1000; S.warp = nw; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); };
  const up = () => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up); S.dragWarpK = null; autoGrid(); };
  cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up); draw(); updateHdr();
}
// ---------- several warp markers picked at once (Andy 02:54 Dec 17, Live: ⌘-click). S.wmulti holds the extra picks by
// their audio time, so they stay right when markers are added or removed; S.sel is still the main pick.
function wSelSet() { const out = new Set(); if (!S.warp || !S.sel || !S.sel.startsWith('w')) return out; const k0 = +S.sel.slice(1); if (S.warp[k0]) out.add(k0);
  for (const t of S.wmulti || []) { const i = S.warp.findIndex((m) => Math.abs(m[1] - t) < 0.0005); if (i >= 0) out.add(i); } return out; }
function wSelToggle(k) { const cur = wSelSet(), t = S.warp[k][1];
  if (!cur.size) { S.sel = 'w' + k; S.wmulti = []; return; }
  if (cur.has(k)) { const rest = [...cur].filter((i) => i !== k); S.wmulti = rest.slice(1).map((i) => S.warp[i][1]); S.sel = rest.length ? 'w' + rest[0] : 'cursor'; return; }
  S.wmulti = (S.wmulti || []).concat([t]); }
// how far a group can move (in beats) before it touches a marker that isn't moving
function wGroupRange(base, grp) { const G = new Set(grp); let lo = -1e9, hi = 1e9;
  for (const i of grp) { let j = i - 1; while (j >= 0 && G.has(j)) j--; if (j >= 0) lo = Math.max(lo, base[j][0] + 0.05 - base[i][0]);
    j = i + 1; while (j < base.length && G.has(j)) j++; if (j < base.length) hi = Math.min(hi, base[j][0] - 0.05 - base[i][0]); }
  return [lo, hi]; }
// Live: ⌘ while grabbing a grey hit marker also makes markers on the hits just before and after it, where they sit now
function wPinNeighbours(t) { const hits = (S.info.beats || []).slice().sort((a, b) => a - b), i = hits.findIndex((h) => Math.abs(h - t) < 0.0005); if (i < 0) return;
  const add = [hits[i - 1], hits[i + 1]].filter((h) => h != null).map((h) => [Math.round(beatAt(h) * 1000) / 1000, h]).filter(([b, h]) => !S.warp.some((m) => Math.abs(m[0] - b) < 0.01 || Math.abs(m[1] - h) < 0.002));
  if (add.length) { S.warp = S.warp.concat(add).sort((a, c) => a[0] - c[0]); S.edit.markers = true; S.dirty = true; } }
// grid: adaptive to the zoom unless fixed; Cmd+1 narrower, Cmd+2 wider, Cmd+4 snap on/off
// Live 12: Adaptive Grid Widest..Narrowest (default Narrow), Fixed Grid 8 Bars..1/32, Triplet Cmd+3; the grid in use shows top right
const GRIDS = [32, 16, 8, 4, 2, 1, 0.5, 0.25, 0.125];
const DENS_PX = [160, 80, 40, 20, 10];
function gridBase() {
  if (S.gridFixed) return S.gridFixed;
  const bpp = S.span / Math.max(1, ($('#cv') || {}).clientWidth || 1000), px = DENS_PX[S.gridDensity == null ? 3 : S.gridDensity];
  for (let i = GRIDS.length - 1; i >= 0; i--) if (GRIDS[i] / bpp >= px) return GRIDS[i];
  return GRIDS[0];
}
function gridNow() { return gridBase() * (S.triplet ? 2 / 3 : 1); }
function snapGrid(b) { if (S.snap === false) return b; const g = gridNow(); return Math.round(b / g) * g; }
const gridName = (g) => ({ 32: '8 Bars', 16: '4 Bars', 8: '2 Bars', 4: '1 Bar', 2: '1/2', 1: '1/4', 0.5: '1/8', 0.25: '1/16', 0.125: '1/32' })[g];
const gridLabel = () => (S.snap === false ? 'Off' : gridName(gridBase()) + (S.triplet ? 'T' : ''));
// Cmd+1/Cmd+2: narrower/wider density on the adaptive grid, one size finer/coarser on a fixed grid (as Live)
// Quantize (Cmd+U): warp markers in the selection (all if none) move onto the nearest grid line, keeping their audio
function quantizeMarkers() {
  if (!S.warp) return; const g = gridNow(), sr = S.selRange, w = S.warp.map((m) => [m[0], m[1]]); let n = 0;
  for (let k = 0; k < w.length; k++) { const b = w[k][0]; if (b === 0 || (sr && (b < sr[0] || b > sr[1]))) continue;
    const q = Math.round(Math.round(b / g) * g * 1000) / 1000; if (q === b) continue;
    if ((k > 0 && q <= w[k - 1][0]) || (k < w.length - 1 && q >= w[k + 1][0])) continue; w[k][0] = q; n++; }
  if (!n) return toast('Nothing to quantize: markers already sit on the ' + gridLabel() + ' grid.');
  S.warp = w; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); toast(`Quantized ${n} marker${n > 1 ? 's' : ''} to ${gridLabel()}`);
}
// Andy 18:23: zoom out to just the part of the song that has sound (first to last sound above about -50 dB, a little margin)
function soundSpan() { const A = S.full; if (!A || !A.mx) return null; if (A._snd) return A._snd; const n = A.mx.length, th = 0.003, loud = (i) => Math.max(Math.abs(A.mx[i]), Math.abs(A.mn[i])) >= th; let i0 = 0, i1 = n - 1;
  while (i0 < n && !loud(i0)) i0++; while (i1 > i0 && !loud(i1)) i1--; return (A._snd = [(i0 * A.B) / A.sr, ((i1 + 1) * A.B) / A.sr]); }
function zoomSound() { const sp = soundSpan(); if (!sp) return; if (S._zs && S._zs[0] === S.p0 && S._zs[1] === S.span && S._zs[2]) { const [p0, span] = S._zs[2]; S._zs = null; return zoomTo(p0, span); }  /* a second tap goes back */
  const back = [S.p0, S.span]; S.zoomStack = (S.zoomStack || []).concat([[S.p0, S.span]]); const a = beatAt(sp[0]), z = beatAt(sp[1]), m = Math.max(1, (z - a) * 0.02); S.followPaused = false; zoomTo(a - m, z - a + 2 * m); S._zs = [S.p0, S.span, back]; }
function zoomWhole() { S.zoomStack = (S.zoomStack || []).concat([[S.p0, S.span]]); zoomTo(-1e9, 1e9); }  /* zoomTo caps it at the sound */
// hover marker: over the warp marker strip (as in Live), the nearest transient within a few pixels shows a ghost marker
function onWaveHover(e) {
  const cv = $('#cv'), r = cv.getBoundingClientRect(), y = e.clientY - r.top, x = e.clientX - r.left; let g = null;
  if (S.warp && e.buttons === 0 && y < WARP_LANE && !(S.warp.some((m) => Math.abs(beatToX(m[0], r.width) - x) < 7))) {
    let best = 11; for (const t of S.info.beats || []) { const d = Math.abs(beatToX(beatAt(t), r.width) - x); if (d < best) { best = d; g = { t }; } }
  }
  if (e.buttons === 0) { const k = S.warp && y < WARP_LANE ? S.warp.findIndex((m) => m[0] !== 0 && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1, rh = regionAtY(x, r.width, y, r.height), hr = rh ? rh[0].id + ':' + rh[1] : null;
    if (k !== S.hoverWarp || hr !== S.hoverRg) { S.hoverWarp = k; S.hoverRg = hr; draw(); }
    cv.style.cursor = rh && rh[1] < 2 ? 'ew-resize' : '';  /* Andy 21:02: resize arrow on a loop/fill bar's edge */
    S.hoverNote = k >= 0 ? noteHint(warpNoteKey(k)) : rh ? noteHint(rh[0].id) : ''; } // ADR 0079: what would move lights up (no special cursors)
  if (S.warp && e.buttons === 0) { const k = y < WARP_LANE ? S.warp.findIndex((m) => m[0] !== 0 && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1, lb = k >= 0 ? markLabel(k) : null;
    cv.title = [lb ? { drop: 'Bar 1', intro: 'Intro', section: 'Warp marker' }[lb] + ' · ' + fmtBeat(S.warp[k][0]) : '', S.hoverNote ? 'Note: ' + S.hoverNote : ''].filter(Boolean).join('\n'); }  // Andy 08:36: hover shows the marker's note
  // Andy 2026-12-11: with the transport stopped, hovering the marker strip over the play point shows a + that adds a warp marker exactly there
  if (S.warp && e.buttons === 0 && y < WARP_LANE && !S.playing && S.cursor != null && Math.abs(beatToX(S.cursor, r.width) - x) < 7
    && !S.warp.some((m) => Math.abs(m[0] - S.cursor) < 0.05)) g = { t: secAt(S.cursor), plus: true };
  if ((g && g.t) !== (S.ghost && S.ghost.t) || !!(g && g.plus) !== !!(S.ghost && S.ghost.plus)) { S.ghost = g; if (g && g.plus) cv.title = 'Add a warp marker at the play point'; draw(); }
}
// right-click a warp marker (or the waveform): Live's warp menu
function songNoteItem(e) { return [ic('pencil', 12) + (noteHint('song') ? ' Edit song note…' : ' Song note…'), () => setTimeout(() => notePanel('song', 'Note on the whole song', SONG_TAGS, e.clientX, e.clientY), 0)]; }  // Andy 08:35 Dec 13
function onWaveMenu(e) {
  e.preventDefault(); const cv = $('#cv'), r = cv.getBoundingClientRect(), x = e.clientX - r.left;
  const k = S.warp ? S.warp.findIndex((m) => m[0] !== 0 && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1;
  const tp = tempoNow().toFixed(2), items = [];
  if (k >= 0) { S.sel = 'w' + k; draw(); // Andy 2026-12-11: right-clicking a warp marker only picks its label
    const lab = markLabel(k), dot = (v) => ic(lab === v ? 'dot' : 'circle', 12) + ' ';
    const none = () => { if (lab === 'drop') return toast('Make another marker Bar 1 first.'); if (lab === 'section') { S.edit.section = null; S.dirty = true; draw(); updateHdr(); return; } if (lab) { S.edit.intro = 'none'; S.edit.intro_time = null; S.dirty = true; draw(); updateHdr(); } };
    const sw = (c) => `<span style="display:inline-block;width:9px;height:9px;margin:0 6px 0 2px;background:${c};border:1px solid #000;vertical-align:-1px"></span>`;
    items.push([dot(null) + sw('#f3b166') + 'None (regular warp marker)', none], [dot('drop') + sw(LABC.drop) + 'Bar 1', () => { set111(k); autoGrid(); }], [ic('pencil', 12) + (noteHint(warpNoteKey(k)) ? ' Edit note…' : ' Note…'), () => { const key = warpNoteKey(k), lab = markLabel(k); setTimeout(() => notePanel(key, 'Note on ' + (lab ? ({ drop: 'Bar 1', intro: 'the Intro', section: 'the next part start' })[lab] : 'this warp marker'), MARKER_TAGS, e.clientX, e.clientY), 0); }]);
    if (M().intro_time != null && Math.abs(S.warp[k][1] - +M().intro_time) < 0.005 && introOff()) items.splice(items.length - 1, 0, ['↔ Put the Intro on a 1 (⌘Z undoes)', introFix]);
    items.pop();  // Andy 08:41: right-click opens the note box straight away (typing ready, Enter saves); the label picks sit above it
    { const key = warpNoteKey(k); notePanel(key, 'Note on ' + (lab ? ({ drop: 'Bar 1', intro: 'the Intro', section: 'the next part start' })[lab] : 'this warp marker'), MARKER_TAGS, e.clientX, e.clientY, items); }
    return;
  }
  { const b = xToBeat(e.clientX), sr = S.selRange, rh = regionAtY(x, r.width, e.clientY - r.top, r.height), bl = barLen(); // ADR 0076 item 20: mark a region from a selection on any stem
    const mark = (id) => () => { let a0 = sr[0], a1 = sr[1]; if (id !== 'fill') { a0 = Math.round(a0 / bl) * bl; a1 = Math.max(a0 + bl, Math.round(a1 / bl) * bl); }
      const nid = id === 'fill' ? setRegion('fnew', a0, a1) : setRegion(id, a0, a1); S.sel = 'rg'; S.selRegion = nid; S.selRange = null; draw(); updateHdr();
      toast(`Marked as (${fillTag(fillKind(a0))}). It's cut when you Set.` + ' Right-click its bar to add a note.', 5000); };
    if (rh) return /* a right-click on a loop/fill bar always opens that bar's menu (walkthrough) */ notePanel(rh[0].id, 'Note on ' + rh[0].label, rh[0].id[0] === 'f' ? FILL_TAGS : LOOP_TAGS.concat(LOOP_WHY), e.clientX, e.clientY, [[`Remove ${rh[0].label}`, () => { setRegion(rh[0].id, null); S.selRegion = null; draw(); updateHdr(); }]]);
    if (sr && b >= sr[0] && b <= sr[1]) items.push(['Mark as Fill', mark('fill')], ['Loop Selection  ⌘L', loopSelection], null); }  // Andy 08:41
  // Andy 15:25 Dec 17 (audit 12): part things (type, remove, new part, chords, song note) live on the parts bar's menu; the waveform keeps warp, Bar 1, zoom and Quantize
  if (k < 0 && S.warp) { const b = xToBeat(e.clientX), t = secAt(b);
    const mk = () => { addWarpAt(b); return S.warp.findIndex((m) => Math.abs(m[1] - t) < 0.002); };
    items.push(['Add Warp Marker at Playhead  ⌘I', () => warpAtPlayhead(false)], ['Set Bar 1 Here', () => { const i = mk(); if (i >= 0) set111(i); }], ['Warp From Here', () => { const i = mk(); if (i >= 0) warpFromHere(i); }], null); }
  items.push(['Zoom To Fit  =', () => { if (!S.selRange) return toast('Select a range first (drag in the waveform).'); S.zoomStack = (S.zoomStack || []).concat([[S.p0, S.span]]); zoomTo(S.selRange[0], S.selRange[1] - S.selRange[0]); }],
    ['Zoom Back  -', () => { if ((S.zoomStack || []).length) { const [p, sp] = S.zoomStack.pop(); zoomTo(p, sp); } }],
    ['Fit Content To View Width  0', zoomWhole], null,
    ['Quantize  ⌘U', quantizeMarkers]);  // Andy 10:27: no grid settings in this menu (⌘1-⌘4 still work)
  const mnu = $('#ctx'); mnu.innerHTML = items.map((it, i) => it ? `<button data-i="${i}">${it[0]}</button>` : '<hr>').join('');
  mnu.style.display = 'block'; mnu.style.left = Math.min(e.clientX, innerWidth - 240) + 'px'; mnu.style.top = Math.min(e.clientY, innerHeight - mnu.offsetHeight - 8) + 'px';
  mnu.onclick = (ev) => { const b = ev.target.closest('button'); if (!b) return; mnu.style.display = 'none'; items[+b.dataset.i][1](); };
}
addEventListener('pointerdown', (e) => { const m = $('#ctx'); if (m && m.style.display === 'block' && !e.target.closest('#ctx')) m.style.display = 'none'; });
addEventListener('keydown', (e) => { const m = $('#ctx'); if (e.key === 'Escape' && m && m.style.display === 'block') { m.style.display = 'none'; e.stopImmediatePropagation(); } }, true);  // Esc closes any right-click menu
addEventListener('pointerdown', (e) => { const c = $('#chglist'); if (c && c.classList.contains('open') && !e.target.closest('#chglist')) c.classList.remove('open'); });
// Set The One Here: renumber the grid so this marker is the 1 (markers keep their audio; nothing re-detected)
// labels sit on warp markers: The One is the marker at beat 0; the Intro/Pickup is the marker at its time
function markLabel(k) {
  const w = S.warp[k]; if (w[0] === 0) return 'drop';
  const m = M();  // (no Intro marker any more: the Intro part's start is the Intro)
  if (m.section && (Math.abs(m.section[1] - w[1]) < 0.02 || m.section[0] === w[0])) return 'section';
  return null;
}
// Andy 2026-12-12 05:18: the Section is the marker on a later 1 (often the next section change) that, with the Drop,
// sets the grid. Labelling one (or dragging one warp marker) rebuilds the grid from the Drop and the Section on Save.
function labelSection(k) {
  // Andy 2026-12-13: a marker he put on bar 9 by ear sits a little off the counted 1; take the nearest 1 (within half a beat)
  const b0 = S.warp[k][0], p = bpos(b0), b = Math.round((p <= barLen() / 2 ? b0 - p : b0 + barLen() - p) * 1000) / 1000;
  if (b < barLen() || Math.abs(b - b0) > 0.5) return toast(`A Section goes on a 1 after Bar 1. This marker is at ${fmtBeat(b0)}: drag it onto a 1 first.`, 5000);
  if (b !== b0) { S.warp[k][0] = b; S.edit.markers = true; }
  S.edit.section = [b, S.warp[k][1]]; S.dirty = true; S.sel = 'w' + k; draw(); updateHdr(); autoGrid();
}
function labelMarker(k) {
  if (S.warp[k][0] === 0) return toast('This is Bar 1. Make another marker Bar 1 first.');
  S.edit.intro_time = S.warp[k][1]; S.edit.intro = 'downbeat';  // the Pickup is gone (Andy 05:22 Dec 15): a label is the Intro
  S.dirty = true; S.sel = 'w' + k; draw(); updateHdr();
}
function move111(t) { // Groove to time t: that spot becomes a warp marker and the new One
  let i = S.warp.findIndex((q) => Math.abs(q[1] - t) < 0.002);
  if (i < 0 && Math.abs(beatAt(t)) < 0.5) { const k = S.warp.findIndex((q) => q[0] === 0), lo = k > 0 ? S.warp[k - 1][1] : 0, hi = k < S.warp.length - 1 ? S.warp[k + 1][1] : S.full.dur; // a small nudge: Groove itself moves
    if (k >= 0 && t > lo + 0.01 && t < hi - 0.01) { S.warp = S.warp.map((m, j) => (j === k ? [0, Math.round(t * 1000) / 1000] : m)); S.edit.markers = true; S.edit.drop = S.warp[k][1]; S.edit.regrid = true; S.dirty = true; S.sel = 'w' + k; autoGrid(); draw(); updateHdr(); } return; }
  if (i < 0) { addWarpAt(beatAt(t)); i = S.warp.findIndex((q) => Math.abs(q[1] - t) < 0.002); }
  if (i >= 0) { set111(i); S.sel = 'w' + i; autoGrid(); draw(); updateHdr(); } }
function set111(k, light) {  // light: no stem-column rebuild (the Push knob steps; rebuilt once the knob stops)
  let d = S.warp[k][0]; if (!d) return;
  // a new 1 within ~0.05 beat of the old grid's beat shifts everything by whole beats, so the old markers stay on whole beats (Dark and Lovely, 2026-12-13)
  if (Math.abs(d - Math.round(d)) < 0.05) d = Math.round(d);
  renumberFrom(d, k); S.edit.markers = true; S.edit.drop = S.warp[k][1]; S.dirty = true;
  S.sel = 'w' + k; if (!light) buildTrack(); draw();
}
/* Groove moves to what was beat d: every beat number shifts by d, but nothing moves in the audio (as in Live).
   Andy 01:27 Dec 15: parts, loops, the Section and loop1/loop2 keep their place too (they used to slide with the Groove). */
function renumberFrom(d, k) { S.wfSkip = true;  /* its own shift of parts/loops (Andy 01:27-01:49) wins over the follow */
  if (!d || !S.warp) return; const r3 = (x) => Math.round((x - d) * 1000) / 1000;
  S.warp = S.warp.map((m, i) => [i === k ? 0 : r3(m[0]), m[1]]);
  const mm = M(), sh = (o) => Object.fromEntries(Object.entries(o || {}).map(([t, b]) => [t, b - d]));
  if (mm.starts) { S.edit.starts = sh(mm.starts); delete S.edit.starts.ful; } /* Live moves the Start to the new One */ if (mm.ends) S.edit.ends = sh(mm.ends); if (mm.loop) S.edit.loop = [mm.loop[0] - d, mm.loop[1] - d];
  /* Andy 01:48 Dec 15: the part (and loop) that started on the Groove moves with it, unless another part start lies between */
  const lo = Math.min(0, d), hi = Math.max(0, d), between = (mm.parts || []).some((q) => Math.abs(q.b) > 0.01 && q.b >= lo - 0.01 && q.b <= hi + 0.01);  /* a part start between, or on the new spot */
  const onOne = (q) => Math.abs(q.b) < 0.01 && !between;
  if ((mm.parts || []).length) S.edit.parts = mm.parts.map((q) => ({ ...q, b: onOne(q) ? 0 : r3(q.b) }));
  if ((mm.loops || []).length) S.edit.loops = mm.loops.map((q) => ({ ...q, b: onOne(q) ? 0 : r3(q.b) }));
  if (mm.section && mm.section[0] != null) S.edit.section = [r3(+mm.section[0]), mm.section[1]];
  for (const id of ['secA', 'secB']) if (Array.isArray(mm[id]) && mm[id].length === 2) S.edit[id] = [r3(mm[id][0]), r3(mm[id][1])];
  S.p0 -= d; if (S.cursor != null) S.cursor = Math.abs(S.cursor) < 0.01 ? 0 : r3(S.cursor);  /* Andy 01:49: a play-from line on the Groove moves with it */ if (S.lastPlayed != null) S.lastPlayed = r3(S.lastPlayed); if (S.selRange) S.selRange = [r3(S.selRange[0]), r3(S.selRange[1])];
}
// Warp From Here (Straight) / Warp N BPM From Here: one tempo from this marker to the end
// Warp From Here: re-warp right of this marker from the detected beats, one marker per bar (as Live's auto-warp)
function warpFromHere(k) {
  const w = S.warp, b0 = w[k][0], t0 = w[k][1], bs = (S.info.beats || []).filter((t) => t > t0 + 0.05);
  if (bs.length < 4) return toast('Not enough detected beats after this marker.');
  const add = []; let n = 0; for (const t of bs) { n++; const b = b0 + n; if (onOne(b)) add.push([b, t]); }
  const lastT = bs[bs.length - 1]; if (!add.length || add[add.length - 1][1] < lastT - 0.01) add.push([b0 + n, lastT]);
  S.warp = w.slice(0, k + 1).concat(add); S.edit.markers = true; S.dirty = true; draw(); updateHdr(); toast(`Warped from here: ${add.length} markers`);
}
// Live's arrow keys: a warp marker or Start/End moves by the grid; the loop brace nudges by the grid,
// up/down shifts it by its own length, Cmd+left/right resizes it, Cmd+up/down doubles/halves it
function arrowKey(e) {
  const g = gridNow(), dir = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : -1, horiz = e.key === 'ArrowLeft' || e.key === 'ArrowRight';
  if (S.sel === 'part' && horiz && S.selPart != null) return nudgePart(S.selPart, dir * ((PART_NUDGE_SHIFT_BAR ? !e.shiftKey : e.shiftKey) ? 1 : barLen()));
  if (S.sel.startsWith('w') && horiz && S.warp[+S.sel.slice(1)] && S.warp[+S.sel.slice(1)][0] === 0) { // Andy 03:21: nudge the Groove: ← → by the grid, ⌥ ← → by 10 ms
    const t0 = S.warp[+S.sel.slice(1)][1], t = e.altKey ? Math.round((t0 + dir * 0.01) * 1000) / 1000 : secAt(snapGrid(dir * g)); if (t > 0 && t < S.full.dur) move111(t); return true; }
  if (S.sel.startsWith('w') && horiz && wSelSet().size > 1) { const grp = [...wSelSet()].filter((i) => S.warp[i][0] !== 0), [lo, hi] = wGroupRange(S.warp, grp), d = dir * g; if (!grp.length || d < lo || d > hi) return true;
    S.warp = S.warp.map((m, i) => (grp.includes(i) ? [Math.round((m[0] + d) * 1000) / 1000, m[1]] : m)); S.edit.markers = true; S.dirty = true; draw(); updateHdr(); return true; }
  if (S.sel.startsWith('w') && horiz) { const k = +S.sel.slice(1), w = S.warp; if (w[k][0] === 0) return false;
    const nb = w[k][0] + dir * g; if ((k > 0 && nb <= w[k - 1][0]) || (k < w.length - 1 && nb >= w[k + 1][0])) return true;
    S.warp = w.map((m, i) => (i === k ? [nb, m[1]] : m)); S.edit.markers = true; S.dirty = true; draw(); updateHdr(); return true; }
  if ((S.sel === 'start' || S.sel === 'end') && horiz) { const key = S.sel === 'start' ? 'starts' : 'ends', o = Object.assign({}, M()[key] || {});
    const both = e.altKey, d = dir * g; if (both) { const so = Object.assign({}, M().starts || {}), eo = Object.assign({}, M().ends || {}); so[S.clip] = clipStart(S.clip) + d; eo[S.clip] = clipEnd(S.clip) + d; S.edit.starts = so; S.edit.ends = eo; }
    else { o[S.clip] = (S.sel === 'start' ? clipStart(S.clip) : clipEnd(S.clip)) + d; S.edit[key] = o; }
    S.dirty = true; renderStemCol(); draw(); updateHdr(); return true; }
  if (S.sel === 'loop' && false) { const lr = [...(loopRange() || [0, 32])], len = lr[1] - lr[0];
    if (e.metaKey || e.ctrlKey) { if (horiz) lr[1] = Math.max(lr[0] + g, lr[1] + dir * g); else lr[1] = lr[0] + Math.max(g, dir > 0 ? len * 2 : len / 2); }
    else if (horiz) { lr[0] += dir * g; lr[1] += dir * g; } else { lr[0] += dir * len; lr[1] += dir * len; }
    S.edit.loop = lr; S.dirty = true; draw(); updateHdr(); return true; }
  return false;
}
function loopSelection() { // Cmd+L: loop the selection; again (same section, loop on) turns the loop off
  S.undo.push(snapNow()); S.redo = []; // Andy 2026-12-12 06:17: ⌘Z undoes an accidental ⌘L
  const on = loopOn(), sr = S.selRange && S.selRange[1] > S.selRange[0] ? S.selRange : null, t = S.clip;
  if (sr) { // Andy 2026-12-11: a selection becomes the selected stem's Start..End, loop on
    S.edit.starts = Object.assign({}, M().starts || {}, { [t]: sr[0] }); S.edit.ends = Object.assign({}, M().ends || {}, { [t]: sr[1] });
    S.edit.loop_on = true; S.selRange = null; S.cursor = sr[0]; renderStemCol();
  } else S.edit.loop_on = !on;
  S.dirty = true; draw(); updateHdr(); toast((loopOn() ? `${S.clip} Start..End set to ${fmtBeat(loopRange()[0])} to ${fmtBeat(loopRange()[1])}, loop on in Live` : 'Clip loop off in Live') + ' · ⌘Z undoes it');
}
async function onWaveDbl(e) {
  if (S.warp) { const r = $('#cv').getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const k = S.warp.findIndex((m) => Math.abs(beatToX(m[0], r.width) - x) < 7 && y < WARP_LANE);
    if (k >= 0) { if (Date.now() - (S.madeAt || 0) < 600) return; return removeMarker('w' + k); } } // a double-click on the pseudo-marker keeps the marker its first click made
  if (!S.warp) { // no warp yet (the batch hasn't reached this song): build the grid the batch would, then add the marker
    const t0 = secAt(xToBeat(e.clientX)); toast('Building the grid from Bar 1…', 8000);
    S.edit.drop = dropTime(); S.edit.regrid = true; S.dirty = true; await saveSong(true);
    if (!S.warp) return toast('Couldn\'t build a grid for this song.');
    return addWarpAt(beatAt(t0));
  }
  const r = $('#cv').getBoundingClientRect();
  if (e.clientY - r.top >= WARP_LANE) return pickPartAt(xToBeat(e.clientX));  // Andy 05:36 Dec 15: double-click inside a part picks it
  if (S.ghost) return addWarpAt(beatAt(S.ghost.t));
  if (Date.now() - (S.madeAt || 0) < 600) return;  // the first click already made a marker on the hit under the mouse: don't add a second on the grid
  if (e.clientY - r.top >= WARP_LANE) return; // Live 12: markers are added in the marker lane only; the waveform body selects
  addWarpAt(snapGrid(xToBeat(e.clientX)));
}
// Insert Warp Marker (Cmd+I, as Live): at the playhead while playing, else at the play point; snaps to the nearest detected hit unless Alt
function warpAtPlayhead(raw) {
  const b0 = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (b0 == null) return toast('Click the waveform to set the play point first.');
  let b = b0; if (!raw) { const t0 = secAt(b0); let best = 0.08, bt = null; for (const t of S.info.beats || []) { const d = Math.abs(t - t0); if (d < best) { best = d; bt = t; } } if (bt != null) b = beatAt(bt); }
  addWarpAt(b);
}
function addWarpAt(b) {
  const t = secAt(b);
  if (S.warp.some((m) => Math.abs(m[0] - b) < 0.05)) return;
  S.warp = S.warp.concat([[Math.round(b * 1000) / 1000, t]]).sort((a, c) => a[0] - c[0]); S.edit.markers = true; S.dirty = true;
  S.sel = 'w' + S.warp.findIndex((m) => Math.abs(m[0] - b) < 0.002); draw(); updateHdr();
}
function rulerStep(W) { const ppb = W / S.span, bl = barLen();  // Andy 06:20-06:22 Dec 15 (Live video): 16ths, beats, bars, then every 4 bars, 16 bars
  for (const st of [0.25, 1, bl, bl * 4, bl * 16, bl * 64]) if (st * ppb >= 56) return st; return bl * 256; }
function rulerLabel(b, st) {
  const bar = barNo(b), beat = Math.floor(bpos(b) + 1e-9) + 1, s16 = Math.floor((((b % 1) + 1) % 1) * 4) + 1;
  if (st >= barLen() || (beat === 1 && s16 === 1)) return String(bar);
  return s16 === 1 ? `${bar}.${beat}` : `${bar}.${beat}.${s16}`;
}
function barsBeats(n) { // Andy: bars.beats, e.g. 10 beats = "2.2 bars", 64 beats = "16 bars"
  const b = Math.max(0, Math.round(n)), br = Math.floor(b / barLen()), bt = b % barLen();
  return `${br}${bt ? '.' + bt : ''} bars`;
}
function songTitle(n) {
  return n.replace(/\.(flac|wav)$/i, '').replace(/ \(ful\)$/, '').replace(/ - [A-G][#b]?m?$/, '').replace(/^[A-G][#b]?m? - (\d+(\.\d+)? - )?/, '').replace(/^\d+(\.\d+)?_[A-G][#b]?m? /, '');
}
// Andy 01:49: a picked part, loop or fill lights up its stretch of the waveform and shows its length in the header
function pickedSpan() {
  if (S.sel === 'sb') return typeof sbSpan === 'function' ? sbSpan() : null;  // a picked drum / chord / vocal block (stembar.js)
  if (S.sel === 'part' && S.selPart != null) { const ps = partsNow(), p = ps[S.selPart]; if (!p) return null; const sb = soundBeats(), z = ps[S.selPart + 1] ? ps[S.selPart + 1].b : sb ? sb[3] : S.full ? beatAt(S.full.dur) : p.b; return { a: p.b, z, lab: partLabels(ps)[S.selPart] || 'Blank space' }; }
  if (S.sel === 'rg' && S.selRegion) { const g = regions().find((x) => x.id === S.selRegion); if (g) return { a: g.b0, z: g.b1, lab: g.label || '' }; }
  return null; }
function updateHdr() {
  const sb = $('#seltxt'); if (!sb) return;
  const sel = S.sel.startsWith('w') && S.warp[+S.sel.slice(1)] ? (S.drag111 || S.warp[+S.sel.slice(1)][0] === 0 ? 'Bar 1' : 'Warp marker ' + fmtBeat(S.warp[+S.sel.slice(1)][0])) : '';  // a selected marker is already labelled on the waveform
  const has = S.selRange && S.sel === 'cursor';
  sb.textContent = has ? '' : sel;
  $('#tempotxt').textContent = tempoNow().toFixed(2) + ' BPM' + (S.edit.half ? ' → ½ on save' : S.edit.half === false ? ' → ×1 on save' : '');
  { const t = $('#tfbtn'), f = $('#feelbox'), o = tfCur(), b0 = tfBase();  // Andy 05:11 Dec 17: tempo and feel are two Live-style boxes
    if (t) { t.textContent = tfBpm(o).toFixed(2); t.classList.toggle('on', !!S.tf && o.mult !== b0.mult); }
    if (f) { f.textContent = (FEELS[o.feel] || o.feel) + (o.live ? ' · Live' : ''); f.classList.toggle('on', !!S.tf && (o.feel !== b0.feel || !!o.live !== b0.live)); } }
  // one readout (Andy 2026-12-11): the selection's length in beats when there is one, else how much is in view
  const st = $('#spantxt');
  if (has) {
    const n = Math.round((S.selRange[1] - S.selRange[0]) * 100) / 100;
    st.textContent = barsBeats(n); st.style.color = '#9fd0e6';
    st.title = `${fmtBeat(S.selRange[0])} to ${fmtBeat(S.selRange[1])}, ${(secAt(S.selRange[1]) - secAt(S.selRange[0])).toFixed(3)} s · = zooms to it, ⌘L loops it`;
  } else if (pickedSpan()) { const q = pickedSpan();
    st.textContent = `${q.lab ? q.lab + ' · ' : ''}${barsBeats(q.z - q.a)}`; st.style.color = '#9fd0e6'; st.title = `${fmtBeat(q.a)} to ${fmtBeat(q.z)}`;
  } else {
    st.textContent = ''; st.style.color = ''; st.title = '';  // Andy 05:53 Dec 15: only what's picked
  }
  const ch = S.dirty ? changeList() : [];
  const cx = trayOf(S.song), confirmOn = !!(cx && (unsure(cx) || cx.auto || isCheckSong(S.song)));  // ADR 0082 item 1: Confirm › on an unanswered song, Save on a confirmed one, never both
  if ($('#nextbtn')) $('#nextbtn').classList.toggle('on', confirmOn);
  showLock();  // Andy 00:18 Dec 16: no Save button; the tag left of the name saves (right-click: what changed, Revert)
  $('#hdrinfo').textContent = '';
  hdrStep();
}
// Andy 05:49-05:57 Dec 15 (grill): the toolbar shows only what this step needs. Always: lock, name, Confirm (Learn), Play, Stop, key, tempo/feel.
// Learn · Start adds Tap; Parts/Fills add what's picked; Export adds the file name it will write. A question lights its own tool amber with "?".
document.addEventListener('contextmenu', (e) => { if (!e.target.closest || !e.target.closest('#songbar .nm, #rksong .nm')) return; e.preventDefault(); e.stopPropagation(); return $('#histpop') ? $('#histpop').remove() : showHistory(); });  // History moved off the bar (Andy 05:53 Dec 15)
// Andy 22:33-22:43 Dec 16 (grill "Unify the bar and beat counters"): ONE counter, toolbar only (no tag on the line, no mouse tip).
// Highlight = its length (light blue) · picked part = its length (part colour) · playing = how far since the line, from 0 ·
// playing a highlight/picked part = "1.2 of 4 bars" (a highlight restarts each loop; past a part's end = plain count) · else nothing.
function bbText(n, floor) { const bl = barLen(), b = Math.max(0, floor ? Math.floor(n + 1e-6) : Math.round(n)), br = Math.floor(b / bl), bt = b % bl;
  return bt ? `${br}.${bt}` : String(br); }
function barCounter() { let el = $('#barctr'); const mid = $('#sbmid'); if (!mid || !S.info) return; if (!el) { el = document.createElement('span'); el.id = 'barctr'; const tr = $('#trslot'); tr ? tr.after(el) : mid.append(el); }
  const BLUE = '#9fd0e6', bl = barLen(), unit = (s) => s;  // Andy 05:35 Dec 17: just the numbers, no "bars" (tooltips say what they count)
  const sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange : null;
  let span = null; // what is picked: [start, end, colour, name]
  if (sr) { // a highlight that is exactly one part (clicking a part's name highlights it) counts as that part, in its colour
    const ps = partsNow(), labs = partLabels(ps), sb = soundBeats(), endB = sb ? sb[3] : beatAt(S.full.dur);
    const k = ps.findIndex((p, j) => Math.abs(p.b - sr[0]) < 0.02 && Math.abs((j + 1 < ps.length ? ps[j + 1].b : endB) - sr[1]) < 0.02);
    span = k >= 0 && ps[k].name ? [sr[0], sr[1], PARTC[ps[k].name] || BLUE, labs[k] || 'the part'] : [sr[0], sr[1], BLUE, 'the highlight']; }
  else { const q = pickedSpan(); if (q) { const p = S.sel === 'part' ? partsNow()[S.selPart] : null; span = [q.a, q.z, p && p.name ? PARTC[p.name] || BLUE : BLUE, q.lab || 'the pick']; } }
  let txt = '', col = BLUE, tip = '';
  const pb = S.playing && S.playBeat != null ? S.playBeat : null;
  if (pb != null) { const len = span ? bbText(span[1] - span[0]) : '';
    if (span && pb >= span[0] - 1e-6 && pb < span[1] - 1e-6) { txt = `${bbText(pb - span[0], true)} of ${unit(len)}`; col = span[2]; tip = `How far into ${span[3]}, in bars.beats, of its length`; }
    else { const from = beatAt(S.playT0 || 0); txt = unit(bbText(pb - from, true)); tip = 'How far it has played since the line, in bars.beats'; } }
  else if (span) { txt = unit(bbText(span[1] - span[0])); col = span[2]; tip = `Length of ${span[3]} in bars.beats`; }
  if (el._t !== txt + col) { el._t = txt + col; el.textContent = txt; el.style.color = `color-mix(in srgb, ${col} 70%, #fff)`; el.title = tip; } }
function hdrStep() { const bar = $('#songbar'); if (!bar || !S.song) return;
  const st = S.lfilter === 'answer' ? (typeof S.tstep === 'number' && S.tstep !== 0 ? 'learn' : 'start') : S.lfilter === 'ready' ? 'export' : 'listen';
  bar.dataset.step = st;
  const q = S.q && S.q.rel === S.song && !S.q.answered ? S.q.topic : null;
  const tq = ['tempo', 'meter', 'restart', 'count'].includes(q), kq = q === 'key';
  ['#tfbtn', '#feelbox'].forEach((q) => { const tf = $(q); if (!tf) return; tf.classList.toggle('ask', tq); if (tq) tf.title = 'The app is asking: ' + (S.q.q || 'which tempo / feel?') + ' Click for the choices.'; });
  const kb = $('#keybtn'); if (kb) { kb.classList.toggle('ask', kq); if (kq && !/\?$/.test(kb.textContent)) kb.textContent += ' ?'; }
  const xn = $('#xname'); if (xn) { if (st !== 'export') { xn.textContent = ''; S.xnFor = null; } else if (S.xnFor !== S.song) { S.xnFor = S.song; const rel = S.song; xn.textContent = ''; if (typeof xpAnswers !== 'function') return;
    api('/api/export/preview', { rels: [rel], answers: (() => { try { return xpAnswers(); } catch (y) { return {}; } })() }).then((r) => { const e = (r.examples || []).find((x) => /\(ful\)|\.(flac|wav)$/i.test(x.to)) || (r.examples || [])[0]; if (S.song === rel && $('#xname')) { let nm = e ? String(e.to).split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ \((ful|drm|ton|vox|fill)\)$/, '') : null;
        // UX audit Dec 15: Export takes the tempo from the song's warp, which Learn writes; before that the name had an "x"
        // where the BPM goes, which looked like a naming bug next to the list's BPM
        const noTempo = nm && /^x_|^[^_ ]+_x /.test(nm); if (noTempo) nm = nm.replace(/^x_/, 'BPM_').replace(/^([^_ ]+)_x /, '$1_BPM ');
        $('#xname').textContent = nm ? '→ ' + nm + (noTempo ? ' (tempo after Check)' : '') : 'Already has its final name'; $('#xname').classList.toggle('mut', !!noTempo);
        $('#xname').title = nm ? (noTempo ? 'Export file name. BPM comes from the warp once the song is set.' : 'The file name Export will write') : ''; } }).catch(() => {}); } } }
// Andy 02:26-02:41 Dec 15 (plan "warping, The One, Intro, Pickup and parts playing nice"): when the grid changes (a warp
// marker moves, a half/double try-on) everything stored in beats MOVES WITH THE MUSIC (parts, part loops, loop1/loop2 and
// the app's dashed guesses stay on the sound they start on), live while dragging; on release each moved start snaps to the
// NEAREST BEAT, always (his 02:33 pick). Fills, Pickup and Intro are kept in seconds: they stay on their exact hit (02:41).
function wfItems() { const out = [], m = M();
  const ps = (S.edit && S.edit.parts) || (S.info.mark && S.info.mark.parts) || []; ps.forEach((p, i) => out.push({ k: 'parts', i, b: +p.b }));
  const ls = (S.edit && S.edit.loops) || (S.info.mark && S.info.mark.loops) || []; ls.forEach((l, i) => l && l.b != null && out.push({ k: 'loops', i, b: +l.b }));
  for (const k of ['secA', 'secB']) if (Array.isArray(m[k])) { out.push({ k, i: 0, b: +m[k][0] }); out.push({ k, i: 1, b: +m[k][1] }); }
  const g = S.tg && S.tg.marks && S.tg.marks.parts; if (g) g.forEach((p, i) => p.b != null && out.push({ k: 'gparts', i, b: +p.b }));
  for (const x of out) x.t = secAt(x.b); return out; }
function wfSet(x, b) { b = Math.round(b * 1000) / 1000; if (Math.abs(b - x.b) < 1e-4) return false;
  if (x.k === 'parts') { if (!S.edit.parts) { S.edit.parts = ((S.info.mark && S.info.mark.parts) || []).map((p) => Object.assign({}, p)); S.edit.parts_follow = true; } S.edit.parts[x.i].b = b; }
  else if (x.k === 'loops') { if (!S.edit.loops) S.edit.loops = ((S.info.mark && S.info.mark.loops) || []).map((l) => Object.assign({}, l)); S.edit.loops[x.i].b = b; }
  else if (x.k === 'secA' || x.k === 'secB') { if (!S.edit[x.k]) { if (!Array.isArray(M()[x.k])) return false; S.edit[x.k] = M()[x.k].slice(); } S.edit[x.k][x.i] = b; }
  else if (x.k === 'gparts') S.tg.marks.parts[x.i].b = b;
  else { const k = x.k.slice(1); if (!S.pred || !Array.isArray(S.pred[k])) return false; S.pred[k] = S.pred[k].slice(); S.pred[k][x.i] = b; }  // a new song's guesses may lack it
  x.b = b; return true; }
function warpFollow() {
  if (!S.info || !S.warp || S.version) { S.wf = null; return; }
  const sig = JSON.stringify(S.warp), f = S.wf;
  if (f && f.song === S.song && f.edit === S.edit && f.pred === S.pred && f.info === S.info && f.sig !== sig && !S.wfSkip && !isSet()) {  // a song switch (new guesses) never moves the old song's items
    S.wfMoved = S.wfMoved || new Set();
    for (const x of f.items) { const nb = beatAt(x.t); if (wfSet(x, nb)) S.wfMoved.add(x.k + ':' + x.i); }
    if (S.edit.parts) S.edit.parts.sort((a, c) => a.b - c.b);
  }
  S.wfSkip = false; S.wf = { song: S.song, edit: S.edit, pred: S.pred, info: S.info, sig, tf: !!S.tfOrig, items: wfItems() };
}
function warpSnap() { const mv = S.wfMoved; S.wfMoved = null; if (!mv || !mv.size || !S.info || !S.warp) return false; let n = 0;
  for (const x of wfItems()) if (mv.has(x.k + ':' + x.i) && wfSet(x, x.k === 'parts' && (partsNow()[x.i] || {}).name === 'Intro' ? Math.round(x.b * 2) / 2 : Math.round(x.b))) n++;  // the Intro may sit on an &
  if (S.edit.parts) S.edit.parts.sort((a, c) => a.b - c.b); S.wf = null; return n > 0; }
addEventListener('keyup', () => { if (S.wfMoved && warpSnap()) draw(); });
// Andy 02:32-02:43 Dec 15: Intros can start on an "and" or be free, so there is no warning mark. Right-click the Intro marker
// > "Put the Intro on a 1" = one-click fix (the smallest tempo change that puts both the Intro and The One on a 1). Nothing
// bends the grid by itself; the Intro never moves.
function introOff() { return false;  // Andy 07:36 Dec 16: the Intro no longer pins the grid
  if (!S.info || !S.warp || S.version) return false; const b = introBeat(); if (b == null) return false;
  const p = bpos(b); return Math.min(p, barLen() - p) > 0.25; }
async function introFix() { if (!introOff()) return; if (isLocked()) return toast(VER_MSG, 3000);
  undoBegin(); S.edit.fit_intro = true; const ok = await saveSong(false, true); delete S.edit.fit_intro; undoEnd(); if (!ok) toast('The grid could not be fitted to your Intro.', 4000); }
function draw() {
  const cv = $('#cv'); if (!cv || !S.full) return; warpFollow(); if (typeof wpPrewarm === 'function' && !S.playing) wpPrewarm(); clampView(); renderPads(); renderBands(cv.clientWidth);  // first: a band that grows changes the canvas height
  barCounter();
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (cv.width !== W * dpr || cv.height !== H * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  g.fillStyle = LANE_B; g.fillRect(0, 0, W, H);
  const shBeat = rulerStep(W) < barLen();  // Live: shading swaps per beat once beats are numbered
  if (S.info) { // alternating bar shades across the whole view; Start..End doesn't change the background (only a loop darkens outside it)
    for (let b = Math.floor(S.p0); b < S.p0 + S.span; b++) { const a = beatToX(b, W), z = beatToX(b + 1, W); g.fillStyle = ((((shBeat ? Math.floor(b) : barIdx(b)) % 2) + 2) % 2 === 0) ? LANE_A : LANE_B; g.fillRect(a, 0, z - a + .5, H); }  /* per beat, so bars stay right after a Restart */ } // dark bars like Live's clip view (Andy 2026-12-17, replaces his Dec 12 lighter bars)
  partTints(g, W, H);  // Andy 05:33 Dec 15: the waveform takes each part's colour (the parts band went)
  const pts = mapPts();
  // grid
  const bpp = S.span / W, step = Math.max(gridNow(), bpp * 3); // the lines drawn are the grid that snaps (Live)
  for (const b of gridSteps(S.p0, S.p0 + S.span, step)) {
    const x = Math.round(beatToX(b, W)) + .5, bar = onOne(b); g.strokeStyle = bar ? 'rgba(0,0,0,.4)' : 'rgba(0,0,0,.2)'; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke();
  }
  // waves
  const lanes = S.view === 'Lanes' ? [['ful', S.full]].concat(S.info.stems.filter((s) => S.stemAudio[s.tag]).map((s) => [s.tag, S.stemAudio[s.tag]])) : null;
  const drawWave = (a, color, y0, h, alpha, half) => {
    g.globalAlpha = alpha; g.fillStyle = color; g.strokeStyle = color;
    const detail = (secAt(S.p0 + S.span) - secAt(S.p0)) * a.sr / W < 24;
    if (detail) { g.beginPath(); for (let x = 0; x < W; x++) { const t = secAt(S.p0 + x * bpp), i = Math.floor(t * a.sr); const v = i >= 0 && i < a.n ? a.data[0][i] : 0; const yy = y0 + h / 2 - v * h / 2; x ? g.lineTo(x, yy) : g.moveTo(x, yy); } g.stroke(); }
    else for (let x = 0; x < W; x++) {
      const t0 = secAt(S.p0 + x * bpp), t1 = secAt(S.p0 + (x + 1) * bpp); if (t1 <= 0 || t0 * a.sr >= a.n) continue;  /* Andy 06:47: nothing before the file's start or after its end (was a solid block) */ let i0 = Math.max(0, Math.floor(t0 * a.sr / a.B)), i1 = Math.min(a.mn.length, Math.ceil(t1 * a.sr / a.B));
      if (i1 <= i0) { if (i0 >= a.mn.length) continue; i1 = i0 + 1; }
      let lo = 1, hi = -1; for (let i = i0; i < i1; i++) { if (a.mn[i] < lo) lo = a.mn[i]; if (a.mx[i] > hi) hi = a.mx[i]; }
      if (half) { const pk = Math.max(Math.abs(lo), Math.abs(hi)); g.fillRect(x, y0 + h - pk * h, 1, Math.max(1, pk * h)); }  /* one-sided: peaks grow up from the bottom */
      else g.fillRect(x, y0 + h / 2 - hi * h / 2, 1, Math.max(1, (hi - lo) * h / 2));
    }
    g.globalAlpha = 1;
  };
  function drawStereo(a, color) { // Live: left channel in the top half, right in the bottom
    const ws = S.waveStyle || localStorage.getItem('waveStyle') || 'mono';  /* Andy 21:00: one waveform instead of L + R */
    if (ws === 'mono') return drawWave(a, color, 25, H - 25, 1);
    if (ws === 'half') return drawWave(a, color, 25, H - 25 - 4, 1, true);
    if (a.data.length < 2) return drawWave(a, color, 25, H - 25, 1);
    const one = (ch) => Object.assign({}, a, { data: [a.data[ch]], mn: a.mnc ? a.mnc[ch] : a.mn, mx: a.mxc ? a.mxc[ch] : a.mx });
    const h = (H - 25) / 2; drawWave(one(0), color, 25, h, 1); drawWave(one(1), color, 25 + h, h, 1);
  }
  if (lanes && lanes.length) { const lh = H / lanes.length; lanes.forEach(([t, a], k) => { drawWave(a, COLORS[t], k * lh, lh, t === S.clip ? .95 : .35); g.fillStyle = '#111'; g.fillRect(0, (k + 1) * lh - 1, W, 1); }); }
  else if (lanes) {}
  if (!lanes && (S.view === 'Full' || S.view === 'Layers') && mixFront() && S.stemAudio[S.clip]) {  // the other stems: one faint outline at half height behind
    const hh = (H - 25) / 2, y = 25 + hh / 2; for (const st of S.info.stems) if (st.tag !== S.clip && st.tag !== 'fill' && !st.silent && S.stemAudio[st.tag]) drawWave(S.stemAudio[st.tag], '#111', y, hh, .28); }
  if (lanes) {}
  else if (S.view === 'Full') { const a = S.clip !== 'ful' && S.stemAudio[S.clip] || S.full; drawStereo(a, a === S.full ? COLORS.ful : COLORS[S.clip]); } // Full shows the stem selected on the right
  else if (S.view === 'Layers') { const a = S.clip !== 'ful' && S.stemAudio[S.clip] || S.full; drawStereo(a, a === S.full ? COLORS.ful : COLORS[S.clip]); }  // Andy 23:31: one stem's waveform at a time (the selected one); its flags and the other stems' flag rows stay
  else { // (old) Layers: the selected stem is drawn last and strongest, the rest faint behind it
    const layer = (t, a, c) => [t, a, c];
    const L = [layer('ful', S.full, S.clip === 'ful' ? COLORS.ful : '#5a5a5a')].concat(S.info.stems.filter((s) => S.stemAudio[s.tag] && !s.silent).map((s) => layer(s.tag, S.stemAudio[s.tag], COLORS[s.tag])));
    L.filter((l) => l[0] !== S.clip).forEach(([t, a, c]) => drawWave(a, '#8a8a8a', 0, H, .13)); // other stems: a faint grey shadow (fainter 2026-12-12 so the picked wave stands out) (Andy 2026-12-11)
    L.filter((l) => l[0] === S.clip).forEach(([t, a, c]) => drawWave(a, c, 0, H, 1)); }
  // stem clip starts
  // Andy 03:41 Dec 17: no stem Start ticks on the warp strip at all (a stem's start is a setting in its stem settings)
  // fill box
  const m = Object.assign({}, S.info.mark || {}, S.edit);
  /* Andy 20:54: loops and fills are a BAR along the bottom (like Live's loop brace), start to end with the name inside;
     the full-height edge lines show only while picked or hovered. Overlapping ones stack upward. App guesses = outlined, yours = filled. */
  /* Andy 21:06: loops/fills look like the parts band (solid colour block, black 2 px edges, small bold black name), just at the bottom; app guesses dimmer + "?" */
  { const rt = restartT() ?? (S.q && S.q.rel === S.song && S.q.topic === 'restart' && !S.q.answered ? S.q.restart : null);  // ADR 0078: pink Restart marker
    if (rt != null) { const x = Math.round(beatToX(Math.round(beatAt(rt)), W)) + .5, guess = restartT() == null; if (x > -10 && x < W + 10) {
      if (guess) guessLine(g, x, H, 'Restart'); else {  // Scan's guess: the one guess look; his own Restart stays pink
      g.strokeStyle = '#ff6fb5'; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke();
      g.fillStyle = '#ff6fb5'; g.beginPath(); g.moveTo(x, 26); g.lineTo(x + 16, 26); g.lineTo(x + 16, 40); g.lineTo(x, 44); g.closePath(); g.fill();
      g.fillStyle = '#111'; g.font = `400 12px ${FONT}`; g.fillText('R', x + 4, 38); } } } }
  { const fx = S.fixMap && S.fixMap[S.song]; if (fx && typeof fx.new === 'number' && fx.unit !== 'BPM') { const x = Math.round(beatToX(beatAt(fx.new), W)) + .5; // Andy 02:03: where Fix them would put it
    if (x > -10 && x < W + 10) { g.strokeStyle = '#e0e0e0'; g.setLineDash([3, 3]); g.lineWidth = 2; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); g.setLineDash([]); g.lineWidth = 1;
      g.font = `400 12px ${FONT}`; const tw = g.measureText('Fixed').width + 10; g.fillStyle = '#e0e0e0'; g.beginPath(); g.moveTo(x, 26); g.lineTo(x + tw, 26); g.lineTo(x + tw, 40); g.lineTo(x, 44); g.closePath(); g.fill(); g.fillStyle = '#111'; g.fillText('Fixed', x + 5, 38); } } }
  // the open question's guesses as lettered flags on the wave (Andy 22:43): A, B (and C after Neither)
  // (Andy 2026-12-17: the same guess look as every Scan guess, named, no yellow; click hears it, drag the marker there to take it)
  { const nm = S.q && S.q.topic === 'section' ? 'Next part' : 'Bar 1'; for (const [, t] of qFlags()) { const x = Math.round(beatToX(beatAt(t), W)) + .5; if (x < -10 || x > W + 10) continue; guessLine(g, x, H, nm); } }
    partLens(g, W, H);
  // warp markers (yellow dots on the centre line) + stretch shading
  if (S.warp) {
    const w = S.warp, avg = (w[w.length - 1][1] - w[0][1]) / ((w[w.length - 1][0] - w[0][0]) || 1);
    const wk = S.dragWarpK ?? S.hoverWarp ?? -1;
    for (let k = 0; k < w.length - 1; k++) { if (wk < 0 || (k !== wk && k !== wk - 1)) continue; // ADR 0079: only either side of the marker you're on
      const spb = (w[k + 1][1] - w[k][1]) / ((w[k + 1][0] - w[k][0]) || 1), r = avg / spb;
      if (Math.abs(r - 1) > 0.004) { const a = beatToX(w[k][0], W), b = beatToX(w[k + 1][0], W); g.fillStyle = r < 1 ? 'rgba(80,140,255,.10)' : 'rgba(255,150,60,.10)'; g.fillRect(a, H - 14, b - a, 14); if (b - a > 50) { g.fillStyle = r < 1 ? '#2f86ff' : '#ffb27a'; g.font = `10px ${FONT}`; g.fillText((r > 1 ? '+' : '') + ((r - 1) * 100).toFixed(1) + '%', (a + b) / 2 - 16, H - 4); } }
    }
    // Live's look: orange tabs on their own strip, a line down through the wave when selected
    const wsl = wSelSet(); w.forEach((mk, k) => { const x = beatToX(mk[0], W); if (x < -8 || x > W + 8) return; const on = wsl.has(k), dr = S.dragWarpK === k;
      if (!on && !dr) return;  // Andy 06:45 Dec 15: a marker's line shows only while it's picked or being set
      g.fillStyle = 'rgba(255,255,255,.85)'; g.fillRect(Math.round(x), WARP_LANE, 1, H - WARP_LANE); });
  }
  { // warp strip + transient ticks (drawn over the top of the waves)
    g.fillStyle = 'rgba(60,60,60,.2)'; g.fillRect(0, 0, W, WARP_LANE);  /* Andy 06:14: see-through so the grid lines show */ g.fillStyle = '#2a2a2a'; g.fillRect(0, WARP_LANE, W, 1);  // Andy 06:12 Dec 15: like Live's warp strip (bar lines run through it, light hit ticks)
    { const bs = Math.max(gridNow(), S.span / W * 3); for (const b of gridSteps(S.p0, S.p0 + S.span, bs)) { const x = Math.round(beatToX(b, W)) + .5; g.strokeStyle = onOne(b) ? 'rgba(0,0,0,.35)' : 'rgba(0,0,0,.15)'; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, WARP_LANE); g.stroke(); } }
    g.fillStyle = '#7a7a7a'; { const tri = rulerStep(W) < barLen();  /* Live: small down-triangles once zoomed in to beats, tiny ticks further out */ const flagX = (S.warp || []).filter((m, k) => markLabel(k)).map((m) => beatToX(m[0], W)); if (tri) for (const t of S.info.beats || []) { const x = beatToX(beatAt(t), W);  /* Andy 03:42 Dec 17: hit marks only when zoomed in to beats */ if (x < 0 || x > W || flagX.some((f) => Math.abs(f - x) < 4)) continue;  /* no hit tick under a flag (Andy 07:26 Dec 16) */ if (tri) { g.beginPath(); g.moveTo(x - 3, 13); g.lineTo(x + 3, 13); g.lineTo(x, 16.5); g.closePath(); g.fill(); }  /* Live 13: small grey down-triangle at the foot of the strip */ else g.fillRect(Math.round(x), 14, 2, 3); } }
    /* Andy 08:06 Dec 16: parts have NO lines in the waveform (or warp strip / bar numbers), just their colour wash */
    // play point and playhead go under the tabs and never above a tab's top edge (Andy 2026-12-11)
    // Andy 2026-12-16 06:53 (Live's look): the play-from line is a thin solid white line through the waves only (not the warp strip);
    // the real-time playhead is drawn last, full height, in front of everything (below)
    if (S.cursor != null) { const x = Math.round(beatToX(S.cursor, W)); g.fillStyle = '#ffffff'; g.fillRect(x, WARP_LANE, 1, H - WARP_LANE);
      if (!(S.warp || []).some((m, k) => markLabel(k) && Math.abs(beatToX(m[0], W) - x) < 8)) { g.beginPath(); g.moveTo(x - 5, 0); g.lineTo(x + 6, 0); g.lineTo(x + .5, 7); g.closePath(); g.fill(); } }  // no point under a flag (Andy 07:26 Dec 16)  // a point at the top, like Live's play-from marker (Andy 06:54)
    // the bar.beat tag on the line is gone: one counter, in the toolbar (Andy 22:36 Dec 16)
    const farOut = viewFar(W);  // Andy 07:02: zoomed out that far, plain warp tabs hide (Groove / Intro flags stay)
    const wsl2 = wSelSet(); (S.warp || []).forEach((mk, k) => { const dr = S.drag111 && S.sel === 'w' + k; if (farOut && !markLabel(k) && !wsl2.has(k)) return; const x = dr ? beatToX(beatAt(S.drag111.t), W) : beatToX(mk[0], W); if (x < -8 || x > W + 8) return; const on = wsl2.has(k);
      if (dr) { g.fillStyle = '#111'; g.fillRect(Math.round(x), WARP_LANE, 1, H - WARP_LANE); } // ADR 0082 item 2: the held Bar 1 shows as a line while dragged
      if (dr || mk[0] === 0) return;  // Andy 03:22 Dec 17: no tab or flag on Bar 1; its handle is the outlined 1 on the bar numbers
      const hv = S.hoverWarp === k || S.dragWarpK === k, lab = markLabel(k) === 'section' ? null : markLabel(k);  /* Andy 06:41: the Next part flag is hidden (a plain warp tab; the grid still pins to that part) */ g.fillStyle = LABC[lab] || (hv ? '#ffcf94' : '#f3b166'); g.strokeStyle = on || hv ? (markLabel(k) === 'drop' && !hv ? '#ffffff' : '#fff') : '#1a1a1a'; g.lineWidth = on || hv ? 1.5 : 1;
      g.beginPath();
      if (lab) { const X = Math.round(x); g.fillStyle = on || hv ? '#ffffff' : (LABC[lab] || '#111'); g.fillRect(X, 0, 1, WARP_LANE); g.moveTo(X + 1, 1); g.lineTo(X + 12, 5.5); g.lineTo(X + 1, 10); g.closePath(); }  // Andy 07:26 Dec 16: crisp 1 px pole (no outline), pennant only gets the edge // Andy 22:11: Groove / Intro / Pickup = a pennant on a pole, colour only (black, white, grey); name on hover
      else { const X = Math.round(x) + .5; g.moveTo(X - 5, 1.5); g.lineTo(X + 5, 1.5); g.lineTo(X + 5, 12); g.lineTo(X, 17); g.lineTo(X - 5, 12); g.closePath(); }  // Andy 04:26 Dec 17 (Live 13 close-up): warp marker = orange tab with a pointed bottom on its beat, dark edge
      if (lab === 'drop' && !(on || hv)) g.strokeStyle = '#c8c8c8';  // a light edge so the black pennant reads on the dark strip
      if (lab) { g.fillStyle = LABC[lab] || '#111'; g.lineWidth = 1; g.fill(); g.stroke(); }  /* picked keeps its own colour (Groove stays black, unlike the white Intro); white edge + pole show it's picked */ else { g.fill(); g.stroke(); } g.lineWidth = 1;  // Dec 17: the else had slipped into the comment, so plain orange warp tabs weren't drawn
      
      if (noteHint(warpNoteKey(k))) { g.fillStyle = '#ffffff'; g.strokeStyle = '#111'; g.beginPath(); g.arc(x + 6, 3, 2.5, 0, 7); g.fill(); g.stroke(); } });  // Andy 08:36: a noted marker gets a dot; hover shows the note
    // labels are shown by tab colour only (Andy 2026-12-11): The One black, Intro white, Pickup grey; the name shows on hover
    if (S.ghost && S.ghost.plus) { const x = Math.round(beatToX(beatAt(S.ghost.t), W)) + .5; g.fillStyle = '#3a3a3a'; g.strokeStyle = '#ddd'; g.beginPath(); g.roundRect(x - 7, 3, 14, 14, 2); g.fill(); g.stroke();
      g.fillStyle = '#fff'; g.fillRect(x - 4.5, 9.5, 9, 1.5); g.fillRect(x - .75, 5.5, 1.5, 9); }
    else if (S.ghost) { const x = beatToX(beatAt(S.ghost.t), W); g.fillStyle = 'rgba(80,210,230,.8)'; g.fillRect(Math.round(x), 25, 1, H - 25); g.strokeStyle = '#bbb'; g.beginPath(); g.roundRect(x - 6, 3, 12, 13, 2); g.stroke();
      g.fillStyle = '#ddd'; g.beginPath(); g.moveTo(x - 9, 9.5); g.lineTo(x - 13, 6.5); g.lineTo(x - 13, 12.5); g.fill(); g.beginPath(); g.moveTo(x + 9, 9.5); g.lineTo(x + 13, 6.5); g.lineTo(x + 13, 12.5); g.fill(); }
  }

  if (S.selRange) { const a = beatToX(S.selRange[0], W), b = beatToX(S.selRange[1], W); g.fillStyle = PICKED; g.globalAlpha = .55; g.fillRect(a, WARP_LANE, b - a, H - WARP_LANE); g.globalAlpha = 1; }  /* Live's highlight blue-grey (Andy 2026-12-17) */
  else { const q = S.sel === 'part' ? null : pickedSpan(); if (q) { const a = beatToX(q.a, W), b = beatToX(q.z, W); g.fillStyle = PICKED; g.globalAlpha = .45; g.fillRect(a, WARP_LANE, b - a, H - WARP_LANE); g.globalAlpha = 1; } }
  // the selected clip's Start/End lines; only a loop that is on darkens the waveform outside them (Andy 2026-12-11)
  // Andy 03:44 Dec 17: no stem Start/End lines through the waves (a stem's start is a setting in its stem settings)
  // ruler
  const ru = $('#ruler'); const lstep = rulerStep(W); let html = '';
  for (const b of gridSteps(S.p0, S.p0 + S.span, lstep)) {  // like Live: every number has a line from its top to the ruler's foot (Andy 06:54 Dec 16)
    if (beatToX(b, W) > W - 30) continue;  // no number cut off at the right edge
    if (Math.abs(b) < 1e-6 && S.warp) { html += `<span class="bar1" data-b1="1" style="left:${beatToX(b, W)}px" title="Bar 1. Drag to where the song's 1 is (snaps to a hit, ⌥ = free, Shift slides the audio). Click = play from here."><i></i><b>${rulerLabel(b, lstep)}</b></span>`; continue; }  // Andy 03:16-03:22 Dec 17: the outlined 1 is Bar 1's handle
    html += `<span style="position:absolute;top:1px;left:${beatToX(b, W)}px;padding-left:3px;font-size:11px;line-height:13px;color:#fff;white-space:nowrap"><i style="position:absolute;left:0;top:1px;bottom:-3px;border-left:1px solid #d6d6d6"></i>${rulerLabel(b, lstep)}</span>`; }
  { const pb = $('#partsband'), cvh = $('#cv'); if (pb && cvh) { const sr = $('#secrow'), t0 = sr ? sr.offsetTop : cvh.offsetTop + WARP_LANE, lift = cvh.offsetTop + WARP_LANE - t0;  /* Andy 16:39 Dec 15: part names = a full-width bar above the bar numbers; the part spans reach down over the waveform */
    pb.style.top = t0 + 'px'; pb.style.height = Math.max(0, cvh.offsetHeight - WARP_LANE + lift) + 'px'; pb.style.setProperty('--lift', lift + 'px'); } }
  if (S.playing && S.playBeat != null) { const x = Math.round(beatToX(S.playBeat, W)); g.fillStyle = '#ffffff'; g.fillRect(x - 1, 0, 2, H); }  // real-time playhead: full height, in front (Andy 06:53 Dec 16)
  { const pb = $('#partsband'); if (pb) { const ps = S.warp ? partsNow() : [], labs = partLabels(ps);  // UI audit item 3: parts under the bar numbers, like Live's locators
    pb.innerHTML = ps.map((p, i) => { const a = beatToX(p.b, W), z = i + 1 < ps.length ? beatToX(ps[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return '';
      const gs = partGuess(p), lab = labs[i];  /* no "?": the thin edges say it's Scan's guess (Andy 2026-12-17) */
      if (gs && S.tguessHide) return '';
      return `<span class="pt${S.sel === 'part' && S.selPart === i ? ' picked' : ''}${p.name ? '' : ' blank'}${gs ? ' guess' : ''}${Math.abs(p.b) < 0.01 ? ' at1' : ''}" data-pi="${i}" style="left:${Math.round(a)}px;width:${Math.max(2, Math.round(z) - Math.round(a))}px"><b${chordTitle(p, lab) ? ` title="${esc(chordTitle(p, lab))}"` : ''} style="${a < 0 ? `padding-left:${Math.round(6 - a)}px;` : ''}color:#111;background:${p.name ? PARTC[p.name] || '#ccc' : '#bbb'};--pc:${p.name ? PARTC[p.name] || '#ccc' : '#bbb'}">${esc(lab)}</b></span>${Math.abs(p.b) > 0.01 ? `<i class="pedge" data-pi="${i}" style="left:${Math.round(a) - 5}px" title="Drag to move where ${esc(labs[i])} starts"></i>` : ''}`; }).join('') + (() => { if (!ps.length || !ps[ps.length - 1].name) return ''; const x = partEndX(W); return x > 0 && x < W + 5 ? `<i class="pedge" data-pi="${ps.length}" style="left:${Math.round(x) - 5}px" title="Drag to end the last part earlier (what's after it doesn't count)"></i>` : ''; })(); pb.insertAdjacentHTML('beforeend', partRulerEdges(W).replace(/<i style="/g, '<i class="pjoin" style="'));
    /* Andy 2026-12-17: while he taps the parts in Check, Scan's own parts stay on the section bar in the guess look
       (name between thin edges), so he sees what Scan heard; only his taps count. */
    if (typeof RL !== 'undefined' && RL.play && RL.cleared === S.song) { const ap = ((S.info.mark || {}).parts || []).filter((x) => x.name && x.by !== 'andy').sort((x, y) => x.b - y.b), apl = partLabels(ap), mineAt = (b) => ps.some((q) => q.by === 'andy' && Math.abs(q.b - b) < 0.3);
      pb.insertAdjacentHTML('beforeend', ap.map((x, i) => { if (mineAt(x.b)) return ''; const a = beatToX(x.b, W), z = i + 1 < ap.length ? beatToX(ap[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return '';
        return `<span class="pt guess scanpart${Math.abs(x.b) < 0.01 ? ' at1' : ''}" style="left:${Math.round(a)}px;width:${Math.max(2, Math.round(z) - Math.round(a))}px"><b>${esc(apl[i])}</b></span>`; }).join('')); }  /* the same shared part lines on the name strip (Andy 07:51 Dec 16) */ } }  /* Andy 08:53 Dec 15: the last part's right edge drags too */
  renderBands(W);  // again: Follow may have scrolled during this draw
  stemBarDraw(W);  // Andy 21:04 Dec 16: the parts bar shows chords / drums / vocals for the picked stem
  { const fb = $('#fillband'), cvh = $('#cv'), sr = $('#secrow'); if (fb && cvh) { const onBar = stemBarKind() === 'drm' && !!sr, t0 = onBar ? sr.offsetTop : cvh.offsetTop + WARP_LANE;  /* Andy 04:20 Dec 17: Scan's fill guesses sit on the parts bar, only while the drum stem is open (never inside the waveform) */
    fb.classList.toggle('onbar', onBar); fb.style.top = t0 + 'px'; fb.style.height = Math.max(0, cvh.offsetTop + cvh.offsetHeight - t0) + 'px';  /* Andy 07:41: his fills sit just above the part-name row; Andy 08:02: the app's guessed fills are small labels under the warp strip */ } }  // Andy 05:38 Dec 15: fills = small labels along the bottom of the wave
  layoutStemCol();
  ru.innerHTML = html;  // part borders on top of the bar numbers (Andy 07:47 Dec 16)  // Andy 00:21 Dec 16: no Grid chip; right-click the bar numbers for the grid (rulerMenu)
  const flag = (t, end) => { const c = TAGC[t] || '#d9d9d9'; return `<svg width="13" height="16" viewBox="0 0 10 12"><path d="${end ? 'M9.25 .75v10.5L.75 6z' : 'M.75 .75v10.5L9.25 6z'}" fill="${t === S.clip ? c : 'none'}" stroke="${t === S.clip ? '#000' : c}" stroke-width="1.5"/></svg>`; };
  const plus = (o) => { const t = o.t, c = TAGC[t] || '#ddd', x = Math.round(beatToX(o.b, W)), at = fmtBeat(o.b);
    return `<div class="cmplus" style="left:${x}px;color:${c}"><b data-plus="end" data-t="${t}" data-b="${o.b}" title="Set ${t}'s End at ${at}"><svg width="13" height="16" viewBox="0 0 10 12"><path d="M9.25 .75v10.5L.75 6z" fill="none" stroke="${c}" stroke-width="1.5"/></svg></b><b data-plus="start" data-t="${t}" data-b="${o.b}" title="Set ${t}'s Start at ${at}"><svg width="13" height="16" viewBox="0 0 10 12"><path d="M.75 .75v10.5L9.25 6z" fill="none" stroke="${c}" stroke-width="1.5"/></svg></b></div>`; };
  const stemRows = clipTags().map((t) => `<div class="cmrow ${t === S.clip ? 'on' : ''}" data-row="${t}" style="background-color:${(TAGC[t] || '#888') + (t === S.clip ? '42' : '2a')}" title="${t}: click to show and play this stem"><div class="cmspan" style="left:${Math.round(beatToX(clipStart(t), W))}px;width:${Math.max(0, Math.round(beatToX(clipEnd(t), W)) - Math.round(beatToX(clipStart(t), W)))}px"></div><div class="cm ${t === S.clip && S.sel === 'start' ? 'picked' : ''}" data-id="start" data-tags="${t}" title="Start of ${t} · click to show and play ${t} · drag to move · Cmd-click resets" style="left:${Math.round(beatToX(clipStart(t), W))}px">${flag(t, false)}</div><div class="cm end ${t === S.clip && S.sel === 'end' ? 'picked' : ''}" data-id="end" data-tags="${t}" title="End of ${t} · click to show and play ${t} · drag to move · Cmd-click resets" style="left:${Math.round(beatToX(clipEnd(t), W))}px">${flag(t, true)}</div>${S.cmPlus && S.cmPlus.t === t ? plus(S.cmPlus) : ''}</div>`).join('');
  $('#clipm').innerHTML = ppl(W) + stemRows;
  updateHdr();
}

