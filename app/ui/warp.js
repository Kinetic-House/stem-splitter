'use strict';
// ---------- warped playback (Andy 07:21 Dec 16, from his Live video): the song plays at one steady tempo, so each stretch
// between two warp markers is sped up or slowed down to fit its beats, the way Live plays a warped clip. Pitch stays
// the same (WSOLA time-stretch, the same family as Live's Beats/Tones modes). The waveform already draws on the beat
// ruler, so what you see and what you hear now match: drag a warp marker and the audio either side of it squeezes
// and stretches, on screen and in the speakers.
//
// Time domains: "sec" = seconds in the original file; "u" = seconds of the warped playback (beat b plays at
// u = (b - B0) * 60 / bpm, B0 = the beat at the file's first sample).

// pts: [[beat, sec], ...] sorted by beat. Straight lines between markers, extended past the ends (same as secAt).
function wpInterp(x, pts, xi, yi) {  // the stretch x falls in, found by halving (as song.js interp)
  let lo = 1, hi = pts.length - 1; while (lo < hi) { const m = (lo + hi) >> 1; if (pts[m][xi] < x) lo = m + 1; else hi = m; }
  const k = lo - 1;
  const a = pts[k], b = pts[k + 1]; return a[yi] + (x - a[xi]) * (b[yi] - a[yi]) / ((b[xi] - a[xi]) || 1e-9);
}
// Songs with tempo changes (Andy 05:56 Dec 18), the same rule as app/warpmap.py song_tempo (tests/test_one_warp_rule.py
// checks the two give the same tempo; change both together): the warp markers follow every
// section's own beats, so the song plays at ONE tempo; that tempo is the one most of the song is played at, not the
// average of first to last marker. A song without a real change (4+ bars, 6%+ off) keeps first-to-last as before.
function wpSections(pts) {  // runs of marker-to-marker stretches within 4% of each other: [{b0, b1, beats, bpm}]
  const out = [];
  for (let k = 1; k < pts.length; k++) { const db = pts[k][0] - pts[k - 1][0], dt = pts[k][1] - pts[k - 1][1]; if (!(db > 1e-6 && dt > 1e-6)) continue;
    const bpm = 60 * db / dt, c = out[out.length - 1];
    if (c && Math.abs(bpm / c.bpm - 1) <= 0.04 && Math.abs(c.b1 - pts[k - 1][0]) < 1e-6) { c.beats += db; c.secs += dt; c.b1 = pts[k][0]; c.bpm = 60 * c.beats / c.secs; }
    else out.push({ b0: pts[k - 1][0], b1: pts[k][0], beats: db, secs: dt, bpm }); }
  return out;
}
function wpMainTempo(pts) {  // the most-used tempo, or null when the song doesn't really change tempo
  const sc = wpSections(pts); let best = null, bestN = -1;
  for (const s of sc) { const pile = sc.filter((x) => Math.abs(x.bpm / s.bpm - 1) <= 0.03), n = pile.reduce((a, x) => a + x.beats, 0);
    if (n > bestN) { bestN = n; best = 60 * n / pile.reduce((a, x) => a + 60 * x.beats / x.bpm, 0); } }
  return best && sc.some((s) => s.beats >= 16 && Math.abs(s.bpm / best - 1) > 0.06) ? best : null;
}
// Andy 06:48 Dec 18: "the app stretches the song to the nearest whole number": the song plays at its tempo rounded
function wpSongTempo(pts) { const n = pts.length, t = wpMainTempo(pts) || 60 * (pts[n - 1][0] - pts[0][0]) / ((pts[n - 1][1] - pts[0][1]) || 1); return Math.round(t) || t; }
function wpBpmTxt(x) { return String(+(+x).toFixed(2)); }  // 118 stays "118"; a half-time 58.5 stays "58.5"
// the warped timeline for a map: the song's own tempo (wpSongTempo) and where beat B0 sits
function wpTimeline(pts, dur, setBpm) {  // setBpm: a song checked by hand plays at the tempo he set, whatever his markers add up to (Andy 00:31 Dec 21)
  const bpm = setBpm || wpSongTempo(pts);
  const B0 = wpInterp(0, pts, 1, 0), B1 = wpInterp(dur, pts, 1, 0), spb = 60 / bpm;
  return { pts, bpm, B0, B1, spb, len: (B1 - B0) * spb,
    u: (sec) => (wpInterp(sec, pts, 1, 0) - B0) * spb,  // original second -> warped second
    sec: (u) => wpInterp(B0 + u / spb, pts, 0, 1),      // warped second -> original second
    beat: (u) => B0 + u / spb, uOfBeat: (b) => (b - B0) * spb };
}
// true when every stretch plays within 0.1% of its own speed: then the original file plays as it is
function wpIsStraight(tl) {
  const p = tl.pts; for (let k = 1; k < p.length; k++) { const r = (p[k][1] - p[k - 1][1]) / (((p[k][0] - p[k - 1][0]) * tl.spb) || 1e-9); if (Math.abs(r - 1) > 0.001) return false; }
  return true;
}
// WSOLA: channels (Float32Array[]) at sample rate sr, laid out on the warped timeline tl. Returns Float32Array[].
// Frames of ~46 ms overlap by 3/4 (Andy 04:44 Dec 18 "why does the full stem sound all crushed?": at 1/2 overlap with a ±6 ms
// search, a full mix needed a poorly matched join about once a second, heard as a crunchy, grainy sound). Where the music
// needs no stretching the frames continue seamlessly (an exact copy); elsewhere each frame goes to the spot within ±12 ms
// of where the grid wants it that best continues what is already playing, pulled toward the grid so hits stay on time.
// Andy 05:52 Dec 18 "why after i set a warp marker it takes a moment to playback?": the whole song used to be stretched again
// after every marker move (2-3 s for a 4-minute song). Now each frame's spot in the original is kept (pos), and a moved
// marker re-stretches only the frames whose spot changes, then joins back onto the old copy where the two agree again:
// the same sound, sample for sample, as stretching the whole song, in a fraction of the time.
function wpPlan(chans, sr) {
  const N = 4 * Math.round(sr * 0.0115), H = N / 4, OL = N - H, S = Math.round(sr * 0.012), D = 8;  // frame, hop, overlap, search reach, decimation
  const nIn = chans[0].length, C = chans.length, win = new Float32Array(N);
  for (let i = 0; i < N; i++) win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / N);  // periodic Hann: 3/4 overlap sums to 2
  // a mono copy for the fine search, and a small one (the average of every D samples) for the coarse search
  const mono = new Float32Array(nIn); for (let c = 0; c < C; c++) { const s = chans[c]; for (let i = 0; i < nIn; i++) mono[i] += s[i]; }
  const nd = Math.floor(nIn / D), md = new Float32Array(nd), wd = new Float32Array(Math.floor(OL / D));
  for (let j = 0; j < nd; j++) { let v = 0; for (let k = 0; k < D; k++) v += mono[j * D + k]; md[j] = v; }
  for (let j = 0; j < wd.length; j++) wd[j] = win[j * D] * win[H + j * D];  // weight the overlap the way the two windows meet
  return { chans, sr, N, H, OL, S, D, PEN: 0.3, nIn, C, win, mono, nd, md, wd };
}
// where frame o (output sample) should start in the original, by the grid
const wpWant = (P, tl, o) => Math.round(tl.sec((o + P.N / 2) / P.sr) * P.sr) - P.N / 2;
// where the frame goes: the seamless continuation of what is playing, or the best match within ±12 ms of the grid's spot
function wpPick(P, prev, want) {
  if (prev == null) return want;
  const { H, OL, S, D, PEN, nIn, nd, md, wd, mono } = P, Ld = wd.length, nat = prev + H;
  if (Math.abs(nat - want) <= Math.round(P.sr * 0.001)) return nat;
  if (!(nat >= 0 && nat + OL < nIn)) return want;
  const n0 = Math.floor(nat / D); let best = -Infinity, bd = want;
  if (n0 + Ld < nd) for (let s = Math.floor((want - S) / D); s <= Math.ceil((want + S) / D); s++) { if (s < 0 || s + Ld >= nd) continue;
    let xy = 0, xx = 1e-9, yy = 1e-9; for (let j = 0; j < Ld; j++) { const w = wd[j], x = md[n0 + j] * w, y = md[s + j] * w; xy += x * y; xx += x * x; yy += y * y; }
    const sc = xy / Math.sqrt(xx * yy) - PEN * Math.abs(s * D - want) / S; if (sc > best) { best = sc; bd = s * D; } }
  let b2 = -Infinity, bp = bd;  // refined at full rate around the coarse pick
  for (let s = bd - D; s <= bd + D; s++) { if (s < 0 || s + OL >= nIn) continue;
    let xy = 0, xx = 1e-9, yy = 1e-9; for (let j = 0; j < OL; j += 2) { const x = mono[nat + j], y = mono[s + j]; xy += x * y; xx += x * x; yy += y * y; }
    const sc = xy / Math.sqrt(xx * yy); if (sc > b2) { b2 = sc; bp = s; } }
  return bp;
}
// how well a frame at s continues the sound that plays on from nat (1 = seamless)
function wpFit(P, nat, s) {
  const { OL, nIn, mono } = P; if (nat < 0 || s < 0 || nat + OL >= nIn || s + OL >= nIn) return 0;
  let xy = 0, xx = 1e-9, yy = 1e-9; for (let j = 0; j < OL; j += 2) { const x = mono[nat + j], y = mono[s + j]; xy += x * y; xx += x * x; yy += y * y; }
  return xy / Math.sqrt(xx * yy);
}
// overlap-add the frames (spots pos) onto output samples r0..r1, divided by how much window landed on each sample
function wpRender(P, pos, r0, r1) {
  const { N, H, C, chans, win, nIn } = P, L = r1 - r0, out = chans.map(() => new Float32Array(L)), wsum = new Float32Array(L);
  for (let k = Math.max(0, Math.floor((r0 - N) / H) + 1); k < pos.length && k * H < r1; k++) {
    const o = k * H, p = pos[k], i0 = Math.max(0, r0 - o), i1 = Math.min(N, r1 - o);
    for (let c = 0; c < C; c++) { const src = chans[c], dst = out[c];
      for (let i = i0; i < i1; i++) { const q = p + i; if (q >= 0 && q < nIn) dst[o + i - r0] += src[q] * win[i]; } }
    for (let i = i0; i < i1; i++) wsum[o + i - r0] += win[i];
  }
  for (let c = 0; c < C; c++) { const d = out[c]; for (let i = 0; i < L; i++) { const w = wsum[i]; d[i] = w > 0.05 ? d[i] / w : 0; } }
  return out;
}
// WSOLA: channels (Float32Array[]) at sample rate sr, laid out on the warped timeline tl. Returns Float32Array[], with .pos
// (each frame's spot in the original) for wpStretchPart.
// Frames of ~46 ms overlap by 3/4 (Andy 04:44 Dec 18 "why does the full stem sound all crushed?": at 1/2 overlap with a ±6 ms
// search, a full mix needed a poorly matched join about once a second, heard as a crunchy, grainy sound). Where the music
// needs no stretching the frames continue seamlessly (an exact copy); elsewhere each frame goes to the spot within ±12 ms
// of where the grid wants it that best continues what is already playing, pulled toward the grid so hits stay on time.
function wpStretch(chans, sr, tl, P = wpPlan(chans, sr)) {  // P: the audio's plan, kept between jobs by the worker
  const nOut = Math.max(1, Math.ceil(tl.len * sr)), nF = Math.ceil(nOut / P.H), pos = new Int32Array(nF);
  let prev = null; for (let k = 0; k < nF; k++) { pos[k] = wpPick(P, prev, wpWant(P, tl, k * P.H)); prev = pos[k]; }
  const out = wpRender(P, pos, 0, nOut); out.pos = pos; return out;
}
// the same stretch after a marker moved, given the old timeline (same length) and its frame spots: re-picks only from the first
// frame whose grid spot changed until the new frames fall back onto the old ones, and renders just those samples.
// Returns { r0, out (samples r0..), pos (all frames) }, or null when the whole song must be stretched again.
function wpStretchPart(chans, sr, tl, oldTl, oldPos, P = wpPlan(chans, sr)) {
  const nOut = Math.max(1, Math.ceil(tl.len * sr)), nF = Math.ceil(nOut / P.H), H = P.H;
  if (!oldPos || oldPos.length !== nF || Math.abs(oldTl.len - tl.len) * sr > 0.5) return null;
  let kA = -1, kL = -1; for (let k = 0; k < nF; k++) if (wpWant(P, tl, k * H) !== wpWant(P, oldTl, k * H)) { if (kA < 0) kA = k; kL = k; }
  if (kA < 0) return { r0: 0, out: chans.map(() => new Float32Array(0)), pos: oldPos };
  if (kL - kA > nF / 2) return null;  // most of the song moved (Q, a new tempo): the whole stretch, with the part around the play line first
  const pos = Int32Array.from(oldPos); let prev = kA > 0 ? pos[kA - 1] : null, kE = nF;
  // past the change the new frames rejoin the old ones at the first frame where the old spot continues what is playing about
  // as well as the best pick does (it always will within a second: a join like any other the stretch makes)
  const cap = kL + Math.ceil(P.sr / H);
  for (let k = kA; k < nF; k++) { let p = wpPick(P, prev, wpWant(P, tl, k * H));
    if (k > kL && (p === oldPos[k] || k >= cap || wpFit(P, prev + H, oldPos[k]) >= wpFit(P, prev + H, p) - 0.02)) { kE = k; break; }
    pos[k] = p; prev = p; }
  const r0 = kA * H, r1 = Math.min(nOut, (kE - 1) * H + P.N);
  return { r0, out: wpRender(P, pos, r0, r1), pos };
}
// Drums (Andy 02:54 Dec 17, like Live's Beats mode, Preserve: Transients, Loop Forward): the audio is cut at each hit and
// every hit starts exactly where the grid puts it, untouched, so hits stay sharp. Sped up, a piece is cut short with a
// quick fade just before the next hit. Slowed down, the piece plays to its end and then its second half repeats, with
// short crossfades, until the next hit.
function wpOnsets(chans, sr) {
  const F = Math.round(sr * 0.005), n = chans[0].length, nf = Math.floor(n / F), e = new Float32Array(nf);
  for (let f = 0; f < nf; f++) { let v = 0; for (const c of chans) { let p = c[f * F]; for (let i = f * F + 1; i < (f + 1) * F; i++) { const d = c[i] - p; v += d * d; p = c[i]; } } e[f] = Math.log(1e-9 + v); }
  const out = []; let last = -1e9;
  for (let f = 2; f < nf; f++) { let mean = 0, cnt = 0; for (let j = Math.max(0, f - 40); j < f; j++) { mean += e[j]; cnt++; } mean /= cnt || 1;
    const rise = e[f] - Math.max(e[f - 1], e[f - 2]);
    if (rise > 2.0 && e[f] > mean + 1.5 && e[f] > -18 && f * F - last > sr * 0.045) { // a hit: back up to the quiet just before it
      let s0 = f * F; const c0 = chans[0]; let q = 1e9, at = s0; for (let i = s0 - F; i < s0 + F && i < n; i++) if (i > 0) { const a = Math.abs(c0[i]); if (a < q) { q = a; at = i; } if (a > 4 * (q + 1e-4)) break; }
      out.push(Math.max(0, at)); last = f * F; }
  }
  return out;
}
// the drum pieces: cut points (samples in the original), and where each piece starts and ends in the output
function wpCuts(chans, sr) { return [0].concat(wpOnsets(chans, sr).filter((x) => x > 0)).concat([chans[0].length]); }
// Andy 19:55 Dec 21 (Heartbreaker: soloed drums 0.39 s late for 2 bars after Bar 1): a drum piece plays at its own speed, so
// one that spans a warp marker can't follow the squeeze or stretch there (the onsets missed Bar 1's soft kick, and one piece
// ran 7.6-11.9 s across his "let's go" marker). Every warp marker's spot in the audio is a cut too.
function wpCutsAt(cuts, sr, ...tls) {
  const n = cuts[cuts.length - 1], gap = Math.round(sr * 0.005), add = [];
  for (const tl of tls) for (const p of (tl && tl.pts) || []) { const x = Math.round(p[1] * sr); if (x > gap && x < n - gap) add.push(x); }
  if (!add.length) return cuts;
  const all = cuts.concat(add).sort((a, b) => a - b), out = [all[0]];
  for (const x of all.slice(1)) if (x - out[out.length - 1] >= gap || x === n) { if (x === n && n - out[out.length - 1] < gap && out.length > 1) out.pop(); out.push(x); }
  return out;
}
const wpPieces = (cuts, sr, tl, nOut) => cuts.slice(0, -1).map((a, s) => [Math.round(tl.u(a / sr) * sr), Math.min(nOut, Math.round(tl.u(cuts[s + 1] / sr) * sr))]);
// where the tail loop of a drum piece [a, b) starts: within the last 25-90 ms, the spot whose first XF samples best match the last XF samples
// of the piece (so the jump back from b to there is seamless), preferring a short loop; a short piece loops its second half as before
function wpTailLoop(c, a, b, XF, sr) {
  const len = b - a, minL = Math.round(sr * 0.025), maxL = Math.min(len >> 1, Math.round(sr * 0.09));
  if (maxL < minL) return a + (len >> 1);
  const e0 = b - XF; let ee = 1e-9; for (let i = 0; i < XF; i++) ee += c[e0 + i] * c[e0 + i];
  let best = -Infinity, bl = maxL;
  for (let L = minL; L <= maxL; L += 2) { const s0 = b - L; let xy = 0, yy = 1e-9; for (let i = 0; i < XF; i += 2) { const x = c[e0 + i], y = c[s0 + i]; xy += x * y; yy += y * y; }
    const sc = xy / Math.sqrt(yy * ee) - 0.15 * (L - minL) / (maxL - minL || 1); if (sc > best) { best = sc; bl = L; } }
  return b - bl;
}
// lay the pieces from..to (indexes) into output samples r0..r1 (each piece writes only its own o0..o1)
function wpBeatsRender(chans, sr, cuts, pcs, from, to, r0, r1) {
  const C = chans.length, XF = Math.round(sr * 0.004), out = chans.map(() => new Float32Array(r1 - r0));
  for (let s = from; s < to; s++) {
    const a = cuts[s], b = cuts[s + 1], o0 = pcs[s][0], o1 = pcs[s][1]; if (o1 <= o0) continue;
    const need = o1 - o0, len = b - a;
    for (let c = 0; c < C; c++) { const src = chans[c], dst = out[c];
      if (need <= len) { // faster: play the start of the piece, fade out over the last few ms
        for (let i = 0; i < need; i++) { const k = o0 + i - r0; if (k < 0 || o0 + i < 0) continue; const f = i > need - XF ? (need - i) / XF : 1; dst[k] += src[a + i] * f; } }
      else { // slower: the whole piece, then its second half again and again (crossfaded) until the next hit
        for (let i = 0; i < len; i++) { const k = o0 + i; if (k >= 0) dst[k - r0] += src[a + i] * (i >= len - XF ? (len - i) / XF : 1); }
        // Andy 22:02 Dec 18 "the drums stutter when it crosses a warp marker": the tail used to repeat the piece's SECOND HALF (a jump
        // back of 100 ms or more, heard as a stutter on every slowed stretch). Now the loop is only the last few tens of ms, at the
        // spot where the end of the piece matches best (wpTailLoop), so the extra time is filled with the sound's own sustain.
        const L0 = wpTailLoop(chans[0], a, b, XF, sr), Ll = b - L0; let pos = o0 + len - XF;
        if (Ll > 4 * XF) while (pos < o1) { for (let i = 0; i < Ll && pos + i < o1; i++) { const k = pos + i; if (k < 0) continue; const fi = i < XF ? i / XF : 1, fo = i >= Ll - XF ? (Ll - i) / XF : 1, end = o1 - k < XF ? (o1 - k) / XF : 1; dst[k - r0] += src[L0 + i] * fi * fo * end; } pos += Ll - XF; }
      } }
  }
  return out;
}
function wpBeats(chans, sr, tl, cuts) {
  const nOut = Math.max(1, Math.ceil(tl.len * sr)); cuts = cuts || wpCuts(chans, sr); const cm = wpCutsAt(cuts, sr, tl);
  const pcs = wpPieces(cm, sr, tl, nOut), out = wpBeatsRender(chans, sr, cm, pcs, 0, pcs.length, 0, nOut); out.cuts = cuts; return out;
}
// after a marker moved: only the pieces that land somewhere new are laid again (same length song), the rest stay as they were
function wpBeatsPart(chans, sr, tl, oldTl, cuts) {
  const nOut = Math.max(1, Math.ceil(tl.len * sr));
  if (!cuts || Math.abs(oldTl.len - tl.len) * sr > 0.5) return null;
  const cm = wpCutsAt(cuts, sr, tl, oldTl), pcs = wpPieces(cm, sr, tl, nOut), old = wpPieces(cm, sr, oldTl, nOut);
  let f = -1, t = -1; for (let s = 0; s < pcs.length; s++) if (pcs[s][0] !== old[s][0] || pcs[s][1] !== old[s][1]) { if (f < 0) f = s; t = s + 1; }
  if (f < 0) return { r0: 0, out: chans.map(() => new Float32Array(0)), cuts };
  // the old and new pieces f..t-1 cover the same stretch of output from end to end (the pieces either side didn't move)
  const r0 = Math.max(0, Math.min(pcs[f][0], old[f][0])), r1 = Math.min(nOut, Math.max(pcs[t - 1][1], old[t - 1][1]));
  return { r0, out: wpBeatsRender(chans, sr, cm, pcs, f, t, r0, r1), cuts };
}
// Andy 15:45 Dec 18 "prioritize what's around the beat 1 first then populate outwards": only warped seconds u0..u1, made
// first so Play can start there while the whole song is stretched. Returns { r0 (first sample), out }.
function wpNear(chans, sr, tl, u0, u1, beats, pre) {  // pre: the worker's kept drum cuts (beats) or plan
  const nOut = Math.max(1, Math.ceil(tl.len * sr));
  let r0 = Math.max(0, Math.round(u0 * sr)), r1 = Math.min(nOut, Math.round(u1 * sr));
  if (r1 <= r0) return null;
  if (beats) {
    const cuts = wpCutsAt(pre || wpCuts(chans, sr), sr, tl), pcs = wpPieces(cuts, sr, tl, nOut);
    let f = 0; while (f < pcs.length - 1 && pcs[f][1] <= r0) f++;
    let t = f + 1; while (t < pcs.length && pcs[t][0] < r1) t++;
    r0 = Math.max(0, Math.min(r0, pcs[f][0])); r1 = Math.min(nOut, Math.max(r1, pcs[t - 1][1]));
    return { r0, out: wpBeatsRender(chans, sr, cuts, pcs, f, t, r0, r1) };
  }
  const P = pre || wpPlan(chans, sr), H = P.H, k0 = Math.max(0, Math.floor(r0 / H) - 4), pos = new Int32Array(Math.min(Math.ceil(nOut / H), Math.ceil(r1 / H)));
  let prev = null; for (let k = k0; k < pos.length; k++) { pos[k] = wpPick(P, prev, wpWant(P, tl, k * H)); prev = pos[k]; }
  r0 = k0 ? (k0 + 3) * H : 0;  // a full overlap of picked frames lands on every sample from here
  return { r0, out: wpRender(P, pos, r0, r1) };
}
// ---------- Complex: the full song, Tonal and Vocals stretched by Signalsmith Stretch ----------
// Andy 04:45 Dec 21 "use a cleaner warping algo like Complex Pro": WSOLA (above) moves whole slices of the sound, which smears
// chords and voices and doubles some hits. Signalsmith Stretch (MIT, app/ui/signalsmith-stretch.js, a WebAssembly
// build) changes the length in the frequency domain, the same family as Live's Complex / Complex Pro. It is fed sample by
// sample from the warp map, so every hit lands where the grid puts it (within 1 ms in tests/test_warp_stretch.py; the
// Dec 18 try ran it in real time and drifted ±100 ms, this does not). m = the loaded module.
const WP_SS_BLOCK = 512;
function wpSSRender(m, chans, sr, tl, r0, r1) {  // output samples r0..r1 of the warped copy
  const C = chans.length, nIn = chans[0].length, out = chans.map(() => new Float32Array(Math.max(0, r1 - r0)));
  if (typeof WP_SS_CHEAP !== 'undefined' && WP_SS_CHEAP) m._presetCheaper(C, sr); else m._presetDefault(C, sr); m._reset();
  const inLat = m._inputLatency(), outLat = m._outputLatency(), BL = Math.max(8192, 2 * (inLat + outLat)), B = WP_SS_BLOCK;
  const ptr = m._setBuffers(C, BL), view = (c, n) => new Float32Array(m.HEAP8.buffer, ptr + BL * 4 * c, n), outv = (c, n) => new Float32Array(m.HEAP8.buffer, ptr + BL * 4 * (c + C), n);
  const srcAt = (o) => Math.round(tl.sec(o / sr) * sr);  // output sample -> input sample
  const fill = (c, a, n) => { const d = view(c, n), src = chans[c]; for (let i = 0; i < n; i++) { const q = a + i; d[i] = q >= 0 && q < nIn ? src[q] : 0; } };
  let o = r0 - outLat - B * 8, inEnd = srcAt(o + outLat) + inLat;  // a few blocks before r0 so the stretch has settled
  { const L = inLat + outLat; for (let c = 0; c < C; c++) fill(c, inEnd - L, L); m._seek(L, 1); }
  while (o < r1) {
    let nin = srcAt(o + B + outLat) + inLat - inEnd; if (nin < 0) nin = 0; if (nin > BL) nin = BL;
    for (let c = 0; c < C; c++) fill(c, inEnd, nin);
    m._process(nin, B); inEnd += nin;
    for (let c = 0; c < C; c++) { const d = outv(c, B), dst = out[c]; for (let i = 0; i < B; i++) { const k = o + i - r0; if (k >= 0 && k < dst.length) dst[k] = d[i]; } }
    o += B;
  }
  return out;
}
// seconds crossfaded where a redone stretch meets the copy it goes into: the two carry the same sound but not the same wave
// (a frequency-domain stretch's phases depend on where it started), so the fade is equal-power and long enough not to dip
// Settings › Check (Andy's grill Dec 24): "Crossfade after an edit" (ms) and "Quality" (Best = presetDefault, Cheaper =
// presetCheaper) are kept in this browser; the warp workers read them when they start (wpRestart after a change)
const wpLS = (k) => (typeof localStorage !== 'undefined' ? localStorage.getItem(k) : null);  // none in node tests
let WP_SS_XF = (+wpLS('stemapp.ssXfMs') || 30) / 1000;
let WP_SS_CHEAP = wpLS('stemapp.ssQuality') === 'cheaper' ? 1 : 0;
function wpRestart() { WP_SS_XF = (+wpLS('stemapp.ssXfMs') || 30) / 1000; WP_SS_CHEAP = wpLS('stemapp.ssQuality') === 'cheaper' ? 1 : 0;
  for (const x of WP.workers) if (x) x.terminate(); WP.workers = []; }
// after a marker moved: only the output that now comes from somewhere else is made again (and a little either side,
// crossfaded in by the page). null when the song's length changed or most of it moved.
function wpSSPart(m, chans, sr, tl, oldTl) {
  const nOut = Math.max(1, Math.ceil(tl.len * sr)); if (Math.abs(oldTl.len - tl.len) * sr > 0.5) return null;
  let a = -1, b = -1; for (let o = 0; o < nOut; o += 256) if (Math.abs(tl.sec(o / sr) - oldTl.sec(o / sr)) * sr > 0.25) { if (a < 0) a = o; b = o; }
  if (a < 0) return { r0: 0, out: chans.map(() => new Float32Array(0)), xf: 0 };
  if (b - a > nOut / 2) return null;
  const pad = Math.round(sr * 0.05), r0 = Math.max(0, a - 256 - pad), r1 = Math.min(nOut, b + 256 + pad);
  return { r0, out: wpSSRender(m, chans, sr, tl, r0, r1), xf: Math.round(sr * WP_SS_XF) };
}
// ---------- the warp worker's side ----------
// Andy 04:45 Dec 21 "why when I warp and play back it's very sluggish": every warp edit used to copy every song file (the
// full song and three stems, ~90 MB each for 4 minutes) and hand the copies to the workers again, then build each new copy
// out of three more full-length arrays. Now each file's samples are handed to its worker once and stay there (with the
// stretch plan and the drum cuts worked out once); a job is only the warp map. A worker keeps its last WP_KEEP files and
// asks for one again ({need}) if it was let go.
const WP_KEEP = 2;  // per worker: the open song's four files and the next Check song's, across four workers
function wpJobs(post, ssMod = () => null) {  // ssMod: the Signalsmith module once loaded (null: WSOLA for every non-drum file)
  const store = new Map();  // audio id -> { chans, P (stretch plan), cuts (drum hits) }
  return (d) => {
    const { id, aid, pts, oldPts, st, dur, sr, mode, near, bpm, oldBpm } = d; let A = store.get(aid);
    if (d.chans) A = { chans: d.chans };
    if (!A) return post({ id, need: true });
    store.delete(aid); store.set(aid, A); while (store.size > WP_KEEP) store.delete(store.keys().next().value);
    const chans = A.chans, tl = wpTimeline(pts, dur, bpm), beats = mode === 'beats', m = beats ? null : ssMod();
    if (m) {  // Complex: no plan to keep; the state passed back is just 'ss' (a WSOLA copy's state means: do it all again)
      const part = oldPts && st === 'ss' ? wpSSPart(m, chans, sr, tl, wpTimeline(oldPts, dur, oldBpm)) : null, nOut = Math.max(1, Math.ceil(tl.len * sr));
      if (!part && near) { const r0 = Math.max(0, Math.round(near[0] * sr)), r1 = Math.min(nOut, Math.round(near[1] * sr)); if (r1 > r0) { const o = wpSSRender(m, chans, sr, tl, r0, r1); post({ id, near: true, out: o, r0 }, o.map((x) => x.buffer)); } }
      const out = part ? part.out : wpSSRender(m, chans, sr, tl, 0, nOut);
      return post({ id, out, r0: part ? part.r0 : 0, xf: part ? part.xf : 0, part: !!part, st: 'ss' }, out.map((x) => x.buffer));
    }
    if (beats) A.cuts = A.cuts || wpCuts(chans, sr); else A.P = A.P || wpPlan(chans, sr);
    const part = oldPts && st && st !== 'ss' ? (beats ? wpBeatsPart(chans, sr, tl, wpTimeline(oldPts, dur, oldBpm), st) : wpStretchPart(chans, sr, tl, wpTimeline(oldPts, dur, oldBpm), st, A.P)) : null;
    if (!part && near) { const nr = wpNear(chans, sr, tl, near[0], near[1], beats, beats ? A.cuts : A.P); if (nr) post({ id, near: true, out: nr.out, r0: nr.r0 }, nr.out.map((x) => x.buffer)); }
    let out, r0 = 0, nst;
    if (part) { r0 = part.r0; out = part.out; nst = beats ? part.cuts : part.pos; }
    else { const o = beats ? wpBeats(chans, sr, tl, A.cuts) : wpStretch(chans, sr, tl, A.P); nst = beats ? o.cuts : o.pos; out = Array.from(o); }
    post({ id, out, r0, part: !!part, st: nst }, out.map((x) => x.buffer));
  };
}
if (typeof module !== 'undefined') module.exports = { wpSSRender, wpSSPart, wpJobs, wpPlan, wpCuts, wpCutsAt, wpInterp, wpTimeline, wpIsStraight, wpStretch, wpStretchPart, wpOnsets, wpBeats, wpBeatsPart, wpNear, wpTailLoop };

// ---------- in the page: one warped copy per audio (full song or a stem), made in the background ----------
if (typeof window !== 'undefined') {
  var WP = { cache: new WeakMap(), workers: [], jobs: new Map(), seq: 0, preT: 0, aids: 0 };
  // playback is always warped (Andy 01:06 Dec 18: the hidden Warp on/off switch was removed)
}
const wpSig = (pts) => pts.map((p) => (+p[0]).toFixed(4) + ':' + (+p[1]).toFixed(5)).join(',');
// the map playback warps to: the full song's warp markers (all stems share them), or none
const wpHandBpm = () => (typeof handOn === 'function' && handOn() && S.hand.bpm) || 0;
const wpSigH = (pts) => wpSig(pts) + (wpHandBpm() ? '|' + wpHandBpm() : '');  // the map plus the BPM he set (by hand)
function wpPts() { if (!S.warp || S.warp.length < 2 || S.version) return null; const p = mapPts(); return p && p.length >= 2 ? p : null; }
// Andy 15:44 Dec 18: after a regrid Play waited while one worker warped the song's files in turn: four workers, and each
// file always goes to the same one (its samples stay there, wpJobs). A fifth works on the next Check song alone, so an edit
// on the open song never waits behind the next song's warm-up.
const WP_AHEAD = 4;
function wpWorker(i) {
  if (WP.workers[i]) return WP.workers[i];
  const code = [wpInterp, wpSections, wpMainTempo, wpSongTempo, wpTimeline, wpPlan, wpPick, wpFit, wpRender, wpStretch, wpStretchPart, wpOnsets, wpCuts, wpCutsAt, wpTailLoop, wpBeatsRender, wpBeats, wpBeatsPart, wpNear, wpSSRender, wpSSPart, wpJobs].map(String).join('\n') +
    '\nconst wpWant = ' + String(wpWant) + ', wpPieces = ' + String(wpPieces) + ', WP_KEEP = ' + (i === WP_AHEAD ? 1 : WP_KEEP) + ', WP_SS_BLOCK = ' + WP_SS_BLOCK + ', WP_SS_XF = ' + WP_SS_XF + ', WP_SS_CHEAP = ' + WP_SS_CHEAP + ';' +
    // Signalsmith loads once per worker; jobs wait for it in turn (if it can't load, WSOLA does the job as before)
    '\nlet SSM = null, q = Promise.resolve();' + (WP_COMPLEX ? ' try { importScripts(' + JSON.stringify(new URL('ui/signalsmith-stretch.js', location.href).href) + '); q = SignalsmithStretch().then((m) => { SSM = m; }).catch(() => {}); } catch (x) {}' : '') +
    '\nconst wpRun = wpJobs((m, t) => postMessage(m, t), () => SSM); onmessage = (e) => { q = q.then(() => wpRun(e.data)); };';
  const w = WP.workers[i] = new Worker(URL.createObjectURL(new Blob([code], { type: 'text/javascript' })));
  w.onmessage = (e) => { const j = WP.jobs.get(e.data.id); if (!e.data.near && !e.data.need) WP.jobs.delete(e.data.id); if (j) j(e.data); };
  w.onerror = () => { for (const j of WP.jobs.values()) j(null); WP.jobs.clear(); for (const x of WP.workers) if (x) x.terminate(); WP.workers = []; };
  return w;
}
// send a job for audio a to its worker; the samples go along only when the worker asks for them (first time, or let go)
const WP_COMPLEX = true;  // the full song, Tonal and Vocals warp with Signalsmith Stretch (false: WSOLA, as before Dec 21)
function wpSend(a, msg, onReply, ahead) {
  const aid = a._wpId || (a._wpId = ++WP.aids), w = wpWorker(ahead ? WP_AHEAD : aid % 4); msg.aid = aid;
  WP.jobs.set(msg.id, (r) => { if (r && r.need) { const chans = a.data.map((d) => d.slice()); w.postMessage(Object.assign({}, msg, { chans }), chans.map((d) => d.buffer)); return; } onReply(r); });
  w.postMessage(msg);
}
// {sig, tl, ab (null = play the original as it is), st (frame spots / drum cuts, to redo only a part next time), p (promise), ready,
//  near {ab, u0, u1} (the part around Bar 1, there first; the rest of ab is silent), pn (promise: near or all of it is there)}
// Andy 19:55 Dec 21 (Heartbreaker: soloed drums sounded off, 0.39 s late after Bar 1): the drum stem plays with the same stretch
// as everything else (every hit within ~1 ms of the full track). localStorage stemapp.drumBeats = '1' brings back Beats mode.
const wpModeOf = (tag) => (tag === 'drm' && localStorage.getItem('stemapp.drumBeats') === '1' ? 'beats' : 'tones');
const wpMode = (a) => wpModeOf(S.stemAudio && a === S.stemAudio.drm ? 'drm' : '');  // the drum stem warps like Live's Beats mode
function wpGet(a, pts, mode = wpMode(a)) {  // mode: given for a song loaded ahead (not in S.stemAudio yet)
  const hb = wpHandBpm();  // by hand: one grid at his set BPM
  const sig = mode + '|' + wpSigH(pts), old = WP.cache.get(a); if (old && old.sig === sig) return old;
  const tl = wpTimeline(pts.map((q) => [+q[0], +q[1]]), a.dur, hb), c = { sig, tl, ab: null, st: null, ready: false };
  if (wpIsStraight(tl)) { c.ready = true; c.p = Promise.resolve(c); WP.cache.set(a, c); return c; }
  // build on the last finished copy of this audio (same mode, same length): only the stretch around the moved marker is redone
  const base = old && old.ready && old.ab && old.st && old.tl && old.sig.split('|')[0] === mode && old.ab.length === Math.max(1, Math.ceil(tl.len * a.sr)) ? old : (old && old.base) || null;
  c.base = base;  // kept until this copy is made, so a quick second move still builds on a finished copy
  // made first: the part around where Play will start (the play line while it plays, else the cursor, else Bar 1)
  const own = a === S.full || Object.values(S.stemAudio || {}).includes(a), at = own ? (S.playing && S.playBeat != null ? S.playBeat : S.cursor != null ? S.cursor : 0) : 0;
  // looping (Check's parts loop, a highlight): start the first part at the loop's start, so the whole loop is in it and Play
  // goes on at once after a marker move, instead of waiting for every file to be warped end to end (Andy 2026-12-22)
  const lp = own && S.playing && S.playL && S.playL[1] - S.playL[0] < WP_NEAR[1] - WP_NEAR[0] - 1 ? tl.u(S.playL[0]) : null;
  const c0 = lp != null ? lp + 1 : tl.uOfBeat(at);
  const near = [Math.max(0, c0 + WP_NEAR[0]), Math.min(tl.len, c0 + WP_NEAR[1])];
  let gotNear; c.pn = new Promise((res) => { gotNear = res; });
  c.p = new Promise((res) => { const id = ++WP.seq;
    wpSend(a, { id, mode, near, pts: tl.pts, bpm: tl.bpm, oldPts: base ? base.tl.pts : null, oldBpm: base ? base.tl.bpm : null, st: base ? base.st : null, dur: a.dur, sr: a.sr }, (r) => { if (!r || !r.near) return res(r);
      const ab = actx.createBuffer(r.out.length, Math.max(1, Math.ceil(tl.len * a.sr)), a.sr); r.out.forEach((d, k) => ab.copyToChannel(d, k, r.r0));
      c.near = { ab, u0: r.r0 / a.sr, u1: (r.r0 + r.out[0].length) / a.sr }; gotNear(c); }, !own); })
    .then(async (r) => {
      const out = r && r.out;
      if (out && out.length) {
        const n = r.part ? base.ab.length : out[0].length, ab = actx.createBuffer(out.length, n, a.sr);
        // one channel at a time, letting the page draw in between (Andy 02:09 Dec 27: copying a whole song's channels in
        // one go held the play line ~0.1 s about 1.5 s after Play)
        for (let k = 0; k < out.length; k++) { const d = out[k]; if (r.part) { const old = base.ab.getChannelData(k); wpXfade(d, old, r.r0, r.xf); ab.copyToChannel(old, k); ab.copyToChannel(d.subarray(0, Math.max(0, Math.min(d.length, n - r.r0))), k, r.r0); } else ab.copyToChannel(d, k);  // the old copy, then the changed stretch over it
          await new Promise((res) => setTimeout(res, 0)); }
        c.ab = ab; c.st = r.st;
      } else c.tl = null;
      c.ready = true; c.base = null; c.near = null; gotNear(c); return c; });
  WP.cache.set(a, c); return c;
}
// a redone stretch d (starting at sample r0) fades in from the old copy over its first xf samples and back out over its last
function wpXfade(d, old, r0, xf) { if (!(xf > 0) || d.length < 2 * xf) return;
  for (let i = 0; i < xf; i++) { const w = Math.sin(0.5 * Math.PI * i / xf), v = Math.cos(0.5 * Math.PI * i / xf), j = d.length - 1 - i;
    if (r0 + i < old.length) d[i] = old[r0 + i] * v + d[i] * w; if (r0 + j < old.length) d[j] = old[r0 + j] * v + d[j] * w; } }
// ---------- GETTING A SONG READY TO PLAY (Dec 18 architecture idea 4) ----------
// One place for the warm-up: which files a song plays from, warping them ahead (the open song after a move, the next
// Check song while he works), and when a copy is far enough along to start playing. wpGet above makes one copy.
const WP_NEAR = [-1, 10];  // (Andy 01:59 Dec 27: "after i move bar 1 have to wait a moment": was [-2, 20], half the work before Play) seconds around the play line (Bar 1 at first) warped first, so Play can start before the whole copy is made
const WP_PLAY_AHEAD = 8;   // seconds a not-yet-whole copy must hold past the play point (when not looping)
// the open song's audio, [[tag, audio], ...]: the full song first, then its stems (Play waits for the ones that sound together)
function wpSongAudio() { return [['ful', S.full], ...Object.entries(S.stemAudio || {})].filter(([, a]) => hasSamples(a)); }  // fake: the quick outline, no samples yet
// warp each [tag, audio] to the map pts; inTurn: one after another (a song loaded ahead must not hold up the open one)
async function wpWarm(list, pts, inTurn) { const out = [];
  for (const [tag, a] of list) { const c = wpGet(a, pts, wpModeOf(tag)); out.push(c); if (inTurn) await c.p; }
  return Promise.all(out.map((c) => c.p)); }
// a copy can play from t0 (seconds in the file), looping L when given, once it is whole, or once the part around Bar 1
// is there and the play point (and the loop) sit inside it
function wpPlayable(x, t0, L) { if (!x || x.ready) return true; if (!x.near) return false;
  const u = x.tl.u(t0), end = L ? x.tl.u(L[1]) : u + WP_PLAY_AHEAD;
  return u >= x.near.u0 - 0.01 && end <= x.near.u1 && (!L || x.tl.u(L[0]) >= x.near.u0 - 0.01); }
// make the warped copies soon after the warp map settles (a regrid remakes them all), so Play starts at once: Play
// waits for the full song and the stems that sound with it, not only the selected one
function wpPrewarm() {
  const pts = wpPts(); if (!pts) return; const all = wpSongAudio(), sig = wpSigH(pts);
  if (all.every(([tag, a]) => { const c = WP.cache.get(a); return c && c.sig === wpModeOf(tag) + '|' + sig; })) return;
  clearTimeout(WP.preT); const go = () => { if (ptrDown) { WP.preT = setTimeout(go, 250); return; } const p2 = wpPts(); if (p2 && !S.playing) wpWarm(wpSongAudio(), p2); };  // never while a marker is being dragged
  WP.preT = setTimeout(go, 120);
}
