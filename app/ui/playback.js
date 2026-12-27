'use strict';
// ---------- playback (original audio; the grid follows the warp map) ----------
let src = null, rafId = 0, mixSrcs = [];
function selBeat() {
  if (S.sel.startsWith('w')) return S.warp[+S.sel.slice(1)][0];
  if (S.sel === 'cursor' || S.sel === 'ruler') return S.cursor;
  if (S.sel === 'part' && S.selPart != null) { const p = partsNow()[S.selPart]; if (p) return p.b; }
  if (S.sel === 'sb') { const q = typeof sbSpan === 'function' && sbSpan(); if (q) return q.a; }  // a picked stem block plays from its start  // Andy 01:29: a picked part plays from its own start
  const m = markerList().find((x) => x.id === S.sel); return m ? m.at : 0;  // a stem just picked ('start') plays from Bar 1
}
// Andy 2026-12-15 17:34: one volume button (top right) sets the song's level too, not just the list preview's
function outNode() { if (!S.outG || S.outG.context !== actx) { S.outG = actx.createGain(); S.outG.connect(actx.destination); } S.outG.gain.value = S.pvVol / 100; return S.outG; }
let playTok = 0;
// Warp off plays the song as it was recorded,
// to hear it without the warp while checking. Only playback changes; the grid and markers stay as they are.
S.warpOff = false;  // no button any more (Andy Dec 21): Tap turns it off, Set to N / Next back on
function toggleWarp() { S.warpOff = !S.warpOff;
  toast(S.warpOff ? 'Warp off: plays as recorded' : 'Warp on: plays at one steady tempo');
  if (S.playing && S.playBeat != null) play(S.playTag, Math.max(0, secAt(S.playBeat)), S.playLoopArg, 0, S.playMix || undefined); }
// Andy 02:11 Dec 27 ("the play line is still not smooth", "it appears a beat later than where I put the playhead"): the audio
// clock moves in 5 ms steps and runs ahead of what the speakers play by the output delay (0.1-0.3 s on Bluetooth or an
// interface). The play line follows the moment being HEARD, read smoothly off the page's own clock between those steps.
function heardNow() {
  const ts = actx.getOutputTimestamp ? actx.getOutputTimestamp() : null;
  if (ts && ts.contextTime > 0 && ts.performanceTime > 0) return ts.contextTime + Math.max(0, Math.min(0.1, (performance.now() - ts.performanceTime) / 1000));
  return actx.currentTime - (actx.outputLatency || 0) - (actx.baseLatency || 0);
}
function play(tag, at, loopSecs, pre, mix) {  // pre: seconds of silence first (a count-in before the song's start)
  // mix (a song rack pad, rack.js rkMixFor): all four song files play at once, each through its own level (the pad's Stems knob,
  // as the chain zones do in the exported rack) and high-pass, like the pad in Live
  if (mix) tag = 'ful';
  if (S.pv) pvStop();
  stop(); if (!S.full) return; tag = tag || S.clip; // the stem selected on the right is the one that plays
  // Andy 19:55 Dec 24 ("a song stuck playing when I opened Check's next song"): while the next song loads, the last song's
  // audio is still in memory. Play then waits for the new song (it starts once it's open) and never plays the old one.
  if (S.song && S.infoRel !== S.song) { S.playAsk = S.song; return; }
  if (S.full.fake) return outlinePlay(tag, at != null ? at : Math.max(0, secAt(selBeat())), loopSecs);  // still unpacking: the quick player plays, the waveform takes over
  const a = tag && tag !== 'ful' ? S.stemAudio[tag] : S.full; if (!a) return toast('That stem is still loading.');
  const t0 = Math.max(0, at != null ? at : secAt(selBeat())); const m = Object.assign({}, S.info.mark || {}, S.edit);
  // a Fill always loops; a highlighted stretch loops while it plays
  const sr = S.selRange && S.selRange[1] > S.selRange[0] ? S.selRange : null;
  const L = loopSecs ? loopSecs : S.sel === 'fill' && m.fill ? [m.fill[0], m.fill[1]] : sr ? [secAt(sr[0]), secAt(sr[1])] : null; // Andy 2026-12-12 06:10: playback loops only over a highlighted region (the loop button sets the clip's loop in Live)
  // Andy 07:21 Dec 16: play warped, like Live: one steady tempo, each stretch between warp markers sped up or slowed to fit
  // up front (Andy 21:31): the other stems play along at 50%, warped the same way
  const mixT = mix ? (S.info.stems || []).filter((st) => st.tag !== 'ful' && st.tag !== 'fill' && !st.silent && S.stemAudio[st.tag] && S.stemAudio[st.tag].ab).map((st) => st.tag)
    : tag === S.clip && tag !== 'ful' && typeof mixFront === 'function' && mixFront()
      ? (S.info.stems || []).filter((st) => st.tag !== tag && st.tag !== 'fill' && !st.silent && S.stemAudio[st.tag] && S.stemAudio[st.tag].ab).map((st) => st.tag) : [];
  const mixAs = mixT.map((t) => S.stemAudio[t]);
  let pts = S.warpOff ? null : wpPts(), w = pts ? wpGet(a, pts) : null, mw = pts ? mixAs.map((b) => wpGet(b, pts)) : []; const tok = ++playTok;
  // a copy can play once it is whole, or once the part around Bar 1 is there and playback starts (and loops) inside it
  const allReady = () => [w, ...mw].every((x) => wpPlayable(x, t0, L));  // warp.js: when a copy can start
  if (pts && !allReady() && pre > 0) { pts = null; w = null; mw = []; }  // a count-in (drum take) can't wait: the original plays this time
  if (pts && !allReady()) { // the warped copies are still being made (a second or so): play when ready, unless something else played or stopped
    S.playWait = tok; Promise.all([w, ...mw].map((x) => (x.near || !x.pn ? x.p : x.pn))).then(() => { if (S.playWait === tok && playTok === tok) { S.playWait = null; play(tag, at, loopSecs, pre, mix); } }); return; }
  const buf = (x) => (x && x.tl ? x.ab || (!x.ready && x.near && x.near.ab) || null : null);
  const tl = buf(w) ? w.tl : null;
  // u = seconds of what's playing: the warped copy's own time, or the original's when it plays as it is
  S.pm = tl ? { u: tl.u, beat: tl.beat, ub: tl.uOfBeat, sig: wpSigH(pts) } : { u: (x) => x, beat: (u) => beatAt(u), ub: (b) => secAt(b), sig: pts ? wpSigH(pts) : null };  // sig: the warp map it was made for
  const u0 = S.pm.u(t0), LU = L ? [S.pm.u(L[0]), S.pm.u(L[1])] : null;
  actx.resume(); src = actx.createBufferSource(); src.buffer = tl ? buf(w) : a.ab; S.rkNodes = mix ? {} : null; src._dest = mix ? mixNode('ful', mix) : outNode(); src._w = tl ? w : null; src.connect(src._dest);
  if (LU) { src.loop = true; src.loopStart = LU[0]; src.loopEnd = LU[1]; }
  const c0 = actx.currentTime + (pre > 0 ? pre : 0); src.start(c0, Math.max(0, u0));
  if (mixAs.length) { const g = mix ? null : actx.createGain(); if (g) { g.gain.value = 0.5; g.connect(outNode()); }
    mixAs.forEach((b, i) => { const o = actx.createBufferSource(); o.buffer = (tl && buf(mw[i])) || b.ab; o._dest = g || mixNode(mixT[i], mix); o._w = tl ? mw[i] : null; o.connect(o._dest); if (LU) { o.loop = true; o.loopStart = LU[0]; o.loopEnd = LU[1]; } o.start(c0, Math.max(0, u0)); mixSrcs.push(o); }); }
  S.playing = true; S.playT0 = t0; S.playU0 = u0; S.playC0 = c0; S.playL = L; S.playLU = LU; S.playTag = tag; S.playLoopArg = loopSecs; S.playMix = mix || null;  /* the drum take reads exact times off these */ { const pb = document.getElementById('playbtn'); if (pb) pb.classList.add('on'); }
  S.followPaused = false; // Play turns Follow back on after a manual scroll (Live)
  // the line's clock: the page's own steady clock, eased toward the heard time (never steps back; snaps on a big jump)
  let hA = null, pA = 0;
  const heardSmooth = () => { const now = performance.now(), m = heardNow(); if (hA == null) { hA = m; pA = now; return m; }
    const pred = hA + (now - pA) / 1000, d = m - pred; hA = Math.abs(d) > 0.05 ? m : pred + Math.max(0, d * 0.05) + Math.min(0, d * 0.05 * 0.5); pA = now; return hA; };
  const tick = () => { if (!S.playing) return; const h = heardSmooth(); let u = u0 + Math.max(0, h - c0); if (LU && u >= LU[1]) u = LU[0] + ((u - LU[0]) % (LU[1] - LU[0])); S.playBeat = S.pm.beat(u);
    if (followOn() && !S.followPaused && !ptrDown && !creep) { const pb = S.playBeat; // ADR 0079 item 5: turn one page at the right edge, jump if off screen
      if (pb < S.p0 || pb > S.p0 + S.span) S.p0 = pb - S.span * 0.25; else if (pb > S.p0 + S.span * 0.75) S.p0 = pb - S.span * 0.75; }  /* Andy 19:54: scroll smoothly once the playhead passes 3/4 of the screen, so it never reaches the edge */
    wpFollowEdit(); drawPlaying(); rafId = requestAnimationFrame(tick); };
  const me = src; src.onended = () => { if (S.playing && src === me) stop(); }; tick(); // an old source ending must not stop the new one
  pvMark();  // one player (Andy 05:21 Dec 24): the song's row shows it playing
  startClicks(u0, c0, LU);
  // playing the part around Bar 1: move onto the whole copy, from where it is, as soon as that is made
  const part = [w, ...mw].filter((x) => x && !x.ready);
  // Andy 02:09 Dec 27 (a hitch ~1.5 s after Play): once the whole warped copies are made, the sources playing the part
  // around Bar 1 hand over to them at one exact moment on the audio clock (no stop and restart, nothing else redone)
  if (tl && part.length) Promise.all(part.map((x) => x.p)).then(() => { if (playTok !== tok || !S.playing) return;
    const c1 = Math.max(actx.currentTime + 0.05, c0 + 0.05); let u = u0 + (c1 - c0); if (LU && u >= LU[1]) u = LU[0] + ((u - LU[0]) % (LU[1] - LU[0]));
    if ([src, ...mixSrcs].some((o) => o && o._w && !(o._w.ab && o._w.tl))) return play(tag, Math.max(0, secAt(S.pm.beat(u0 + Math.max(0, actx.currentTime - c0)))), loopSecs, 0, mix);  // the copy came out different: start again as before
    const swap = (o) => { if (!o || !o._w || o.buffer === o._w.ab) return o; const n = actx.createBufferSource(); n.buffer = o._w.ab; n._dest = o._dest; n._w = o._w; n.connect(o._dest);
      if (LU) { n.loop = true; n.loopStart = LU[0]; n.loopEnd = LU[1]; } n.start(c1, Math.max(0, u)); o.onended = null; try { o.stop(c1); } catch (x) { /* already stopped */ } return n; };
    const n0 = swap(src); if (n0 !== src) { src = n0; const me2 = src; src.onended = () => { if (S.playing && src === me2) stop(); }; } mixSrcs = mixSrcs.map(swap); });
}
// Andy 04:45 Dec 21 "why when I warp and play back it's very sluggish": every frame while a song played used to draw the whole
// song view again (waveform, ruler, parts, the header and its question box), over half of each frame. Now the play line
// moves over a saved picture of the view; the view itself is drawn again when it scrolls or changes, and every 100 ms.
const PLAY_REDRAW_MS = 100;
const PV = { snap: null, k: '', t: 0 };
function drawPlaying() {
  const cv = $('#cv'); if (!cv) return draw();
  const k = S.p0 + '|' + S.span + '|' + cv.width + '|' + cv.height + '|' + (S.view || '');
  if (!PV.snap || PV.k !== k || !(performance.now() - PV.t < PLAY_REDRAW_MS)) { S.tickDraw = true; try { draw(); } finally { S.tickDraw = false; } return; }
  const g = cv.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(PV.snap, 0, 0); playLine(cv); barCounter();
}
// where the quick player is in the open song while the waveform gets ready to take over (one player, Andy Dec 24)
function handBeat() { const P = S.pv; return P && P.hand && P.rel === S.song && S.info && !P.a.paused ? beatAt(P.a.currentTime) : null; }
// the play line, full height, in front of everything (Andy 06:53 Dec 16)
function playLine(cv) { const hb = handBeat(); if ((!S.playing || S.playBeat == null) && hb == null) return; const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight, g = cv.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0); const x = Math.round(beatToX(S.playing && S.playBeat != null ? S.playBeat : hb, W)); g.fillStyle = '#ffffff'; g.fillRect(x - 1, 0, 2, H); }
// after every whole draw (and the screens' own layers on top of it): keep a picture of the view while playing, then the play line
onAfter('draw', 'playline', 99, () => { const cv = $('#cv'); if (!cv || !S.full) return;
  if (S.playing) { if (!PV.snap) PV.snap = document.createElement('canvas'); const c = PV.snap; if (c.width !== cv.width || c.height !== cv.height) { c.width = cv.width; c.height = cv.height; }
    const g = c.getContext('2d'); g.clearRect(0, 0, c.width, c.height); g.drawImage(cv, 0, 0); PV.k = S.p0 + '|' + S.span + '|' + cv.width + '|' + cv.height + '|' + (S.view || ''); PV.t = performance.now(); }
  else PV.snap = null;
  playLine(cv); });
// one song file's way out when a rack pad plays: high-pass (24 dB, as the rack's Clean filter) > level > out. S.rkNodes[tag] is the level.
function mixNode(tag, mix) { const m = mix[tag] || { g: 0 }, g = actx.createGain(); g.gain.value = m.g; g.connect(outNode()); let head = g;
  if (m.hp > 0) for (let k = 0; k < 2; k++) { const f = actx.createBiquadFilter(); f.type = 'highpass'; f.frequency.value = m.hp; f.Q.value = 0.707; f.connect(head); head = f; }
  S.rkNodes[tag] = g; return head; }
// the Stems knob turned while the pad plays: glide each file's level (no clicks)
function mixLevels(mix) { if (!S.rkNodes || !S.playing) return; S.playMix = mix; for (const [t, g] of Object.entries(S.rkNodes)) g.gain.setTargetAtTime((mix[t] || { g: 0 }).g, actx.currentTime, 0.015); }
// a warp marker moved (drag released, undo, ÷2 …) while playing: keep playing the old copy until the new one is made,
// then carry on from the same beat, as Live does
function wpFollowEdit() {
  if (ptrDown || !S.pm || S.playWait || S.ttake || S.warpOff) return; const pts = wpPts(), sig = pts ? wpSigH(pts) : null; if (sig === S.pm.sig) return;
  const a = S.playTag && S.playTag !== 'ful' ? S.stemAudio[S.playTag] : S.full; if (!a) return;
  const tok = playTok, go = () => { if (playTok === tok && S.playing && S.playBeat != null) play(S.playTag, Math.max(0, secAt(S.playBeat)), S.playLoopArg, 0, S.playMix); };
  if (!pts) return go(); const w = wpGet(a, pts); S.pm.sig = sig; if (w.ready) go(); else (w.pn || w.p).then(go);
}
// ---------- song-list preview (Andy 2026-12-12): stems like Live's browser, with the metronome on the song's grid ----------
const PV_TAGS = ['ful', 'drm', 'ton', 'vox', 'fill'];
S.pvVol = +(localStorage.getItem('stemapp.pvVol') || 80); S.pvClick = +(localStorage.getItem('stemapp.pvClick') || 70);
document.querySelectorAll('[data-lv]').forEach((x) => { x.value = S[x.dataset.lv]; });
const pvLevel = () => S.pvVol / 100;
const pvInfo = {};
async function pvLoad(rel) {
  if (pvInfo[rel]) return pvInfo[rel];
  const R = rowInfo[rel], i = R && !R.error ? { warp: { markers: R.warp, start: R.start }, mark: R.mark, stems: Object.entries(R.stems || {}).map(([tag, v]) => ({ tag, rel: v.rel, start_beat: v.start, markers: v.markers })) }
    : await api('/api/song?fast=1&rel=' + encodeURIComponent(rel));
  const w = i.warp || {}, m = (w.markers || []).map((x) => [+x[0], +x[1]]).sort((a, b) => a[0] - b[0]);
  const src = { ful: { rel, start: w.start } };
  (i.stems || []).forEach((st) => { if (['drm', 'ton', 'vox'].includes(st.tag)) src[st.tag] = { rel: st.rel, start: st.start_beat, m: (st.markers || []).map((x) => [+x[0], +x[1]]).sort((a, b) => a[0] - b[0]) }; });
  const fl = (i.mark || {}).fill; if (fl && src.drm) src.fill = { rel: src.drm.rel, m: src.drm.m, fill: fl.map(Number) };  // the Fill box on the drum stem
  const I = (pvInfo[rel] = { m, src, mark: i.mark || {} });
  // no grid yet (the batch hasn't reached this song): find the beats in the background and click on them once found
  if (m.length < 2) api('/api/song/heard?rel=' + encodeURIComponent(rel)).then((i2) => pvFromBeats(I, i2)).catch(() => {});
  return I;
}
// a grid from Beat This beats, counted from the suggested Drop (or the first downbeat) as the 1
function pvFromBeats(I, i2) {
  if (I.m.length >= 2 || !(i2.beats || []).length) return;
  const b = i2.beats, d = (i2.suggested || {}).t ?? (i2.downs || [])[0] ?? b[0];
  let k = 0; for (let i = 0; i < b.length; i++) if (Math.abs(b[i] - d) < Math.abs(b[k] - d)) k = i;
  I.m = b.map((t, i) => [i - k, +t]);
}
// beat <-> seconds on the full song's warp markers (straight lines between them, extended past the ends)
function pvSec(m, b) { if (m.length < 2) return null; let k = m.findIndex((x) => x[0] > b); k = k < 0 ? m.length - 1 : Math.max(1, k); const [b0, t0] = m[k - 1], [b1, t1] = m[k]; return t0 + (b - b0) * (t1 - t0) / (b1 - b0); }
function pvBeat(m, t) { if (m.length < 2) return null; let k = m.findIndex((x) => x[1] > t); k = k < 0 ? m.length - 1 : Math.max(1, k); const [b0, t0] = m[k - 1], [b1, t1] = m[k]; return b0 + (t - t0) * (b1 - b0) / (t1 - t0); }
// Andy 2026-12-12: the preview starts at Bar 1, the full song and every stem alike (no clip starts, Andy 06:26 Dec 18).
// No grid yet = from 0:00.
const pvGrid = (I, tag) => { const m = (I.src[tag] || {}).m; return m && m.length >= 2 ? m : I.m; };  // that clip's own warp grid
function pvStartSec(I, tag) { const t = pvSec(pvGrid(I, tag), 0); return Math.max(0, t || 0); }
let pvTok = 0;  // a newer preview, or a stop, while this one still loads its details wins (no second player left sounding)
async function pvPlay(rel, tag, at) {
  actx = actx || new AudioContext(); if (actx.state !== 'running') actx.resume();
  if (S.playing) stop(); const tk = ++pvTok;
  let I; try { I = await pvLoad(rel); } catch (x) { return toast('Can\'t preview: ' + (x.message || x)); }
  if (tk !== pvTok) return;
  if (tag === 'fill' && !I.src.fill) { pvMark(); return toast('No fill marked on this song'); }
  if (!I.src[tag]) { const t2 = PV_TAGS.find((t) => I.src[t]); if (!t2) return toast('Nothing to preview yet'); tag = t2; }
  const a = (S.pv && S.pv.a) || pvEl || (pvEl = new Audio());  // one quick player for the whole app, so none can be left playing a.preload = 'auto'; a.onended = () => { pvClicks(false); pvMark(); };  // the pause sign turns back into ▶ at the end
  const url = '/audio?rel=' + encodeURIComponent(I.src[tag].rel);
  let t = at != null ? at : pvStartSec(I, tag);
  // Fill (Andy 2026-12-12): the metronome starts on the 1 of the fill's bar, the fill comes in where it starts and
  // plays until one bar after the downbeat it lands on
  clearTimeout(pvFillT); a.volume = pvLevel(); let fillEnd = null;
  if (tag === 'fill') { const G = pvGrid(I, tag), [fs, fe] = I.src.fill.fill, bf = pvBeat(G, fs);
    if (bf != null) { const bl = 4, b1 = Math.floor(bf / bl + 1e-6) * bl; t = pvSec(G, b1); fillEnd = pvSec(G, Math.ceil(pvBeat(G, fe) / bl - 1e-6) * bl + bl);
      if (fs - t > 0.01) { a.volume = 0; a.addEventListener('playing', () => { pvFillT = setTimeout(() => { a.volume = pvLevel(); }, Math.max(0, (fs - a.currentTime) * 1000)); }, { once: true }); } }
    else t = fs; }
  if (a.dataset.url !== url) { a.src = url; a.dataset.url = url; }
  S.pv = { rel, tag, a, I, end: fillEnd };
  const go = () => { try { a.currentTime = Math.min(t, (a.duration || t + 1) - 0.05); } catch (x) {} a.play().catch(() => {}); pvClicks(true); };
  if (a.readyState >= 1) go(); else a.addEventListener('loadedmetadata', go, { once: true });
  pvMark(); pvRow(rel);
}
let pvEl = null;
function pvStop() { pvTok++; clearTimeout(pvFillT); if (S.pv) { S.pv.a.pause(); pvClicks(false); } if (pvEl) pvEl.pause(); S.pv = null; pvMark(); }
// the song that's sounding: the quick player's, or the waveform's while it plays (one player for rows, waveform and Space)
function pvNow() { return S.pv && !S.pv.a.ended ? S.pv.rel : S.playing && S.song ? S.song : null; }
function pvMark() { document.querySelectorAll('.lrow.pvrow').forEach((r) => r.classList.remove('pvrow'));  // every song list (Downloads and Exports too: data-pvrow)
  const rel = pvNow(); if (!rel) return; const q = CSS.escape(rel), tag = S.pv ? S.pv.tag : S.playTag || 'ful', I = S.pv ? S.pv.I : null;
  document.querySelectorAll(`#tray .lrow[data-rel="${q}"], .lrow[data-pvrow="${q}"]`).forEach((row) => { row.classList.add('pvrow');
    const c = row.querySelector(`[data-pv="${tag}"]`); if (c) c.classList.add('on');
    if (I) row.querySelectorAll('[data-pv]').forEach((c) => c.classList.toggle('none', !I.src[c.dataset.pv])); }); }
// Andy 05:18-05:21 Dec 24 (thread "Keep playback going between preview and waveform"): ONE PLAYER. A row's ▶ opens that
// song in the waveform and plays from Bar 1. The sound starts at once from the file (the quick player streams it), and the
// waveform takes over on the same spot as soon as it can play (about a second: the song unpacks and warps first).
// The song already open just plays in the waveform. plain: a Downloads song (plain playback, nothing found or saved).
async function rowPlay(rel, tag = 'ful', plain) {
  if (tag === 'fill') return pvPlay(rel, tag);  // a fill plays on its own, as a preview
  if (S.song === rel && S.full && !!S.plain === !!plain) { if (S.pv) pvStop();
    if (tag !== 'ful') { if (!S.stemAudio[tag]) return toast('That stem is still loading.'); S.clip = tag; S.mix = 'solo'; } else S.clip = 'ful';
    return play(tag, S.warp && !S.plain ? Math.max(0, secAt(0)) : 0); }
  if (!plain && S.info && hasMoves()) return openSong(rel);  // unsaved changes: the app asks first, and nothing plays till then
  await pvPlay(rel, tag); const P = S.pv; if (!P || P.rel !== rel) return;
  P.hand = true; S.libNav = true; setLibSel(rel);  // ↑ ↓ keep stepping the list while it plays
  openSong(rel, false, false, plain);  // not awaited: it goes on finding beats on a song with none yet, the hand-over needs only the sound
  handOver(P, rel, tag);
}
// Play while the open song still shows only its quick outline: the quick player plays from that spot, the waveform takes over
async function outlinePlay(tag, at, loop) { const rel = S.song; await pvPlay(rel, tag, at); const P = S.pv; if (!P || P.rel !== rel) return; if (S.song !== rel) return pvStop(); /* moved on while it started */ P.hand = true; P.loop = loop || null; handOver(P, rel, tag); }  // loop: Check's question loop goes on looping (and is kept when the waveform takes over)
// the waveform takes over from the quick player P on the same spot, once the song is open, unpacked and its warp copy can play
function handOver(P, rel, tag) {
  const step = () => { if (S.pv !== P || P.a.ended || S.song !== rel) return;  // stopped, or moved on to another song (paused = not started yet)
    if (P.loop && P.a.currentTime >= P.loop[1]) P.a.currentTime = P.loop[0];
    const a = tag !== 'ful' ? S.stemAudio[tag] : S.full; if (S.infoRel !== rel || !S.info || !hasSamples(a) || !hasSamples(S.full) || P.a.readyState < 2 || P.a.paused) return setTimeout(step, 60);
    const pts = S.warpOff || S.plain ? null : wpPts(), w = pts ? wpGet(a, pts) : null;
    if (w && !wpPlayable(w, P.a.currentTime + 0.1, null)) return setTimeout(step, 60);
    if (tag !== 'ful') { S.clip = tag; S.mix = 'solo'; } else S.clip = 'ful';
    play(tag, P.a.currentTime, P.loop || undefined); };  // same file seconds: the waveform carries on where the quick player is
  step();
}
// ↑ ↓ while a song plays: the next song opens and plays (Andy's card Dec 24); holding the key waits till it's let go
let rowStepT = 0;
function rowStep(rel, tag) { setLibSel(rel); clearTimeout(rowStepT); rowStepT = setTimeout(() => { if (S.libRel === rel) rowPlay(rel, tag); }, 250); }
const rowTag = () => { const t = S.pv ? S.pv.tag : S.playTag; return ['drm', 'ton', 'vox'].includes(t) ? t : 'ful'; };
function pvRow(rel) { const row = rowEl(rel); if (row) row.scrollIntoView({ block: 'nearest' }); }
let pvT = 0, pvDone = 0, pvFillT = 0, pvLastB = -1e9;
function pvClicks(on) { clearInterval(pvT); clickNodes.forEach((o) => { try { o.stop(); } catch (x) {} }); clickNodes = []; if (!on || !S.pv) return;
  pvDone = S.pv.a.currentTime; pvLastB = -1e9;
  const step = () => { const P = S.pv; if (!P || P.a.paused || pvGrid(P.I, P.tag).length < 2) return; const now = P.a.currentTime, until = now + 0.25;
    if (P.end && now >= P.end) { P.a.pause(); pvClicks(false); return; }
    if (P.tour && now >= P.tour.stops[P.tour.i].t1) { if (++P.tour.i >= P.tour.stops.length) { pvStop(); return; } const st = P.tour.stops[P.tour.i]; P.a.currentTime = st.t0; pvDone = st.t0; pvLastB = -1e9; toast(st.label, 1500); return; }
    if (pvDone < now - 0.5 || pvDone > until + 0.5) { pvDone = now; pvLastB = -1e9; }  // jumped
    const G = pvGrid(P.I, P.tag), pvBl = 4;
    let b = Math.max(pvLastB + 1, Math.ceil(pvBeat(G, Math.max(pvDone, now) - 0.06) - 1e-6));
    for (let t = pvSec(G, b); t < (P.end ? Math.min(until, P.end) : until); b++, t = pvSec(G, b)) if (t >= now - 0.06) { clickAt(actx.currentTime + Math.max(0, t - now), ((b % pvBl) + pvBl) % pvBl === 0, S.pvClick); pvLastB = b; }
    pvDone = until; };
  pvT = setInterval(step, 60); S.pv.a.addEventListener('playing', step, { once: true }); }
function pvJump(d) { if (S.pv.tag === 'fill') return pvPlay(S.pv.rel, S.pv.tag); const a = S.pv.a; a.currentTime = Math.max(0, Math.min((a.duration || 0) - 0.1, a.currentTime + d)); if (a.paused) a.play().catch(() => {}); pvClicks(true); }
// the song's part starts in seconds (parts are beats from The One on the full song's grid); none set = 30 s jumps
function pvPart(dir) { const P = S.pv, ps = ((P.I.mark || {}).parts || []).map((p) => pvSec(P.I.m, +p.b)).filter((t) => t != null && isFinite(t)).sort((a, b) => a - b);
  if (P.tag === 'fill' || !ps.length) return pvJump(30 * dir);
  const now = P.a.currentTime, t = dir > 0 ? ps.find((x) => x > now + 0.25) : [...ps].reverse().find((x) => x < now - 1.5);
  if (t == null) { if (dir > 0) return toast('That was the last part', 1500); }
  const a = P.a; a.currentTime = Math.max(0, t == null ? Math.min(ps[0], now) : t); if (a.paused) a.play().catch(() => {}); pvClicks(true); }
function pvRows() { return listRels().filter((rel) => { const r = tray.querySelector(`.lrow[data-rel="${CSS.escape(rel)}"]`); return r ? !!r.querySelector('[data-pv]') : ['done'].includes((trayOf(rel) || {}).st); }); }  // scanned songs only
addEventListener('keydown', (e) => {
  if (!S.pv || e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,select,textarea')) return;
  const P = S.pv, k = e.key; let used = true;
  if (k === '1') pvPart(-1); else if (k === '2') pvPart(1);
  else if (k === 'ArrowLeft' || k === 'ArrowRight') { const have = PV_TAGS.filter((t) => P.I.src[t]); const i = have.indexOf(P.tag); const nt = have[(i + (k === 'ArrowRight' ? 1 : -1) + have.length) % have.length]; pvPlay(P.rel, nt); }  // Andy: a new stem restarts at Bar 1
  else if (k === 'ArrowUp' || k === 'ArrowDown') { const r = P.tour ? pvRows() : listRels(), i = r.indexOf(P.tour ? P.rel : S.libRel || P.rel), n = r[i + (k === 'ArrowDown' ? 1 : -1)]; if (n) { if (P.tour) { setLibSel(n); pvTour(n); } else rowStep(n, rowTag()); } }
  else if (k === ' ' || k === 'Escape') pvStop();
  else used = false;
  if (used) { e.preventDefault(); e.stopImmediatePropagation(); }
}, true);


// ---------- library strips (Andy 2026-12-12 23:26-23:28): every row shows a thin waveform from the start to the end of
// its last tonA/tonB loop (or 8 bars past the Section), with its markers, so a wrong Drop or grid shows by eye.
// Click a strip to hear from that bar with the click; Space plays a tour of every marker; clicking a pad plays that marker.
let scanBusy = false, scanAgain = 0;
addEventListener('pointerdown', (e) => { if (!(e.target.closest && e.target.closest('#tray'))) S.libNav = false; }, true);  // a click outside the list ends ↑ ↓ list stepping
let scanMore = false;  // audit Dec 15: rows drawn while a fetch was running (scrolling a big folder) waited for nothing
async function scanRows() {
  if (scanBusy) { scanMore = true; return; } if (S.folder == null) return; const rels = [...tray.querySelectorAll('.lrow[data-rel]')].map((r) => r.dataset.rel).filter((r) => !rowInfo[r] || rowInfo[r].stale || !rowInfo[r].pk || rowInfo[r].pred_pending);
  if (!rels.length) return; scanBusy = true;
  try { for (let i = 0; i < rels.length; i += 25) { const r = await api('/api/scan-rows', { rels: rels.slice(i, i + 25) }); Object.assign(rowInfo, r.rows); for (const k of Object.keys(r.rows)) delete pvInfo[k];
      drawMinis(); if (r.pending) { clearTimeout(scanAgain); scanAgain = setTimeout(scanRows, 2500); } } } catch (x) {} scanBusy = false;
  if (scanMore) { scanMore = false; setTimeout(scanRows, 0); }
}
const miniBar = () => 4;  // Andy 02:13 Dec 15: always 4/4
const miniM = (R) => (R.warp || []).map((x) => [+x[0], +x[1]]).sort((a, b) => a[0] - b[0]);
function miniPk(R) { if (R._pk || !R.pk) return R._pk; const b = atob(R.pk), a = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return (R._pk = a); }
// the strip's own markers, in seconds: [id, label, colour, t, t1?]
const secTime = (v) => (Array.isArray(v) ? (v[1] != null ? +v[1] : null) : v != null ? +v : null);
function miniMarks(R) {
  const m = miniM(R), mk = R.mark || {}, out = [], sec = (b) => pvSec(m, +b);
  if (m.length >= 2) out.push(['drop', 'Bar 1', LABC.drop, sec(0)]); else if (mk.drop != null) out.push(['drop', 'Bar 1', LABC.drop, +mk.drop]); // no grid yet: the suggested the Groove, as the song view shows
  // (Section dropped from view: the parts band shows where the next part starts) // at its time (beats move when a grid is rebuilt)
  const pd = R.pred || {}, guess = (x) => x.concat([true]); // the app's own guesses: drawn dashed, as in the song view
  if (!mk.fills && !mk.fill) for (const f of pd.fills || []) if (f && f.t && !f.removed) out.push(guess(['f' + f.kind, fillTag(f.kind), '#ff7aa2', +f.t[0], +f.t[1]]));
  const fl = mk.fills || (mk.fill ? [{ t: mk.fill, kind: m.length >= 2 ? String(((Math.floor(pvBeat(m, +mk.fill[0]) + 1e-6) % miniBar(R)) + miniBar(R)) % miniBar(R) + 1) : '4' }] : []);
  for (const f of fl) if (f && f.t && !f.removed) out.push(['f' + f.kind, fillTag(f.kind), '#ff7aa2', +f.t[0], +f.t[1]]);
  return out.filter((x) => x[3] != null && isFinite(x[3]));
}
function miniRange(R) {
  const pk = miniPk(R), hop = R.hop || 0.1, dur = R.dur || (pk ? pk.length * hop : 0), m = miniM(R), bar = miniBar(R);
  let t0 = 0; if (pk) { let mx = 0; for (const v of pk) mx = Math.max(mx, v); const i = pk.findIndex((v) => v > mx * 0.12); t0 = Math.max(0, i * hop - 0.5); }
  const mk = R.mark || {};
  let t1 = m.length >= 2 ? pvSec(m, secTime(mk.section) != null ? pvBeat(m, secTime(mk.section)) + 8 * bar : 16 * bar) : Math.min(dur, t0 + 45);
  const ms = miniMarks(R); if (ms.length) t0 = Math.min(t0, Math.max(0, Math.min(...ms.map((x) => x[3])) - 1));
  t1 = Math.min(dur || t1, Math.max(t1, t0 + 8)); return [t0, t1];
}
function drawMini(cv) {
  const rel = cv.dataset.mini, R = rowInfo[rel], dpr = devicePixelRatio || 1, W = Math.round(cv.clientWidth * dpr), H = Math.round(cv.clientHeight * dpr);
  cv._dirty = false; if (!W || !H) return; if (cv.width !== W) cv.width = W; if (cv.height !== H) cv.height = H;
  const g = cv.getContext('2d'); g.clearRect(0, 0, W, H); if (!R || R.error) return;
  const pk = miniPk(R); if (!pk && !(R.warp || []).length) { g.fillStyle = '#555'; g.font = `${10 * dpr}px sans-serif`; g.fillText('…', 4, H * 0.7); return; }
  const [t0, t1] = miniRange(R), X = (t) => ((t - t0) / (t1 - t0)) * W, hop = R.hop || 0.1, m = miniM(R), bar = miniBar(R), mid = H / 2 + 1 * dpr;
  cv._range = [t0, t1];
  for (const [id, , c, a, b, gs] of miniMarks(R)) if (b != null) { g.fillStyle = c + (gs ? '22' : '40'); g.fillRect(X(a), 0, Math.max(1, X(b) - X(a)), H);
    if (gs) { g.strokeStyle = c; g.lineWidth = dpr; g.setLineDash([3 * dpr, 3 * dpr]); g.strokeRect(X(a) + .5, .5, Math.max(1, X(b) - X(a)) - 1, H - 1); g.setLineDash([]); } }
  if (m.length >= 2) { const b0 = Math.ceil(pvBeat(m, t0) / bar) * bar, b1 = pvBeat(m, t1); if ((X(pvSec(m, b0 + bar)) - X(pvSec(m, b0))) > 3 * dpr) { g.fillStyle = '#ffffff1c'; for (let b = b0; b <= b1; b += bar) g.fillRect(Math.round(X(pvSec(m, b))), 0, 1, H); } }
  if (pk) { g.fillStyle = '#2f86ff'; const amp = (H / 2 - 1.5 * dpr); for (let x = 0; x < W; x++) { const a = Math.floor((t0 + (x / W) * (t1 - t0)) / hop), z = Math.max(a + 1, Math.floor((t0 + ((x + 1) / W) * (t1 - t0)) / hop)); let v = 0; for (let i = a; i < z && i < pk.length; i++) v = Math.max(v, pk[i]); const h = (v / 255) * amp; g.fillRect(x, mid - h, 1, Math.max(1, 2 * h)); } }
  for (const [id, , c, a, b] of miniMarks(R)) { if (b != null) continue; const x = Math.round(X(a)); g.fillStyle = c; g.fillRect(x - dpr, 0, 2 * dpr, H); g.fillRect(x - dpr, 0, 6 * dpr, 4 * dpr); g.strokeStyle = '#cfcfcf'; g.lineWidth = 1; g.strokeRect(x - dpr + 0.5, 0.5, 6 * dpr, 4 * dpr); }
  { const fx = S.fixMap && S.fixMap[rel]; if (fx && typeof fx.new === 'number' && fx.unit !== 'BPM') { const x = Math.round(Math.min(W - 3 * dpr, Math.max(0, X(fx.new)))); // where Fix them puts it (off the strip: pinned to its edge)
    g.fillStyle = '#e0e0e0'; for (let y = 0; y < H; y += 4 * dpr) g.fillRect(x - dpr, y, 2 * dpr, 2 * dpr); g.fillRect(x - dpr, H - 4 * dpr, 6 * dpr, 4 * dpr); } }
  { const pt = S.pv && S.pv.rel === rel && S.pv.a ? S.pv.a.currentTime : S.playing && S.song === rel && S.playBeat != null && !S.plain ? secAt(S.playBeat) : null;
    if (pt != null) { const x = X(pt); if (x >= 0 && x <= W) { g.fillStyle = '#ffa529'; g.fillRect(Math.round(x), 0, 2 * dpr, H); } } }
}
// audit 2026-12-13: only the strips you can see are drawn (the rest when they scroll into view); 1,300 songs took ~3.5 s per redraw
const miniIO = new IntersectionObserver((es) => es.forEach((e) => { const cv = e.target; cv._vis = e.isIntersecting; if (cv._vis && cv._dirty) drawMini(cv); }), { rootMargin: '300px 0px' });
function drawMinis() { tray.querySelectorAll('canvas.mini').forEach((cv) => { cv._dirty = true; if (!cv._obs) { cv._obs = 1; miniIO.observe(cv); } else if (cv._vis) drawMini(cv); }); }
let handDrawT = 0;
(function miniTick() { if (!S.playing && handBeat() != null && performance.now() - handDrawT > 50 && $('#cv')) { handDrawT = performance.now(); draw(); }  // the play line moves before the waveform takes over
  const r = S.pv && S.pv.a && !S.pv.a.paused ? S.pv.rel : S.playing ? S.song : null; if (r) { const c = tray.querySelector(`canvas.mini[data-mini="${CSS.escape(r)}"]`); if (c) drawMini(c); } requestAnimationFrame(miniTick); })();
tray.addEventListener('scroll', () => {}, true);
addEventListener('resize', () => drawMinis());
// the selected library song gets its own orange frame; with the library framed, the keys go to it (Andy 23:38)
function setLibSel(rel) { S.libRel = rel; tray.querySelectorAll('.lrow.lsel').forEach((r) => { r.classList.remove('lsel'); r.setAttribute('aria-selected', 'false'); }); const r = rel && rowEl(rel); if (r) { r.classList.add('lsel'); r.setAttribute('aria-selected', 'true'); r.scrollIntoView({ block: 'nearest' }); } }
// Andy 16:32 Dec 15: no tick boxes; pick songs like Finder. Shift-click = every song from the last one clicked to this one,
// Cmd-click = add or remove one. Picked songs feed what the ticks did (Start, Export "Picked only", ⋯ actions). A plain click opens as before.
tray.addEventListener('mousedown', (e) => { if (e.shiftKey && e.target.closest('.lrow[data-rel]')) e.preventDefault(); }, true);  /* no text selection on Shift-click */
tray.addEventListener('click', (e) => { const r = e.target.closest('.lrow[data-rel]'); if (!r || !(e.shiftKey || e.metaKey || e.ctrlKey) || e.target.closest('input,button,.colgrip')) return;
  e.stopImmediatePropagation(); e.preventDefault(); const rel = r.dataset.rel, pk = S.ticked || (S.ticked = new Set());
  if (e.shiftKey) { const list = listRels(), a = list.indexOf(S.pickAnchor || S.libRel || rel), b = list.indexOf(rel);
    if (a < 0) pk.add(rel); else for (let i = Math.min(a, b); i <= Math.max(a, b); i++) pk.add(list[i]); }
  else { if (pk.has(rel)) pk.delete(rel); else pk.add(rel); S.pickAnchor = rel; }
  listChanged(); renderTray(); }, true);
addEventListener('keydown', (e) => { if (e.key !== 'Escape' || !S.ticked || !S.ticked.size || e.defaultPrevented || document.querySelector('.modal.open,#leaveask:not([hidden])') || (typeof railsOn === 'function' && railsOn())) return;
  if (!tray.contains(document.activeElement) && !tray.matches(':hover')) return; S.ticked.clear(); listChanged(); renderTray(); });
tray.addEventListener('click', (e) => { const r = e.target.closest('.lrow[data-rel]'); if (r && !e.target.closest('input')) { if (!(e.shiftKey || e.metaKey || e.ctrlKey)) S.pickAnchor = r.dataset.rel; setLibSel(r.dataset.rel); if (!e.target.closest('button,canvas.mini,.colgrip') && r.dataset.rel !== S.song) libLoad(r.dataset.rel, 0); } }, true);
// Andy 18:21: selecting a song in the library loads its waveform (arrow keys wait a moment, so holding one doesn't load every row)
let libLoadT = null; function libLoad(rel, ms) { clearTimeout(libLoadT); libLoadT = setTimeout(() => { if (S.libRel === rel && rel !== S.song) openSong(rel); }, ms); }
tray.addEventListener('dblclick', (e) => { const r = e.target.closest('.lrow[data-rel]'); if (!r || e.target.closest('input,button,canvas.mini,.colgrip')) return; getSelection().removeAllRanges(); openSong(r.dataset.rel); });  // audit 2026-12-13
// ⌘1-⌘4 pick a Process step: ui/process.js (Andy 2026-12-15, the old ⌘1-⌘7 step tabs are gone)
// the panel you clicked last gets a thin frame, like Live; keys go to it (Andy 23:31-23:32)
const PANELS = '#lib,#track';  // Andy 23:37: one frame round the whole top (library) or bottom (song view)
/* Andy 07:39 Dec 15 (card): no active panel. No frame; keys always act on the open song; ↑↓ walk the song list while nothing is picked on the waveform */
function setPanel(el) { document.querySelectorAll('.pactive').forEach((x) => x.classList.remove('pactive')); S.libActive = false; }
const wavePicked = () => !!((S.sel && !['cursor', 'ruler'].includes(S.sel)) || (S.selRange && S.selRange[1] > S.selRange[0]));
// (Tab no longer steps a panel frame: Andy 07:39 Dec 15)
addEventListener('pointerdown', (e) => { const el = e.target.closest(PANELS); if (el || !e.target.closest('#settings,.modal,#keypop')) setPanel(el); }, true);
// Andy 2026-12-15 16:13-16:15: the row's ▶ plays the full song from The One (press again to stop); 1 / 2 jump by part
tray.addEventListener('click', (e) => { const b = e.target.closest('.pvplay'); if (!b) return; e.stopImmediatePropagation(); const rel = b.dataset.pvplay;
  if (pvNow() === rel && (S.playing || !S.pv.a.paused)) { pvStop(); stop(); return; } setLibSel(rel); rowPlay(rel, 'ful'); }, true);
// a click on a strip: hear the full song from the bar before that point, with the click
tray.addEventListener('click', (e) => {
  const cv = e.target.closest('canvas.mini'); if (!cv) return; e.stopImmediatePropagation(); const rel = cv.dataset.mini, R = rowInfo[rel]; if (!R || !cv._range) return;
  const [t0, t1] = cv._range, r = cv.getBoundingClientRect(), t = t0 + ((e.clientX - r.left) / r.width) * (t1 - t0), m = miniM(R), bar = miniBar(R);
  // Andy 18:02: no Load button; a click on a song's strip loads it into the waveform view
  const at = m.length >= 2 ? pvSec(m, Math.floor(pvBeat(m, t) / bar + 1e-6) * bar) : t;
  /* Andy 20:19: loading a song never starts it; the play-from line goes to that bar. A click on the strip of the song already open plays from there. */
  const loaded = S.song === rel && S.full;
  pvStop(); setLibSel(rel); (loaded ? Promise.resolve() : openSong(rel)).then(() => { if (S.song === rel && S.full) { S.sel = 'cursor'; S.cursor = beatAt(at); updateHdr(); draw(); } });  /* Andy 07:37 Dec 15: the library never plays: a strip click only opens the song with the play line on that bar */
}, true);
// the tour: Intro, Pickup, Drop, Section, fills and loops in song order, about 2 bars each with the click
async function pvTour(rel) {
  const tx = trayOf(rel);
  if (tx && tx.st === 'failed') return toast('Can\'t read this song');
  if (tx && (tx.st === 'waiting' || tx.st === 'queued')) return toast('Not scanned yet');
  let R = rowInfo[rel];
  if (!R || R.stale || R.error || !miniMarks(R).length) { try { const r = await api('/api/scan-rows', { rels: [rel] }); Object.assign(rowInfo, r.rows); delete pvInfo[rel]; drawMinis(); } catch (x) {} R = rowInfo[rel]; } // just finished in a batch: fetch its new marks first
  if (!R || R.error) return toast('This song isn\'t scanned yet');
  const m = miniM(R), bar = miniBar(R), BS = (t, n) => (m.length >= 2 ? pvSec(m, pvBeat(m, t) + n * bar) : t + n * 2);
  const stops = miniMarks(R).sort((a, b) => a[3] - b[3]).map(([id, lab, , a, b]) => {
    if (id === 'drop' || id === 'section') return { label: lab, t0: BS(a, -1), t1: BS(a, 2) };
    if (id[0] === 'f') { const fb = m.length >= 2 ? Math.floor(pvBeat(m, a) / bar + 1e-6) * bar : null; return { label: lab, t0: fb != null ? pvSec(m, fb) : a, t1: fb != null ? pvSec(m, Math.ceil(pvBeat(m, b) / bar - 1e-6) * bar + bar) : b + 1 }; }
    if (b != null) return { label: lab, t0: a, t1: Math.min(b, BS(a, 2)) };
    return { label: lab, t0: a, t1: BS(a, 2) };
  }).filter((x) => x.t1 > x.t0);
  if (!stops.length) return toast('No markers on this song yet');
  setLibSel(rel); await pvPlay(rel, 'ful', Math.max(0, stops[0].t0)); if (S.pv) { S.pv.tour = { stops, i: 0 }; S.pv.end = null; } toast(stops[0].label, 1500);
}
const libRel = () => S.libRel || (S.pv && S.pv.rel) || S.song;
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,select,textarea')) return;
  if (!['ArrowUp', 'ArrowDown'].includes(e.key) && !(e.key === ' ' && S.pv)) return;  /* only ↑↓ (and stopping an old preview) belong to the list now */
  const inList = !!(document.activeElement && document.activeElement.closest && document.activeElement.closest('#tray .lbody'));  // UX audit Dec 15: focus in the song list = ↑ ↓ move in the list
  if (wavePicked() && !S.libNav && !inList && !(S.pv && !S.pv.a.paused)) return;  // audit Dec 15: S.libNav = still stepping through the list (a song it loads can pre-pick the Groove, which used to swallow the next ↑ ↓)
  const rel = libRel(); if (!rel) { const f = e.key !== ' ' && typeof listRels === 'function' && listRels()[0]; if (f) { e.preventDefault(); setLibSel(f); } return; }  // UX audit Dec 15: ↑ ↓ with nothing picked picks the first song
  if (e.key === ' ' && S.pv && !S.pv.a.paused) { e.preventDefault(); e.stopImmediatePropagation(); pvStop(); return; }  /* Andy 07:37 Dec 15: no playing from the library; Space plays the open song */
  if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && !(S.pv && !S.pv.a.paused)) { const r = listRels(), i = r.indexOf(rel), n = r[i < 0 ? 0 : i + (e.key === 'ArrowDown' ? 1 : -1)]; e.preventDefault(); e.stopImmediatePropagation(); if (n) { S.libNav = true; if (S.playing || S.playWait) rowStep(n, rowTag()); else { setLibSel(n); libLoad(n, 250); } } return; }
  if (e.key === 'Enter' && !(S.pv && !S.pv.a.paused)) { e.preventDefault(); e.stopImmediatePropagation(); openSong(rel); return; }
  if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && S.pv && S.pv.tour) { const r = pvRows(), i = r.indexOf(S.pv.rel), n = r[i + (e.key === 'ArrowDown' ? 1 : -1)]; e.preventDefault(); e.stopImmediatePropagation(); if (n) { pvRow(n); pvTour(n); } return; }
}, true);

// ---------- metronome: clicks on the warp grid's beats, in time with the original audio ----------
let clickTimer = 0, clickNodes = [];
S.click = localStorage.getItem('stemapp.click') === '1';
S.clickVol = +(localStorage.getItem('stemapp.clickVol') || 60);
function showClick() {}  // the song bar's metronome button shows it (shell.js lvShow, hooked after this)
function clickAt(when, accent, vol) {
  const o = actx.createOscillator(), g = actx.createGain(), v = ((vol ?? S.clickVol) / 100) * (accent ? 0.9 : 0.55);
  o.frequency.value = accent ? 1600 : 1000; o.connect(g); g.connect(actx.destination);
  g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(v, when + 0.001); g.gain.exponentialRampToValueAtTime(0.0001, when + 0.04);
  o.start(when); o.stop(when + 0.05); clickNodes.push(o); o.onended = () => { clickNodes = clickNodes.filter((x) => x !== o); };
}
// playback seconds [s, e) played starting at context time `at`
function clicksIn(s, e, at) {
  const gb = typeof gridClickBeats === 'function' ? gridClickBeats() : null;  // Andy 19:49 Dec 27: on "Which beat grid is closest?" the click plays the picked finder's own beats (grids.js)
  if (gb) { const u = (S.pm && S.pm.u) || ((x) => x); for (const [t, acc] of gb) { const x = u(t); if (x >= s && x < e) clickAt(at + (x - s), acc); } return; }
  const st = 1 / (S.clickRate || 1); // the tempo question clicks at half (every 2 beats) or double time
  const pm = S.pm || { beat: (u) => beatAt(u), ub: (b) => secAt(b) };  // s, e: seconds of what's playing (warped or not)
  let b = Math.ceil(pm.beat(s) / st - 1e-6) * st;
  for (let t = pm.ub(b); t < e; b += st, t = pm.ub(b)) if (t >= s) clickAt(at + (t - s), Math.abs(b / ((S.clickBar || barLen()) * st) - Math.round(b / ((S.clickBar || barLen()) * st))) < 1e-6);
}
function startClicks(t0, c0, loop) {
  stopClicks(); let done = 0; // seconds of playback already scheduled
  const step = () => {
    if (!S.playing) return stopClicks();
    const until = actx.currentTime - c0 + 0.2;
    if (!S.click) { done = Math.max(done, until); return; }
    const from = Math.max(done, actx.currentTime - c0); if (until <= from) return;
    if (!loop) clicksIn(t0 + from, t0 + until, c0 + from);
    else { // first pass t0..loopEnd, then whole loops
      const L = loop[1] - loop[0], first = Math.max(0, loop[1] - t0);
      for (let a = from; a < until - 1e-9;) {
        let ss, se, ae;
        if (a < first) { ss = t0 + a; ae = Math.min(until, first); }
        else { const k = Math.floor((a - first) / L), off = (a - first) - k * L; ss = loop[0] + off; ae = Math.min(until, first + (k + 1) * L); }
        se = ss + (ae - a); clicksIn(ss, se, c0 + a); a = ae;
      }
    }
    done = until;
  };
  step(); clickTimer = setInterval(step, 50);
}
function stopClicks() { clearInterval(clickTimer); clickTimer = 0; clickNodes.forEach((o) => { try { o.stop(); } catch (x) {} }); clickNodes = []; }
function toggleClick() { S.clickWas = false; S.click = !S.click; localStorage.setItem('stemapp.click', S.click ? '1' : '0'); showClick(); }
/* Andy 08:17: a removed loop/fill must not keep playback looping over its old span */
function unloopPlay() { if (S.playing && S.playL && S.playBeat != null) play(null, secAt(S.playBeat)); }
showClick();
function stop() { S.playWait = null; S.playAsk = null; if (S.pv && S.pv.hand && S.pv.rel === S.song && typeof pvStop === 'function') pvStop();  /* Stop also stops the quick player standing in for the open song (Andy Dec 24: it kept playing) */ if (S.playing && S.playBeat != null) S.lastPlayed = S.playBeat;  /* Andy 01:27 Dec 15: the bar readout stays where the song last played */ stopClicks(); if (src) { try { src.stop(); } catch (x) {} src = null; } mixSrcs.forEach((o) => { try { o.stop(); } catch (x) {} }); mixSrcs = []; S.rkNodes = null; S.playMix = null; S.playing = false; S.solo = null; cancelAnimationFrame(rafId); { const pb = document.getElementById('playbtn'); if (pb) pb.classList.remove('on'); } if (typeof pvMark === 'function' && document.querySelector('.lrow.pvrow')) pvMark(); if (S.trayLater) { S.trayLater = false; setTimeout(() => { if (!S.playing && typeof renderTray === 'function') renderTray(); else S.trayLater = true; }, 0); } }  // the list redraw the poll held back while playing (tray.js refreshTray)
const TR_B = $('#trB');
$('#playbtn').onclick = () => play(); // Live: Play restarts from the play point; Stop stops
$('#stopbtn').onclick = () => stop();

