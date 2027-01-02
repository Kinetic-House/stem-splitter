'use strict';
// ---------- track view ----------
let actx = null;
const audioCache = {};
// only the open song (and the one loaded ahead) stay unpacked: each file is ~100 MB once decoded, and keeping every
// opened song made each next open slower (Andy 23:15)
var rowInfo = {}; // rel -> the library strip's outline + warp + markers (Andy 23:26)
var prePred = {}; // rel -> the next song's fill/loop guesses
var preInfo = {}; // rel -> the next song's quick details, fetched while Andy works on the current one
var preFull = {}; // rel -> the next Check song's full details (beats, hits, Scan's Bar 1), asked for ahead (Andy 18:14 Dec 21)
// When a song with a question opens, quietly load the next song that needs an answer once this one is unpacked (Andy 23:18)
async function preloadNext(cur) {
  // Andy 15:43 Dec 18: in Check a song took a while to play: the next test song is loaded and warped ahead too
  const check = S.tab === 'learn' && typeof testsOnly === 'function' && testsOnly();
  if (S.song !== cur) return;
  let nx, home = false;
  if (check) nx = testNextRel(cur);
  else if (!unsure(trayOf(cur))) { if (S.tab === 'learn') return; home = true; const rr = S.rowRels || [], i = rr.indexOf(cur); nx = i >= 0 ? rr[i + 1] : null; }  // Andy 22:33 Dec 22: Home gets the next row's audio ready too (only the audio)
  else {
    if (!S.qs) await refreshQs().catch(() => {});
    const order = (S.qs && S.qs.order) || [], i = order.indexOf(cur);
    nx = order.slice(i + 1).concat(order.slice(0, Math.max(0, i))).find((r) => r !== cur && unsure(trayOf(r)));
  }
  if (!nx || S.song !== cur) return;
  try {
    const info = preInfo[nx] || (preInfo[nx] = await api('/api/song?fast=1&rel=' + encodeURIComponent(nx), undefined, true));
    // Check: the next test song's beats + hits + Scan's Bar 1 come ahead too, so its guess shows as soon as it opens; a song
    // with no beat grid yet goes to the front of the server's background queue instead (~20 s of md_beat_this, not on open)
    if (check && !preFull[nx]) { if (info.has_grid) { const p = api('/api/song/heard?rel=' + encodeURIComponent(nx), undefined, true); p.catch(() => {}); preFull = { [nx]: p }; }
      else api('/api/grids-ahead', { rels: [nx], first: true }, true).catch(() => {}); }
    const files = [nx, ...info.stems.map((st) => st.rel)];
    // the open song's copies first, so its Play never waits behind the next song's (and never waits for a Stop)
    const open = !home && wpPts(), ahead = info.warp && info.warp.markers;
    if (open) { await wpWarm(wpSongAudio(), open, true); if (S.song !== cur) return; }  // warp.js: the open song first, so its Play never waits
    for (const r of files) { if (!(await aheadQuiet(() => S.song === cur))) return; audioKeep.add(r); await decode(r, true); }
    if (home) return;  // a plain Home row: no warp copies or parts guess ahead
    if (ahead && ahead.length >= 2 && (await aheadQuiet(() => S.song === cur))) { const list = []; for (const r of files) { list.push([(info.stems.find((st) => st.rel === r) || {}).tag || 'ful', await decode(r, true)]); if (S.song !== cur) return; }
      await wpWarm(list, ahead.map((m) => [m[0], m[1]]), true); }
    if (S.song === cur && !prePred[nx]) prePred[nx] = await api('/api/cut/predict', { rel: nx }, true);
  } catch (x) { delete preInfo[nx]; }
}
// Andy 02:09 + 02:32 Dec 27 ("notice where it's glitchy"; picked "all"): the next song is made ready only while nothing plays,
// so its unpacking never lands while he listens (on his Mac it froze the play line 3 times right after a song started).
// After 20 s of playing without a break it goes ahead anyway (in small slices), so Check's next song is still quick.
async function aheadQuiet(still) {
  for (let t0 = Date.now(); still() && S.playing && Date.now() - t0 < 20000;) await new Promise((r) => setTimeout(r, 400));
  return still(); }
const audioKeep = new Set();
// Andy 22:33 Dec 22 (speed): resting the mouse on a song row for a moment gets that song (quick details, audio, stems) ready,
// so the click shows the waveform and stems at once. Only the last hovered song is kept; it never asks for beats or saves.
let hoverRel = null, hoverFiles = [], hoverT = 0;
function preHover(rel) { clearTimeout(hoverT); if (!rel || rel === S.song || rel === hoverRel || S.playing) return;  // not while a song plays (Dec 27)
  hoverT = setTimeout(async () => {
    for (const r of hoverFiles) if (!(S.info && (r === S.song || (S.info.stems || []).some((st) => st.rel === r)))) { audioKeep.delete(r); delete audioCache[r]; }
    hoverRel = rel; hoverFiles = [];
    try { const info = preInfo[rel] || (preInfo[rel] = await api('/api/song?fast=1&rel=' + encodeURIComponent(rel), undefined, true));
      for (const r of [rel, ...(info.stems || []).map((st) => st.rel)]) { if (hoverRel !== rel || S.song === rel) return; hoverFiles.push(r); audioKeep.add(r); await decode(r, true); }
    } catch (x) { delete preInfo[rel]; }
  }, 350); }
document.addEventListener('mouseover', (e) => { const row = e.target.closest && e.target.closest('.lrow[data-rel]'); if (row) preHover(row.dataset.rel); });
function pruneAudio(keep) {
  audioKeep.clear(); for (const r of keep) audioKeep.add(r);
  for (const r of Object.keys(audioCache)) if (!audioKeep.has(r)) delete audioCache[r];
  for (const r of Object.keys(decodeBusy)) if (!audioKeep.has(r)) delete decodeBusy[r];
}
const decodeBusy = {};
function decode(rel, quiet) {  // quiet: getting the next song ready in the background shows no busy sign
  if (!decodeBusy[rel]) decodeBusy[rel] = (async () => {
    const c = audioCache[rel];
    if (c) { // the file may have been re-made since it was unpacked: the server's size + date must still match
      try { const r = await fetch('/audio?rel=' + encodeURIComponent(rel), { headers: { Range: 'bytes=0-0' } });
        if (r.headers.get('X-Audio-Sig') === c.sig) return c; } catch (x) { return c; }
      delete audioCache[rel]; }
    return decode1(rel);
  })().finally(() => { delete decodeBusy[rel]; });
  return quiet ? decodeBusy[rel] : busyWith(quiet === false ? 'Loading the stems' : 'Loading the audio', () => decodeBusy[rel]);
}
async function decode1(rel) {
  actx = actx || new AudioContext();
  const resp = await fetch('/audio?rel=' + encodeURIComponent(rel)), sig = resp.headers.get('X-Audio-Sig'), buf = await resp.arrayBuffer();
  const ab = await actx.decodeAudioData(buf);
  const ch = ab.numberOfChannels, n = ab.length, data = [];
  for (let c = 0; c < ch; c++) data.push(ab.getChannelData(c));
  // the waveform's summaries: every 32 samples' lowest and highest (fine), and every 256 (B), for all channels and for each
  // of the first two (Live's L/R view); the fine level keeps the per-column edge scan short while the song plays
  const B = 256, F = 32, { all, per } = await wavSums(data, n, F, B);
  const r = { ab, sr: ab.sampleRate, n, data, B, F, mn: all.mn, mx: all.mx, fmn: all.fmn, fmx: all.fmx, per, mnc: per ? per.map((x) => x.mn) : null, mxc: per ? per.map((x) => x.mx) : null, dur: ab.duration, sig };
  if (!audioKeep.size || audioKeep.has(rel)) audioCache[rel] = r; return r;
}
// Andy 02:09 Dec 27 ("notice where it's glitchy or freezes"): the summaries used to be made in one go, three passes over
// every sample (0.15-0.3 s frozen per file on his Mac, 8 files per song with the next one loading). Now one pass per
// channel, in slices with a break whenever ~8 ms have gone by, so the play line and the mouse keep moving. Same numbers.
let wavSumsQ = Promise.resolve();  // one file at a time, in the order asked: the open song's outline is done first, not last
function wavSums(data, n, F, B) { const p = wavSumsQ.then(() => wavSums1(data, n, F, B)); wavSumsQ = p.catch(() => {}); return p; }
async function wavSums1(data, n, F, B) {
  const nf = Math.ceil(n / F), lo = data.map(() => new Float32Array(nf)), hi = data.map(() => new Float32Array(nf));
  let t = performance.now();
  for (let i0 = 0; i0 < nf; i0 += 2048) { const i1 = Math.min(nf, i0 + 2048);
    for (let c = 0; c < data.length; c++) { const d = data[c], L = lo[c], H = hi[c];
      for (let i = i0; i < i1; i++) { let a = 1, b = -1; for (let j = i * F, z = Math.min(n, j + F); j < z; j++) { const v = d[j]; if (v < a) a = v; if (v > b) b = v; } L[i] = a; H[i] = b; } }
    if (performance.now() - t > 8) { await new Promise((r) => setTimeout(r, 0)); t = performance.now(); } }
  const coarse = (fmn, fmx) => { const k = B / F, nb = Math.ceil(n / B), mn = new Float32Array(nb), mx = new Float32Array(nb);
    for (let i = 0; i < nb; i++) { let a = 1, b = -1; for (let j = i * k, z = Math.min(nf, j + k); j < z; j++) { if (fmn[j] < a) a = fmn[j]; if (fmx[j] > b) b = fmx[j]; } mn[i] = a; mx[i] = b; }
    return { mn, mx, fmn, fmx }; };
  let fmn = lo[0], fmx = hi[0];
  if (data.length > 1) { fmn = new Float32Array(nf); fmx = new Float32Array(nf); for (let i = 0; i < nf; i++) { let a = 1, b = -1; for (let c = 0; c < data.length; c++) { if (lo[c][i] < a) a = lo[c][i]; if (hi[c][i] > b) b = hi[c][i]; } fmn[i] = a; fmx[i] = b; } }
  return { all: coarse(fmn, fmx), per: data.length > 1 ? [coarse(lo[0], hi[0]), coarse(lo[1], hi[1])] : null };
}
// Andy 00:33 Dec 15 (card): switching to a folder the open song isn't in closes the song (empty waveform)
function closeSong() { if (!S.song) return; stop(); if (S.pv) pvStop(); clearTimeout(S.tfT);
  S.song = null; S.info = null; S.full = null; S.warp = null; S.edit = {}; S.dirty = false; S.undo = []; S.redo = []; S.selRange = null; S.sel = null; S.cursor = null; S.version = null; S.pred = null; S.tg = null;
  $('#trhold').append(TR_B); $('#track').classList.remove('loading'); $('#track').innerHTML = '<div class="empty">Click a song to see its waveform.</div>';
  renderFiles(); if (typeof PUSH !== 'undefined') PUSH.leds(); }
function songInFolder(song, folder) { return !folder || song === folder || song.startsWith(folder + '/'); }
// Andy 18:04: leaving a song with changes asks first: Select (Push) / Enter = Confirm it, Shift = leave without saving, Esc = stay
function leaveAsk(rel, opt) { S.leave = Object.assign({ to: rel }, opt || {}); let el = $('#leaveask'); if (!el) { el = document.createElement('div'); el.id = 'leaveask'; el.className = 'waveask'; document.body.appendChild(el); }
  const d = libItem(S.song), nm = d && d.artist ? `${d.artist} – ${d.title}` : qName(S.song).replace(/^[A-G][#b]?m? - [\d.]+ - /, "").replace(/^[\d.]+_[A-G#bmx]+ /, "");
  // Andy Dec 18 (walkthrough): your moves are a draft; three cards say what each button does; nothing keeps by a key (Enter / Esc = keep editing)
  const card = (id, t, dsc, cls) => `<button class="la-card ${cls || ''}" id="${id}"><b>${t}</b><span>${dsc}</span></button>`;
  el.innerHTML = `<div class="la-box"><div class="la-q">You moved things in <b>${esc(nm)}</b></div><div class="la-b">${card('la-yes', 'Keep my moves', 'Saves them to the song.', 'pri')}${card('la-no', 'Throw away', 'Goes back to how it was.')}${card('la-stay', 'Keep editing', 'Stay on this song.')}</div><div class="mut la-hint">Click one. Enter and Esc also keep editing.</div></div>`;
  const w = ($('#track') || document.body).getBoundingClientRect(); Object.assign(el.style, { left: w.left + 'px', top: w.top + 'px', width: w.width + 'px', height: w.height + 'px', display: 'flex' }); /* Andy 18:05: over the whole waveform, blacked out */ if (typeof PUSH !== 'undefined') PUSH.leds(); }
function leaveDone() { S.leave = null; const el = $('#leaveask'); if (el) el.style.display = 'none'; if (typeof PUSH !== 'undefined') PUSH.leds(); }
async function leaveAnswer(k) { const L = S.leave; if (!L) return; leaveDone(); if (k === 'stay') return;
  const cur = S.song;
  const go = L.rails ? () => railsLeave(true) : L.folder != null ? () => { closeSong(); openFolder(L.folder); } : () => openSong(L.to, false, true);  // Andy 00:33 Dec 15: a folder switch asks too
  if (k === 'yes') { const save = hasMoves() && S.dirty ? saveSong(true, false, true, true) : Promise.resolve(true); S.draft = null; go();
    if (!(await save)) toast(`${cur.split('/').pop()} was NOT saved. Open it and press Keep again.`, 10000); else toast('Kept your moves'); return; }
  S.dirty = false; S.edit = {}; try { await draftDiscard(cur); } catch (x) { toast('Could not put the song back: ' + x.message, 8000); } go(); toast('Thrown away: back to how it was'); }
document.addEventListener('click', (e) => { const b = e.target.closest('#leaveask button'); if (b) leaveAnswer(b.id === 'la-yes' ? 'yes' : b.id === 'la-no' ? 'no' : 'stay'); });
addEventListener('keydown', (e) => { if (!S.leave) return; const k = e.key === 'Enter' || e.key === 'Escape' ? 'stay' : null; if (!k) return; e.preventDefault(); e.stopImmediatePropagation(); leaveAnswer(k); }, true);  // never a key that keeps or throws away
// ---------- history (ADR 0089, Andy 08:50-08:59): every change to a song; an earlier version opens LOCKED to look at
// and hear; Use this version (or unlocking it) makes it the current one, Back to now goes back
const WHO_WORD = { andy: 'You', app: 'App', learner: 'Teach Scan' };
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
  toast(unlock ? 'That version is now current, not set. Set locks it.' : 'That version is now current (later ones stay in the Undo list).', 5000);
}
function backToNow() { const rel = S.version ? S.version.rel : S.song; S.version = null; openSong(rel, true, true); }
document.addEventListener('click', (e) => {
  if (e.target.closest('#veruse')) return useVersion(false);
  if (e.target.closest('#vernow')) return backToNow();
});
// plain: Andy's grill Dec 23 20:01-20:02 (thread "Unify the Downloads, Library and Exports song lists"): a Completed or
// Processing download opens for PLAIN PLAYBACK: waveform, minutes:seconds ruler, play/stop. No beat finding, no grid,
// parts, key or tempo, and nothing is saved.
// the song view's quick outline (outline.fine on the server): looks like unpacked audio to draw(), but holds no samples
// (fake: true). Lowest/highest value per 1/200 s, so a zoomed-in view is a little soft until the real audio replaces it.
// The quick outline and the decoded song share one shape (Dec 24 architecture review idea 7): sr, n, mn, mx and dur.
// Only real audio has samples (data, ab); readers that need them ask hasSamples(a), everything else reads .dur.
const hasSamples = (a) => !!(a && !a.fake && a.ab);
function outlineAudio(rel) {
  return api('/api/outline/fine?rel=' + encodeURIComponent(rel), undefined, true).then((d) => {
    const un = (b) => { const s = atob(b), out = new Float32Array(s.length); for (let i = 0; i < s.length; i++) { const v = s.charCodeAt(i); out[i] = (v > 127 ? v - 256 : v) / 127; } return out; };
    const mn = un(d.mn), mx = un(d.mx); return { fake: true, sr: d.rate, n: mn.length, data: [], B: 1, F: 0, mn, mx, dur: d.dur }; }).catch(() => null);
}
async function openSong(rel, keepView, force, plain) {
  if (!force && hasMoves() && rel !== S.song && S.info) return leaveAsk(rel);
  if (S.leave && typeof leaveDone === 'function') leaveDone();  // Dec 27: the "You moved things" box never stays over another song (it hid the ruler's 1)
  stop(); if (S.pv && !(S.pv.hand && S.pv.rel === rel)) pvStop();  // a library preview never keeps playing under the opened song (a row's ▶ hands over to the waveform: rowPlay)
  S.plain = !!plain; document.body.classList.toggle('plainsong', S.plain);
  // Andy Dec 24: Downloads songs (no grid) start with the click off; the saved setting comes back on the next Library song
  if (S.plain) { if (S.click) { S.clickWas = true; S.click = false; showClick(); } } else if (S.clickWas) { S.clickWas = false; S.click = true; showClick(); }
  S.version = null;  // ADR 0089: an earlier version is only ever shown until the song is opened again
  clearTimeout(S.tfT); S.tf = null; S.tfOrig = null; S.tfTrip = null; S.tfMeter = null; S.song = rel; S.keyOpen = false; S.keyShut = false; S.selRange = null; S.edit = {}; S.wmulti = []; S.dispPts = null; S.clip = 'ful'; S.dirty = false; S.undo = []; S.redo = []; renderFiles(); trayAfterOpen();
  setLibSel(rel);  // audit 2026-12-13: the library selection follows the opened song, so L locks the song you see
  { const tr = $('#track'); if (tr.querySelector('#cv')) tr.classList.add('loading'); else tr.innerHTML = '<div class="empty">Loading the song…</div>'; }
  try {
    // the quick song details first (no beat finding), so the waveform shows as soon as it's decoded; the beats
    // (and a suggested Drop on a song the batch hasn't reached, ~5 s) follow and redraw (Andy 2026-12-12 02:40)
    audioKeep.add(rel);
    const pre = preInfo[rel]; delete preInfo[rel];
    const infoP = pre ? Promise.resolve(pre) : api('/api/song?fast=1&rel=' + encodeURIComponent(rel));
    // Andy 22:33 Dec 22 (speed): the stems start unpacking as soon as the quick details name them, not after the full song is unpacked
    infoP.then((i0) => { if (S.song !== rel) return; for (const st of i0.stems || []) { audioKeep.add(st.rel); decode(st.rel, true); } }).catch(() => {});
    // Andy 06:07 Dec 24 (card "Whole outline at once"): the whole song's shape shows as soon as the quick details are here,
    // from a small outline the server keeps (outline.fine), while the audio unpacks; it sharpens when that's done. Play in
    // the meantime starts the quick player, and the waveform takes over on the same spot (playback.js handOver).
    const fullP = decode(rel); let full = null; fullP.then((a) => { full = a; }, () => {});
    const info = await infoP; if (S.song !== rel) return;
    if (!full) { const olP = outlineAudio(rel); full = await Promise.race([fullP, olP.then((o) => o || fullP, () => fullP)]); }
    if (S.song !== rel) return;
    if (full.fake) fullP.then((a) => { if (S.song === rel && S.full && S.full.fake) { S.full = a; draw(); if (typeof wpPrewarm === 'function') wpPrewarm(); } }, () => {});
    S.info = info; S.infoRel = rel; S.full = full; S.stemAudio = {};
    if (!keepView) { const mk = info.mark || {}, x = trayOf(rel); S.triplet = ['12/8', '6/8'].includes(mk.time) || (!mk.time && ['12/8', '6/8'].includes(mk.time_scan)) || (!mk.time && !mk.time_scan && (mk.meter === '12/8' || ['slow128', 'in3'].includes(mk.feel) || !!(x && ['slow128', 'in3'].includes(x.feel)))); }  // Andy's grill Dec 23: a 12/8 or 6/8 song (his pick, else Scan's) opens on the triplet grid; a waltz (3/4) is straight  // Andy 05:46 Dec 16: a Triplet-feel song shows (and snaps to) the triplet grid  // ADR 0078 item 3: a slow 12/8 opens on the triplet grid (⌘3 back)
    pruneAudio([rel, ...info.stems.map((st) => st.rel)]);
    S.warp = !S.plain && info.warp && info.warp.markers ? info.warp.markers.map((m) => [m[0], m[1]]) : null;
    if (S.plain) { info.beats = []; info.downs = []; info.has_grid = false; }  // the ruler counts minutes:seconds only
    if (typeof handOpen === 'function') handOpen();
    S.sel = 'drop';
    if (!keepView) { S.p0 = -8; S.span = S.plain ? 4000 : 40; } S.lastPlayed = null;  // Andy Dec 24: a Downloads song opens with the whole song zoomed to fit (clampView shrinks the span to the song)
    buildTrack(); draw(); showLock(); if (S.playAsk === rel) { S.playAsk = null; setTimeout(() => { if (S.song === rel && S.infoRel === rel && !S.playing && !S.pv) play(); }, 0); }  // Play pressed while it loaded
    if (S.plain) { $('#title').textContent = info.name || 'Stem app'; Promise.allSettled(info.stems.map((st) => decode(st.rel, false).then((a) => { if (S.song === rel) { S.stemAudio[st.tag] = a; draw(); } }))); return; }
    loadQ(rel).then(() => reviewStart(rel, true));
    S.partsFor = null; if (S.warp) loadParts(rel, info);  // Andy 18:26: parts, names as a guess
    S.chords = null; if (S.warp) loadChords(rel);  // Andy 19:34 Dec 16: chords on each part
    Promise.allSettled(info.stems.map((st) => decode(st.rel, false).then((a) => { if (S.song === rel) { S.stemAudio[st.tag] = a; draw(); } }))).then(() => preloadNext(rel));
    // Andy 23:08 Dec 22: "can I just play the waveform and the scan happens in the background?" A song with no beat grid yet
    // (~14 s to find) says "Finding the beats" with no busy pointer, so it's clear Play works now; the bars redraw when they come.
    const heard1 = () => info.has_grid ? api('/api/song/heard?rel=' + encodeURIComponent(rel)) : busyWith(BUSY_SOFT, () => api('/api/song/heard?rel=' + encodeURIComponent(rel), undefined, true));
    const heardP = preFull[rel] ? preFull[rel].catch(heard1) : heard1(); delete preFull[rel];
    heardP.then((i2) => { if (S.song !== rel || S.info !== info) return;
      Object.assign(info, i2);  // everything Scan heard (engine.heard): no hand-kept list of keys
      const sw = scanWarp(info); if (sw) info.suggested = { ...info.suggested, t: sw.bar1 };  // the 1 the library run settled on
      if (typeof handHisTempo === 'function' && handHisTempo()) { handWarpOn(); buildTrack(); updateHdr(); }
      if (!S.warp && !S.version) { S.warp = startWarp(info); if (S.warp) { if (typeof handOpen === 'function') handOpen(); buildTrack(); updateHdr(); } }  // a song Scan only listened to (no warp yet)
      if (S.partsFor !== rel && !(info.warp && info.warp.markers) && S.warp && !S.version) loadParts(rel, info, S.warp);
      if (pvInfo[rel] && i2.beats) pvFromBeats(pvInfo[rel], i2); draw(); }).catch(() => {});
  } catch (x) { $('#trhold').append(TR_B); $('#track').classList.remove('loading'); $('#track').innerHTML = `<div class="empty">Couldn't open this song: ${esc(x.message)}</div>`; }
  $('#title').textContent = (S.info && S.info.name) || 'Stem app';
}
// The song's parts, shown as a guess and never saved by opening it. warp: the straight grid of a song with no saved warp
// (startWarp); the parts are placed on it.
function loadParts(rel, info, warp) {
  api('/api/song/parts', { rel, markers: warp }).then((r) => { if (S.song !== rel || S.info !== info || S.version) return; info.mark = Object.assign(info.mark || {}, { parts: r.parts }); S.partsFor = rel; draw(); if (typeof rlPartsArrived === 'function') rlPartsArrived(rel); }).catch(() => { S.partsFor = rel; });
}
// Seconds per beat over the whole song. Scan's beats sit on 20 ms steps, so the middle gap alone can only be one of a few
// tempos (The Beginning opened at 157.9, Andy set 156: 5 beats off by the end). A song played to one tempo gets that exact
// tempo (hand.js steadyTempo); any other the average of its ordinary gaps (within 8% of the middle one: no missed beats).
function beatLen(beats) {
  const b = beats.slice().sort((p, q) => p - q), d = b.slice(1).map((t, i) => t - b[i]), mid = d.slice().sort((p, q) => p - q)[d.length >> 1];
  if (!(mid > 0)) return 0;
  const st = typeof steadyTempo === 'function' ? steadyTempo(b) : null; if (st) return 60 / st;
  const near = d.filter((x) => Math.abs(x / mid - 1) <= 0.08); return near.reduce((a, x) => a + x, 0) / near.length;
}
// Andy's Scan rules (Dec 21): Scan writes no warp, so a song it only listened to opens with a straight grid at the tempo
// it heard, Bar 1 on its guess (two markers: Bar 1 and the last beat). Nothing is saved until he changes something.
// scanWarp: what the library run (tools/library_run.py) worked out for a song it was sure of, kept in the song's notebook:
// Bar 1 and warp markers. It counts only for the beats it was made from, and only until the song has a saved warp.
function scanWarp(info) {
  const w = info && info.mark && info.mark.scan_warp, b = (info && info.beats) || []; if (!w || !w.beats || (info.warp && info.warp.markers)) return null;
  const near = (x, y) => Math.abs(x - y) < 0.002; return w.beats[0] === b.length && near(w.beats[1], b[0]) && near(w.beats[2], b[b.length - 1]) ? w : null;
}
function startWarp(info) {
  const b = (info && info.beats) || []; if (b.length < 4) return null;
  const sw = scanWarp(info); if (sw && (sw.markers || []).length >= 2) return sw.markers.map((m) => [m[0], m[1]]);
  const spb = beatLen(b); if (!(spb > 0)) return null;
  const t1 = info.suggested && info.suggested.t != null ? +info.suggested.t : ((info.downs || [])[0] ?? b[0]);
  const n = Math.max(4, Math.round((b[b.length - 1] - t1) / spb)); return [[0, +t1.toFixed(4)], [n, +(t1 + n * spb).toFixed(4)]];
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
  // the stretch x falls in, found by halving (the same stretch the old one-by-one walk found): a song Quantized every
  // beat has ~400 markers and the waveform asks this twice per pixel column on every frame while it plays
  let lo = 1, hi = pts.length - 1; while (lo < hi) { const m = (lo + hi) >> 1; if (pts[m][xi] < x) lo = m + 1; else hi = m; }
  const k = lo - 1;
  const a = pts[k], b = pts[k + 1]; return a[yi] + (x - a[xi]) * (b[yi] - a[yi]) / ((b[xi] - a[xi]) || 1e-9);
}
const secAt = (beat, pts = mapPts()) => interp(beat, pts, 0, 1);
const beatAt = (sec, pts = mapPts()) => interp(sec, pts, 1, 0);
function tempoNow() { if (typeof handOn === 'function' && handOn()) return handGridBpm();  // By hand (hand.js): the grid stays at his tempo
  let p = mapPts(); const g = p.findIndex((q) => q[0] >= 0); if (g > 0 && g < p.length - 1) p = p.slice(g);  // Andy 07:34 Dec 16: markers before the Groove never count
  return wpSongTempo(p); }  // Andy 05:56 Dec 18: a song that changes tempo reads its most-used tempo
// The count runs straight on from Bar 1 (Restart removed Dec 17: warp + beat-snapped parts made it unneeded)
function bpos(b) { const bl = barLen(); return ((b % bl) + bl) % bl; }
function barIdx(b) { return Math.floor(b / barLen()); }
function gridSteps(a, z, step) { const out = []; for (let n = Math.ceil(a / step); n * step < z; n++) out.push(n * step); return out; }  // beats from a to z every step
const onOne = (b) => { const p = bpos(b); return p < 1e-6 || barLen() - p < 1e-6; };
const barNo = (b) => { const n = barIdx(b); return n >= 0 ? n + 1 : n; };
// Andy 2026-12-16 05:56: the playhead / play-from readout counts from the start of the part it sits in ("3.2" in a part = bar 3, beat 2);
// outside any part it counts from the Groove (1.1.1), as before
const fmtBeat = (b) => { const bar = barNo(b), beat = Math.floor(bpos(b) + 1e-9) + 1, s16 = Math.floor((((b % 1) + 1) % 1) * 4) + 1; return `${bar}.${beat}.${s16}`; };
function buildTrack() {
  $('#track').classList.remove('loading');
  const i = S.info, m = M();
  const mk = i.mark || {}, kc = mk.key_check, keyAsk = S.keyOpen;  // walkthrough Dec 24 #6: no Keysh reading -> pick any key by hand // ADR 0081: an unsure key is asked in the question strip like every other question; the pop-up only opens from the key button
  // Andy 2026-12-12: a small pop-up on the key button with just the choices (opens by itself when the key is unsure)
  const short = (l) => /Mixed/i.test(l) ? 'old MIK' : /runner/i.test(l) ? 'Keysh 2nd' : /^Keysh/i.test(l) ? 'Keysh' : /relative/i.test(l) ? 'relative' : l;
  // Andy 21:16 Dec 19: every question over the waveform uses the black overlay with the question on it (like "You moved things")
  const kcard = (o) => `<button class="la-card ${i.key === o.key ? 'pri' : ''}" data-key="${esc(o.key)}" title="${esc(o.label)}"><b>${esc(o.key)}</b><span>${esc(short(o.label))}</span></button>`;
  const KEYS_ALL = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  const kall = (k) => `<button class="la-card ${i.key === k ? 'pri' : ''}" data-key="${k}"><b>${musicHtml(k)}</b></button>`;
  const keypop = keyAsk && !S.keyShut && !kc ? `<div id="keypop" class="waveask" role="dialog" aria-label="Which key?"><div class="la-box"><div class="la-q">Which key? <span class="mut">Keysh hasn't read this song, so pick it by ear</span></div>
    <div class="la-b keyall">${KEYS_ALL.map(kall).join('')}${KEYS_ALL.map((k) => kall(k + 'm')).join('')}</div>
    <div class="la-b"><button class="la-card" id="keyshut"><b>Close</b><span>Keep ${esc(i.key || '')}</span></button></div>
    <div class="mut la-hint">Top row major (happy), bottom row minor (sad) · Esc closes</div></div></div>`
    : keyAsk && !S.keyShut ? `<div id="keypop" class="waveask" role="dialog" aria-label="Which key?"><div class="la-box"><div class="la-q">Which key?</div>
    <div class="la-b">${(kc.options || []).map(kcard).join('')}<button class="la-card" id="keyshut"><b>Close</b><span>Keep ${esc(i.key || '')}</span></button></div>
    <div class="mut la-hint" title="${esc(kc.why)}\nKeysh ${(+kc.conf).toFixed(2)} sure · ${Math.round(kc.share * 100)}% of the song\nFeels ${kc.major_p >= 0.5 ? 'major' : 'minor'} ${(+kc.major_p).toFixed(2)}">Space to listen · happy = major, sad = minor · Esc closes</div></div></div>` : '';
  const keybar = '';  // the song's question lives in the footer row (Andy 22:24: no empty strip, no jump)
  $('#track').innerHTML = `${keybar}${keypop}<div id="songbar">
    <span class="sbside left"><span style="position:relative;display:inline-flex"><button class="settag off" id="lockbtn"></button><div id="chglist"></div></span><span class="nm" title="${esc(i.name)}">${sbNameHtml(i)}</span><button class="tb" id="nextbtn" title="Set and next (Enter)\nSets only this song, opens the next one">Set ›</button><span id="trslot" class="grp"></span>
    <span class="grp">
      ${i.key ? `<span style="position:relative;display:inline-flex"><button class="tb q ${keyAsk && !S.keyShut ? 'on' : ''}" id="keybtn" title="${kc ? 'Key (used in names and tags)\nClick: see the key check and change it' : 'Key from the file name (Keysh hasn\'t read this song yet)\nClick: pick the key by hand'}">${musicHtml(i.key)}${mk.key_by_andy ? ' ✓' : ''}</button></span>` : ''}
      <span id="tempotxt" class="mut"></span>
      <span class="seg"><button class="tb q" id="tfprev" title="Previous tempo + time pair" aria-label="Previous option">${ic('left', 12)}</button><button class="tb q" id="tfbtn" title="Tempo and time signature\nClick: try other readings (3/4, 12/8, half, double)\nDrag up / down: 1 BPM faster / slower, Bar 1 stays put\nShift-drag: 0.01 BPM steps\nSet keeps it, Revert goes back">–</button><button class="tb q" id="tfnext" title="Next tempo + time pair" aria-label="Next option">${ic('right', 12)}</button><button class="tb q" id="tftap" title="Tap tempo (T)\nTap 4+ times: the closest tempo is tried on">Tap</button></span><span class="seg"><button class="tb q" id="warpbtn" title="Warp the whole song onto the grid from Bar 1 (Q in Check)\nOnly the warp markers it needs · ▾ picks the way">Warp</button><button class="tb q" id="warpdd" title="How Warp lines the song up" aria-label="Warp options">${ic('down', 12)}</button></span>
      <span class="sep"></span>
      <span id="spantxt" class="mut"></span>
    </span>
    <span id="seltxt" class="mut" style="font-size:12px"></span></span>
    <span id="qzone"><span id="qstrip" class="${S.q && S.q.rel === i.rel ? (S.q.answered ? 'done' : 'ask') : isCheckSong(i.rel) ? 'ask' : ''}"><span id="qslot">${qBarHtml()}</span></span></span>
    <span class="sbside right"><span id="xname" class="mut"></span>
    <span class="grp">${typeof stBtnHtml === 'function' ? stBtnHtml() : ''}</span>
    ${i.beats_error ? `<span style="color:#ff9b9b">Beats: ${esc(i.beats_error)}</span>` : ''}</span>
    </div>
    <div id="tbody"><div id="stemcol"></div><div id="wavewrap"><div id="secrow" aria-hidden="true"></div><div id="ruler" title="Click: set the play point"></div><div id="partsband" title="Lane: what the picked stem does\nFull: song parts (click: pick · right-click: rename, move, remove, new)\nTonal: every chord (right-click: change it)\nDrums: the groove · Vocals: who sings"></div><div id="loopband" data-name="Loops" title="Loops\nEach block is a loop on a part, its icons are its stems\nRight-click an empty spot: add a loop"></div><div id="fillband" data-name="Fills" title="Drum fills\nEach block leads into the part it names\nRight-click an empty spot: add a fill"></div><canvas id="cv" tabindex="0" aria-label="Waveform. Double-click in the marker lane at the top adds a warp marker; drag an orange tab to warp; Delete removes it."></canvas></div></div>`;
  $('#trslot').append(TR_B); // the transport sits in the waveform header (Andy, 2026-12-11)
  { const mid = document.createElement('span'); mid.id = 'sbmid'; const kg = $('#keybtn') ? $('#keybtn').closest('.grp') : $('#tfbtn').closest('.grp');  // Andy 05:58 Dec 15: Confirm and the tools sit in the middle of the bar
    mid.append($('#nextbtn'), $('#trslot'), kg, $('#seltxt')); $('#songbar .sbside.right').before(mid); }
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
    if (S.warp && onBar1(e)) {  // Andy 21:30 Dec 18: right-click the 1 = redraw the grid from it (a plain drag only moves the 1)
      const regrid = (clean) => { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); if (typeof handWake === 'function') handWake(true); if (typeof handOn === 'function' && handOn()) return handRegrid(clean); S.edit.drop = dropTime(); S.edit.regrid = true; S.edit.rebuild = true; if (clean) { S.edit.drop_mine = true; delete S.edit.markers; } S.dirty = true; autoGrid(); };
      const bp = wpBpmTxt(tempoNow());  /* Andy 19:47 Dec 21: show the BPM the grid will be set to */ return showCtx([[`Regrid from this 1 at ${bp} BPM`, () => regrid(false)], [`Regrid at ${bp} BPM and drop my markers`, () => regrid(true)]], e); }  // Andy 22:13 Dec 19: start clean when his markers sat on a wrong grid
    showCtx([[`<span style="opacity:.6">Grid now: ${esc(gridLabel())} (follows zoom)</span>`, () => {}], null,
      [`${rulerTime() ? '' : ic('check', 12) + ' '}Show bars and beats`, () => setRulerTime(false)],
      [`${rulerTime() ? ic('check', 12) + ' ' : ''}Show minutes and seconds`, () => setRulerTime(true)], null,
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
  new ResizeObserver(() => draw()).observe($('#wavewrap'));
}
/* DESIGN.md §9: the column lines up with the waveform. The corner names the bands beside it (Bars, Parts, Loops, Fills);
   below, the stems share the waveform's height in even boxes; when they don't fit, the picked stem stays open and the rest fold to a name line */
// Andy 2026-12-15 03:49: each stem's header sits beside the waveform itself, between the warp marker ticks (top lane)
// and the Loops bar, all the same height; its settings open from the button on the header
const WARP_LANE = 18;  // Andy 06:42 Dec 15: thinner warp strip (was 24)
function stemSummary(st, m) { const L = ((m.launch || {})[st.tag]) || ((S.settings.launch || {})[st.tag]) || ''; if (st.tag === 'ful') return [S.warp ? S.warp.length + ' warp markers' : 'no warp yet', L].filter(Boolean).join(' · ');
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
  const rows = [{ tag: 'ful', rel: i.rel }].concat(i.stems.filter((st) => st.tag !== 'fill'))
    .concat((i.silent_stems || []).map((tag) => ({ tag, gone: true })))  // Andy 22:41 Dec 23: a stem with no sound is deleted; its header stays, greyed
    .sort((a, b) => ['ful', 'drm', 'ton', 'vox'].indexOf(a.tag) - ['ful', 'drm', 'ton', 'vox'].indexOf(b.tag));  // Andy 08:03 Dec 18: fills are rack pads cut from the drums, not a stem row
  $('#stemcol').innerHTML = '<div id="stemhd"><div data-b="ruler" title="Ruler\nClick: switch between bars and minutes:seconds" style="cursor:pointer" onclick="setRulerTime(!rulerTime())">' + (rulerTime() ? 'Time' : 'Bars') + '</div><div data-b="secrow" title="Song parts\nClick a name: pick the part">Parts</div><div data-b="warplane" title="Warp markers\nThe ticks along the top of the waveform">Warp</div></div><div id="stembox">' + rows.map((st) => {
    const show = st.tag === 'ful' ? S.view === 'Full' || S.view === 'Lanes' : S.view !== 'Full';
    if (st.gone) return `<div class="stem gone" data-gone="${st.tag}" title="${({ drm: 'Drums', ton: 'Tonal', vox: 'Vocals' })[st.tag]}: silent\nNo sound in this song, so Scan deleted the stem"><div class="h"><b>${STEM_SVG[st.tag] ? `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="square" stroke-linejoin="miter">${STEM_SVG[st.tag]}</svg>` : ''}${st.tag}</b></div><div class="ssum">No sound</div></div>`;
    return `<div class="stem ${S.clip === st.tag ? 'on' : ''}" data-clip="${st.tag}" title="${({ ful: 'Full song', drm: 'Drums', ton: 'Tonal', vox: 'Vocals', fill: 'Fills' })[st.tag] || st.tag}\nClick: show and hear it\nRight-click: its settings" style="border-left-color:${TAGC[st.tag] || COLORS[st.tag]};opacity:${show ? 1 : .55}">
      <div class="h"><b style="color:${TXTC[st.tag] || TAGC[st.tag] || COLORS[st.tag]};display:inline-flex;align-items:center;gap:4px">${STEM_SVG[st.tag] ? `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="${TAGC[st.tag]}" stroke-width="1.5" stroke-linecap="square" stroke-linejoin="miter" style="color:${TAGC[st.tag]}">${STEM_SVG[st.tag]}</svg>` : ''}${st.tag}</b>${S.clip === st.tag && S.mix === 'solo' && st.tag !== 'ful' ? '<span class="flag" title="Solo: only this stem plays\nClick again: the others back at half">solo</span>' : ''}${st.silent ? '<span class="flag" title="Silent stem\nMoved to Stem App/Silent stems">silent</span>' : ''}
      ${(i.notes || []).some((n) => (n.why || '').startsWith(st.tag + ' low')) ? '<span class="flag">' + ic('warn', 12) + ' low</span>' : ''}
      <div style="flex:1"></div><button class="sgear ${S.stemSet === st.tag ? 'on' : ''}" data-sset="${st.tag}" title="${st.tag} settings" aria-label="${st.tag} settings" aria-expanded="${S.stemSet === st.tag}"><svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M2 4h8M13 4h1M2 8h2M7 8h7M2 12h6M11 12h3"/><circle cx="11.5" cy="4" r="1.5"/><circle cx="5.5" cy="8" r="1.5"/><circle cx="9.5" cy="12" r="1.5"/></svg></button></div>
      <div class="ssum">${esc(stemSummary(st, m))}</div>
      <div class="sset ${S.stemSet === st.tag ? 'open' : ''}" data-sfor="${st.tag}"><div class="ssh" style="color:${TXTC[st.tag] || TAGC[st.tag] || COLORS[st.tag]}">${st.tag} settings</div>
      ${launchSel(st.tag)}${st.tag === 'ful' ? songLaunchRows() : ''}
      ${st.tag === 'fill' ? `<div class="lr">Starts<span style="color:#ddd">${st.start_beat != null ? fmtBeat(st.start_beat) : '–'}</span></div>` : st.tag === 'ful' ? `<div class="lr">Warp<span style="color:#ddd">${S.warp ? S.warp.length + ' markers' : 'none yet'}</span></div>` : `
      `}
    </div></div>`;
  }).join('') + '</div><div id="stemft"></div>'; S.colKey = null; layoutStemCol(); placeStemSet();  // Andy 2026-12-15 03:43: Loops and Fills bars sit under the waveform
  $('#stemcol').onchange = (e) => {
    const t = e.target;
    if (t.dataset.pl === 'quant') S.edit.quant_all = t.value;
    if (t.dataset.pl === 'vel') S.edit.velocity = +t.value;
    if (t.dataset.launch) { S.edit.launch = Object.assign({}, (S.info.mark || {}).launch || {}, S.edit.launch || {}, { [t.dataset.launch]: t.value }); }
    S.dirty = true; updateHdr();
  };
  $('#stemcol').oncontextmenu = (e) => { const row = e.target.closest('.stem:not(.gone)'); if (!row || e.target.closest('.sset')) return; e.preventDefault(); S.stemSet = row.dataset.clip; renderStemCol(); };  // Andy 05:46 Dec 15: icon-only column, settings on right-click
  $('#stemcol').onclick = (e) => {
    const g = e.target.closest('[data-sset]'); if (g) { S.stemSet = S.stemSet === g.dataset.sset ? null : g.dataset.sset; renderStemCol(); return; }  // Andy 2026-12-15 03:49: settings behind a button
    if (e.target.closest('.sset')) return;
    const row = e.target.closest('.stem:not(.gone)');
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
function barLen() { return 4; }
const fillsNew = () => !!(S.info && S.info.fill_names);  // a server without ADR 0076 keeps the one Fill box
function fillsNow() { const m = M(); if (!fillsNew()) return m.fill ? [{ kind: fillKind(beatAt(+m.fill[0])), t: m.fill, by: m.fill_how === 'fill finder' && !('fill' in S.edit) ? 'app' : 'andy' }] : []; if (m.fills) return m.fills; const p = S.pred && S.pred.rel === S.song ? S.pred.fills : null; return (p || []).map((f) => Object.assign({}, f, { by: 'app' })); }
function regions() {
  if (S.info && S.info.warp) loadPred();
  const m = M(), out = [], p = S.pred && S.pred.rel === S.song ? S.pred : {};
  { const fs = fillsNow(); fs.forEach((f, i) => { if (!f.removed) out.push({ id: fillId(fs, i), kind: f.kind, b0: beatAt(+f.t[0]), b1: beatAt(+f.t[1]), c: '#ff7aa2', label: fillTag(f.kind), guess: f.by !== 'andy', src: f.src }); }); }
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
// the full song's row also holds the song-wide launch Quantize and Velocity (Andy 2026-12-11: out of the header)
function songLaunchRows() {
  const m = M(), q = m.quant_all || S.settings.quant || 'Global', v = m.velocity ?? S.settings.velocity ?? 0;
  return `<label class="lr" title="Launch quantize for every clip of this song">Quantize<select class="sel" data-pl="quant">${QUANT.map((x) => `<option ${q === x ? 'selected' : ''}>${x}</option>`).join('')}</select></label>
      <label class="lr" title="Velocity for every clip of this song">Velocity<select class="sel" data-pl="vel">${[0, 25, 50, 75, 100].map((x) => `<option value="${x}" ${+v === x ? 'selected' : ''}>${x}%</option>`).join('')}</select></label>`;
}
$('#track').addEventListener('click', async (e) => {
  const w = e.target.closest('#rv-yes,#rv-no,#keyshut');  // questions on the black overlay (Andy 21:16 Dec 19)
  if (w && w.id === 'keyshut') { S.keyOpen = false; S.keyShut = true; buildTrack(); draw(); return; }
  if (w) { $('#revask') && $('#revask').remove(); if (w.id === 'rv-yes') revertSong(true); return; }
  const k = e.target.closest('[data-key]');
  if (k) setKey(k.dataset.key, () => { S.keyOpen = false; S.keyShut = true; });
});
// the song's key, picked from the key check (Andy 01:42 Dec 25: shows at once, saved behind, put back with a pop-up if the save fails)
async function setKey(key, also) { const rel = S.song, info = S.info; if (!rel || !info) return;
  const before = { mark: info.mark, key: info.key, flags: info.flags }, redraw = () => { if (S.song === rel) { buildTrack(); draw(); } };
  const res = await optimistic('key:' + rel, 'The key', () => { info.key = key; info.mark = Object.assign({}, info.mark, { key }); info.flags = (info.flags || []).filter((f) => !f.startsWith('key:')); if (also) also(); redraw(); toast(`Key set to ${key}: used in names and tags at Export.`); },
    () => api0('/api/song/key', { rel, key }), () => { Object.assign(info, before); redraw(); });
  if (res.ok && res.latest && res.r) { info.mark = res.r; info.key = res.r.key; redraw(); refreshTray(); }
  return res; }
async function onSongbar(e) {
  const b = e.target.closest('button'); if (!b) return;
  if (b.id === 'typebtn') return isLocked() ? toast(VER_MSG, 3000, VER_TIP) : pickType(b);
  if (b.id === 'feelbtn') return pickFeel(b);
  if (b.id === 'introkbtn') return pickIntroKind(b);
  if (b.id === 'keybtn') { const open = !!$('#keypop'); S.keyOpen = !open; S.keyShut = open; buildTrack(); draw(); return; }
  if (b.id === 'keyshut') { S.keyOpen = false; S.keyShut = true; buildTrack(); draw(); return; }
  if (b.id === 'zfit') { if (S.zoomDragged) { S.zoomDragged = false; return; } S.zoomStack = (S.zoomStack || []).concat([[S.p0, S.span]]);
    if (S.selRange) zoomTo(S.selRange[0], S.selRange[1] - S.selRange[0]); else zoomTo(-1e9, 1e9); }
  if (b.id === 'tfbtn') return tfMenuTempo(b);
  if (b.id === 'tfprev') return tfStep(-1);
  if (b.id === 'tfnext') return tfStep(1);
  if (b.id === 'tftap') return tfTap();
  if (b.id === 'warpbtn') return warpNow();  // Andy 20:12 Dec 26
  if (b.id === 'warpdd') return warpMenu({ clientX: b.getBoundingClientRect().left, clientY: b.getBoundingClientRect().bottom + 2 });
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
// Andy 21:31-21:33 Dec 16: a stem's icon puts it UP FRONT (full volume and height; the other stems at 50% volume, drawn as one
// faint outline at half height). The same icon again = solo (only it plays); again = up front again. Full = everything loud.
function mixClick(tag) { if (S.clip !== tag) { S.clip = tag; S.mix = 'front'; } else if (tag !== 'ful') S.mix = S.mix === 'solo' ? 'front' : 'solo';
  if (tag !== 'ful') toast(`${({ drm: 'Drums', ton: 'Tonal', vox: 'Vocals' })[tag] || tag} ${S.mix === 'solo' ? 'alone' : 'up front'}`, 1400, S.mix === 'solo' ? 'Click again: the others come back at half' : 'Click again: alone'); }
const mixFront = () => S.mix !== 'solo' && S.clip && S.clip !== 'ful';
function pickClip(tag) { // show and play this stem (as clicking it on the right)
  if (S.clip === tag) return; S.clip = tag;
  renderStemCol(); draw(); if (S.playing) play(null, secAt(S.playBeat));
}
// Cmd-click (or Delete): remove a marker. The One stays: drag it, or double-click an Intro to make it The One.
function removeMarker(id) {
  if (id === 'drop') return toast('Bar 1 stays', 3000, 'Drag it, or make another marker Bar 1.');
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
    const prev = ps.filter((p) => p.b < b).pop(); setParts(ps.concat([{ b, name: (prev || {}).name || 'Verse', by: 'andy' }])); return toast(`New part starts at ${fmtBeat(b)}`, 3000, 'Right-click: name it'); }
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
function qFlags() { const q = S.q; if (!q || q.rel !== S.song || q.answered || !(q.topic === 'drop' || q.topic === 'section')) return [];
  const at = qMarkT(q); return q.opts.slice(0, 2).map((t, k) => ['ABC'[k], +t]).filter(([, t]) => Math.abs(t - at) > 0.05); }
function onWavePointer(e) {
  const cv = $('#cv'), r = cv.getBoundingClientRect(), w = r.width, x = e.clientX - r.left, y = e.clientY - r.top;
  { const f = e.button === 0 && y >= WARP_LANE && y <= WARP_LANE + 22 && qFlags().find(([, t]) => x >= beatToX(beatAt(t), w) - 2 && x <= beatToX(beatAt(t), w) + 20);
    if (f) { e.preventDefault(); return reviewPlay(f[1]); } } // the faint other guess: a click hears it (drag the marker there to take it)
  const rh = regionAtY(x, w, y, r.height), nearWarp = S.warp && S.warp.some((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], w) - x) < 7 && y < WARP_LANE);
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
    const k = S.warp.findIndex((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], w) - x) < 7 && y < WARP_LANE);  // Bar 1 has no tab: its handle is the 1 on the bar numbers (Andy 03:22 Dec 17)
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
  // click: play point; click-drag: select a section (snaps to the grid), as in Live; playback loops over it.
  if (e.button !== 0) return;
  // Andy 2026-12-11: the play point snaps to the grid in use; hold Cmd to place it freely
  const sn = (b) => (e.metaKey || e.ctrlKey ? b : snapGrid(b));
  S.sel = 'cursor'; S.cursor = sn(xToBeat(e.clientX)); S.selRange = null; S.tapClick = S.playing ? S.cursor : null; draw(); updateHdr();
  if (S.playing) play();
  const x0 = e.clientX, b0 = Math.round(xToBeat(e.clientX)); cv.setPointerCapture(e.pointerId);  // Andy 22:14 Dec 17: a selection snaps only to beats
  const mv = (m) => { if (Math.abs(m.clientX - x0) < 4) return; creepDrag(m, mv); const b1 = Math.round(xToBeat(m.clientX)); S.selRange = b1 === b0 ? null : [Math.min(b0, b1), Math.max(b0, b1)]; if (S.selRange) S.cursor = S.selRange[0]; wSweep(m); draw(); updateHdr(); };
  const up = (u) => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up);
    // Andy 05:51 Dec 18: every plain click on the waveform just sets the play point, top or bottom (double-click still picks a part)
    if (!S.selRange && Math.abs(u.clientX - x0) < 4 && rh && rh[1] === 2 && !nearWarp) { // a click on a region plays just it, cycling (item 17)
      S.sel = 'rg'; S.selRegion = rh[0].id; S.selRange = [rh[0].b0, rh[0].b1]; S.cursor = rh[0].b0; draw(); updateHdr(); return play(null, secAt(rh[0].b0)); }
    S.selRegion = null; if (S.playing && S.selRange) play(null, secAt(S.selRange[0])); }; // dragging a selection loops it right away
  cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up);
}
/* Andy 03:16-03:22 Dec 17: the Groove is now "Bar 1", and its only handle is the outlined 1 on the bar numbers (no flag,
   no warp tab under it). Dragging the 1 is what dragging the flag was: it snaps to a hit, the grid rebuilds as it moves,
   Shift slides the audio under it instead. A click without a drag puts the play-from line on bar 1. */
function onBar1(e) { const h = $('#ruler [data-b1]'); if (!h) return false; const r = h.getBoundingClientRect(); return e.clientX >= r.left - 4 && e.clientX <= r.right + 4 && e.clientY >= r.top - 2 && e.clientY <= r.bottom + 2; }  // the 1's outlined handle (the ruler redraws under the pointer, so e.target is not reliable)
function dragBar1(e) {
  const el = $('#ruler'), r = $('#cv').getBoundingClientRect(), w = r.width, k = S.warp.findIndex((m) => m[0] === 0); if (k < 0) return;
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  { const x0c = e.clientX; el.addEventListener('pointerup', function cl(u) { el.removeEventListener('pointerup', cl); if (Math.abs(u.clientX - x0c) < 3) { S.sel = 'w' + k; S.cursor = 0; S.selRange = null; if (S.playing) play(); draw(); updateHdr(); } }); }
  // Andy 20:56 Dec 20: "dropping the 1 anywhere regrid but option drag moves the waveform underneath it": ⌥-drag (and
  // Shift-drag, as in Live) slides the audio under the 1, which keeps its beat; no regrid.
  if (!e.shiftKey && !e.altKey) { // Live: Groove moves over the still waveform (snapping to a hit); on release that hit becomes the Groove
      S.sel = 'w' + k; e.preventDefault(); el.setPointerCapture(e.pointerId); const x0 = e.clientX; S.drag111 = null;
      // Andy 03:21: fine control. A hit within 6 px wins, else the grid at this zoom (finer when zoomed in); ⌥ = no snap
      const hitNear = (cx, free) => { if (free) return Math.round(secAt(xToBeat(cx)) * 1000) / 1000; const px = cx - r.left; let best = 6, t = null;
        for (const h of hitSnap().concat(S.warp.filter((q, j) => j !== k).map((q) => q[1]))) { const d = Math.abs(beatToX(beatAt(h), w) - px); if (d < best) { best = d; t = h; } }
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
        const t = hitNear(m.clientX, m.altKey); S.drag111 = { t, alt: m.altKey }; lastD = 0; draw(); };  // Andy 17:06 Dec 18: only the 1 moves while held; the grid is rebuilt once on release
      const up = () => { el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up); const dg = S.drag111; S.drag111 = null; keep.p0 += S.p0 - (keep.p0 - lastD); back();
        if (!dg || Math.abs(dg.t - S.warp[k][1]) < 0.0005) return draw(); const zt = dg.t, d = shiftOf(zt); if (typeof handWake === 'function') handWake('one'); if (typeof handOn === 'function' && handOn()) handMove1(zt); else { move111(zt);
        bar1Regrid(); }  /* Andy 20:56 Dec 20: dropping the 1 anywhere redraws the grid from it (⌥ pressed mid-drag only turns snapping off) */  /* the server nudges it to the zero line on save (app/bar1.py) */ S.p0 = keep.p0 - d; draw(); };
      el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up); draw(); return;
    }
  { // ⌥- or Shift-drag the 1: its beat stays 0, the audio slides under it (Live's Shift-drag; ⌥ Andy 20:56 Dec 20)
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
  S.dragWarpK = k; if (typeof handOn === 'function' && handOn()) { handUnthin(S.warp[k][1]); handWarpOn(); }  // dragged by hand: a tab, his own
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
// Andy 05:22 Dec 18 (Live): highlight a stretch of waveform and drag up into the warp marker strip: every warp marker
// inside it is picked (Bar 1's stays out), so Delete removes them all. Back down below the strip drops the pick.
function wSweep(m) { const cv = $('#cv'); if (!cv || !S.warp) return; const up = m.clientY < cv.getBoundingClientRect().top + WARP_LANE;
  if (up && S.selRange) { const [a, b] = S.selRange, ks = S.warp.map((w, k) => k).filter((k) => S.warp[k][0] >= a - 1e-6 && S.warp[k][0] <= b + 1e-6 && S.warp[k][0] !== 0);
    if (ks.length) { S.sel = 'w' + ks[0]; S.wmulti = ks.slice(1).map((k) => S.warp[k][1]); S.wswept = true; return; } }
  if (S.wswept) { S.sel = 'cursor'; S.wmulti = []; } S.wswept = false; }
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
function wPinNeighbours(t) { const hits = hitSnap().slice().sort((a, b) => a - b), i = hits.findIndex((h) => Math.abs(h - t) < 0.0005); if (i < 0) return;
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
// Andy 17:23 Dec 18: the hit marks on the warp strip (and what a marker snaps to). Where the Drums stem plays they are its hits
// (drum_hits, heard from the stem); where nothing plays on the drums, Beat This's beats as before.
// Hits (Andy's grill Dec 21): what snapping and Q use follows the picked stem: Drums = its hits, Tonal = the repeating
// Tonal instrument, Full (and Vocals: the warp follows the band, never the singer) = the band's hits (I.drum_hits).
function hitSrc(I, tag) { const h = I.hits || {}; return (tag === 'drm' || tag === 'ton') && h[tag] && h[tag].length ? h[tag] : I.drum_hits; }
// what the grey triangles show: the picked stem's hits (Vocals = sung words, shown only)
function hitShown() { const I = S.info; if (!I) return []; const v = I.hits && I.hits.vox; return S.clip === 'vox' && v ? v : hitSnap(); }
// Soft chords where the drums are quiet (hits.py soft_hits; Andy 00:27 UTC Jan 2, Drift): shown, and a marker he drags or adds
// snaps to them. Q and Scan keep to hitList().
function hitSnap() { const I = S.info, l = hitList(), s = (I && I.soft_hits) || []; if (!s.length || S.clip === 'drm' || (typeof gridHits === 'function' && gridHits())) return l;
  if (I._hs && I._hs.l === l && I._hs.s === s) return I._hs.r;
  const far = (t) => { let lo = 0, hi = l.length; while (lo < hi) { const m = (lo + hi) >> 1; if (l[m] < t) lo = m + 1; else hi = m; } return !((lo < l.length && l[lo] - t < 0.05) || (lo > 0 && t - l[lo - 1] < 0.05)); };
  const r = l.concat(s.filter(far)).sort((a, b) => a - b); I._hs = { l, s, r }; return r; }
function hitList() { const I = S.info; if (!I) return []; const gh = typeof gridHits === 'function' ? gridHits() : null; if (gh) return gh;  // PLPDP's (or BeatNet+'s) beats are the hits once its row is picked (grids.js)
  const src = hitSrc(I, S.clip); if (I._hl && I._hl.b === I.beats && I._hl.d === src) return I._hl.l;
  const bt = I.beats || [], dh = (src || []).slice().sort((a, b) => a - b); let l = bt;
  if (I.hits) l = dh;  /* Andy's grill Dec 21: only real hits; a free-time stretch with nothing repeating has none */
  else if (dh.length >= 8 && bt.length > 2) { const w = 2 * (bt[Math.min(bt.length - 1, 8)] - bt[7]) / 1 || 1;  // two beats' reach: a beat with no drum hit this near is outside the drums
    const near = (t) => { let lo = 0, hi = dh.length; while (lo < hi) { const m = (lo + hi) >> 1; if (dh[m] < t) lo = m + 1; else hi = m; } return (lo < dh.length && dh[lo] - t < w) || (lo > 0 && t - dh[lo - 1] < w); };
    l = dh.concat(bt.filter((t) => !near(t))).sort((a, b) => a - b); }
  I._hl = { b: I.beats, d: src, l }; return l; }
// With hardly any drums the band's hits are few and far apart, so they show from the bars view on (Andy 07:26 Dec 28), not
// only once zoomed in to beats (hits.py few_drums)
function hitsFar(W) { const I = S.info, st = rulerStep(W), bl = barLen(); return st < bl || (st === bl && !!(I && I.hits && I.beats) && (I.hits.drm || []).length < I.beats.length / 4); }
// hover marker: over the warp marker strip (as in Live), the nearest transient within a few pixels shows a ghost marker
function onWaveHover(e) {
  const cv = $('#cv'), r = cv.getBoundingClientRect(), y = e.clientY - r.top, x = e.clientX - r.left; let g = null;
  if (S.warp && e.buttons === 0 && y < WARP_LANE && !(S.warp.some((m) => Math.abs(beatToX(m[0], r.width) - x) < 7))) {
    let best = 11; for (const t of hitSnap()) { const d = Math.abs(beatToX(beatAt(t), r.width) - x); if (d < best) { best = d; g = { t }; } }
  }
  if (e.buttons === 0) { const k = S.warp && y < WARP_LANE ? S.warp.findIndex((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1, rh = regionAtY(x, r.width, y, r.height), hr = rh ? rh[0].id + ':' + rh[1] : null;
    if (k !== S.hoverWarp || hr !== S.hoverRg) { S.hoverWarp = k; S.hoverRg = hr; draw(); }
    cv.style.cursor = rh && rh[1] < 2 ? 'ew-resize' : '';  /* Andy 21:02: resize arrow on a loop/fill bar's edge */
  } // ADR 0079: what would move lights up (no special cursors)
  if (S.warp && e.buttons === 0) { const k = y < WARP_LANE ? S.warp.findIndex((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1, lb = k >= 0 ? markLabel(k) : null;
    cv.title = [lb ? { drop: 'Bar 1', intro: 'Intro', section: 'Warp marker' }[lb] + ' · ' + fmtBeat(S.warp[k][0]) : ''].filter(Boolean).join('\n'); }
  // Andy 2026-12-11: with the transport stopped, hovering the marker strip over the play point shows a + that adds a warp marker exactly there
  if (S.warp && e.buttons === 0 && y < WARP_LANE && !S.playing && S.cursor != null && Math.abs(beatToX(S.cursor, r.width) - x) < 7
    && !S.warp.some((m) => Math.abs(m[0] - S.cursor) < 0.05)) g = { t: secAt(S.cursor), plus: true };
  if ((g && g.t) !== (S.ghost && S.ghost.t) || !!(g && g.plus) !== !!(S.ghost && S.ghost.plus)) { S.ghost = g; if (g && g.plus) cv.title = 'Add a warp marker at the play point'; draw(); }
}
// Andy 20:41 UTC Dec 24: right-click any warp marker > "Delete all warp markers" (only Bar 1 stays; ⌘Z undoes)
function delAllWarpItem() {
  if (!S.warp) return null; const keep = (m) => m[0] === 0 || handHidden(m), gone = S.warp.filter((m, i) => !keep(m, i)).length;
  if (!gone) return null;
  return [`Delete all warp markers (${gone})`, () => { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const bpm = tempoNow(); partUndo(); S.warp = delAllKeep(S.warp.filter(keep), bpm); S.wmulti = []; S.edit.markers = true; S.dirty = true; S.sel = 'drop'; buildTrack(); draw(); updateHdr(); toast(`Deleted ${gone} warp marker${gone > 1 ? 's' : ''}`, 2500, '⌘Z undoes'); }];
}
// Andy 01:52 Dec 27 ("why when i delete all warp markers does the bar 1 marker move?", and Ooh Boy's tempo box read
// 11538462): Bar 1 alone is no warp map, so the page fell back to the tracker's beats and Bar 1 jumped. Bar 1 stays where it is
// and the song runs on a straight line at its tempo through it: a marker on the file's first and last sample (hidden by hand,
// where hand.js handFix makes the same two).
function delAllKeep(w, bpm) {  // bpm: the song's tempo before the markers went
  if (w.length >= 2 || (typeof handOn === 'function' && handOn())) return w;
  const one = w.find((m) => m[0] === 0), dur = S.full && S.full.dur; if (!one || !(dur > 0) || !(bpm > 0 && bpm < 400)) return w;
  const k = bpm / 60, r3 = (x) => Math.round(x * 1000) / 1000, out = [];
  if (one[1] > 0.05) out.push([r3(-k * one[1]), 0]);
  out.push([0, one[1]]); if (one[1] < dur - 0.05) out.push([r3(k * (dur - one[1])), +dur.toFixed(4)]);
  return out;
}
// right-click a warp marker: its label menu; anywhere else on the waveform: the type box
function onWaveMenu(e) {
  e.preventDefault(); const cv = $('#cv'), r = cv.getBoundingClientRect(), x = e.clientX - r.left;
  const k = S.warp ? S.warp.findIndex((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1;
  const items = [];
  if (k >= 0) { S.sel = 'w' + k; draw(); // Andy 2026-12-11: right-clicking a warp marker only picks its label
    const lab = markLabel(k), dot = (v) => ic(lab === v ? 'dot' : 'circle', 12) + ' ';
    const none = () => { if (lab === 'drop') return toast('Make another marker Bar 1 first.'); if (lab === 'section') { S.edit.section = null; S.dirty = true; draw(); updateHdr(); return; } if (lab) { S.edit.intro = 'none'; S.edit.intro_time = null; S.dirty = true; draw(); updateHdr(); } };
    const sw = (c) => `<span style="display:inline-block;width:9px;height:9px;margin:0 6px 0 2px;background:${c};border:1px solid #000;vertical-align:-1px"></span>`;
    items.push([dot(null) + sw('#f3b166') + 'None (regular warp marker)', none], [dot('drop') + sw(LABC.drop) + 'Bar 1', () => { set111(k); autoGrid(); }]);
    if (M().intro_time != null && Math.abs(S.warp[k][1] - +M().intro_time) < 0.005 && introOff()) items.push(['↔ Put the Intro on a 1 (⌘Z undoes)', introFix]);
    if (typeof handOn === 'function' && handOn()) items.push([`This is a 1 (the grid fixes from here at ${Math.round(handGridBpm())} BPM)`, () => handThisIsOne(k)]);  // Andy's card 05:28 Dec 21
    { const th = typeof thinWarpItem === 'function' ? thinWarpItem() : null, d = delAllWarpItem(); if (th || d) items.push(null); if (th) items.push(th); if (d) items.push(d); }  // Andy's card 01:51 Dec 26: thin Q's markers  // Andy Dec 24: right-click any warp marker > delete them all
    return showCtx(items, e);  // Andy 22:17 Dec 17: no notes on warp markers
  }
  // Andy 22:20 Dec 17: no waveform menu. A right-click is the ⌘R type box for the stem's bar under the mouse;
  // inside a selection it names that whole stretch (select + ⌘R). Keys still do the rest: ⌘I ⌘U = - 0, Delete
  { const bar = barNow(); if (!bar || !S.warp) return; const at = xToBeat(e.clientX), sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange.slice() : null;
    if (sr && at >= sr[0] && at <= sr[1]) return showCtx([...(typeof handOn === 'function' && handOn() ? [...quantMenuItems(sr), null] : []), ['Fill (F)', () => makeFill()], [bar.hear ? 'Pick the chord… (⌘R)' : 'Name it… (⌘R)', () => { barTypeBox(bar, sr[0], e, sr); draw(); updateHdr(); }], ['Split (⌘E)', () => barSplit(bar)], null, ...flagAsItems(sr)], e);  // Andy 08:03 Dec 18: highlight + right-click > Fill
    { const fi = flagUnder(e); if (fi >= 0) return showCtx([[`Remove flag “${esc(S.info.andy_flags[fi].kind)}”`, () => unflagSong(fi)]], e); }
    barTypeBox(bar, at, e);
    draw(); updateHdr(); }
}
addEventListener('pointerdown', (e) => { const m = $('#ctx'); if (m && m.style.display === 'block' && !e.target.closest('#ctx')) m.style.display = 'none'; });
addEventListener('keydown', (e) => { const m = $('#ctx'); if (e.key === 'Escape' && m && m.style.display === 'block') { m.style.display = 'none'; e.stopImmediatePropagation(); } }, true);  // Esc closes any right-click menu
addEventListener('pointerdown', (e) => { const c = $('#chglist'); if (c && c.classList.contains('open') && !e.target.closest('#chglist')) c.classList.remove('open'); });
// ---------- Flag as… (Andy 23:46 UTC Dec 23): highlight + right-click. Each flag is a lesson for the next retrain;
// "Check later" also goes on his Check later list. Flags sit in orange on the warp % line under the waveform, beside
// Scan's own notes (tempo changes, beats off the drums: Andy 23:24 Dec 23, notes there instead of Problem marks).
const FLAG_KINDS = ['Long intro', 'Tempo change', 'Fill', 'Pickup', 'Loose timing', 'Check later'];
const FLAG_LINE = 14;  // the warp % line's height along the waveform's bottom (the stretch shading above uses it too)
function flagAsItems(sr) {
  return [['Flag as…', null], ...FLAG_KINDS.map((k) => [k, () => flagSong(sr, k)])]; }
// Andy 01:42 Dec 25: a flag shows (or goes) at once, saved behind; a failed save puts it back as it was with a pop-up
async function flagChange(rel, what, change, send) { const info = S.info, before = (info.andy_flags || []).slice();
  const res = await optimistic('flags:' + rel, what, () => { info.andy_flags = change(before.slice()); if (S.song === rel) draw(); }, send, () => { info.andy_flags = before; if (S.song === rel) draw(); });
  if (res.ok && res.latest && res.r && S.song === rel) { info.andy_flags = res.r.andy_flags; draw(); } return res.ok; }
async function flagSong(sr, kind) {
  const rel = S.song, t0 = secAt(sr[0]), t1 = secAt(sr[1]); if (!rel || !S.info) return;
  const ok = flagChange(rel, 'That flag', (L) => L.concat({ t0: Math.min(t0, t1), t1: Math.max(t0, t1), kind, at: Math.round(Date.now() / 1000) }), () => api0('/api/song/flag', { rel, t0, t1, kind }));
  toast(kind === 'Check later' ? 'Flagged: on your Check later list' : `Flagged as ${kind}: kept as a lesson for the next retrain`, 2500); return ok; }
async function unflagSong(i) {
  const rel = S.song; if (!rel || !S.info) return;
  return flagChange(rel, 'Removing that flag', (L) => { L.splice(i, 1); return L; }, () => api0('/api/song/unflag', { rel, i })); }
function flagUnder(e) {  // the flag of his under the mouse on the warp % line, or -1
  const cv = $('#cv'), r = cv.getBoundingClientRect(), y = e.clientY - r.top, x = e.clientX - r.left; if (y < r.height - FLAG_LINE) return -1;
  return (S.info.andy_flags || []).findIndex((f) => { const a = beatToX(beatAt(f.t0), r.width), b = beatToX(beatAt(f.t1), r.width); return x >= Math.min(a, b) - 3 && x <= Math.max(a, b, a + 6) + 3; }); }
function drawFlagLine(g, W, H) {
  const fl = (S.info && S.info.andy_flags) || [], notes = (S.info && S.info.notes) || [], chg = typeof handChanges === 'function' ? handChanges() : []; if (!fl.length && !notes.length && !chg.length) return;
  g.save(); g.font = `10px ${FONT}`; const y = H - FLAG_LINE;
  const label = (t, x, c) => { g.fillStyle = c; g.fillText(t, x, H - 4); return g.measureText(t).width; };
  for (const n of notes) { if (n.t == null) continue; const x = Math.round(beatToX(beatAt(n.t), W)) + .5; if (x < -60 || x > W) continue;
    g.fillStyle = tok('text-quiet'); g.fillRect(x, y, 1, FLAG_LINE); label(n.what, x + 3, tok('text-quiet')); }
  // Andy Dec 24: Half-time, Double time, Speeds up... sit here with the stretch %, under the waveform, not on the ruler
  for (const o of chg) { const x = Math.round(beatToX(o.b, W)) + .5; if (x < -120 || x > W) continue;
    g.fillStyle = tok('text-quiet'); g.fillRect(x, y, 1, FLAG_LINE); label(o.t, x + 3, tok('text-quiet')); }
  const whole = notes.filter((n) => n.t == null).map((n) => n.what).join(' · ');
  if (whole) { const w = g.measureText(whole).width; g.fillStyle = tok('panel'); g.fillRect(W - w - 10, y, w + 10, FLAG_LINE); label(whole, W - w - 5, tok('text-quiet')); }
  for (const f of fl) { const a = beatToX(beatAt(f.t0), W), b = Math.max(a + 2, beatToX(beatAt(f.t1), W)); if (b < 0 || a > W) continue;
    g.fillStyle = tok('needs-line'); g.fillRect(a, y, b - a, FLAG_LINE); g.fillStyle = tok('needs'); g.fillRect(a, y, 2, FLAG_LINE);
    label(f.kind, a + 5, tok('needs-soft')); }
  g.restore(); }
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
  if (b < barLen() || Math.abs(b - b0) > 0.5) return toast('A Section goes on a 1 after Bar 1', 5000, `This marker is at ${fmtBeat(b0)}: drag it onto a 1 first.`);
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
  /* Andy 2026-12-22 04:48 "keep the parts with their audio, Bar 1 independent": every part and loop, the one on the 1 too, stays on its music */
  if ((mm.parts || []).length) S.edit.parts = mm.parts.map((q) => ({ ...q, b: r3(q.b) }));
  if ((mm.loops || []).length) S.edit.loops = mm.loops.map((q) => ({ ...q, b: r3(q.b) }));
  if (mm.section && mm.section[0] != null) S.edit.section = [r3(+mm.section[0]), mm.section[1]];
  for (const id of ['secA', 'secB']) if (Array.isArray(mm[id]) && mm[id].length === 2) S.edit[id] = [r3(mm[id][0]), r3(mm[id][1])];
  S.p0 -= d; if (S.cursor != null) S.cursor = Math.abs(S.cursor) < 0.01 ? 0 : r3(S.cursor);  /* Andy 01:49: a play-from line on the Groove moves with it */ if (S.lastPlayed != null) S.lastPlayed = r3(S.lastPlayed); if (S.selRange) S.selRange = [r3(S.selRange[0]), r3(S.selRange[1])];
}
// Live's arrow keys: a warp marker moves by the grid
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
  return false;
}
async function onWaveDbl(e) {
  if (S.warp) { const r = $('#cv').getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const k = S.warp.findIndex((m) => Math.abs(beatToX(m[0], r.width) - x) < 7 && y < WARP_LANE);
    if (k >= 0) { if (Date.now() - (S.madeAt || 0) < 600) return; return removeMarker('w' + k); } } // a double-click on the pseudo-marker keeps the marker its first click made
  if (!S.warp) { // no warp yet (the batch hasn't reached this song): build the grid the batch would, then add the marker
    const t0 = secAt(xToBeat(e.clientX)); toast('Building the grid from Bar 1…', 8000);
    S.edit.drop = dropTime(); S.edit.regrid = true; S.dirty = true; await saveSong(true, true);  // grid only: building a grid is not a Set (Dec 24)
    if (!S.warp) return toast('Couldn\'t build a grid for this song.');
    return addWarpAt(beatAt(t0));
  }
  const r = $('#cv').getBoundingClientRect();
  if (e.clientY - r.top >= WARP_LANE) return pickPartAt(xToBeat(e.clientX));  // Andy 05:36 Dec 15: double-click inside a part picks it
  if (S.ghost) return addWarpAt(beatAt(S.ghost.t));
  if (Date.now() - (S.madeAt || 0) < 600) return;  // the first click already made a marker on the hit under the mouse: don't add a second on the grid
  if (e.clientY - r.top >= WARP_LANE) return; // Live 12: markers are added in the marker lane only; the waveform body selects
  addWarpAt(xToBeat(e.clientX));  // Andy 17:17 Dec 18: anywhere on the strip, exactly where he double-clicked (a hit within a few px is the ghost above); it used to snap to the grid
}
// Insert Warp Marker (Cmd+I, as Live): at the playhead while playing, else at the play point; snaps to the nearest detected hit unless Alt
function warpAtPlayhead(raw) {
  const b0 = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (b0 == null) return toast('Set the play line first', 3000, 'Click the waveform.');
  let b = b0; if (!raw) { const t0 = secAt(b0); let best = 0.08, bt = null; for (const t of hitList()) { const d = Math.abs(t - t0); if (d < best) { best = d; bt = t; } } if (bt != null) b = beatAt(bt); }
  addWarpAt(b);
}
// (Automatic drift markers on open were removed Dec 21, Andy's card 02:31: songs open unwarped; Q warps on demand.)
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
// Andy 13:10 Dec 19: the ruler in minutes and seconds (time in the song file; Bar 1's box stays as its handle). Right-click the ruler or click its corner name to switch.
const rulerTime = () => !!S.plain || localStorage.getItem('rulerTime') === '1';  // plain playback (Downloads): always minutes:seconds
function setRulerTime(on) { localStorage.setItem('rulerTime', on ? '1' : '0'); const c = document.querySelector('#stemhd [data-b="ruler"]'); if (c) c.textContent = on ? 'Time' : 'Bars'; draw(); }
function fmtTime(t, st) { const neg = t < 0; t = Math.abs(t); const d = st < 0.5 ? 2 : st < 1 ? 1 : 0, m = Math.floor(t / 60 + 1e-9), s = t - m * 60;
  const ss = d ? s.toFixed(d).padStart(3 + d, '0') : String(Math.round(s)).padStart(2, '0'); return (neg ? '-' : '') + m + ':' + ss; }
function timeRulerHtml(W) {
  const t0 = secAt(S.p0), t1 = secAt(S.p0 + S.span); if (!(t1 > t0)) return '';
  const pps = W / (t1 - t0); let st = 600; for (const c of [0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300]) if (c * pps >= 56) { st = c; break; }
  const b1x = S.warp ? beatToX(0, W) : null; let html = '';
  for (let n = Math.ceil(Math.max(0, t0) / st); n * st < t1; n++) { const t = n * st, x = beatToX(beatAt(t), W); if (x > W - 40) continue;
    if (b1x != null && x > b1x - 34 && x < b1x + 18) continue;  // leave room for Bar 1's box
    html += `<span style="position:absolute;top:1px;left:${x}px;padding-left:3px;font-size:11px;line-height:13px;color:#fff;white-space:nowrap"><i style="position:absolute;left:0;top:1px;bottom:-3px;border-left:1px solid #d6d6d6"></i>${fmtTime(t, st)}</span>`; }
  return html; }
function barsBeats(n) { // Andy: bars.beats, e.g. 10 beats = "2.2 bars", 64 beats = "16 bars"
  const b = Math.max(0, Math.round(n)), br = Math.floor(b / barLen()), bt = b % barLen();
  return `${br}${bt ? '.' + bt : ''} bars`;
}
// Andy's card 14:51 Dec 24: the header names the song like a Library row, "Title · Artist" (title white, artist grey);
// the file name's [Key BPM] tag never shows (key and tempo sit in the middle of the bar)
function sbNameHtml(i) { const d = typeof libItem === 'function' ? libItem(i.rel) : null, n = songTitle(i.name || ''), cut = n.indexOf(' - ');
  const a = (d && d.artist) || (cut > 0 ? n.slice(0, cut) : ''), t = (d && d.title) || (cut > 0 ? n.slice(cut + 3) : n);
  return `<b>${esc(songTitle(t))}</b>${a ? `<span class="sart"> · ${esc(a)}</span>` : ''}`; }
function songTitle(n) {
  return n.replace(/\.(flac|wav)$/i, '').replace(/ \(ful\)$/, '').replace(/ \[[A-G][#b]?m? \d{2,3}\]$/, '').replace(/ - [A-G][#b]?m?$/, '').replace(/^[A-G][#b]?m? - (\d+(\.\d+)? - )?/, '').replace(/^\d+(\.\d+)?_[A-G][#b]?m? /, '');
}
// Andy 01:49: a picked part, loop or fill lights up its stretch of the waveform and shows its length in the header
function pickedSpan() {
  if (S.sel === 'sb') return typeof sbSpan === 'function' ? sbSpan() : null;  // a picked drum / chord / vocal block (stembar.js)
  if (S.sel === 'part' && S.selPart != null) { const ps = partsNow(), p = ps[S.selPart]; if (!p) return null; const sb = soundBeats(), z = ps[S.selPart + 1] ? ps[S.selPart + 1].b : sb ? sb[3] : S.full ? beatAt(S.full.dur) : p.b; return { a: p.b, z, lab: partLabels(ps)[S.selPart] || 'Blank space' }; }
  if (S.sel === 'rg' && S.selRegion) { const g = regions().find((x) => x.id === S.selRegion); if (g) return { a: g.b0, z: g.b1, lab: g.label || '' }; }
  return null; }
function updateHdr() {
  const sb = $('#seltxt'); if (!sb) return;
  const sel = S.sel.startsWith('w') && S.warp[+S.sel.slice(1)] ? (S.drag111 || S.warp[+S.sel.slice(1)][0] === 0 ? 'Bar 1' : 'Warp marker ' + fmtBeat(S.warp[+S.sel.slice(1)][0])) + (typeof handSegTxt === 'function' ? handSegTxt(+S.sel.slice(1)) : '') : '';  // a selected marker is already labelled on the waveform
  const has = S.selRange && S.sel === 'cursor';
  sb.textContent = has ? '' : sel;
  $('#tempotxt').textContent = wpBpmTxt(tempoNow()) + ' BPM' + (S.edit.half ? ' → ½ on save' : S.edit.half === false ? ' → ×1 on save' : '');
  { const t = $('#tfbtn'), o = tfCur(), b0 = tfBase();  // Andy's grill Dec 23: one box, tempo + time signature
    { const hon = typeof handOn === 'function' && handOn(); let h = $('#handhint');   // by hand: his markers' own tempo, a grey hint by the tempo box (Andy's Q2 22:32 Dec 20)
      if (!h && t && hon) { h = document.createElement('span'); h.id = 'handhint'; t.closest('.seg').after(h); }
      if (h) { h.textContent = hon ? handHint() : ''; h.title = hon ? `The tempo your warp markers add up to, Bar 1 to the last one. The grid stays at ${S.hand.bpm || '–'}.` : ''; } }
    if (t) { t.textContent = (typeof handOn === 'function' && handOn() && !S.hand.bpm ? '–' : wpBpmTxt(tfBpm(o))) + ' · ' + (o.time || '4/4'); t.classList.toggle('on', !!S.tf && !tfSame(o, b0));
      if (!t.dataset.tip) t.dataset.tip = t.title || t.dataset.ttl || '';  // Andy 05:56 Dec 18: a song that changes tempo lists its tempos on hover
      const p = mapPts(), main = p.length > 2 ? wpMainTempo(p) : null;
      t.title = main ? `This song changes tempo. It plays at ${Math.round(main)}, the tempo most of it is played at:\n`
        + wpSections(p).filter((x) => x.beats >= 16).map((x) => `Bars ${barNo(x.b0)} to ${barNo(x.b1 - 1e-6)}: ${x.bpm.toFixed(1)}`).join('\n') + '\n\n' + t.dataset.tip : t.dataset.tip; }
  }
  // one readout (Andy 2026-12-11): the selection's length in beats when there is one, else how much is in view
  const st = $('#spantxt');
  if (has) {
    const n = Math.round((S.selRange[1] - S.selRange[0]) * 100) / 100;
    st.textContent = barsBeats(n); st.style.color = '#9fd0e6';
    st.title = `${fmtBeat(S.selRange[0])} to ${fmtBeat(S.selRange[1])}, ${(secAt(S.selRange[1]) - secAt(S.selRange[0])).toFixed(3)} s · = zooms to it`;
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
// History moved into the one Undo list in the footer (Andy's card 17:22 Dec 20); right-click on the name no longer opens it
// Andy 22:33-22:43 Dec 16 (grill "Unify the bar and beat counters"): ONE counter, toolbar only (no tag on the line, no mouse tip).
// Highlight = its length (light blue) · picked part = its length (part colour) · playing = how far since the line, from 0 ·
// playing a highlight/picked part = "1.2 of 4 bars" (a highlight restarts each loop; past a part's end = plain count) · else nothing.
function bbText(n, floor) { const bl = barLen(), b = Math.max(0, floor ? Math.floor(n + 1e-6) : Math.round(n)), br = Math.floor(b / bl), bt = b % bl;
  return bt ? `${br}.${bt}` : String(br); }
function barCounter() { let el = $('#barctr'); const mid = $('#sbmid'); if (!mid || !S.info) return; if (!el) { el = document.createElement('span'); el.id = 'barctr'; const tr = $('#trslot'); tr ? tr.after(el) : mid.append(el); }
  const BLUE = '#9fd0e6', bl = barLen(), unit = (s) => s + (s === '1' ? ' bar' : ' bars');  // Andy's card Dec 26 (audit item 10): "4 bars" (was just the numbers, Dec 17)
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
  const tq = ['tempo', 'meter', 'count'].includes(q) || (typeof handOn === 'function' && handOn() && !S.hand.bpm), kq = q === 'key';  // by hand: the empty tempo box asks
  ['#tfbtn'].forEach((q) => { const tf = $(q); if (!tf) return; tf.classList.toggle('ask', tq); if (tq) tf.title = 'The app is asking\n' + ((S.q && S.q.q) || 'Which tempo and time? Tap it (T)') + '\nClick: see the choices'; });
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
  if (x.k === 'parts') { if (!S.edit.parts) { S.edit.parts = ((S.info.mark && S.info.mark.parts) || []).map((p) => Object.assign({}, p)); } S.edit.parts[x.i].b = b; }
  else if (x.k === 'loops') { if (!S.edit.loops) S.edit.loops = ((S.info.mark && S.info.mark.loops) || []).map((l) => Object.assign({}, l)); S.edit.loops[x.i].b = b; }
  else if (x.k === 'secA' || x.k === 'secB') { if (!S.edit[x.k]) { if (!Array.isArray(M()[x.k])) return false; S.edit[x.k] = M()[x.k].slice(); } S.edit[x.k][x.i] = b; }
  else if (x.k === 'gparts') S.tg.marks.parts[x.i].b = b;
  else { const k = x.k.slice(1); if (!S.pred || !Array.isArray(S.pred[k])) return false; S.pred[k] = S.pred[k].slice(); S.pred[k][x.i] = b; }  // a new song's guesses may lack it
  x.b = b; return true; }
// A Set song's parts follow too, but only his own grid change (a marker, a tempo by hand, Bar 1): opening it moves nothing.
// They used to stay behind on screen, and a part edited in the same go saved every part at its old count (Dec 29).
function warpFollow() {
  if (!S.info || !S.warp || S.version) { S.wf = null; return; }
  const sig = JSON.stringify(S.warp), f = S.wf;
  if (f && f.song === S.song && f.edit === S.edit && f.pred === S.pred && f.info === S.info && f.sig !== sig && !S.wfSkip && (!isSet() || S.edit.markers || S.edit.drop !== undefined)) {  // a song switch (new guesses) never moves the old song's items
    S.wfMoved = S.wfMoved || new Set();
    for (const x of f.items) { const nb = beatAt(x.t); if (wfSet(x, nb)) S.wfMoved.add(x.k + ':' + x.i); }
    if (S.edit.parts) S.edit.parts.sort((a, c) => a.b - c.b);
    if (typeof rlPartsFollowed === 'function') rlPartsFollowed();
  }
  S.wfSkip = false; S.wf = { song: S.song, edit: S.edit, pred: S.pred, info: S.info, sig, tf: !!S.tfOrig, items: wfItems() };
}
function warpSnap() { const mv = S.wfMoved; S.wfMoved = null; if (!mv || !mv.size || !S.info || !S.warp) return false; let n = 0; const b0 = beatAt(0) - 1e-3, up = (b, g) => (b < b0 ? Math.ceil(b0 / g) * g : b);  // no part starts before the file does
  for (const x of wfItems()) if (mv.has(x.k + ':' + x.i) && wfSet(x, x.k !== 'parts' ? Math.round(x.b) : (partsNow()[x.i] || {}).name === 'Intro' ? up(Math.round(x.b * 2) / 2, 0.5) : up(Math.round(x.b), 1))) n++;  // the Intro may sit on an &
  if (S.edit.parts) S.edit.parts.sort((a, c) => a.b - c.b); S.wf = null; if (n && typeof rlPartsFollowed === 'function') rlPartsFollowed(); return n > 0; }
addEventListener('keyup', () => { if (S.wfMoved && warpSnap()) draw(); });
// Andy 02:32-02:43 Dec 15: Intros can start on an "and" or be free, so there is no warning mark. Right-click the Intro marker
// > "Put the Intro on a 1" = one-click fix (the smallest tempo change that puts both the Intro and The One on a 1). Nothing
// bends the grid by itself; the Intro never moves.
function introOff() { return false;  // Andy 07:36 Dec 16: the Intro no longer pins the grid
  if (!S.info || !S.warp || S.version) return false; const b = introBeat(); if (b == null) return false;
  const p = bpos(b); return Math.min(p, barLen() - p) > 0.25; }
async function introFix() { if (!introOff()) return; if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  undoBegin(); S.edit.fit_intro = true; const ok = await saveSong(false, true); delete S.edit.fit_intro; undoEnd(); if (!ok) toast('The grid could not be fitted to your Intro.', 4000); }
// the lowest and highest sample of audio a in samples [u, v), into WPK: whole 32-sample summaries inside, real samples at the
// two ragged ends (the same answer as reading every sample, a fraction of the work)
const WPK = new Float32Array(2);
function wavePeak(a, u, v) {
  let lo = 1, hi = -1; const F = a.F, f0 = F ? Math.ceil(u / F) : 0, f1 = F ? Math.floor(v / F) : 0;
  const raw = (x, y) => { for (const d of a.data) for (let i = x; i < y; i++) { const s = d[i]; if (s < lo) lo = s; if (s > hi) hi = s; } };
  if (!a.fmn || f1 <= f0) raw(u, v); else { raw(u, f0 * F); raw(f1 * F, v); for (let i = f0; i < f1; i++) { if (a.fmn[i] < lo) lo = a.fmn[i]; if (a.fmx[i] > hi) hi = a.fmx[i]; } }
  WPK[0] = lo; WPK[1] = hi;
}
function draw() {
  const cv = $('#cv'); if (!cv || !S.full) return; if (typeof handFix === 'function') { if (S.edit && (S.edit.markers || S.edit.drop !== undefined)) handWake(); handFix(); } warpFollow(); if (typeof wpPrewarm === 'function' && !S.playing) wpPrewarm(); clampView(); renderPads(); renderBands(cv.clientWidth);  // first: a band that grows changes the canvas height
  barCounter();
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (cv.width !== W * dpr || cv.height !== H * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  g.fillStyle = LANE_B; g.fillRect(0, 0, W, H);
  const shBeat = rulerStep(W) < barLen();  // Live: shading swaps per beat once beats are numbered
  if (S.info && !S.plain) { // alternating bar shades across the whole view; Start..End doesn't change the background (only a loop darkens outside it)
    for (let b = Math.floor(S.p0); b < S.p0 + S.span; b++) { const a = beatToX(b, W), z = beatToX(b + 1, W); g.fillStyle = ((((shBeat ? Math.floor(b) : barIdx(b)) % 2) + 2) % 2 === 0) ? LANE_A : LANE_B; g.fillRect(a, 0, z - a + .5, H); }  /* per beat, so bars stay right after a Restart */ } // dark bars like Live's clip view (Andy 2026-12-17, replaces his Dec 12 lighter bars)
  partTints(g, W, H);  // Andy 05:33 Dec 15: the waveform takes each part's colour (the parts band went)
  const pts = mapPts();
  // grid
  const bpp = S.span / W, step = Math.max(gridNow(), bpp * 3); // the lines drawn are the grid that snaps (Live)
  for (const b of S.plain ? [] : gridSteps(S.p0, S.p0 + S.span, step)) {  // plain playback: no grid
    const x = Math.round(beatToX(b, W)) + .5, bar = onOne(b); g.strokeStyle = bar ? 'rgba(0,0,0,.4)' : 'rgba(0,0,0,.2)'; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke();
  }
  // Andy's grill Dec 23: a waltz keeps Live's 4/4 grid; a faint light line marks each waltz 1 (every 3 beats from Bar 1),
  // brighter where the 12-beat loop starts over (4 waltz bars = 3 Live bars)
  if (typeof waltzOn === 'function' && waltzOn() && 3 / bpp >= 6) { for (let b = Math.ceil(S.p0 / 3) * 3; b <= S.p0 + S.span; b += 3) {
    const x = Math.round(beatToX(b, W)) + .5; g.strokeStyle = ((b % WALTZ_LOOP) + WALTZ_LOOP) % WALTZ_LOOP === 0 ? 'rgba(255,255,255,.55)' : 'rgba(255,255,255,.3)'; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); } }
  // waves
  const lanes = S.view === 'Lanes' ? [['ful', S.full]].concat(S.info.stems.filter((s) => S.stemAudio[s.tag]).map((s) => [s.tag, S.stemAudio[s.tag]])) : null;
  const drawWave = (a, color, y0, h, alpha, half) => {
    g.globalAlpha = alpha; g.fillStyle = color; g.strokeStyle = color;
    const spp = (secAt(S.p0 + S.span) - secAt(S.p0)) * a.sr / W;  // samples per pixel
    if (spp < 3 && hasSamples(a)) { g.beginPath(); for (let x = 0; x < W; x++) { const t = secAt(S.p0 + x * bpp), i = Math.floor(t * a.sr); let v = 0; if (i >= 0 && i < a.n) for (const d of a.data) if (Math.abs(d[i]) > Math.abs(v)) v = d[i]; const yy = y0 + h / 2 - v * h / 2; x ? g.lineTo(x, yy) : g.moveTo(x, yy); } g.stroke(); }
    else for (let x = 0; x < W; x++) {  // every column = the file's real lowest and highest sample in its time span: whole summary steps inside, real samples at the two ragged edges (no overreach)
      const t0 = secAt(S.p0 + x * bpp), t1 = secAt(S.p0 + (x + 1) * bpp); if (t1 <= 0 || t0 * a.sr >= a.n) continue;  /* Andy 06:47: nothing before the file's start or after its end (was a solid block) */
      const s0 = Math.max(0, Math.floor(t0 * a.sr)), s1 = Math.min(a.n, Math.max(s0 + 1, Math.ceil(t1 * a.sr))), b0 = Math.ceil(s0 / a.B), b1 = Math.floor(s1 / a.B);
      let lo = 1, hi = -1;
      if (a.fake && b1 <= b0) { if (s0 < a.n) { lo = a.mn[s0]; hi = a.mx[s0]; } } else if (b1 <= b0) { wavePeak(a, s0, s1); lo = WPK[0]; hi = WPK[1]; } else { wavePeak(a, s0, b0 * a.B); lo = WPK[0]; hi = WPK[1]; wavePeak(a, b1 * a.B, s1); if (WPK[0] < lo) lo = WPK[0]; if (WPK[1] > hi) hi = WPK[1];
        for (let i = b0; i < b1; i++) { if (a.mn[i] < lo) lo = a.mn[i]; if (a.mx[i] > hi) hi = a.mx[i]; } }
      if (hi < lo) continue;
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
    const one = (ch) => Object.assign({}, a, { data: [a.data[ch]], mn: a.mnc ? a.mnc[ch] : a.mn, mx: a.mxc ? a.mxc[ch] : a.mx, fmn: a.per ? a.per[ch].fmn : a.fmn, fmx: a.per ? a.per[ch].fmx : a.fmx });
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
  // fill box
  const m = Object.assign({}, S.info.mark || {}, S.edit);
  /* Andy 20:54: loops and fills are a BAR along the bottom (like Live's loop brace), start to end with the name inside;
     the full-height edge lines show only while picked or hovered. Overlapping ones stack upward. App guesses = outlined, yours = filled. */
  /* Andy 21:06: loops/fills look like the parts band (solid colour block, black 2 px edges, small bold black name), just at the bottom; app guesses dimmer + "?" */
  { const fx = S.fixMap && S.fixMap[S.song]; if (fx && typeof fx.new === 'number' && fx.unit !== 'BPM') { const x = Math.round(beatToX(beatAt(fx.new), W)) + .5; // Andy 02:03: where Fix them would put it
    if (x > -10 && x < W + 10) { g.strokeStyle = '#e0e0e0'; g.setLineDash([3, 3]); g.lineWidth = 2; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); g.setLineDash([]); g.lineWidth = 1;
      g.font = `400 12px ${FONT}`; const tw = g.measureText('Fixed').width + 10; g.fillStyle = '#e0e0e0'; g.beginPath(); g.moveTo(x, 26); g.lineTo(x + tw, 26); g.lineTo(x + tw, 40); g.lineTo(x, 44); g.closePath(); g.fill(); g.fillStyle = '#111'; g.fillText('Fixed', x + 5, 38); } } }
  // the open question's guesses as lettered flags on the wave (Andy 22:43): A, B (and C after Neither)
  // (Andy 2026-12-17: the same guess look as every Scan guess, named, no yellow; click hears it, drag the marker there to take it)
  { const nm = S.q && S.q.topic === 'section' ? 'Next part' : 'Bar 1'; for (const [, t] of qFlags()) { const x = Math.round(beatToX(beatAt(t), W)) + .5; if (x < -10 || x > W + 10) continue; guessLine(g, x, H, nm === 'Bar 1' ? '' : nm); } }
    partLens(g, W, H);
  // warp markers (yellow dots on the centre line) + stretch shading
  if (S.warp) {
    const w = S.warp, avg = (w[w.length - 1][1] - w[0][1]) / ((w[w.length - 1][0] - w[0][0]) || 1);
    // Andy 18:52 Dec 21: along the bottom of the waveform, how much each stretch between two warp markers is sped up (+)
    // or slowed down (-) to sit on the grid (his set tempo when checking by hand, else the song's average)
    const tgt = (typeof handOn === 'function' && handOn() && S.hand.bpm) ? 60 / handGridBpm() : avg; g.font = `10px ${FONT}`;
    for (let k = 0; k < w.length - 1; k++) { const a = beatToX(w[k][0], W), b = beatToX(w[k + 1][0], W); if (b < 0 || a > W) continue;
      const pct = (((w[k + 1][1] - w[k][1]) / ((w[k + 1][0] - w[k][0]) || 1)) / tgt - 1) * 100; if (Math.abs(pct) < 0.5) continue;
      g.fillStyle = pct < 0 ? 'rgba(80,140,255,.12)' : 'rgba(255,150,60,.12)'; g.fillRect(a, H - FLAG_LINE, b - a, FLAG_LINE);
      if (b - a > 34) { const t = (pct > 0 ? '+' : '') + pct.toFixed(Math.abs(pct) < 10 ? 1 : 0) + '%'; g.fillStyle = pct < 0 ? '#6fa8ff' : '#ffb27a'; g.fillText(t, (a + b) / 2 - g.measureText(t).width / 2, H - 4); } }
    // Live's look: orange tabs on their own strip, a line down through the wave when selected
    const wsl = wSelSet(); w.forEach((mk, k) => { const x = beatToX(mk[0], W); if (x < -8 || x > W + 8) return; const on = wsl.has(k), dr = S.dragWarpK === k;
      if (!on && !dr) return;  // Andy 06:45 Dec 15: a marker's line shows only while it's picked or being set
      g.fillStyle = 'rgba(255,255,255,.85)'; g.fillRect(Math.round(x), WARP_LANE, 1, H - WARP_LANE); });
  }
  drawFlagLine(g, W, H);
  { // warp strip + transient ticks (drawn over the top of the waves)
    g.fillStyle = 'rgba(60,60,60,.2)'; g.fillRect(0, 0, W, WARP_LANE);  /* Andy 06:14: see-through so the grid lines show */ g.fillStyle = '#2a2a2a'; g.fillRect(0, WARP_LANE, W, 1);  // Andy 06:12 Dec 15: like Live's warp strip (bar lines run through it, light hit ticks)
    { const bs = Math.max(gridNow(), S.span / W * 3); for (const b of S.plain ? [] : gridSteps(S.p0, S.p0 + S.span, bs)) { const x = Math.round(beatToX(b, W)) + .5; g.strokeStyle = onOne(b) ? 'rgba(0,0,0,.35)' : 'rgba(0,0,0,.15)'; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, WARP_LANE); g.stroke(); } }
    if (typeof handStretches === 'function') for (const st of handStretches()) { const x0 = beatToX(st.b0, W), x1 = beatToX(st.b1, W); if (x1 < 0 || x0 > W) continue;  // Andy 07:43 Dec 21: a short/long bar's stretched last beat
      g.fillStyle = 'rgba(243,177,102,.45)'; g.fillRect(x0, 0, x1 - x0, WARP_LANE); if (x1 - x0 > 46) { g.fillStyle = '#1b1b1b'; g.font = '10px ' + (getComputedStyle(document.body).fontFamily || 'sans-serif'); g.fillText(st.kind, x0 + 4, 11); } }
    g.fillStyle = '#7a7a7a'; { const tri = hitsFar(W);  /* Live: small down-triangles once zoomed in to beats, tiny ticks further out */ const flagX = (S.warp || []).filter((m, k) => markLabel(k)).map((m) => beatToX(m[0], W)); if (tri) for (const t of hitShown()) { const x = beatToX(beatAt(t), W);  /* Andy 03:42 Dec 17: hit marks only when zoomed in to beats */ if (x < 0 || x > W || flagX.some((f) => Math.abs(f - x) < 4)) continue;  /* no hit tick under a flag (Andy 07:26 Dec 16) */ if (tri) { g.beginPath(); g.moveTo(x - 3, 13); g.lineTo(x + 3, 13); g.lineTo(x, 16.5); g.closePath(); g.fill(); }  /* Live 13: small grey down-triangle at the foot of the strip */ else g.fillRect(Math.round(x), 14, 2, 3); } }
    /* Andy 08:06 Dec 16: parts have NO lines in the waveform (or warp strip / bar numbers), just their colour wash */
    // play point and playhead go under the tabs and never above a tab's top edge (Andy 2026-12-11)
    // Andy 2026-12-16 06:53 (Live's look): the play-from line is a thin solid white line through the waves only (not the warp strip);
    // the real-time playhead is drawn last, full height, in front of everything (below)
    if (S.cursor != null) { const x = Math.round(beatToX(S.cursor, W)); g.fillStyle = '#ffffff'; g.fillRect(x, WARP_LANE, 1, H - WARP_LANE);
      if (!(S.warp || []).some((m, k) => markLabel(k) && Math.abs(beatToX(m[0], W) - x) < 8)) { g.beginPath(); g.moveTo(x - 5, 0); g.lineTo(x + 6, 0); g.lineTo(x + .5, 7); g.closePath(); g.fill(); } }  // no point under a flag (Andy 07:26 Dec 16)  // a point at the top, like Live's play-from marker (Andy 06:54)
    // the bar.beat tag on the line is gone: one counter, in the toolbar (Andy 22:36 Dec 16)
    const farOut = viewFar(W);  // Andy 07:02: zoomed out that far, plain warp tabs hide (Groove / Intro flags stay)
    const wsl2 = wSelSet(), hOn = typeof handOn === 'function' && handOn(); (S.warp || []).forEach((mk, k) => { if (hOn && handEdge(mk)) return; const dr = S.drag111 && S.sel === 'w' + k; if (farOut && !markLabel(k) && !wsl2.has(k)) return; const x = dr ? beatToX(beatAt(S.drag111.t), W) : beatToX(mk[0], W); if (x < -8 || x > W + 8) return; const on = wsl2.has(k);
      if (dr) { g.fillStyle = '#111'; g.fillRect(Math.round(x), WARP_LANE, 1, H - WARP_LANE); } // ADR 0082 item 2: the held Bar 1 shows as a line while dragged
      if (dr || mk[0] === 0) return;
      if (hOn && !on && S.hoverWarp !== k && S.dragWarpK !== k && handThin(mk)) { g.fillStyle = tok('mark-warp'); g.fillRect(Math.round(x), WARP_LANE - 9, 1, 9); return; }  // by hand: Quantize's markers are thin ticks (Andy's card 23:07 Dec 20); a tab on hover  // Andy 03:22 Dec 17: no tab or flag on Bar 1; its handle is the outlined 1 on the bar numbers
      const hv = S.hoverWarp === k || S.dragWarpK === k, lab = markLabel(k) === 'section' ? null : markLabel(k);  /* Andy 06:41: the Next part flag is hidden (a plain warp tab; the grid still pins to that part) */ g.fillStyle = LABC[lab] || (hv ? '#ffcf94' : '#f3b166'); g.strokeStyle = on || hv ? (markLabel(k) === 'drop' && !hv ? '#ffffff' : '#fff') : '#1a1a1a'; g.lineWidth = on || hv ? 1.5 : 1;
      g.beginPath();
      if (lab) { const X = Math.round(x); g.fillStyle = on || hv ? '#ffffff' : (LABC[lab] || '#111'); g.fillRect(X, 0, 1, WARP_LANE); g.moveTo(X + 1, 1); g.lineTo(X + 12, 5.5); g.lineTo(X + 1, 10); g.closePath(); }  // Andy 07:26 Dec 16: crisp 1 px pole (no outline), pennant only gets the edge // Andy 22:11: Groove / Intro / Pickup = a pennant on a pole, colour only (black, white, grey); name on hover
      else { const X = Math.round(x) + .5; g.moveTo(X - 5, 1.5); g.lineTo(X + 5, 1.5); g.lineTo(X + 5, 12); g.lineTo(X, 17); g.lineTo(X - 5, 12); g.closePath(); }  // Andy 04:26 Dec 17 (Live 13 close-up): warp marker = orange tab with a pointed bottom on its beat, dark edge
      if (lab === 'drop' && !(on || hv)) g.strokeStyle = '#c8c8c8';  // a light edge so the black pennant reads on the dark strip
      if (lab) { g.fillStyle = LABC[lab] || '#111'; g.lineWidth = 1; g.fill(); g.stroke(); }  /* picked keeps its own colour (Groove stays black, unlike the white Intro); white edge + pole show it's picked */ else { g.fill(); g.stroke(); } g.lineWidth = 1;  // Dec 17: the else had slipped into the comment, so plain orange warp tabs weren't drawn

    });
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
  if (rulerTime()) html = timeRulerHtml(W);  // Andy 13:10 Dec 19: the ruler can show minutes:seconds instead of bars
  for (const b of rulerTime() ? (S.warp ? [0] : []) : gridSteps(S.p0, S.p0 + S.span, lstep)) {  // like Live: every number has a line from its top to the ruler's foot (Andy 06:54 Dec 16)
    if (beatToX(b, W) > W - 30) continue;  // no number cut off at the right edge
    if (Math.abs(b) < 1e-6 && S.warp && S.drag111) continue;  // held: the 1 is drawn at the held spot below
    if (Math.abs(b) < 1e-6 && S.warp) { const fl = S.flash1 && S.flash1.rel === S.song && Date.now() < S.flash1.until;  // Andy Dec 18: after dropping the 1, flash it and leave a dashed "1 was here" at the old spot
      if (fl && S.flash1.oldT != null) { const gx = beatToX(beatAt(S.flash1.oldT), W); if (gx > -10 && gx < W - 60) html += `<span class="bar1 ghost" style="left:${gx}px" title="Bar 1 was here"><b>1</b></span>`; }
      html += `<span class="bar1${fl ? ' flash' : ''}" data-b1="1" style="left:${beatToX(b, W)}px" title="Bar 1\nClick: play from here\nDrag: move it to the song's 1, the grid is redrawn (snaps to a hit)\n⌥-drag: free, moves only the 1\nShift-drag: slide the audio"><i></i><b>${rulerLabel(b, lstep)}</b></span>`; continue; }  // Andy 03:16-03:22 Dec 17: the outlined 1 is Bar 1's handle
    html += `<span style="position:absolute;top:1px;left:${beatToX(b, W)}px;padding-left:3px;font-size:11px;line-height:13px;color:#fff;white-space:nowrap"><i style="position:absolute;left:0;top:1px;bottom:-3px;border-left:1px solid #d6d6d6"></i>${rulerLabel(b, lstep)}</span>`; }
  if (S.drag111 && S.warp) html += `<span class="bar1" data-b1="1" style="left:${beatToX(beatAt(S.drag111.t), W)}px"><i></i><b>1</b></span>`;  // Andy 17:06 Dec 18: the held 1
  if (S.q && S.q.topic === 'drop') for (const [, t] of qFlags()) { const bx = beatToX(beatAt(t), W); if (bx < -10 || bx > W - 30) continue; html += `<span class="bar1 guess" style="left:${Math.round(bx)}px" title="Scan's Bar 1 guess"><b>1</b></span>`; }  // Andy 16:52 Dec 18: the guess looks like Bar 1, outline only
  { const pb = $('#partsband'), cvh = $('#cv'); if (pb && cvh) { const sr = $('#secrow'), t0 = sr ? sr.offsetTop : cvh.offsetTop + WARP_LANE, lift = cvh.offsetTop + WARP_LANE - t0;  /* Andy 16:39 Dec 15: part names = a full-width bar above the bar numbers; the part spans reach down over the waveform */
    pb.style.top = t0 + 'px'; pb.style.height = Math.max(0, cvh.offsetHeight - WARP_LANE + lift) + 'px'; pb.style.setProperty('--lift', lift + 'px'); } }
  // the real-time playhead (full height, in front, Andy 06:53 Dec 16) is drawn after everything else: playback.js playLine
  { const pb = $('#partsband'); if (pb) { const ps = S.warp ? partsNow() : [], labs = partLabels(ps);  // UI audit item 3: parts under the bar numbers, like Live's locators
    pb.innerHTML = ps.map((p, i) => { const a = beatToX(p.b, W), z = i + 1 < ps.length ? beatToX(ps[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return '';
      const gs = partGuess(p), lab = labs[i];  /* no "?": the thin edges say it's Scan's guess (Andy 2026-12-17) */
      if (gs && S.tguessHide) return '';
      return `<span class="pt${S.sel === 'part' && S.selPart === i ? ' picked' : ''}${p.name ? '' : ' blank'}${gs ? ' guess' : ''}${p.unsure && p.by !== 'andy' ? ' unsure' : ''}${Math.abs(p.b) < 0.01 ? ' at1' : ''}" data-pi="${i}"${gs ? ` data-gtip="${esc(guessTip(lab, partSrcKind(p.b), p, chordTitle(p, lab)))}"` : ''} style="left:${Math.round(a)}px;width:${Math.max(2, Math.round(z) - Math.round(a))}px"><b${!gs && chordTitle(p, lab) ? ` title="${esc(chordTitle(p, lab))}"` : ''} style="${a < 0 ? `padding-left:${Math.round(6 - a)}px;` : ''}color:#111;background:${p.name ? PARTC[p.name] || '#ccc' : '#bbb'};--pc:${p.name ? PARTC[p.name] || '#ccc' : '#bbb'}">${esc(lab)}</b></span>${Math.abs(p.b) > 0.01 ? `<i class="pedge" data-pi="${i}" style="left:${Math.round(a) - 5}px" title="Start of ${esc(labs[i])}\nDrag: move it"></i>` : ''}`; }).join('') + (() => { if (!ps.length || !ps[ps.length - 1].name) return ''; const x = partEndX(W); return x > 0 && x < W + 5 ? `<i class="pedge" data-pi="${ps.length}" style="left:${Math.round(x) - 5}px" title="End of the last part\nDrag: end it earlier (what's after it doesn't count)"></i>` : ''; })(); pb.insertAdjacentHTML('beforeend', partRulerEdges(W).replace(/<i style="/g, '<i class="pjoin" style="'));
    /* Andy 2026-12-17: while he taps the parts in Check, Scan's own parts stay on the section bar in the guess look
       (name between thin edges), so he sees what Scan heard; only his taps count. */
    if (typeof RL !== 'undefined' && RL.play && RL.cleared === S.song) { const ap = ((S.info.mark || {}).parts || []).filter((x) => x.name && x.by !== 'andy').sort((x, y) => x.b - y.b), apl = partLabels(ap), mineAt = (b) => ps.some((q) => q.by === 'andy' && Math.abs(q.b - b) < 0.3);
      pb.insertAdjacentHTML('beforeend', ap.map((x, i) => { if (mineAt(x.b)) return ''; const a = beatToX(x.b, W), z = i + 1 < ap.length ? beatToX(ap[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return '';
        return `<span class="pt guess scanpart${Math.abs(x.b) < 0.01 ? ' at1' : ''}" data-gtip="${esc(guessTip(apl[i], partSrcKind(x.b), x))}" style="left:${Math.round(a)}px;width:${Math.max(2, Math.round(z) - Math.round(a))}px"><b>${esc(apl[i])}</b></span>`; }).join('')); }  /* the same shared part lines on the name strip (Andy 07:51 Dec 16) */ } }  /* Andy 08:53 Dec 15: the last part's right edge drags too */
  renderBands(W);  // again: Follow may have scrolled during this draw
  stemBarDraw(W);  // Andy 21:04 Dec 16: the parts bar shows chords / drums / vocals for the picked stem
  { const fb = $('#fillband'), cvh = $('#cv'), sr = $('#secrow'); if (fb && cvh) { const onBar = stemBarKind() === 'drm' && !!sr, t0 = onBar ? sr.offsetTop : cvh.offsetTop + WARP_LANE;  /* Andy 04:20 Dec 17: Scan's fill guesses sit on the parts bar, only while the drum stem is open (never inside the waveform) */
    fb.classList.toggle('onbar', onBar); fb.style.top = t0 + 'px'; fb.style.height = Math.max(0, cvh.offsetTop + cvh.offsetHeight - t0) + 'px';  /* Andy 07:41: his fills sit just above the part-name row; Andy 08:02: the app's guessed fills are small labels under the warp strip */ } }  // Andy 05:38 Dec 15: fills = small labels along the bottom of the wave
  layoutStemCol();
  if (typeof handUnsureHtml === 'function') html += handUnsureHtml(W);
  // (the Half-time / Double time / Speeds up labels moved under the waveform, drawFlagLine; Andy Dec 24)  // Scan's unsure bars (Andy's grill 09:27 Dec 21)  // by hand: bars still off the grid (Andy's card 23:03 Dec 20)
  ru.innerHTML = html;  // part borders on top of the bar numbers (Andy 07:47 Dec 16)  // Andy 00:21 Dec 16: no Grid chip; right-click the bar numbers for the grid (rulerMenu)
  // while it plays, the header and its question box follow a few times a second, not on every frame (playback.js drawPlaying)
  if (!S.tickDraw || !(performance.now() - (S.hdrT || 0) < 250)) { S.hdrT = performance.now(); updateHdr(); }
}

