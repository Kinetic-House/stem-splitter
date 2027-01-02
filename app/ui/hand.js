'use strict';
// ---------- Setting a song by hand (Andy, Dec 20 grill, "build it" 22:43 UTC) ----------
// Every Check song he hasn't checked yet starts from scratch, the way he sets a clip in Live:
// 1. it opens playing as recorded (Warp off), the tempo box empty, Bar 1 parked on the first Drums or Tonal sound, and
//    nothing of Scan's (its tempo, Bar 1 and warp markers are still kept on the server for the score);
// 2. he taps, then sets the tempo (one whole-number tempo per song: the one most of it plays at) and the feel;
//    the grid STAYS at that tempo while he warps (Live); his markers' own tempo is only a grey hint ("markers: 136.8");
// 3. he drops Bar 1 on its hit: the grid moves with it, nothing is rebuilt;
// 4. he warps from Bar 1 on: drags markers onto beats, or highlights a stretch > right-click > Quantize (every beat / bar /
//    hit), which keeps his markers and fills the rest; free-time intros before Bar 1 are left alone;
// 5. Next saves his answer (tempo, Bar 1, markers) and the song stays unset.
// The grid is held at his tempo by two hidden end markers, one on the first sample and one on the last; they are the app's
// own (sent as auto_mk, so they never count as his) and make the saved map's tempo, first to last, exactly his.
// The "By hand" button (next to Warp) starts the same thing outside Check.
S.hand = null;  // { rel, bpm: his whole-number tempo (null until he taps), guess: the grid's tempo until then }
S.handSongs = new Set((() => { try { return JSON.parse(localStorage.getItem('stemapp.handSongs') || '[]'); } catch (x) { return []; } })());
const handKeep = () => localStorage.setItem('stemapp.handSongs', JSON.stringify([...S.handSongs].slice(-500)));
// his tempo per song, so a reopened song keeps it whatever the saved map says
S.handBpm = (() => { try { return JSON.parse(localStorage.getItem('stemapp.handBpm') || '{}'); } catch (x) { return {}; } })();
function handBpmKeep(rel, bpm) { S.handBpm[rel] = bpm; const k = Object.keys(S.handBpm); if (k.length > 500) delete S.handBpm[k[0]]; try { localStorage.setItem('stemapp.handBpm', JSON.stringify(S.handBpm)); } catch (x) { /* full: the map's tempo is used */ } }
const handOn = () => !!(S.hand && S.hand.rel === S.song && S.warp && S.warp.length);
const handDur = () => (S.full && S.full.dur) || 0;
const hR3 = (x) => Math.round(x * 1000) / 1000;
const hR2 = (x) => Math.round(x * 100) / 100;  // a tempo: to the hundredth (Andy 23:28 Dec 26: "88.23")
// the two hidden end markers (never Bar 1): on the first sample or the last
const handEdge = (m) => { const d = handDur(); return !!d && m[0] !== 0 && (Math.abs(m[1]) < 1e-4 || Math.abs(m[1] - d) < 1e-3); };
const handMine = (w) => (w || []).filter((m) => !handEdge(m));
// the grid's tempo: his, or (until he taps) the tempo the song opened at
const handGridBpm = () => (S.hand && (S.hand.bpm || S.hand.guess)) || 120;
// the tempo his own markers give, from Bar 1 on (null with fewer than two): the grey hint
function handTempoOf(w) {
  const k = w.findIndex((m) => m[0] === 0), p = k >= 0 ? w.slice(k) : w; if (p.length < 2) return null;
  const a = p[0], z = p[p.length - 1]; return wpMainTempo(p) || 60 * (z[0] - a[0]) / ((z[1] - a[1]) || 1e-9);
}
// puts the end markers back where his tempo says (top of every draw and save): before his first marker and after his
// last, the song plays straight at his tempo
function handFix() {
  if (!handOn()) return; const dur = handDur(); if (!dur) return;
  const w = handMine(S.warp); if (!w.length) return;
  const k = handGridBpm() / 60, a = w[0], z = w[w.length - 1], h0 = a[0] - k * a[1];
  if (a[1] > 0.05) w.unshift([hR3(h0), 0]);
  // past his last marker the song plays on as recorded (Andy 01:07 Dec 21: "at bar 62 the whole play line slows down":
  // the end was pinned to a straight line from Bar 1, so everything after his last marker was squeezed or stretched)
  if (z[1] < dur - 0.05) w.push([hR3(z[0] + k * (dur - z[1])), +dur.toFixed(4)]);
  if (w.length !== S.warp.length || w.some((m, i) => m[0] !== S.warp[i][0] || m[1] !== S.warp[i][1])) S.warp = w;
}
// where Bar 1 is parked on a fresh start: the first Drums or Tonal sound (the stems' first sound, else the first hit)
function handFirstSound() {
  // Andy 01:58 Dec 21: Scan's Bar 1 guess = md_beat_this's first 1 where Drums or Tonal plays (sent as suggested)
  const sg = S.info && S.info.suggested && S.info.suggested.t; if (sg != null && isFinite(sg)) return hR3(+sg);
  const st = ((S.info && S.info.stems) || []).filter((s) => (s.tag === 'drm' || s.tag === 'ton') && !s.silent && s.first_sound != null);
  let t = st.length ? Math.min(...st.map((s) => +s.first_sound)) : null;
  const hl = hitList();
  if (t == null) t = (S.info.drum_hits || [])[0] ?? hl[0] ?? Math.max(0, secAt(tFirstSoundBeat()));
  const nh = hl.reduce((b, h) => (Math.abs(h - t) < Math.abs(b - t) ? h : b), Infinity);  // onto its hit, if one is that near
  return hR3(Math.abs(nh - t) < 0.1 ? nh : t);
}
// a start from scratch: Bar 1 on the first sound, no other marker, tempo empty, playing as recorded
function handFresh() {
  if (!S.song || !S.warp || !handDur()) return;
  const guess = hR2(tempoNow()), b1 = handFirstSound();
  S.hand = { rel: S.song, bpm: null, guess }; S.handSongs.add(S.song); handKeep();
  S.warp = [[0, b1]]; handFix(); S.wmulti = []; S.edit.markers = true; S.edit.drop = b1;
  if (typeof tapWarpOff === 'function') tapWarpOff();  // as recorded; Set to N (or Enter on the tempo) turns Warp back on
}
// a tempo from Tap, the tempo list or a drag: the grid's tempo, to the hundredth (Andy 23:28 Dec 26: tempos like 88.23;
// Andy 23:33 Dec 26: "the app can scan decimals", so Scan's picks keep theirs; Tap gives whole numbers); his markers stay put
function handSetTempo(bpm, quiet) {
  if (!handOn() || !(bpm > 0)) return; bpm = hR2(bpm); if (!quiet) partUndo(); if (S.hand.bpm && S.hand.bpm0 == null) S.hand.bpm0 = S.hand.bpm;  // the tempo before his first change (handStale)
  S.hand.bpm = bpm; handBpmKeep(S.song, bpm); S.edit.markers = true; S.dirty = true; S.warp = handMine(S.warp); handFix();
  handWarpOn();
  buildTrack(); draw(); updateHdr(); if (typeof rlBar === 'function' && typeof railsOn === 'function' && railsOn()) rlBar();
  if (!quiet) toast(`Grid at ${wpBpmTxt(bpm)} BPM`, 2500, 'Your warp markers stay where they are.');
}
// Andy 19:01 Dec 24 ("adjust the tempo by single digits but keep the bar 1 on the bar its at so we can see the song line
// up", 19:05: "by clicking and holding tempo box and dragging up or down"): dragging the tempo box moves the grid 1 BPM down / up from Bar 1, which stays on its hit. To see the song as recorded against a
// straight grid, the warp markers after Bar 1 go on the first nudge (⌘Z brings them back); Q warps it again once it
// lines up. One drag is one undo step. Andy 23:28 Dec 26 ("shift drag the tempo to adjust finely"): fine = 0.01 BPM a step;
// a plain step goes to the next whole number (88.23 -> 89 / 88).
function handNudge(d, fresh, fine) {
  if (!handOn()) return false;
  const cur = handGridBpm(), bpm = Math.max(30, Math.min(250, fine ? hR2(cur + d * 0.01) : d > 0 ? Math.floor(cur + 1e-6) + d : Math.ceil(cur - 1e-6) + d));
  if (fresh) partUndo();
  const cleared = S.warp.filter((m) => m[0] !== 0 && !handEdge(m)).length;  // before Bar 1 too: those were pinned at the old tempo (Andy 03:51 UTC Jan 2 2027)
  if (cleared) { S.warp = S.warp.filter((m) => m[0] === 0); handQKeep(new Set()); }
  handSetTempo(bpm, true);
  toast(`Grid at ${wpBpmTxt(bpm)} BPM`, 2000, cleared ? `Bar 1 stays put. ${cleared} warp marker${cleared === 1 ? '' : 's'} cleared so you hear and see it straight (⌘Z brings them back). Q warps it once it lines up.` : 'Bar 1 stays put. Keep dragging until the hits sit on the grid lines.');
  return true;
}
// Andy 01:24 Dec 21 ("show scan tempo"): instead of tapping, pick Scan's tempo or the usual slips of it (half, double,
// 2/3, 3/2 for swung notes counted as beats); a pick sets the grid from Bar 1 like a tap. To the hundredth (Andy 23:33 Dec 26), 40-250, no repeats.
// Andy's grill Dec 23: the picks are tempo + time signature pairs (edit.js tsPairs), Scan's own pair first.
function handPicks() {
  const g = S.hand && S.hand.guess; if (!(g > 0)) return [];
  return tsPairs(g, scanTime()).map((o, i) => ({ ...o, i, bpm: hR2(o.bpm) }));
}
// a pair picked in Check: the time first (the triplet grid for 12/8 / 6/8), then the grid's tempo
async function handPickPair(o) { if (o.time !== timeNow()) await tsTime(o.time); handSetTempo(o.bpm); }
// Andy 04:45 Dec 21 ("allow me to also pick other tempos from other parts of song the scan finds"): the tempos Scan's beats
// hold for 8 bars or more in a part of the song, other than the song's main one (The Song Is Over: intro ~91, band ~103).
// [{bpm (to the hundredth), t0, t1 (seconds), label "91 · 0:00-0:58"}], in song order; one per tempo (3% apart), longest kept.
const hMSS = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
function handPartTempos(beats, main) {
  const b = beats || (S.info && S.info.beats) || []; if (b.length < 40) return [];
  const runs = []; let cur = null;  // a bar's tempo = 8 beats from its first beat; a run ends where a bar is 5% off the run's tempo
  for (let i = 0; i + 8 < b.length; i += 4) { const bpm = 480 / ((b[i + 8] - b[i]) || 1e-9);
    if (cur && Math.abs(bpm / cur.bpm - 1) <= 0.05) { cur.n++; cur.sum += bpm; cur.bpm = cur.sum / cur.n; cur.i1 = i + 4; }
    else { cur = { i0: i, i1: i + 4, n: 1, sum: bpm, bpm }; runs.push(cur); } }
  const out = [];
  for (const r of runs.filter((x) => x.n >= 8)) {  // 8 bars or more
    const bpm = 60 * (r.i1 - r.i0) / ((b[Math.min(r.i1, b.length - 1)] - b[r.i0]) || 1e-9), same = out.find((o) => Math.abs(o.bpm / bpm - 1) <= 0.03);
    if (same) { if (r.n > same.n) Object.assign(same, { bpm, n: r.n, t0: b[r.i0], t1: b[Math.min(r.i1, b.length - 1)] }); continue; }
    out.push({ bpm, n: r.n, t0: b[r.i0], t1: b[Math.min(r.i1, b.length - 1)] }); }
  return out.map((o) => ({ ...o, bpm: hR2(o.bpm) })).filter((o) => !(main > 0) || Math.abs(o.bpm / main - 1) > 0.03)
    .sort((x, y) => x.t0 - y.t0).map((o) => ({ ...o, label: `${wpBpmTxt(o.bpm)} · ${hMSS(o.t0)}-${hMSS(o.t1)}` }));
}
// Andy 09:46 UTC Dec 28 ("Build it": he tapped 167 on a song made at 164, and every regrid squeezed in beats): when Scan's
// beats sit on one straight line all song (a click or a machine), the song's exact tempo, else null. Allowed: 9 of 10 beats
// within 30 ms of the line, and no 16 beats in a row off it by more. A whole number when the beats can't tell it from one.
const STEADY_MS = 30;
function steadyTempo(beats) {
  const b = (beats || (S.info && S.info.beats) || []).slice().sort((x, y) => x - y); if (b.length < 48) return null;
  const mid = (a) => { const q = a.slice().sort((x, y) => x - y); return q.length % 2 ? q[q.length >> 1] : (q[q.length / 2 - 1] + q[q.length / 2]) / 2; };
  const line = (i) => { const n = i.length, mx = i.reduce((a, k) => a + N[k], 0) / n, my = i.reduce((a, k) => a + b[k], 0) / n; let u = 0, v = 0;
    for (const k of i) { u += (N[k] - mx) * (b[k] - my); v += (N[k] - mx) ** 2; } return [u / v, my - u / v * mx]; };
  const all = b.map((_, i) => i); let g = mid(b.slice(1).map((t, i) => t - b[i])), c = 0, N = [];
  if (!(g > 0)) return null;
  for (let r = 0; r < 2; r++) { N = [0]; for (let i = 1; i < b.length; i++) N.push(N[i - 1] + Math.max(0, Math.round((b[i] - b[i - 1]) / g))); [g, c] = line(all); }  // a beat Scan missed still counts
  const off = () => b.map((t, i) => t - (g * N[i] + c)), o = off(), m = mid(o), on = all.filter((i) => Math.abs(o[i] - m) < 0.05); if (on.length < 0.8 * b.length) return null;
  [g, c] = line(on); const e = off(), lim = STEADY_MS / 1000, part = {}; if (!(g > 0) || e.filter((x) => Math.abs(x) <= lim).length < 0.9 * b.length) return null;
  e.forEach((x, i) => { const k = Math.floor(N[i] / 16); (part[k] = part[k] || []).push(x); });
  if (Object.values(part).some((p) => p.length >= 6 && Math.abs(mid(p)) > lim)) return null;
  const bpm = 60 / g, w = Math.round(bpm); return Math.abs(bpm / w - 1) * (b[b.length - 1] - b[0]) < 0.03 ? w : hR2(bpm);
}
// that tempo when he taps close to it (within 3%), also counted at half or double time
function steadyNear(bpm) { const t = steadyTempo(); return t ? [1, 2, 0.5].map((k) => hR2(t * k)).find((x) => Math.abs(bpm / x - 1) <= 0.03) || null : null; }
// Andy 01:38 Dec 21: "the grid and click should just be 1 tempo per song", the audio stretching between markers: once
// he has a tempo, a song he sets by hand plays warped (Warp off plays as recorded, so the click followed his markers)
function handWarpOn() {
  if (!handOn() || !S.hand.bpm) return; S.tapWarp = false;
  if (S.warpOff && typeof toggleWarp === 'function') toggleWarp();
}
// Andy 18:28 UTC Dec 29 ("some of the bpm and grids are wrong allow to change them there"): a round that asks only his parts
// opens with the warp left alone; his first grid change (tempo, Bar 1, a warp marker, Warp) turns by hand on, so the grid
// goes where he puts it, nothing is saved before the last Enter, and his parts follow the music (song.js warpFollow).
// Andy 03:15 UTC Dec 30 (Little More Baby: his 359 markers became 19 loose ones): on a Set song Regrid was left for the
// server, which rebuilt the grid by its older 30 ms rule, and a tempo tried on threw Q's markers away at Set. whole = he
// pressed Q, Warp or Regrid: a Set song then goes by hand too, at the tempo he is trying on, else the one saved with it.
// A tempo tried on at half or double (over 10% away) still goes the old way: every part and loop is recounted there.
function handWake(whole) {
  // Andy Dec 31 (Neighborhood #1: "i just set where the beat 1 should be but the q didnt work"): Scan's own warp markers, not saved
  // yet, counted as his, so Q kept every one at its old beat. A new 1, Q, Warp or Regrid now takes the song by hand with
  // all of them as ticks, which Q clears.
  const sw = whole && !handOn() && S.song && S.info && S.infoRel === S.song && S.warp && S.warp.length && !S.tf && !isLocked() && typeof scanWarp === 'function' && scanWarp(S.info);
  if (sw && (sw.markers || []).length > 2 && sw.bpm > 0) {
    const was = S.handBpm[S.song]; handAsSaved(); Object.assign(S.hand, { woke: true, scanned: true, keptWas: was, bpm: hR2(sw.bpm), ofMap: false });
    handQKeep(new Set(sw.markers.map((m) => m[1]))); return; }
  if (whole === true && !handOn() && S.song && S.info && S.infoRel === S.song && S.warp && S.warp.length && isSet() && !isLocked()) {
    const o = S.tf || null, k = o ? o.mult / tfBase().mult : 1; if (Math.abs(k - 1) > 0.1 || ['tempo', 'half', 'double'].some((x) => S.edit[x])) return;
    const t = o ? tfBpm(o) : 0, m = /^tempo \S+ by Andy \(([\d.]+);/.exec(S.info.tempo_note || ''), was = S.handBpm[S.song]; if (o) tfClear();
    handAsSaved(); S.hand.woke = true; S.hand.keptWas = was;
    const bpm = t || (!was && m && Math.abs(+m[1] / S.hand.guess - 1) < 0.1 ? +m[1] : 0); if (bpm > 0) { S.hand.bpm = hR2(bpm); S.hand.ofMap = false; if (t) handBpmKeep(S.song, S.hand.bpm); }
    return; }
  if (handOn() || !S.song || !S.info || S.infoRel !== S.song || !S.warp || !S.warp.length || isLocked() || !(typeof tPartsAgain === 'function' && tPartsAgain())) return;
  handAsSaved(); S.hand.woke = true; S.hand.keptWas = S.handBpm[S.song];
}
// Andy 02:57 UTC Jan 2 2027 (Blue Condition, a Set song: "deleted all the warp markers and tried to change the tempo to see how
// the waveform looks against the grid but its not realtime"): outside Check a new tempo was only tried on, and the picture waited
// 1.5 s after the last step. A tempo drag (and any tempo once he has edited the markers) now takes any song by hand from the
// tempo on screen, so the waveform moves against the grid at once. Nothing is saved until Set; ⌘Z or Revert goes back.
function handLive() {
  if (handOn() || S.tf || !S.song || !S.info || S.infoRel !== S.song || !S.warp || !S.warp.length || !handDur() || isLocked() || ['tempo', 'half', 'double'].some((x) => S.edit[x])) return false;
  const bpm = hR2(tempoNow()); if (!(bpm > 0)) return false;
  partUndo();  // before by hand starts, so one ⌘Z puts all of it back
  const was = S.handBpm[S.song]; handAsSaved(); Object.assign(S.hand, { woke: true, keptWas: was, bpm, guess: bpm, ofMap: false }); return true;
}
// undone back to before that first change: the warp is left alone again
function handSleep() { if (!S.hand || !S.hand.woke) return; const k = S.hand.keptWas; if (k) handBpmKeep(S.song, k); else delete S.handBpm[S.song]; S.hand = null; }
// his saved tempo, Bar 1 and markers, ready to change by hand
function handAsSaved() {
  const p = S.warp, a = p[0], z = p[p.length - 1], ed = p.length > 1 && (handEdgeAt(a) || handEdgeAt(z));
  const bpm = p.length > 1 ? hR2(60 * (z[0] - a[0]) / ((z[1] - a[1]) || 1e-9)) : hR2(tempoNow());
  // the tempo this browser kept follows the saved map's octave (Andy 04:12 UTC Dec 28: songs switched to double time for him)
  let kept = S.handBpm[S.song]; const oct = kept && p.length > 1 && bpm > 0 ? Math.round(Math.log2(bpm / kept)) : 0; if (oct) handBpmKeep(S.song, kept = hR2(kept * 2 ** oct));
  S.hand = { rel: S.song, bpm: kept || (ed ? bpm : hR2(tempoNow())), guess: kept || bpm, ofMap: !kept }; handHisTempo(); handWarpOn();
}
// opening a song: one he is setting by hand reopens as he left it; an unchecked Check song starts from scratch
function handOpen() {
  S.hand = null; if (S.tapWarp && typeof tapWarpBack === 'function') tapWarpBack();  // Warp went off for the last song's tap: back on
  if (!S.song || !S.warp) return;
  if (typeof tPartsAgain === 'function' && tPartsAgain()) return;  // only his parts are asked: the warp stays out of it until he changes it (handWake)
  if (S.handSongs.has(S.song) || reviewing()) return handAsSaved();  // a review round shows his saved answer, never a fresh start
  if (learnActive() && !isSet() && !testDone(S.song) && !(typeof tPartsOnly === 'function' && (tPartsOnly() || tChordsOnly()))) {  /* a Parts test keeps his checked warp (Dec 22) */ handFresh(); if (HAND_SCAN_FIRST && typeof inTestRun === 'function' && inTestRun(S.song)) handScanDone(); }
}
// no tempo kept in this browser: the one he saved with the song (the grid's note, engine.andy_tempo), not the map's average
// speed, which is off on songs that change tempo. Again when the note arrives (song.js), a moment after the song opens.
function handHisTempo() {
  const h = S.hand, m = /^tempo \S+ by Andy \(([\d.]+);/.exec((S.info && S.info.tempo_note) || ''), t = m ? +m[1] : 0;
  if (!h || !h.ofMap || h.rel !== S.song || S.dirty || !(t > 0) || Math.round(Math.log2(h.guess / t))) return false;
  const was = h.bpm; h.bpm = h.guess = t; h.ofMap = false; return was !== t;
}
// Andy 21:43-21:44 Chicago Dec 20 ("just check the beat 1 and auto warping is correct ... for the test songs"): a test
// song opens with Scan's work done: the grid at Scan's tempo, the 1 on Scan's guess, the whole song warped by Q. He
// fixes only what's wrong; any fix counts against Scan (a new tempo or a moved 1), untouched = Scan was right.
var HAND_SCAN_FIRST = true;  // false = test songs start from scratch too (the by-hand test turns it off)
function handScanDone(tries = 0, noQ = false) {  // noQ: tempo and Bar 1 only, no warp markers (he lines up the 1s himself: grids.js)
  if (!handOn() || !(S.hand.guess > 0)) return;
  if (!hitList().length || !(S.info && S.info.hits)) {  // the hits come with the song's beats, a moment after it opens
    const rel = S.song; if (tries < 40) setTimeout(() => { if (S.song === rel && S.hand && !S.hand.scan) handScanDone(tries + 1, noQ); }, 250); return;
  }
  const sg = S.info.suggested && S.info.suggested.t, b1 = S.warp.find((m) => m[0] === 0);  // the 1 on Scan's guess (it may come late too)
  if (sg != null && b1 && Math.abs(b1[1] - sg) > 5e-4) { S.warp = S.warp.map((m) => (m[0] === 0 ? [0, hR3(+sg)] : m)); S.edit.drop = hR3(+sg); }
  S.hand.bpm = S.hand.guess; S.hand.scan = true; handBpmKeep(S.song, S.hand.bpm); handFix(); handWarpOn();
  if (!noQ) quantizeWhole(wholeKind());  // Next saves it as his answer: unchanged = Scan was right
  buildTrack(); draw(); updateHdr();
}
const handEdgeAt = (m) => { const d = handDur(); return m[0] !== 0 && (Math.abs(m[1]) < 1e-4 || (!!d && Math.abs(m[1] - d) < 1e-3)); };
// the save: his markers as they are, nothing rebuilt; the end markers are the app's own
function handEdit(edit) {
  if (!handOn()) return edit; handFix();
  delete edit.regrid; delete edit.rebuild; delete edit.anchor; delete edit.tempo; delete edit.half; delete edit.double; delete edit.tempoMult;
  if (S.hand.bpm && !(S.hand.scanned && S.hand.bpm === hR2(S.info.mark.scan_warp.bpm))) edit.hand_bpm = S.hand.bpm;  // Scan's own tempo kept: its beats stay as heard
  if (S.hand.answers && S.hand.answers.length) edit.flag_answers = S.hand.answers;  // his answers on the orange flags (Andy 18:12 Dec 21) // his tapped tempo: the song's beat grid on the server, outranking the file name's BPM
  edit.markers = S.warp; const t = S.warp.filter(handEdge).map((m) => m[1]); if (t.length) edit.auto_mk = (edit.auto_mk || []).concat(t);
  return edit;
}
// the grey hint by the tempo: what his markers add up to
function handHint() {
  if (!handOn()) return ''; const t = handTempoOf(handMine(S.warp));
  return t ? `markers: ${(Math.round(t * 10) / 10).toFixed(1)}` : '';
}
// the picked marker's own stretch: "137.4 BPM here" (from the marker before it)
function handSegTxt(k) {
  if (!handOn() || !S.warp[k] || k < 1 || handEdge(S.warp[k]) || handEdge(S.warp[k - 1])) return '';
  const a = S.warp[k - 1], b = S.warp[k], bpm = 60 * (b[0] - a[0]) / ((b[1] - a[1]) || 1e-9);
  return ` · ${(Math.round(bpm * 10) / 10).toFixed(1)} BPM here`;
}
// dropping Bar 1 by hand: only its own marker moves; the grid moves with it, nothing is rebuilt
function handMove1(t) {
  const k = S.warp.findIndex((m) => m[0] === 0); if (k < 0) return;
  if (!(t > 0.01 && t < handDur() - 0.01)) return;
  // Andy 2026-12-22 "let it pass": Bar 1 may cross warp markers; the ones it crosses (and any within 10 ms of the new 1)
  // go, the rest keep their beats. One ⌘Z brings them back.
  const mine = handMine(S.warp), t0 = mine.find((m) => m[0] === 0)[1], a = Math.min(t0, t) - 0.01, b = Math.max(t0, t) + 0.01;
  const kept = mine.filter((m) => m[0] !== 0 && !(m[1] > a && m[1] < b)), n = mine.length - 1 - kept.length;
  partUndo(); S.warp = kept.concat([[0, hR3(t)]]).sort((x, y) => x[1] - y[1]); handFix();
  if (n) toast(`Bar 1 moved past ${n} warp marker${n > 1 ? 's' : ''}: removed`, 2500, '⌘Z brings them back.');
  S.edit.markers = true; S.edit.drop = hR3(t); S.dirty = true; S.sel = 'w' + S.warp.findIndex((m) => m[0] === 0);
  if (S.hand.scanned && S.hand.bpm) return quantizeWhole(wholeKind());  // Scan's warp was counted from the old 1: again from his
  buildTrack(); draw(); updateHdr();
}
// ---------- Quantize (Andy 22:33-22:42 Dec 20): highlight a stretch > right-click > Quantize > every beat / bar / hit.
// Each grid spot in the stretch (from Bar 1 on) gets a warp marker on the hit nearest it, if one is within a 16th; his
// own markers stay, and spots next to one are left to it. Hits are the Drums stem's, or the low Tonal stem's where no
// drums play. "Every hit" follows the feel: 16ths on Straight, triplets on Shuffle / Triplet. ⌘U repeats the last pick.
const HQUANT = { beat: 'Every beat', bar: 'Every bar', hit: 'Every hit' };
// triplets: a 12/8 or 6/8 song, an old Shuffle / Triplet feel, or a swinging Groove name on the drums (Dec 23)
function swungNow() { const f = (typeof tfCur === 'function' && tfCur().feel) || 'straight'; if (f === 'swung' || f === 'slow128' || S.triplet) return true;
  const sw = ['Shuffle', 'Half-time shuffle', 'Swing']; try { return typeof barStem === 'function' && barStem('drm').list().some((c) => sw.includes(c.n)); } catch (x) { return false; } }
function quantStep(kind) {
  if (kind === 'bar') return typeof waltzOn === 'function' && waltzOn() ? 3 : barLen(); if (kind === 'beat') return 1;  // a waltz: every waltz bar (3 beats)
  return swungNow() ? 1 / 3 : 0.25;
}
// Quantize's own markers (thin ticks, Andy's card 23:07 Dec 20), by their audio time, kept per song
S.handQ = (() => { try { return JSON.parse(localStorage.getItem('stemapp.handQ') || '{}'); } catch (x) { return {}; } })();
const handQSet = () => new Set(S.handQ[S.song] || []);
function handQKeep(set) { S.handQ[S.song] = [...set]; const k = Object.keys(S.handQ); if (k.length > 300) delete S.handQ[k[0]]; try { localStorage.setItem('stemapp.handQ', JSON.stringify(S.handQ)); } catch (x) { /* full: ticks show as tabs */ } }
const handThin = (m) => (S.handQ[S.song] || []).some((t) => Math.abs(t - m[1]) < 5e-4);
function handUnthin(t) { const q = handQSet(); for (const x of q) if (Math.abs(x - t) < 5e-4) q.delete(x); handQKeep(q); }
const handHidden = (m) => handOn() && handEdge(m);
// Andy's card 05:1x Dec 21 (The Song Is Over: the piano intro's "hits" are every loose piano note, so Q grabbed the wrong
// ones): where the Drums stem is quiet (no drum hit within 2 s), Q lines beats up to Scan's tracked beats, each moved onto a
// hit only when one sits within 30 ms of it. Where the drums play, Q uses the hits as before.
function quantHits() {
  const I = S.info, hits = hitList(), drm = ((I && I.hits && I.hits.drm) || []).slice().sort((a, b) => a - b), bt = (I && I.beats) || [];
  if (!drm.length || bt.length < 8) return hits;
  const near = (arr, t, w) => { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] < t) lo = m + 1; else hi = m; }
    const c = [arr[lo - 1], arr[lo]].filter((x) => x != null && Math.abs(x - t) <= w).sort((p, q) => Math.abs(p - t) - Math.abs(q - t)); return c.length ? c[0] : null; };
  const quiet = (t) => near(drm, t, 2) == null;
  return hits.filter((t) => !quiet(t)).concat(bt.filter(quiet).map((t) => { const h = near(hits, t, 0.03); return h == null ? t : h; })).sort((a, b) => a - b);
}
// Andy's card 05:28 Dec 21 (The Song Is Over: a 5-bar fill Scan never marked put the band's 1 on 39.4): a right-click on a
// warp marker > "This is a 1" moves it to the nearest bar line, renumbering every bar after it, and Q's markers in the bar
// before it come off so that bar takes up the difference (what he did by hand). The marker becomes his own.
function handThisIsOne(k) {
  if (!handOn() || !S.warp || !S.warp[k]) return; const bl = barLen(), m = S.warp[k], B = m[0], T = Math.round(B / bl) * bl, t0 = m[1];
  const d = hR3(T - B), s0 = T - bl; partUndo();
  // Andy 06:40 Dec 21: "the grid fixes from there": Q's ticks from the bar before on are cleared and Q runs again from that
  // bar's 1 (his own tabs stay, shifted with the bars after). Andy 07:43 Dec 21 ("stretch the last hit so the bar is 4/4"):
  // a short (3-beat) or long (5-beat) bar keeps its beats at their own speed and only its LAST beat is stretched (or
  // squeezed) up to his 1; the warp strip marks that beat (handStretches).
  let w = S.warp.filter((x) => !(x[0] !== 0 && x[0] > s0 + 1e-6 && handThin(x) && Math.abs(x[1] - t0) > 1e-6));
  w = w.map((x) => (x[0] !== 0 && x[1] >= t0 - 1e-6 ? [hR3(x[0] + d), x[1]] : x)).filter((x) => x[1] >= t0 - 1e-6 || x[0] < T - 1e-6);
  S.warp = w; handUnthin(t0); handFix();
  if (S.hand.bpm) quantize('beat', [Math.max(0, s0), beatAt(handDur()) - 0.01], true, HAND_THIN);
  S.edit.markers = true; S.dirty = true; buildTrack(); draw(); updateHdr();
  toast(`Bar ${Math.round(T / bl) + 1} starts here`, 3000, (d > 0 ? 'The bar before is short: its last beat is stretched. ' : d < 0 ? 'The bar before is long: its last beat is squeezed. ' : '') + 'The bars after it were warped again from your 1. ⌘Z undoes it.');
}
// Andy 07:43 Dec 21: "mark the stretch something in warp bar": a beat between two warp markers that plays much slower or
// faster than his tempo (a short or long bar's last beat after This is a 1). Fills have no markers inside, so they don't show.
function handStretches() {
  if (!handOn() || !S.hand.bpm || !S.warp) return []; const spb = 60 / S.hand.bpm, out = [];
  for (let i = 1; i < S.warp.length; i++) { const a = S.warp[i - 1], b = S.warp[i], g = b[0] - a[0]; if (g <= 0 || g > 2.01 || handEdge(a) || handEdge(b)) continue;
    const r = (b[1] - a[1]) / g / spb; if (r < 0.7) out.push({ b0: a[0], b1: b[0], kind: 'Stretched' }); else if (r > 1.4) out.push({ b0: a[0], b1: b[0], kind: 'Squeezed' }); }
  return out;
}
// Andy 18:10 Dec 21 (grill, "never, just ask me in checks to refine the scan"): Q never adds, drops or stretches a beat to
// reach a 1 Scan heard; it keeps counting at his tempo. Where Scan's 1s start landing a beat or more off his bar lines (2 in
// a row, after they agreed), the first of them gets an orange "Scan hears a 1 here" flag, and he says who's right
// (Enter = his count, 1 = Scan's). Each disagreement gets one flag, not one per bar. Returns seconds of Scan's 1s.
function handClashes() {
  const downs = (S.info && S.info.downs) || [], w = S.warp, bl = barLen(); if (!w || downs.length < 4 || w.length < 3) return [];
  if (S._hcl && S._hcl.w === w && S._hcl.d === downs) return S._hcl.l;
  const pts = w.map((m) => [m[0], m[1]]), s0 = pts[0][1], s1 = pts[pts.length - 1][1], out = []; let good = false, bad = [], flagged = false;
  for (const d of downs) { if (d < s0 + 0.01 || d > s1) continue;
    const b = wpInterp(d, pts, 1, 0), r = b - bl * Math.round(b / bl);
    if (Math.abs(r) < 0.35) { good = true; bad = []; flagged = false; continue; }
    if (!good || flagged) continue;
    bad.push(d); if (bad.length >= 2) { out.push(bad[0]); flagged = true; bad = []; } }
  S._hcl = { w, d: downs, l: out }; return out;
}
// Andy's pickup grill 20:03-20:11 Dec 21 ("if a song starts with a drums, tonal or vocal pickup, can we make the pickup
// to the grid?"): music before Bar 1 that keeps time (any length; Isn't She Lovely's 6-bar drum intro too) is lined up.
// A pickup (up to 2 bars) gets one marker on its first note, on the nearest 16th (pickups can start on the "and" or the
// "e"), and stretches evenly into Bar 1; only if its other hits then sit more than PICK_CLOSE off a 1/32 line is each one
// lined up to its nearest 1/32. The hits are the Drums stem's, else Tonal's, else Vocals' (a sung count-in): mixing them
// made grace notes and sung syllables add markers his one drag didn't need (Barry White, 20:2x). Music before Bar 1 longer than a pickup is
// counted back on Scan's beats, one marker a beat (Q every beat; between his own markers there too), since it can run a little faster or slower than his
// tempo (Slut's intro is 9% quicker), and its first note is pinned to its 16th. His own markers there win.
const PICK_CLOSE = 0.025;
// Andy Dec 22: music before Bar 1 can be slower or faster than the song, so its length is counted in the beats Scan heard
// there; fewer than 2 heard beats (free time, one note): at his tempo. The same count as pickup.lead_beats (tests/test_pickup.py).
function pickupBeats(f, b1, beats, spb) { if (b1 <= f) return 0;
  const bt = (beats || []).map(Number).sort((a, b) => a - b), inside = bt.filter((t) => t > f + 0.02 && t < b1 - 0.02);
  if (inside.length < 2 || bt.length < 2) return (b1 - f) / spb;
  const at = (t) => { if (t <= bt[0]) return (t - bt[0]) / (bt[1] - bt[0]); const n = bt.length; if (t >= bt[n - 1]) return n - 1 + (t - bt[n - 1]) / (bt[n - 1] - bt[n - 2]);
    let i = 0; while (bt[i + 1] < t) i++; return i + (t - bt[i]) / (bt[i + 1] - bt[i]); };
  return at(b1) - at(f); }
function handPickupMarks(mine) {
  const I = S.info, one = (mine || []).find((m) => m[0] === 0); if (!I || !I.hits || !one) return [];
  const his = mine.filter((m) => m[0] < 0 && !handThin(m)).map((m) => m[0]);  // his own markers before Bar 1 stay; a short pickup he marked is his
  const b1 = one[1], spb = 60 / handGridBpm(), H = I.hits, pre = (l) => (l || []).map(Number).filter((t) => t > 0.02 && t < b1 - 0.05).sort((a, b) => a - b);
  const raw = PICKUP.stems.map((k) => (k === 'drm' ? I.drm_all || H.drm : H[k])).map(pre).find((l) => l.length >= PICKUP.minHits) || [];  // pickup.py  // a stem needs 3+ hits there: 1-2 stray drum hits (Heartbreaker 7.62 s) don't beat a sung pickup  // every drum onset (drm_all): the pattern-only list drops a fill
  const hits = []; for (const t of raw) if (!hits.length || t - hits[hits.length - 1] > 0.03) hits.push(t);
  if (!hits.length) return [];
  const f = hits[0], near = (t, w) => hits.reduce((c, h) => (Math.abs(h - t) <= w && (c == null || Math.abs(h - t) < Math.abs(c - t)) ? h : c), null);
  const isPick = pickupBeats(f, b1, I.beats, spb) <= PICKUP.bars * 4 + PICKUP.slack;  // pickup.py, in its own heard beats (Andy Dec 22)
  if (isPick && his.length) return [];
  if (!isPick) {  // longer than a pickup: an Intro, counted back one beat per beat Scan heard there
    // Andy 02:28 UTC Dec 26: music before Bar 1 longer than 4 beats is an Intro and is WARPED TO THE SONG'S ONE TEMPO,
    // whatever speed it was played at (was: left as recorded when free time or 5%+ off his tempo)
    const bt = ((I.beats || []).map(Number)).filter((t) => t >= f - 0.1 && t < b1 - 0.3 * spb).sort((a, b) => a - b), iv = bt.slice(1).map((t, i) => t - bt[i]).concat(bt.length ? [b1 - bt[bt.length - 1]] : []);
    if (iv.length < 4) {  // Scan heard almost no beats there (a held chord, free time): its first note lands at the song's tempo
      if (his.length) return [];
      const B = Math.round(4 * (f - b1) / spb) / 4; return B < -1e-6 ? [[B, hR3(f)]] : [];
    }
    const mean = iv.reduce((a, b) => a + b, 0) / iv.length;
    const out = []; let k = 0;
    for (let i = bt.length - 1; i >= 0; i--) { k++; const h = near(bt[i], 0.125 * mean);  /* an 8th of a beat: Scan's beats in Isn't She Lovely's drum intro ran 37-53 ms late */ out.unshift([-k, hR3(h == null ? bt[i] : h)]); }
    if (his.length) return out.filter((m) => !his.some((x) => Math.abs(x - m[0]) < 0.5));  // Andy 20:4x (Isn't She Lovely): fill the beats between his markers, like Q after Bar 1
    if (f < bt[0] - 0.05) { const B = -k + Math.round(4 * (f - bt[0]) / mean) / 4; if (B < -k - 1e-6) out.unshift([B, hR3(f)]); }
    return out;
  }
  let Bf = Math.round(4 * (f - b1) / spb) / 4; if (Bf > -0.25) Bf = -0.25;
  const at = (h) => Bf + (h - f) * (0 - Bf) / (b1 - f), off = (h) => { const x = at(h); return Math.abs(x - Math.round(8 * x) / 8) * (b1 - f) / -Bf; };  // seconds, at the pickup's stretched speed
  const out = [[Bf, hR3(f)]];
  if (hits.slice(1).every((h) => off(h) <= PICK_CLOSE)) return out;
  let last = Bf;
  for (const h of hits.slice(1)) { const B = Math.round(8 * at(h)) / 8; if (B <= last + 1e-6 || B > -0.125 + 1e-6) continue; out.push([B, hR3(h)]); last = B; }
  return out;
}
// ---------- Fewest warp markers (Andy's grill 01:40-01:52 UTC Dec 26, "use as little warp markers as necessary"):
// Q / Regrid still find a hit for every beat, then keep a marker only where the song needs one. A marker stretches the
// whole stretch back to the marker before it evenly, so every beat's hit in between is checked after that stretch: if
// all land within THIN_MS of their beats, none of them needs a marker. Where they don't, the marker goes on the beat
// furthest off (any beat, not only a 1) and both halves are checked again (Douglas-Peucker). One stray hit on its own
// (a pushed snare, a flam: the beats either side land fine) gets no marker if it's within LONE_MS; 2+ beats in a row off do.
// Only markers that are candidates (Q's new ones, or Q's thin ticks for "Use fewer warp markers") can go; his own,
// Bar 1, pickup 16ths (part beats) and the hidden end markers always stay. The last candidate before a fixed marker's
// gap at either end of the song stays too, since past it the song runs straight at his tempo.
const THIN_MS = 5, LONE_MS = 15;  // a lone stray hit is let off only up to LONE_MS (Andy's card: "stays up to ~15 ms off")
var HAND_THIN = true;  // false = Q and Regrid put a marker on every beat's hit as before (the older by-hand checks turn it off)
// Andy Dec 26 (How Soon Is Now: a steady 95.52, but the drums wobble ~20 ms around the beat, so pinning every hit took
// 248 markers): Q follows the band's AVERAGE timing. Each candidate's time is first replaced by a straight line through
// the hits within THIN_AVG beats either side (same side of Bar 1), read at its beat; the 5 ms rule then runs on that.
// Markers go only where the band itself pushes or drags; each hit keeps the drummer's feel (38 markers on that song).
const THIN_AVG = 8;
const PHRASE_BEATS = 16;  // every 4 bars from Bar 1 is pinned tight
// Andy 20:12 UTC Dec 26 ("A, but can we add these others as options? maybe make a warp button that drop down its options"):
// the Warp button in the song bar warps the whole song with the picked way; its ▾ picks the way (remembered app-wide).
const WARP_MODES = { pin: { avg: 0, name: 'Lock every hit', tip: 'Every drum hit on its beat. Without drums, the Tonal hits.' },
  bars1: { avg: 4, name: 'Follow the band, 1 bar', tip: 'Fewer markers. Hits can sit a little off.' },
  bars2: { avg: 8, name: 'Follow the band, 2 bars', tip: 'Fewest markers. Each hit keeps the drummer\'s feel.' } };
// Andy Dec 31 ("use the drums stem hits to warp in", then "yes very goood" to six songs warped so): a plain Warp / Q / Regrid locks every hit
// (it averaged over 2 bars since Dec 26); a pick in ▾ warps once that way, not remembered
let warpPick = null; try { localStorage.removeItem('stemapp.warpMode'); } catch (x) { /* nothing kept */ }
const warpMode = () => warpPick && WARP_MODES[warpPick] ? warpPick : 'pin';
const warpAvg = () => WARP_MODES[warpMode()].avg;
function warpNow() { handWake(true);  // the Warp button: Q's markers come off and the whole song is warped again from Bar 1 the picked way
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); if (!S.warp) return;
  if (handOn()) return handRegrid(false);
  quantizeWhole(wholeKind()); }
function warpCounts() {  // Andy 20:21 Dec 26 "can the options also show how many warp markers we would add": what each way would add from Bar 1, nothing changed
  if (!S.warp || !handDur()) return {}; const was = S.warp, out = {};
  try { if (handOn()) S.warp = S.warp.filter((m) => m[0] === 0 || (!handThin(m) && !handEdge(m)));  // as Warp starts: Q's ticks off, his own markers stay
    for (const [k, v] of Object.entries(WARP_MODES)) out[k] = quantize('beat', [0, beatAt(handDur()) - 0.01], true, true, { avg: v.avg }); } catch (x) { /* menu shows no counts */ }
  S.warp = was; return out; }
function warpMenu(e) {
  const cnt = warpCounts(), num = (k) => cnt[k] == null ? '' : ` <span class="mut">· ${cnt[k]} marker${cnt[k] === 1 ? '' : 's'}</span>`;
  const cur = 'pin', items = [['Warp the whole song', null]].concat(Object.entries(WARP_MODES).map(([k, v]) => [`${ic(k === cur ? 'dot' : 'circle', 12)} ${v.name}${num(k)}<span class="mut" style="display:block;margin-left:18px;font-size:11px">${v.tip}</span>`,
    () => { warpPick = k; try { warpNow(); } finally { warpPick = null; } }]));
  showCtx(items, e); }
function thinSmooth(pts, canGo, avg) {
  const on = pts.filter((m) => Math.abs(m[0] - Math.round(m[0])) < 1e-6 && !handEdgeAt(m));
  return pts.map((m) => { if (!canGo(m) || !avg) return m;
    const nb = on.filter((x) => Math.abs(x[0] - m[0]) <= avg && (x[0] < 0) === (m[0] < 0)); if (nb.length < 3) return m;
    const n = nb.length, mb = nb.reduce((a, x) => a + x[0], 0) / n, mt = nb.reduce((a, x) => a + x[1], 0) / n;
    const sxx = nb.reduce((a, x) => a + (x[0] - mb) ** 2, 0), sxy = nb.reduce((a, x) => a + (x[0] - mb) * (x[1] - mt), 0);
    const c = m.slice(); c[1] = Math.round((mt + (sxx ? sxy / sxx : 0) * (m[0] - mb)) * 1000) / 1000; return c; });
}
// Every hit on its beat (scanwarp.py _lock, the same rules; tests/test_scanwarp.py runs both). Every marker is a hit where it was played,
// never an average. A beat nobody plays on (soft) gets none; only in 16 beats or more without a hit does Scan's average time hold every 8th
// beat. A hit more than LOCK_LONE off the line between the hits beside it is a push or a fill: another Drums hit (alt) on that line
// takes its place, or it gets no marker. Then the fewest markers that keep every hit within THIN_MS, or within LOCK_LOOSE where one
// less keeps the playback from jerking.
const LOCK_LONE = 0.04, LOCK_LOOSE = 0.012, LOCK_JERK = 0.05, LOCK_QUIET = 16, LOCK_STEEP = 0.14, LOCK_LOOSER = 0.02;
function lockMarks(list, cand, soft, alt) {
  const pts = list.slice().sort((p, q) => p[0] - q[0]), whole = (m) => Math.abs(m[0] - Math.round(m[0])) < 1e-6;
  const canGo = (m) => cand(m) && whole(m) && m[0] !== 0 && !handEdgeAt(m), isSoft = (m) => canGo(m) && !!soft && soft.has(m[0]);
  const sm = soft && soft.size ? thinSmooth(pts, canGo, THIN_AVG) : pts, hard = pts.filter((m) => !isSoft(m)).map((m) => m[0]);
  let P = []; pts.forEach((m, k) => { const c = m.slice(); c.go = canGo(m);
    if (isSoft(m)) { let i = 0; while (i < hard.length && hard[i] <= m[0]) i++; const a = i ? hard[i - 1] : null, z = i < hard.length ? hard[i] : null;
      if (Math.round(m[0]) % 8 || Math.min(a == null ? LOCK_QUIET : m[0] - a, z == null ? LOCK_QUIET : z - m[0]) < 4 || (z == null ? pts[pts.length - 1][0] : z) - (a == null ? pts[0][0] : a) < LOCK_QUIET) return;
      c[1] = sm[k][1]; }
    P.push(c); });
  P = P.filter((p, i) => !p.go || ((i === 0 || p[1] > P[i - 1][1] + 0.001) && (i === P.length - 1 || p[1] < P[i + 1][1] - 0.001)));
  const line = (i, j, k) => P[i][1] + (P[k][1] - P[i][1]) * (P[j][0] - P[i][0]) / (P[k][0] - P[i][0]);
  const turn = (j) => [[j - 1, j - 3], [j + 1, j + 3]].some(([i, k]) => k >= 0 && k < P.length && Math.abs(P[j][1] - line(i, j, k)) <= LOCK_LONE / 2);  // the band goes to another speed here: it stays
  for (let n = 2 * P.length; n > 0; n--) { let w = -1, e = LOCK_LONE;  // the furthest lone hit first
    for (let j = 1; j < P.length - 1; j++) if (P[j].go && P[j + 1][0] - P[j - 1][0] <= 8 && !turn(j)) { const d = Math.abs(P[j][1] - line(j - 1, j, j + 1)); if (d > e) { e = d; w = j; } }
    if (w < 0) break; const at = line(w - 1, w, w + 1); let h = null; for (const t of alt || []) if (Math.abs(t - at) <= 0.01 && (h == null || Math.abs(t - at) < Math.abs(h - at))) h = t;
    if (h == null) P.splice(w, 1); else P[w][1] = Math.round(h * 1000) / 1000; }
  if (P.length < 3) return P;
  const keep = new Set([0, P.length - 1]); P.forEach((p, i) => { if (!p.go) keep.add(i); });
  const ends = [...keep].sort((a, b) => a - b), todo = ends.slice(1).map((z, i) => [ends[i], z]);
  while (todo.length) { const [a, z] = todo.pop(); let w = -1, e = THIN_MS / 1000 + 1e-9; for (let i = a + 1; i < z; i++) { const d = Math.abs(P[i][1] - line(a, i, z)); if (d > e) { e = d; w = i; } }
    if (w >= 0) { keep.add(w); todo.push([a, w], [w, z]); } }
  const K = [...keep].sort((a, b) => a - b), speed = (a, z) => (P[z][1] - P[a][1]) / (P[z][0] - P[a][0]);
  for (const [most, loose, lone] of [[LOCK_JERK, LOCK_LOOSE, 0], [LOCK_STEEP, LOCK_LOOSER, 0], [LOCK_STEEP, LOCK_LOOSER, 1]]) for (;;) { const jerk = [];  // the worst jerk first; one that could be heard may cost a little more, or the one pushed hit that causes it
    for (let n = 1; n < K.length - 1; n++) if (P[K[n]].go) jerk.push([Math.abs(speed(K[n], K[n + 1]) / speed(K[n - 1], K[n]) - 1), n]);
    jerk.sort((x, y) => y[0] - x[0] || x[1] - y[1]);
    const hit = jerk.find(([j, n]) => { if (j <= most) return false; let off = 0; for (let i = K[n - 1] + 1; i < K[n + 1]; i++) if (Math.abs(P[i][1] - line(K[n - 1], i, K[n + 1])) > loose + 1e-9) off++; return off <= lone; });
    if (!hit) break; K.splice(hit[1], 1); }
  return K.map((i) => P[i]);
}
function thinMarks(list, cand, tolMs, avg, soft) {  // soft: beats with no hit under them (a Set)
  const tol = (tolMs == null ? THIN_MS : tolMs) / 1000;
  // Andy 20:38 Dec 26 ("tighten the first downbeat of every 16 beats … Shook Me bar 9 should be as tight as possible"): the 1 of
  // bars 5, 9, 13 … (every 16 beats from Bar 1) keeps a marker right on its own hit, never averaged; the rest follows the band
  const canGo = (m) => cand(m) && Math.abs(m[0] - Math.round(m[0])) < 1e-6 && m[0] !== 0 && !handEdgeAt(m) && !(m[0] > 0 && Math.round(m[0]) % PHRASE_BEATS === 0 && !(soft && soft.has(m[0])));  // Dec 30: in a stop (Ballroom Blitz 1:29) there is no hit to be tight on, and the pin jerked the tempo 14 BPM
  const pts = thinSmooth(list.slice().sort((p, q) => p[0] - q[0]), canGo, avg == null ? THIN_AVG : avg);  // candidates come back as copies at the band's average time
  // the average can carry a beat past a marker that stays (his, close by): that beat is dropped, never his
  for (let i = 0, last = null; i < pts.length; i++) if (!canGo(pts[i])) last = pts[i]; else { const next = pts.slice(i + 1).find((x) => !canGo(x));
    if ((last && pts[i][1] <= last[1] + 0.001) || (next && pts[i][1] >= next[1] - 0.001)) pts.splice(i--, 1); }
  const keep = new Set();
  const dp = (seg) => {  // seg[0] and seg[last] stay; returns the inner ones kept
    if (seg.length < 3) return;
    const a = seg[0], z = seg[seg.length - 1], k = (z[1] - a[1]) / ((z[0] - a[0]) || 1e-9);
    const err = seg.map((m, i) => (i === 0 || i === seg.length - 1 ? 0 : Math.abs(m[1] - (a[1] + (m[0] - a[0]) * k))));
    const off = err.map((e) => e > tol); let wi = -1;
    for (let i = 1; i < seg.length - 1; i++) if (off[i] && (off[i - 1] || off[i + 1] || err[i] > LONE_MS / 1000) && (wi < 0 || err[i] > err[wi])) wi = i;  // a lone stray hit within LONE_MS doesn't count
    if (wi < 0) return;
    keep.add(seg[wi]); dp(seg.slice(0, wi + 1)); dp(seg.slice(wi));
  };
  let run = [], last = null;  // the candidates since the last marker that must stay
  for (const m of pts) {
    if (canGo(m)) { run.push(m); continue; }
    keep.add(m); if (last) dp([last, ...run, m]); else if (run.length) { keep.add(run[0]); dp([...run, m]); }
    run = []; last = m;
  }
  if (run.length) { const z = run[run.length - 1]; keep.add(z); if (last) dp([last, ...run]); else { keep.add(run[0]); dp(run); } }
  return pts.filter((m) => keep.has(m));
}
// Dec 28 (tools/warp_score.py, his checked songs): walking from hit to hit, Q lost or gained a beat on 46 of 117 songs (an
// offbeat hit near the guess is enough, and the bars after it stay shifted). Scan's listener keeps the count instead: from
// Bar 1, or from each of his own markers, its beats are numbered one by one and each goes on the hit under it. The same
// count as app/scanwarp.py _count. A stretch is walked the old way when the listener can't be used there: no beat of its
// own under the marker it starts from, another number of beats than his next marker says, or not his tempo (half, 3:2).
const COUNT_SNAP = 0.04;  // s: scanwarp.SNAP
function handCount(bt, from, mine, end, g, gAt) {  // -> { at: beat number -> seconds, held(B): the listener has the count at B } or null
  if (bt.length < 8 || g < 1) return null;
  const at = new Map(), spans = [], starts = [from, ...mine.filter((m) => m[0] > from[0] + 1e-6)].filter((m) => Math.abs(m[0] - Math.round(m[0])) < 1e-6);
  starts.forEach((m, k) => {
    const next = starts[k + 1], spb = gAt(m[1]); let i = 0; for (let j = 1; j < bt.length; j++) if (Math.abs(bt[j] - m[1]) < Math.abs(bt[i] - m[1])) i = j;
    if (Math.abs(bt[i] - m[1]) > 0.25 * spb) return;
    const got = []; let B = Math.round(m[0]), last = bt[i];
    for (let j = i + 1; j < bt.length && (!next || bt[j] < next[1] + 0.25 * spb); j++) {
      const n = Math.round((bt[j] - last) / gAt(last)); if (n < 1) continue; B += n; last = bt[j]; got.push([B, bt[j]]); }
    if (got.length < 4 && !next) return;
    if (next && B !== Math.round(next[0])) return;  // he counts this stretch differently: his way
    const near = bt.slice(Math.max(0, i - 4), i + Math.max(got.length, 4) + 1), gaps = near.slice(1).map((t, q) => t - near[q]).sort((x, y) => x - y);
    if (Math.abs(gaps[gaps.length >> 1] / spb - 1) > 0.15) return;  // the listener isn't at his tempo here
    got.forEach((x) => at.set(x[0], x[1])); spans.push([m[0], next ? next[0] : Math.min(end, B)]); });
  return spans.length ? { at, held: (B) => spans.some(([a, z]) => B > a && B <= z + 1e-6) } : null;
}
function quantize(kind, range, quiet, thin, dry) { if (!dry) { handWake(true); handWarpOn(); }  // dry {avg}: only count the markers it would add (Warp ▾)  // quiet: part of another step (one ⌘Z, its own toast); thin: only the markers needed (Q, Regrid)
  const sr = range || S.selRange; if (dry && (!S.warp || !sr || (handOn() && !S.hand.bpm))) return 0;
  if (!S.warp || !sr || !(sr[1] - sr[0] > 0.01)) return toast('Highlight a stretch first', 3000, 'Then right-click it > Quantize, or press Q for the whole song.');
  if (handOn() && !S.hand.bpm) return toast('Tap the tempo first (T)', 3000, 'Quantize pulls hits onto your grid, so it needs your tempo.');
  if (!dry) S.quantLast = kind; const g = quantStep(kind), win = 0.25 * 60 / handGridBpm(), hits = quantHits();
  if (!hits.length) return dry ? 0 : toast('No hits heard in this song yet.');
  const mine = handMine(S.warp), keep = mine.map((m) => m[0]), add = [], soft = new Set(), played = hitList().slice().sort((a, b) => a - b);  // soft: beats nobody plays on; quantHits() fills quiet spots with Scan's own beats, which aren't hits
  // Andy 05:17 Dec 21 "make drum fills not get warped and land on the original song's down beat": no markers inside a fill
  // (Scan's guesses and his), so it plays as the drummer played it; the 1 after it is pinned to the grid like any beat
  const fs = typeof fillsNow === 'function' ? fillsNow() : [], gone = fs.filter((f) => f.removed && f.t), over = (a, z) => gone.some((f) => a < +f.t[1] && z > +f.t[0]);
  const fl = fs.filter((f) => !f.removed && f.t).concat((S.info && S.info.fills_all) || []).map((f) => [+f.t[0], +f.t[1]]).filter(([a, z]) => z > a && !over(a, z));  // every fill Scan hears (Andy 05:20), less any he deleted
  // walk the stretch in order, each spot guessed from the last hit found, so a song drifting off the grid is followed
  const b0 = Math.max(0, Math.ceil((sr[0] - 1e-6) / g) * g);  // free-time intros before Bar 1 are left alone
  const before = mine.filter((m) => m[0] <= b0).pop(); let prev = before ? [before[0], before[1]] : [b0, secAt(b0)];
  // Andy 16:39 Dec 21 (Sealand, no snare, steady 8ths): the beat length Q follows could creep up a 16th at a time until each
  // beat took 3 eighths of audio, and every beat after his 1 came out "Squeezed". The beat length now stays within 15% of
  // his tempo, a hit that would make a beat play under 0.75x or over 1.33x is skipped, and where Scan heard a beat the hit
  // on Scan's beat wins over an off-beat one (with 8ths everywhere Q drifted onto the "and"s).
  // Andy 19:3x Dec 21 (My Boy: a 68 opening, then 90; all set at 90): where Scan hears 8+ bars at a really different speed
  // (3%+ off his tempo, not a half/double reading), Q follows that speed there, so it doesn't add beats that aren't played
  const main = 60 / handGridBpm(), runs = handTempoRuns(((S.info && S.info.beats) || []).slice().sort((a, b) => a - b))
    .filter((r) => { const q = r.bpm * main / 60; return Math.abs(q - 1) > 0.03 && q > 0.6 && q < 1.6; });
  const gAt = (sec) => { const r = runs.find((x) => sec >= x.t0 - 0.05 && sec < x.t1); return r ? 60 / r.bpm : main; };
  let grid = gAt(prev[1]); const clampSpb = (x) => Math.min(1.15 * grid, Math.max(grid / 1.15, x)); let spb = grid, prevHis = !!before && !handThin(before);
  const sbt = ((S.info && S.info.beats) || []).slice().sort((a, b) => a - b);
  const nearIn = (arr, x, w) => { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] < x) lo = m + 1; else hi = m; }
    const c = [arr[lo - 1], arr[lo]].filter((h) => h != null).sort((p, q) => Math.abs(p - x) - Math.abs(q - x))[0]; return c != null && Math.abs(c - x) <= w ? c : null; };
  // Andy 20:12 + 20:50 Dec 27 ("i set the beat 1 and then q grids those pdpdp beats"; Never Leave bar 53.5): on a finder's
  // beats (grids.js, one per Scan beat) Q counts them from Bar 1, or from his last marker, and pins each beat on the next
  // one: no 16th window, no speed limit, so a band dragging hard (1.5x a beat at 2:37) still lands
  const GB = typeof gridHits === 'function' ? gridHits() : null, gbAt = (t) => GB.reduce((a, x, i) => (Math.abs(x - t) < Math.abs(GB[a] - t) ? i : a), 0);
  let gA = GB && GB.length ? [prev[0], gbAt(prev[1])] : null;
  const cnt = GB ? null : handCount(sbt, prev, mine, sr[1], g, gAt);  // each beat's own time where Scan's listener keeps the count
  for (let b = b0; b <= sr[1] + 1e-6; b += g) {
    const B = hR3(Math.round(b / g) * g), own = mine.find((m) => Math.abs(m[0] - B) < 1e-6);
    if (gA) { if (own) { gA = [own[0], gbAt(own[1])]; continue; }
      if (B === 0 || keep.some((x) => Math.abs(x - B) < Math.min(g, 1) / 2 - 1e-6) || Math.abs(B - Math.round(B)) > 1e-6) continue;
      const t = GB[gA[1] + Math.round(B - gA[0])]; if (t != null && (!add.length || t > add[add.length - 1][1])) add.push([B, hR3(t)]); continue; }
    if (cnt && !own && cnt.held(B)) { const t = cnt.at.get(B); if (t == null || B === 0 || keep.some((x) => Math.abs(x - B) < Math.min(g, 1) / 2 - 1e-6)) continue;
      if (fl.some(([a, z]) => t > a + 0.03 && t < z - 0.03)) continue;  // inside a drum fill: it plays as recorded
      const h = nearIn(hits, t, COUNT_SNAP); if (nearIn(played, t, COUNT_SNAP) == null) soft.add(B); prev = [B, h == null ? t : h]; prevHis = false; grid = gAt(prev[1]); spb = grid; add.push([B, hR3(prev[1])]); continue; }
    { const G = gAt(prev[1]); if (Math.abs(G - grid) > 1e-9) { grid = G; spb = G; } }  // a stretch Scan hears at its own speed starts or ends
    if (own) { prev = [own[0], own[1]]; prevHis = !handThin(own); grid = gAt(own[1]); spb = grid; continue; }  // each marker already there starts the guess afresh at his tempo
    if (B === 0 || keep.some((x) => Math.abs(x - B) < Math.min(g, 1) / 2 - 1e-6)) continue;  // his markers stay
    const t = prev[1] + (B - prev[0]) * spb; if (fl.some(([a, z]) => t > a + 0.03 && t < z - 0.03)) continue;  // inside a drum fill: it plays as recorded
    // Andy 18:10 Dec 21: the 1 after a fill is counted at his tempo like any beat (no pin to Scan's 1); a clash gets a flag
    let lo = 0, hi = hits.length; while (lo < hi) { const m = (lo + hi) >> 1; if (hits[m] < t) lo = m + 1; else hi = m; }
    let c = [hits[lo - 1], hits[lo]].filter((h) => h != null).sort((p, q) => Math.abs(p - t) - Math.abs(q - t))[0];
    if (c == null || Math.abs(c - t) > win) continue;  // no hit within a 16th: that spot is skipped
    // a beat Scan heard within half a beat, with a hit right on it and on Scan's 2 beats before it (a steady stretch), wins:
    // Q comes back off the "and"s after a loose breakdown. Not right after one of his own markers that disagrees with Scan.
    if (Math.abs(B - Math.round(B)) < 1e-6) { const sb = nearIn(sbt, t, 0.5 * spb), i = sb == null ? -1 : sbt.indexOf(sb);
      const onIt = (k) => k >= 0 && nearIn(hits, sbt[k], 0.04) != null, hisOff = prevHis && nearIn(sbt, prev[1], win) == null;
      if (i >= 2 && onIt(i) && onIt(i - 1) && onIt(i - 2) && !hisOff) c = nearIn(hits, sb, 0.04); }
    const rr = (c - prev[1]) / (B - prev[0]) / grid; if (B - prev[0] <= 2.01 && (rr < 0.75 || rr > 1.33)) continue;
    if (B - prev[0] >= 0.99) spb = clampSpb(0.5 * spb + 0.5 * (c - prev[1]) / (B - prev[0]));
    add.push([B, hR3(c)]); prev = [B, c]; prevHis = false;
  }
  if (sr[0] <= 1e-6 && handOn()) add.push(...handPickupMarks(mine).filter((m) => !keep.some((x) => Math.abs(x - m[0]) < 1e-6)));  // the music before Bar 1 (pickup or longer)
  // in order on both sides (beats and seconds), so no stretch runs backwards; a new marker crossing one of his loses
  const all = mine.map((m) => [m[0], m[1], 1]).concat(add.map((m) => [m[0], m[1], 0])).sort((p, q) => p[0] - q[0]), out = [];
  for (const m of all) { const late = () => out.length && m[1] <= out[out.length - 1][1] + 0.01; while (m[2] && late() && !out[out.length - 1][2]) out.pop(); if (!late()) out.push(m); }
  const dense = out.filter((m) => !m[2]).length, avg = dry ? dry.avg : warpAvg(), outT = !thin ? out : avg || GB ? thinMarks(out, (m) => !m[2], null, avg, soft) : lockMarks(out, (m) => !m[2], soft, (S.info && S.info.drm_all) || []);  // a finder's beats aren't hits: each stays pinned as before
  if (thin) { out.length = 0; out.push(...outT); }
  const n = out.filter((m) => !m[2]).length; if (dry) return n;
  if (!n) return quiet ? 0 : toast(`${HQUANT[kind]}: nothing to add`, 3000, 'No hit sits within a 16th of a beat there, or your markers already cover it.');
  if (!quiet) partUndo(); S.warp = out.map((m) => [m[0], m[1]]); if (handOn()) { handFix(); const q = handQSet(); out.forEach((m) => { if (!m[2]) q.add(m[1]); }); handQKeep(q); }
  S.edit.markers = true; S.dirty = true; if (quiet) return n; buildTrack(); draw(); updateHdr();
  if (thin) return toast(`Lined up with ${n} warp marker${n > 1 ? 's' : ''} · ${WARP_MODES[warpMode()].name}`, 3000, `${warpAvg() ? `Only where the band drifts more than ${THIN_MS} ms off the beat on average` : 'Every hit on its beat'} (a marker on every beat would be ${dense}). Warp ▾ picks the way. ⌘Z undoes it.`);
  toast(`Quantized: ${n} warp marker${n > 1 ? 's' : ''} added (${HQUANT[kind].toLowerCase()})`, 3000, '⌘Z undoes it. ⌘U repeats it on another stretch.');
}
// the markers saved with the song, once his Bar 1 or tempo is no longer the saved one (none otherwise)
function handStale() {
  const sv = S.info && S.info.warp && S.info.warp.markers; if (!handOn() || !S.hand.bpm || !sv || sv.length < 3) return [];
  const one = S.warp.find((m) => m[0] === 0), was = sv.find((m) => m[0] === 0); if (!one || !was) return [];
  if (Math.abs(one[1] - was[1]) < 5e-4 && (S.hand.bpm0 == null || S.hand.bpm === S.hand.bpm0)) return [];
  return S.warp.filter((m) => m[0] !== 0 && sv.some((x) => Math.abs(x[1] - m[1]) < 5e-4));
}
// Q / Shift-Q on the warp step: the whole song from Bar 1, every beat / every bar (Andy's card 23:06 Dec 20)
// Andy 04:57 Dec 21 ("i chose 101 and regrid from this 1" and the intro stayed off): by hand the grid is his, so Regrid
// used to do nothing. Now it warps the whole song again onto his grid from the 1: Quantize's ticks are cleared and Q runs
// from Bar 1 at his tempo (his own tabs stay; "drop my markers" clears those too).
function handRegrid(clean) {
  if (!handOn() || !S.warp) return; if (!S.hand.bpm) return toast('Set the tempo first', 3000, 'Pick one from the tempo box, or Tap (T).');
  partUndo(); S.warp = handRebeat(S.warp.filter((m) => m[0] === 0 || (!clean && !handThin(m) && !handEdge(m)))); handQKeep(new Set()); handFix();
  quantizeWhole(wholeKind());
}
// Andy 01:11 Dec 27 ("regrid ... its showing 102 after the tempo on the toolbar says 97", You Ain't Right): the markers a
// regrid keeps stay on their hits, but their beat numbers were counted at the old tempo (beat 395 at 4:29 pinned the song
// to 102). Each one is counted again on the straight grid at his tempo from Bar 1 (nearest beat); two on one beat keep the closer.
// Dec 30: a straight count is beats off by the end of a song that drifts (Little More Baby at 88: 2 beats by 6:54), so where
// Scan's listener is at his tempo its own beats are counted instead. -> seconds -> beat number (with its fraction), or null
function handHeardCount(one) {
  const b = ((S.info && S.info.beats) || []).slice().sort((x, y) => x - y), spb = 60 / S.hand.bpm; if (b.length < 16) return null;
  const gaps = b.slice(1).map((t, i) => t - b[i]).sort((x, y) => x - y), g = gaps[gaps.length >> 1]; if (!(g > 0) || Math.abs(g / spb - 1) > 0.15) return null;
  const N = [0]; for (let i = 1; i < b.length; i++) N.push(N[i - 1] + Math.max(1, Math.round((b[i] - b[i - 1]) / g)));
  const at = (t) => { if (t < b[0] - 0.5 * g || t > b[b.length - 1] + 0.5 * g) return null; let i = 0; while (i < b.length - 2 && b[i + 1] <= t) i++;
    return N[i] + (t - b[i]) * (N[i + 1] - N[i]) / (b[i + 1] - b[i]); };
  const n1 = at(one); return n1 == null || Math.abs(n1 - Math.round(n1)) > 0.25 ? null : (t) => { const n = at(t); return n == null ? null : n - Math.round(n1); };
}
function handRebeat(w) {
  const one = w.find((m) => m[0] === 0); if (!one || !S.hand || !S.hand.bpm) return w;
  const k = S.hand.bpm / 60, by = new Map(), heard = handHeardCount(one[1]);
  for (const m of w) { if (m[0] === 0) continue; const h = heard && heard(m[1]), x = h == null ? (m[1] - one[1]) * k : h, b = Math.round(x); if (b === 0) continue;
    const was = by.get(b); if (!was || Math.abs(x - b) < was.off) by.set(b, { m: [b, m[1]], off: Math.abs(x - b) }); }
  return [one, ...[...by.values()].map((o) => o.m)].sort((p, r) => p[0] - r[0]);
}
// Andy's grill 17:11-17:16 UTC Dec 27: a drumless song whose beat wanders (server's "loose") is warped with a marker on
// every bar, following the guitar; every other song keeps Q's fewest markers (2-bar averaging)
const wholeKind = () => (S.info && S.info.loose && !(typeof gridHits === 'function' && gridHits()) ? 'bar' : 'beat');  // on PLPDP's beats Q follows every one of them (Andy 20:12: "i set the beat 1 and then q grids those pdpdp beats")
function quantizeWhole(kind) { if (!S.warp || !handDur()) return; handWake(true);
  // Andy 03:51 UTC Jan 2 2027 (Tuesday Afternoon, a Set song: "i set the beat one where it should be but why didnt the q work?"):
  // the markers saved with the song filled every beat, so Q said "nothing to add". Once he moves Bar 1 or picks another tempo
  // they were counted from the wrong place, so Q drops them and warps from his Bar 1. Markers he placed since opening stay.
  const old = handStale(); if (old.length) { partUndo(); S.warp = S.warp.filter((m) => !old.includes(m)); handFix(); }
  // Q starts afresh from Bar 1: its own ticks go first (they were counted from where the 1 was then), his markers stay
  if (handOn() && S.hand.bpm && HAND_THIN && kind === 'beat' && quantHits().length && S.warp.some((m) => m[0] !== 0 && handThin(m))) { partUndo(); S.warp = S.warp.filter((m) => m[0] === 0 || !handThin(m)); handFix(); }
  quantize(kind, [0, beatAt(handDur()) - 0.01], false, HAND_THIN && kind === 'beat'); }  // Q (every beat) = fewest markers; ⇧Q every bar as before
// Andy's card 01:51 Dec 26: songs warped before keep their markers; right-click a warp marker > "Use fewer warp markers"
// thins Q's own markers (thin ticks) the same way. His own markers and Bar 1 stay; ⌘Z undoes it.
function thinWarpItem() {
  if (!S.warp || !(S.handQ[S.song] || []).length) return null;
  const now = S.warp.filter((m) => !handEdgeAt(m)), thinned = thinMarks(now, handThin, null, warpAvg()), gone = now.length - thinned.length;
  if (gone < 1) return null;
  return [`Use fewer warp markers (${now.length - 1} → ${thinned.length - 1})`, () => {
    if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); partUndo();
    const q = handQSet(), was = now.filter(handThin), kept = thinned.filter((m) => !now.includes(m) || handThin(m));  // copies = Q's markers moved to the band's average
    for (const m of was) for (const x of q) if (Math.abs(x - m[1]) < 5e-4) q.delete(x);
    kept.forEach((m) => q.add(m[1])); handQKeep(q);
    S.warp = thinned.concat(S.warp.filter(handEdgeAt)).sort((p, r) => p[0] - r[0]); S.wmulti = []; handFix();
    S.edit.markers = true; S.dirty = true; buildTrack(); draw(); updateHdr();
    toast(`${gone} warp marker${gone > 1 ? 's' : ''} removed`, 3000, `Kept only where the band drifts more than ${THIN_MS} ms off the beat on average. ⌘Z undoes it.`); }];
}
// (the orange off-grid bar line and Next's "bars still off" ask were removed: Andy 18:52 Dec 21, they flagged in-between
// notes Q never moves; the stretch % along the waveform's bottom shows the warping instead)
// Andy 19:01 Dec 21: a small label on the ruler where the band really changes: "Speeds up · 108", "Slows down · 92"
// (8+ bars of Scan's beats at a tempo 3%+ off the run before), "Half-time" / "Double time" (4+ bars with the snare on 3,
// or on the "and"s, where the song's backbeat is on 2 and 4), and "Back to 100" / "Normal time" where it returns.
// For information only: nothing is re-warped.
function handTempoRuns(b) {
  const runs = []; let cur = null;
  for (let i = 0; i + 8 < b.length; i += 4) { const bpm = 480 / ((b[i + 8] - b[i]) || 1e-9);
    if (cur && Math.abs(bpm / cur.bpm - 1) <= 0.05) { cur.n++; cur.sum += bpm; cur.bpm = cur.sum / cur.n; cur.i1 = i + 4; }
    else { cur = { i0: i, i1: i + 4, n: 1, sum: bpm, bpm }; runs.push(cur); } }
  return runs.filter((r) => r.n >= 8).map((r) => ({ t0: b[r.i0], t1: b[Math.min(r.i1 + 4, b.length - 1)], bpm: 60 * (r.i1 - r.i0) / ((b[Math.min(r.i1, b.length - 1)] - b[r.i0]) || 1e-9) }));
}
function handFeelBars(sn) {  // each bar on his grid: 'back' (snare on 2 and 4), 'half' (on 3 only), 'dbl' (on the "and"s), or null
  const bars = new Map();
  for (const t of sn) { const x = beatAt(t); if (!(x >= 0)) continue; const n = Math.floor(x / 4 + 1e-9), p = x - 4 * n, r = p - Math.round(p);
    const c = bars.get(n) || { b24: 0, b3: 0, and: 0 }; if (Math.abs(r) <= 0.15) { const k = ((Math.round(p) % 4) + 4) % 4; if (k === 1 || k === 3) c.b24++; else if (k === 2) c.b3++; }
    else if (Math.abs(Math.abs(r) - 0.5) <= 0.12) c.and++; bars.set(n, c); }
  const out = new Map(); for (const [n, c] of bars) out.set(n, c.b24 >= 1 && c.b24 >= c.and ? 'back' : c.b3 >= 1 && !c.b24 ? 'half' : c.and >= 2 && c.and > c.b24 ? 'dbl' : null);
  return out;
}
function handChanges() {
  const I = S.info; if (!I || !S.warp || !S.warp.length) return [];
  const key = [S.warp, I.beats, I.snares, S.hand && S.hand.bpm].map((x) => x && (x.length || x)).join('|') + S.warp.map((m) => m[1]).join();
  if (S._hch && S._hch.k === key) return S._hch.l;
  const out = [], main = (handOn() && S.hand.bpm) || null, tr = handTempoRuns(I.beats || []);
  let prev = main || (tr[0] && tr[0].bpm);
  for (const r of tr) { const q = r.bpm / prev; if (Math.abs(q - 1) <= 0.03) continue;
    const t = Math.abs(q - 2) < 0.12 ? 'Double time' : Math.abs(q - 0.5) < 0.03 ? 'Half-time' : main && Math.abs(r.bpm / main - 1) <= 0.03 ? `Back to ${Math.round(main)}` : `${q > 1 ? 'Speeds up' : 'Slows down'} · ${Math.round(r.bpm)}`;
    out.push({ b: beatAt(r.t0), t }); prev = r.bpm; }
  const fb = handFeelBars(I.snares || []), kinds = [...fb.values()].filter(Boolean), cnt = (k) => kinds.filter((x) => x === k).length;
  if (kinds.length >= 8 && cnt('back') >= kinds.length / 2) {
    const ns = [...fb.keys()].sort((a, b) => a - b); let run = null, inRun = false; const NAME = { half: 'Half-time', dbl: 'Double time' };
    const close = () => { if (run && run.n >= 4) { out.push({ b: run.a * 4, t: NAME[run.k] }); inRun = run; } run = null; };
    for (const n of ns) { const k = fb.get(n); if (!k) continue;
      if (k === 'back') { close(); if (inRun && n > inRun.z) { out.push({ b: n * 4, t: 'Normal time' }); inRun = false; } continue; }
      if (run && run.k === k && n - run.z <= 2) { run.z = n; run.n++; } else { close(); run = { k, a: n, z: n, n: 1 }; } }
    close(); }
  const l = out.filter((o) => o.b > 0.5).sort((a, b) => a.b - b.b); S._hch = { k: key, l }; return l;
}
function quantMenuItems(sr) { return Object.entries(HQUANT).map(([k, v]) => [`Quantize: ${v.toLowerCase()}${S.quantLast === k ? ' (⌘U)' : ''}`, () => quantize(k, sr)]); }
// Andy's grill Dec 21 09:27 ("guesses + flag unsure spots"; his own songs too, card 09:44): once the tempo is set, the bars
// Scan is unsure of get a small orange flag over their number (engine.unsure_spots: drums coming in, the 1 after a fill,
// a bar where Scan's 1s hold 3 or 5 beats, the tempo moving). Enter jumps to the next one he hasn't looked at; once
// every flag is seen, Enter is Next again.
function handUnsure() {
  if (!handOn() || !S.hand.bpm || !S.info) return [];  // every song, once the tempo is set (Andy's card 09:44 Dec 21)
  // Andy's card 18:13 Dec 21: no "After a fill" flags (they sat on most bars); "Scan hears a 1 here" covers a fill that
  // throws the count off. Each flag keeps the second it points at, for key 1.
  const bl = barLen(), out = [], seen = new Set();
  const all = (Array.isArray(S.info.unsure) ? S.info.unsure : []).filter((u) => u.why !== 'After a fill').concat(handClashes().map((t) => ({ t, why: 'Scan hears a 1 here' })));
  for (const u of all) { const n = Math.floor(beatAt(u.t) / bl + 1e-6); if (n < 0 || seen.has(n)) continue; seen.add(n); out.push({ n, why: u.why, t: +u.t }); }
  return out.sort((x, y) => x.n - y.n);
}
function handUnsureHtml(W) {
  const l = handUnsure(); if (!l.length) return ''; const bl = barLen(), done = S.hand.useen || new Set();
  return l.map((u) => { const a = beatToX(u.n * bl, W); if (a < -8 || a > W) return '';
    return `<span class="unsure${done.has(u.n) ? ' seen' : ''}" style="left:${Math.round(a) + 2}px" title="Bar ${u.n + 1}: ${esc(u.why)}\nEnter: next flag"></span>`; }).join('');
}
// Andy's card 18:12 Dec 21: on a flag, Enter = his count is right (and on to the next flag), key 1 = Scan's right. Every
// answer is kept with the song (flag_answers) so Scan can learn from his checks when md_beat_this is retrained.
const HFLAG_KEY = { 'Scan hears a 1 here': '\\: Scan\u2019s right, make this the 1', 'Drums come in': '\\: Bar 1 goes where the drums come in' };  // \ = take Scan's guess (1 is the Intro since Dec 22)
function handAnswer(f, pick) {
  if (!f || f.answered) return; f.answered = true; const a = S.hand.answers || (S.hand.answers = []);
  a.push({ t: +f.t.toFixed(3), why: f.why, pick }); S.edit.markers = true; S.dirty = true;
}
function handNextUnsure() { if (S.hand && S.hand.woke) return false;  // a parts round: Enter answers the part
  const l = handUnsure(); if (!l.length) return false; const done = S.hand.useen || (S.hand.useen = new Set());
  if (S.hand.flag && S.cursor === S.hand.flag.cur) handAnswer(S.hand.flag, 'mine');  // Enter on a flag: his count stands
  const u = l.find((x) => !done.has(x.n)); if (!u) { S.hand.flag = null; return false; } done.add(u.n);
  const bl = barLen(), b = u.n * bl; zoomTo(b - bl, 4 * bl); S.cursor = b; S.hand.flag = { ...u, cur: b }; draw(); updateHdr();
  const left = l.filter((x) => !done.has(x.n)).length, k = HFLAG_KEY[u.why];
  toast(`Bar ${u.n + 1}: ${u.why}`, 4000, (k ? `Enter: my count is right \u00b7 ${k}. ` : '') + (left ? `Enter: next flag (${left} left)` : 'That was the last flag. Enter: Next song'));
  return true;
}
// key \ (was 1 until Dec 22) on a flag Enter jumped to (the play line still there): Scan was right
function handFlagKey() {
  const f = S.hand && S.hand.flag; if (!f || S.cursor !== f.cur || !HFLAG_KEY[f.why]) return false; handAnswer(f, 'scan'); S.hand.flag = null;
  if (f.why === 'Drums come in') { if (typeof tTake === 'function') tTake({ k: 'drop', t: Math.max(0, f.t) }); return true; }
  // Scan's 1: a warp marker on it (one there already, else a new one of his) becomes the 1, like right-click > This is a 1
  let k = S.warp.findIndex((m) => Math.abs(m[1] - f.t) < 0.04);
  if (k < 0) { S.warp = S.warp.concat([[hR3(beatAt(f.t)), hR3(f.t)]]).sort((p, q) => p[1] - q[1]); k = S.warp.findIndex((m) => Math.abs(m[1] - hR3(f.t)) < 1e-6); }
  handThisIsOne(k); return true;
}
