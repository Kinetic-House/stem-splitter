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
  const guess = Math.round(tempoNow()), b1 = handFirstSound();
  S.hand = { rel: S.song, bpm: null, guess }; S.handSongs.add(S.song); handKeep();
  S.warp = [[0, b1]]; handFix(); S.wmulti = []; S.edit.markers = true; S.edit.drop = b1;
  if (typeof tapWarpOff === 'function') tapWarpOff();  // as recorded; Set to N (or Enter on the tempo) turns Warp back on
}
// "By hand" (outside Check): Bar 1 where it is now, everything else gone, the grid at the song's tempo
function handStart() {
  if (!S.song || !S.warp || isLocked()) return; if (!handDur()) return toast('The song is still loading.');
  const b1 = S.warp.find((m) => m[0] === 0); if (!b1) return toast('Set Bar 1 first.');
  partUndo(); const bpm = Math.round(tempoNow());
  S.hand = { rel: S.song, bpm, guess: bpm }; S.handSongs.add(S.song); handKeep();
  S.warp = [[0, b1[1]]]; handFix(); S.wmulti = []; S.edit.markers = true; S.dirty = true;
  buildTrack(); draw(); updateHdr();
  toast(`By hand: only Bar 1, grid at ${bpm} BPM`, 6000, 'Drag a hit onto its beat, or highlight a stretch, right-click, Quantize. T taps a new tempo.');
}
function handStop() {
  S.hand = null; S.handSongs.delete(S.song); handKeep(); buildTrack(); draw(); updateHdr();
  toast('By hand off: the grid stays as you warped it', 5000, 'Right-click the 1 > Regrid from this 1 for Scan\'s grid again.');
}
function handToggle() { if (handOn()) handStop(); else handStart(); }
// a tempo from Tap or the tempo list: the grid's tempo, a whole number; his markers stay where they are
function handSetTempo(bpm) {
  if (!handOn() || !(bpm > 0)) return; bpm = Math.round(bpm); partUndo();
  S.hand.bpm = bpm; handBpmKeep(S.song, bpm); S.edit.markers = true; S.dirty = true; S.warp = handMine(S.warp); handFix();
  handWarpOn();
  buildTrack(); draw(); updateHdr(); if (typeof rlBar === 'function' && typeof railsOn === 'function' && railsOn()) rlBar();
  toast(`Grid at ${bpm} BPM`, 2500, 'Your warp markers stay where they are.');
}
// Andy 01:24 Dec 21 ("show scan tempo"): instead of tapping, pick Scan's tempo or the usual slips of it (half, double,
// 2/3, 3/2 for swung notes counted as beats); a pick sets the grid from Bar 1 like a tap. Whole numbers, 40-250, no repeats.
const HAND_PICKS = [[1, ''], [0.5, '½'], [2, '×2'], [2 / 3, '⅔'], [1.5, '3/2']];
function handPicks() {
  const g = S.hand && S.hand.guess; if (!(g > 0)) return [];
  const seen = new Set(); return HAND_PICKS.map(([r, l], i) => ({ i, bpm: Math.round(g * r), l })).filter((o) => o.bpm >= 40 && o.bpm <= 250 && !seen.has(o.bpm) && seen.add(o.bpm));
}
// Andy 04:45 Dec 21 ("allow me to also pick other tempos from other parts of song the scan finds"): the tempos Scan's beats
// hold for 8 bars or more in a part of the song, other than the song's main one (The Song Is Over: intro ~91, band ~103).
// [{bpm (whole number), t0, t1 (seconds), label "91 · 0:00-0:58"}], in song order; one per tempo (3% apart), longest kept.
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
  return out.map((o) => ({ ...o, bpm: Math.round(o.bpm) })).filter((o) => !(main > 0) || Math.abs(o.bpm / main - 1) > 0.03)
    .sort((x, y) => x.t0 - y.t0).map((o) => ({ ...o, label: `${o.bpm} · ${hMSS(o.t0)}-${hMSS(o.t1)}` }));
}
// Andy 01:38 Dec 21: "the grid and click should just be 1 tempo per song", the audio stretching between markers: once
// he has a tempo, a song he sets by hand plays warped (Warp off plays as recorded, so the click followed his markers)
function handWarpOn() {
  if (!handOn() || !S.hand.bpm) return; S.tapWarp = false;
  if (S.warpOff && typeof toggleWarp === 'function') toggleWarp();
}
// opening a song: one he is setting by hand reopens as he left it; an unchecked Check song starts from scratch
function handOpen() {
  S.hand = null; if (S.tapWarp && typeof tapWarpBack === 'function') tapWarpBack();  // Warp went off for the last song's tap: back on
  if (!S.song || !S.warp) return;
  if (S.handSongs.has(S.song)) {
    const p = S.warp, a = p[0], z = p[p.length - 1], ed = p.length > 1 && (handEdgeAt(a) || handEdgeAt(z));
    const bpm = p.length > 1 ? Math.round(60 * (z[0] - a[0]) / ((z[1] - a[1]) || 1e-9)) : Math.round(tempoNow());
    const kept = S.handBpm[S.song]; S.hand = { rel: S.song, bpm: kept || (ed ? bpm : Math.round(tempoNow())), guess: kept || bpm }; handWarpOn(); return;
  }
  if (learnActive() && !isSet() && !testDone(S.song)) { handFresh(); if (HAND_SCAN_FIRST && typeof inTestRun === 'function' && inTestRun(S.song)) handScanDone(); }
}
// Andy 21:43-21:44 Chicago Dec 20 ("just check the beat 1 and auto warping is correct ... for the test songs"): a test
// song opens with Scan's work done: the grid at Scan's tempo, the 1 on Scan's guess, the whole song warped by Q. He
// fixes only what's wrong; any fix counts against Scan (a new tempo or a moved 1), untouched = Scan was right.
var HAND_SCAN_FIRST = true;  // false = test songs start from scratch too (the by-hand test turns it off)
function handScanDone(tries = 0) {
  if (!handOn() || !(S.hand.guess > 0)) return;
  if (!hitList().length || !(S.info && S.info.hits)) {  // the hits come with the song's beats, a moment after it opens
    const rel = S.song; if (tries < 40) setTimeout(() => { if (S.song === rel && S.hand && !S.hand.scan) handScanDone(tries + 1); }, 250); return;
  }
  const sg = S.info.suggested && S.info.suggested.t, b1 = S.warp.find((m) => m[0] === 0);  // the 1 on Scan's guess (it may come late too)
  if (sg != null && b1 && Math.abs(b1[1] - sg) > 5e-4) { S.warp = S.warp.map((m) => (m[0] === 0 ? [0, hR3(+sg)] : m)); S.edit.drop = hR3(+sg); }
  S.hand.bpm = S.hand.guess; S.hand.scan = true; handBpmKeep(S.song, S.hand.bpm); handFix(); handWarpOn();
  quantizeWhole('beat');  // Next saves it as his answer: unchanged = Scan was right
  buildTrack(); draw(); updateHdr();
}
const handEdgeAt = (m) => { const d = handDur(); return m[0] !== 0 && (Math.abs(m[1]) < 1e-4 || (!!d && Math.abs(m[1] - d) < 1e-3)); };
// the save: his markers as they are, nothing rebuilt; the end markers are the app's own
function handEdit(edit) {
  if (!handOn()) return edit; handFix();
  delete edit.regrid; delete edit.rebuild; delete edit.anchor; delete edit.tempo; delete edit.half; delete edit.double; delete edit.tempoMult;
  if (S.hand.bpm) edit.hand_bpm = S.hand.bpm; // his tapped tempo: the song's beat grid on the server, outranking the file name's BPM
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
  const mine = handMine(S.warp), j = mine.findIndex((m) => m[0] === 0), lo = j > 0 ? mine[j - 1][1] : 0, hi = j < mine.length - 1 ? mine[j + 1][1] : handDur();
  if (!(t > lo + 0.01 && t < hi - 0.01)) return toast('Bar 1 can\'t pass a warp marker', 3000, 'Move or delete that marker first.');
  partUndo(); mine[j] = [0, hR3(t)]; S.warp = mine; handFix();
  S.edit.markers = true; S.edit.drop = hR3(t); S.dirty = true; S.sel = 'w' + S.warp.findIndex((m) => m[0] === 0);
  buildTrack(); draw(); updateHdr();
}
// ---------- Quantize (Andy 22:33-22:42 Dec 20): highlight a stretch > right-click > Quantize > every beat / bar / hit.
// Each grid spot in the stretch (from Bar 1 on) gets a warp marker on the hit nearest it, if one is within a 16th; his
// own markers stay, and spots next to one are left to it. Hits are the Drums stem's, or the low Tonal stem's where no
// drums play. "Every hit" follows the feel: 16ths on Straight, triplets on Shuffle / Triplet. ⌘U repeats the last pick.
const HQUANT = { beat: 'Every beat', bar: 'Every bar', hit: 'Every hit' };
function quantStep(kind) {
  if (kind === 'bar') return barLen(); if (kind === 'beat') return 1;
  const f = (typeof tfCur === 'function' && tfCur().feel) || 'straight'; return f === 'swung' || f === 'slow128' || S.triplet ? 1 / 3 : 0.25;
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
  if (S.hand.bpm) quantize('beat', [Math.max(0, s0), beatAt(handDur()) - 0.01], true);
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
// Andy's card 05:28 Dec 21 ("Both"): after Q, its bar lines are checked against the 1s Scan heard. Where they agreed and then
// two of Scan's 1s in a row land a beat off, Q lost or gained a beat in between: the beat goes back in (or out) at the
// stretch in between that is most out of tempo, and the markers after it renumber. Scan's 1s that never agreed with his
// Bar 1 (a pickup) change nothing. out: [[beat, sec, his], ...] by beat; returns how many slips it fixed.
function handBarCheck(out) {
  // Andy 05:53 Dec 21: the old check could keep adding beats into one spot (12 passes) and bunch markers.
  // Now a fix is tried on a copy and kept only if more of Scan's 1s line up AND no beat ends up much
  // faster or slower than the grid tempo. At most 4 fixes per run.
  const downs = (S.info && S.info.downs) || [], bl = barLen(); if (downs.length < 4 || out.length < 3) return 0; let fixes = 0;
  const spb = 60 / handGridBpm();
  const agree = (arr) => { const pts = arr.map((m) => [m[0], m[1]]), s0 = pts[0][1], s1 = pts[pts.length - 1][1]; let n = 0;
    for (const d of downs) { if (d < s0 + 0.01 || d > s1) continue; const b = wpInterp(d, pts, 1, 0); if (Math.abs(b - bl * Math.round(b / bl)) < 0.35) n++; } return n; };
  const odd = (arr) => { let n = 0; for (let k = 1; k < arr.length; k++) { const g = arr[k][0] - arr[k - 1][0]; if (g <= 1e-6) { n++; continue; }
    const r = (arr[k][1] - arr[k - 1][1]) / g / spb; if (r < 0.75 || r > 1.33) n++; } return n; };
  for (let pass = 0; pass < 4; pass++) {
    const pts = out.map((m) => [m[0], m[1]]), s0 = pts[0][1], s1 = pts[pts.length - 1][1]; let good = null, bad = [], found = null;
    for (const d of downs) { if (d < s0 + 0.01 || d > s1) continue;
      const b = wpInterp(d, pts, 1, 0), r = b - bl * Math.round(b / bl);
      if (Math.abs(r) < 0.35) { good = d; bad = []; continue; }
      const off = Math.round(r); if (good == null || Math.abs(r - off) > 0.35 || Math.abs(off) !== 1) { bad = []; continue; }
      if (bad.length && bad[0].off !== off) bad = [];
      bad.push({ d, off }); if (bad.length >= 2) { found = { from: good, to: bad[0].d, delta: -off }; break; } }
    if (!found) break;
    const t = out.map((m) => m.slice());
    const rate = (i) => (t[i][1] - t[i - 1][1]) / ((t[i][0] - t[i - 1][0]) || 1e-9);
    let idx = []; for (let i = 1; i < t.length; i++) if (t[i - 1][1] >= found.from - 1e-6 && t[i][1] <= found.to + 1e-6) idx.push(i);
    if (!idx.length) { const i = t.findIndex((m) => m[1] > found.to - 1e-6); if (i < 1) break; idx = [i]; }
    const i = idx.sort((a, b) => (found.delta > 0 ? rate(b) - rate(a) : rate(a) - rate(b)))[0];
    if (found.delta < 0 && t[i][0] - t[i - 1][0] < 1.5) { if (t[i][2]) break; t.splice(i, 1); }
    let stop = t.length; for (let j = i; j < t.length; j++) if (t[j][2]) { stop = j; break; }  // his own markers stay as he set them
    for (let j = i; j < stop; j++) t[j][0] = hR3(t[j][0] + found.delta);
    for (let j = stop; j < t.length && j > 0; ) { if (t[j][0] <= t[j - 1][0] + 1e-6) { t.splice(j - 1, 1); j--; } else break; }
    if (agree(t) < agree(out) + 2 || odd(t) > odd(out)) break;  // not clearly better, or it squeezes/stretches a beat: leave it
    out.splice(0, out.length, ...t); fixes++;
  }
  return fixes;
}
function quantize(kind, range, quiet) { handWarpOn();  // quiet: part of another step (one ⌘Z, its own toast)
  const sr = range || S.selRange; if (!S.warp || !sr || !(sr[1] - sr[0] > 0.01)) return toast('Highlight a stretch first', 3000, 'Then right-click it > Quantize, or press Q for the whole song.');
  if (handOn() && !S.hand.bpm) return toast('Tap the tempo first (T)', 3000, 'Quantize pulls hits onto your grid, so it needs your tempo.');
  S.quantLast = kind; const g = quantStep(kind), win = 0.25 * 60 / handGridBpm(), hits = quantHits();
  if (!hits.length) return toast('No hits heard in this song yet.');
  const mine = handMine(S.warp), keep = mine.map((m) => m[0]), add = [];
  // Andy 05:17 Dec 21 "make drum fills not get warped and land on the original song's down beat": no markers inside a fill
  // (Scan's guesses and his), so it plays as the drummer played it; the 1 after it is pinned to the grid like any beat
  const fs = typeof fillsNow === 'function' ? fillsNow() : [], gone = fs.filter((f) => f.removed && f.t), over = (a, z) => gone.some((f) => a < +f.t[1] && z > +f.t[0]);
  const fl = fs.filter((f) => !f.removed && f.t).concat((S.info && S.info.fills_all) || []).map((f) => [+f.t[0], +f.t[1]]).filter(([a, z]) => z > a && !over(a, z));  // every fill Scan hears (Andy 05:20), less any he deleted
  // walk the stretch in order, each spot guessed from the last hit found, so a song drifting off the grid is followed
  const downs = (S.info && S.info.downs) || [], bl = barLen();
  const near = (x, w) => { let lo = 0, hi = hits.length; while (lo < hi) { const m = (lo + hi) >> 1; if (hits[m] < x) lo = m + 1; else hi = m; }
    const c = [hits[lo - 1], hits[lo]].filter((h) => h != null).sort((p, q) => Math.abs(p - x) - Math.abs(q - x))[0]; return c != null && Math.abs(c - x) <= w ? c : x; };
  const b0 = Math.max(0, Math.ceil((sr[0] - 1e-6) / g) * g);  // free-time intros before Bar 1 are left alone
  const before = mine.filter((m) => m[0] <= b0).pop(); let prev = before ? [before[0], before[1]] : [b0, secAt(b0)];
  // Andy 16:39 Dec 21 (Sealand, no snare, steady 8ths): the beat length Q follows could creep up a 16th at a time until each
  // beat took 3 eighths of audio, and every beat after his 1 came out "Squeezed". The beat length now stays within 15% of
  // his tempo, a hit that would make a beat play under 0.75x or over 1.33x is skipped, and where Scan heard a beat the hit
  // on Scan's beat wins over an off-beat one (with 8ths everywhere Q drifted onto the "and"s).
  const grid = 60 / handGridBpm(), clampSpb = (x) => Math.min(1.15 * grid, Math.max(grid / 1.15, x)); let spb = grid, prevHis = !!before && !handThin(before);
  const sbt = ((S.info && S.info.beats) || []).slice().sort((a, b) => a - b);
  const nearIn = (arr, x, w) => { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] < x) lo = m + 1; else hi = m; }
    const c = [arr[lo - 1], arr[lo]].filter((h) => h != null).sort((p, q) => Math.abs(p - x) - Math.abs(q - x))[0]; return c != null && Math.abs(c - x) <= w ? c : null; };
  for (let b = b0; b <= sr[1] + 1e-6; b += g) {
    const B = hR3(Math.round(b / g) * g), own = mine.find((m) => Math.abs(m[0] - B) < 1e-6);
    if (own) { prev = [own[0], own[1]]; prevHis = !handThin(own); spb = grid; continue; }  // each marker already there starts the guess afresh at his tempo
    if (B === 0 || keep.some((x) => Math.abs(x - B) < Math.min(g, 1) / 2 - 1e-6)) continue;  // his markers stay
    const t = prev[1] + (B - prev[0]) * spb; if (fl.some(([a, z]) => t > a + 0.03 && t < z - 0.03)) continue;  // inside a drum fill: it plays as recorded
    // Andy 06:31 Dec 21 ("after the fill on beat 40 its not on the downbeat"): guessing across a 5-bar fill from the beat
    // before it lands between beats, and Q then grabbed the off-beat hits. The 1 after a fill is pinned to Scan's heard
    // 1 at the fill's end (its own bar line, counted in whole bars from the last marker), and the walk goes on from there.
    const fz = fl.find(([a, z]) => prev[1] < z - 0.03 && t >= z - 0.03);
    if (fz) { const z = fz[1]; let d = downs.reduce((p, x) => (Math.abs(x - z) < Math.abs(p - z) ? x : p), Infinity); if (!(Math.abs(d - z) <= 0.5 * spb)) d = z;
      const Bd = prev[0] + (d - prev[1]) / spb, Bb = hR3(Math.round(Bd / bl) * bl), c = near(d, 0.03);
      if (Bb > prev[0] && Math.abs(Bd - Bb) <= 1.5) {
        const his = mine.find((m) => Math.abs(m[0] - Bb) < 0.5), p1 = his ? [his[0], his[1]] : [Bb, c]; if (!his) add.push([Bb, hR3(c)]);
        spb = clampSpb((p1[1] - prev[1]) / (p1[0] - prev[0])); prev = p1;
        b = Bb; continue; } }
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
  // in order on both sides (beats and seconds), so no stretch runs backwards; a new marker crossing one of his loses
  const all = mine.map((m) => [m[0], m[1], 1]).concat(add.map((m) => [m[0], m[1], 0])).sort((p, q) => p[0] - q[0]), out = [];
  for (const m of all) { const prev = out[out.length - 1]; if (prev && m[1] <= prev[1] + 0.01) { if (m[2] && !prev[2]) out.pop(); else continue; } out.push(m); }
  const slips = handBarCheck(out);
  const n = out.filter((m) => !m[2]).length;
  if (!n) return quiet ? 0 : toast(`${HQUANT[kind]}: nothing to add`, 3000, 'No hit sits within a 16th of a beat there, or your markers already cover it.');
  if (!quiet) partUndo(); S.warp = out.map((m) => [m[0], m[1]]); if (handOn()) { handFix(); const q = handQSet(); out.forEach((m) => { if (!m[2]) q.add(m[1]); }); handQKeep(q); }
  S.edit.markers = true; S.dirty = true; if (quiet) return n; buildTrack(); draw(); updateHdr();
  toast(`Quantized: ${n} warp marker${n > 1 ? 's' : ''} added (${HQUANT[kind].toLowerCase()})` + (slips ? `; ${slips} lost beat${slips > 1 ? 's' : ''} put back by Scan\u2019s 1s` : ''), 3000, '⌘Z undoes it. ⌘U repeats it on another stretch.');
}
// Q / Shift-Q on the warp step: the whole song from Bar 1, every beat / every bar (Andy's card 23:06 Dec 20)
// Andy 04:57 Dec 21 ("i chose 101 and regrid from this 1" and the intro stayed off): by hand the grid is his, so Regrid
// used to do nothing. Now it warps the whole song again onto his grid from the 1: Quantize's ticks are cleared and Q runs
// from Bar 1 at his tempo (his own tabs stay; "drop my markers" clears those too).
function handRegrid(clean) {
  if (!handOn() || !S.warp) return; if (!S.hand.bpm) return toast('Set the tempo first', 3000, 'Pick one from the tempo box, or Tap (T).');
  partUndo(); S.warp = S.warp.filter((m) => m[0] === 0 || (!clean && !handThin(m) && !handEdge(m))); handQKeep(new Set()); handFix();
  quantizeWhole('beat');
}
function quantizeWhole(kind) { if (!S.warp || !handDur()) return; quantize(kind, [0, beatAt(handDur()) - 0.01]); }
// bars still off the grid (Andy's card 23:03 Dec 20): a loud hit more than 20 ms from its grid spot, from Bar 1 on
function handOffBars() {
  if (!handOn() || !S.hand.bpm) return []; const hits = hitList(); if (!hits.length) return [];
  if (S._hob && S._hob.w === S.warp && S._hob.h === hits) return S._hob.l;
  const g = quantStep('hit'), spb = 60 / handGridBpm(), bl = barLen(), end = beatAt(handDur()), out = new Set();
  for (const t of hits) { const b = beatAt(t); if (b < -0.25 || b > end) continue; const q = Math.round(b / g) * g; if (Math.abs(b - q) * spb > 0.02) out.add(Math.floor(q / bl + 1e-9)); }
  const l = [...out].filter((n) => n >= 0).sort((a, b) => a - b); S._hob = { w: S.warp, h: hits, l }; return l;
}
function handOffHtml(W) {
  const l = handOffBars(); if (!l.length) return ''; const bl = barLen();
  return l.map((n) => { const a = beatToX(n * bl, W), z = beatToX((n + 1) * bl, W); if (z < 0 || a > W) return '';
    return `<span class="offbar" style="left:${Math.round(a) + 1}px;width:${Math.max(2, Math.round(z - a) - 2)}px" title="Bar ${n + 1}: a hit is more than 20 ms off its beat"></span>`; }).join('');
}
// Next on the warp step with bars still off the grid: ask once (Andy's card 23:05 Dec 20). Enter shows the first, S saves.
function handAskOff(go) {
  const l = handOffBars(); if (!l.length || S.hand.okOff) return false; const tr = $('#track'); if (!tr) return false;
  let m = $('#offask'); if (!m) { m = document.createElement('div'); m.id = 'offask'; m.className = 'waveask'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-label', 'Bars still off the grid'); tr.append(m); }
  const s = l.slice(0, 4).map((n) => n + 1).join(', ') + (l.length > 4 ? '…' : ''), one = l.length === 1;
  m.innerHTML = `<div class="la-box"><div class="la-q"><b>${l.length} bar${one ? ' is' : 's are'}</b> still off the grid (bar${one ? '' : 's'} ${s})</div><div class="la-b"><button class="la-card pri" data-oa="show"><b>Show me</b><span>Jumps to the first one. Enter</span></button><button class="la-card" data-oa="save"><b>Save anyway</b><span>Next song. S</span></button></div><div class="mut la-hint">They have the orange line under their bar number.</div></div>`;
  const close = () => { m.remove(); removeEventListener('keydown', key, true); };
  const show = () => { close(); const b = l[0] * barLen(); zoomTo(b - barLen(), 4 * barLen()); S.cursor = b; draw(); updateHdr(); };
  const save = () => { close(); S.hand.okOff = true; go(); };
  const key = (e) => { if (!$('#offask')) return removeEventListener('keydown', key, true); const k = e.key.toLowerCase(); if (!['enter', 'escape', 's'].includes(k)) return; e.preventDefault(); e.stopImmediatePropagation(); if (k === 's') save(); else show(); };
  addEventListener('keydown', key, true);
  m.onclick = (e) => { const b = e.target.closest('[data-oa]'); if (b) (b.dataset.oa === 'save' ? save : show)(); };
  return true;
}
function quantMenuItems(sr) { return Object.entries(HQUANT).map(([k, v]) => [`Quantize: ${v.toLowerCase()}${S.quantLast === k ? ' (⌘U)' : ''}`, () => quantize(k, sr)]); }
// Andy's grill Dec 21 09:27 ("guesses + flag unsure spots"; his own songs too, card 09:44): once the tempo is set, the bars
// Scan is unsure of get a small orange flag over their number (engine.unsure_spots: drums coming in, the 1 after a fill,
// a bar where Scan's 1s hold 3 or 5 beats, the tempo moving). Enter jumps to the next one he hasn't looked at; once
// every flag is seen, Enter is Next again.
function handUnsure() {
  if (!handOn() || !S.hand.bpm || !S.info || !Array.isArray(S.info.unsure)) return [];  // every song, once the tempo is set (Andy's card 09:44 Dec 21)
  const bl = barLen(), out = [], seen = new Set();
  for (const u of S.info.unsure) { const n = Math.floor(beatAt(u.t) / bl + 1e-6); if (n < 0 || seen.has(n)) continue; seen.add(n); out.push({ n, why: u.why }); }
  return out;
}
function handUnsureHtml(W) {
  const l = handUnsure(); if (!l.length) return ''; const bl = barLen(), done = S.hand.useen || new Set();
  return l.map((u) => { const a = beatToX(u.n * bl, W); if (a < -8 || a > W) return '';
    return `<span class="unsure${done.has(u.n) ? ' seen' : ''}" style="left:${Math.round(a) + 2}px" title="Bar ${u.n + 1}: ${esc(u.why)}. Enter jumps to the next flag"></span>`; }).join('');
}
function handNextUnsure() {
  const l = handUnsure(); if (!l.length) return false; const done = S.hand.useen || (S.hand.useen = new Set());
  const u = l.find((x) => !done.has(x.n)); if (!u) return false; done.add(u.n);
  const bl = barLen(), b = u.n * bl; zoomTo(b - bl, 4 * bl); S.cursor = b; draw(); updateHdr();
  const left = l.filter((x) => !done.has(x.n)).length;
  toast(`Bar ${u.n + 1}: ${u.why}`, 4000, left ? `Enter: next flag (${left} left)` : 'That was the last flag. Enter: Next song');
  return true;
}
