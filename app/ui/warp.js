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
function wpInterp(x, pts, xi, yi) {
  let k = 0; while (k < pts.length - 2 && pts[k + 1][xi] < x) k++;
  const a = pts[k], b = pts[k + 1]; return a[yi] + (x - a[xi]) * (b[yi] - a[yi]) / ((b[xi] - a[xi]) || 1e-9);
}
// the warped timeline for a map: the song's own tempo (first to last marker) and where beat B0 sits
function wpTimeline(pts, dur) {
  const n = pts.length, bpm = 60 * (pts[n - 1][0] - pts[0][0]) / ((pts[n - 1][1] - pts[0][1]) || 1);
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
// Frames of ~46 ms overlap by half (Hann windows sum to 1). Where the music needs no stretching the frames continue
// seamlessly (an exact copy); elsewhere each frame is nudged (±6 ms, so hits stay on time) to the spot that best continues the last one.
function wpStretch(chans, sr, tl) {
  const N = sr >= 88000 ? 4096 : 2048, H = N / 2, S = Math.round(sr * 0.006), D = 8;  // frame, hop, search reach, decimation
  const nIn = chans[0].length, nOut = Math.max(1, Math.ceil(tl.len * sr)), C = chans.length;
  const out = chans.map(() => new Float32Array(nOut + N)), win = new Float32Array(N);
  for (let i = 0; i < N; i++) win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / N);  // periodic Hann: 50% overlap sums to 1
  // a small mono copy (every D-th sample) for the search
  const nd = Math.ceil(nIn / D), mono = new Float32Array(nd);
  for (let j = 0; j < nd; j++) { let v = 0; for (let c = 0; c < C; c++) v += chans[c][j * D] || 0; mono[j] = v; }
  const L = Math.floor(H / D), Sd = Math.ceil(S / D);
  let prev = null;
  for (let o = 0; o < nOut; o += H) {
    // where this frame's centre sits in the original, then its start
    const want = Math.round(tl.sec((o + H) / sr) * sr) - H;
    let pos = want;
    if (prev != null) {
      const nat = prev + H;  // the seamless continuation of the last frame
      if (Math.abs(nat - want) <= 48) pos = nat;
      else { // best match to the continuation over the overlap, on the small copy, then refined at full rate
        const nd0 = Math.floor(nat / D); let best = -Infinity, bd = 0;
        const c0 = Math.floor(want / D);
        for (let d = -Sd; d <= Sd; d++) { const s = c0 + d; if (s < 0 || s + L >= nd || nd0 < 0 || nd0 + L >= nd) continue;
          let xy = 0, xx = 1e-9, yy = 1e-9; for (let j = 0; j < L; j++) { const x = mono[nd0 + j], y = mono[s + j]; xy += x * y; xx += x * x; yy += y * y; }
          const sc = xy / Math.sqrt(xx * yy) - 0.3 * Math.abs(s * D - want) / S;  // pulled toward where the grid says, so it never drifts
          if (sc > best) { best = sc; bd = s * D; } }
        if (best === -Infinity) pos = want;
        else { let b2 = -Infinity, bp = bd; const c = chans[0];
          for (let d = -D; d <= D; d++) { const s = bd + d; if (s < 0 || s + H >= nIn || nat < 0 || nat + H >= nIn) continue;
            let xy = 0, xx = 1e-9, yy = 1e-9; for (let j = 0; j < H; j += 4) { const x = c[nat + j], y = c[s + j]; xy += x * y; xx += x * x; yy += y * y; }
            const sc = xy / Math.sqrt(xx * yy); if (sc > b2) { b2 = sc; bp = s; } }
          pos = bp; }
      }
    }
    for (let c = 0; c < C; c++) { const src = chans[c], dst = out[c];
      for (let i = 0; i < N; i++) { const k = pos + i; if (k >= 0 && k < nIn) dst[o + i] += src[k] * win[i]; } }
    prev = pos;
  }
  // the very first half-frame has only one window on it: undo the fade-in there
  for (let c = 0; c < C; c++) { const d = out[c]; for (let i = 0; i < H && i < nOut; i++) { const w = win[i]; if (w > 0.05) d[i] /= w; else d[i] = 0; } }
  return out.map((d) => d.subarray(0, nOut));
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
function wpBeats(chans, sr, tl) {
  const nIn = chans[0].length, nOut = Math.max(1, Math.ceil(tl.len * sr)), C = chans.length, XF = Math.round(sr * 0.004);
  const out = chans.map(() => new Float32Array(nOut)), on = wpOnsets(chans, sr);
  const cuts = [0].concat(on.filter((x) => x > 0)).concat([nIn]);
  for (let s = 0; s < cuts.length - 1; s++) {
    const a = cuts[s], b = cuts[s + 1], o0 = Math.round(tl.u(a / sr) * sr), o1 = Math.min(nOut, Math.round(tl.u(b / sr) * sr)); if (o1 <= o0) continue;
    const need = o1 - o0, len = b - a;
    for (let c = 0; c < C; c++) { const src = chans[c], dst = out[c];
      if (need <= len) { // faster: play the start of the piece, fade out over the last few ms
        for (let i = 0; i < need; i++) { const k = o0 + i; if (k < 0) continue; const f = i > need - XF ? (need - i) / XF : 1; dst[k] += src[a + i] * f; } }
      else { // slower: the whole piece, then its second half again and again (crossfaded) until the next hit
        for (let i = 0; i < len; i++) { const k = o0 + i; if (k >= 0) dst[k] += src[a + i] * (i >= len - XF ? (len - i) / XF : 1); }
        const L0 = a + (len >> 1), Ll = b - L0; let pos = o0 + len - XF;
        if (Ll > 4 * XF) while (pos < o1) { for (let i = 0; i < Ll && pos + i < o1; i++) { const k = pos + i; if (k < 0) continue; const fi = i < XF ? i / XF : 1, fo = i >= Ll - XF ? (Ll - i) / XF : 1, end = o1 - k < XF ? (o1 - k) / XF : 1; dst[k] += src[L0 + i] * fi * fo * end; } pos += Ll - XF; }
      } }
  }
  return out;
}
if (typeof module !== 'undefined') module.exports = { wpInterp, wpTimeline, wpIsStraight, wpStretch, wpOnsets, wpBeats };

// ---------- in the page: one warped copy per audio (full song or a stem), made in the background ----------
if (typeof window !== 'undefined') {
  var WP = { cache: new WeakMap(), worker: null, jobs: new Map(), seq: 0, preT: 0 };
  // Live's clip Warp switch: on unless turned off (the W key in the song view)
  WP.on = localStorage.getItem('stemapp.warpPlay') !== '0';
}
const wpSig = (pts) => pts.map((p) => (+p[0]).toFixed(4) + ':' + (+p[1]).toFixed(5)).join(',');
// the map playback warps to: the full song's warp markers (all stems share them), or none
function wpPts() { if (!WP.on || !S.warp || S.warp.length < 2 || S.version) return null; const p = mapPts(); return p && p.length >= 2 ? p : null; }
function wpWorker() {
  if (WP.worker) return WP.worker;
  const code = [wpInterp, wpTimeline, wpStretch, wpOnsets, wpBeats].map(String).join('\n') +
    '\nonmessage = (e) => { const { id, pts, dur, sr, chans, mode } = e.data; const out = (mode === "beats" ? wpBeats : wpStretch)(chans, sr, wpTimeline(pts, dur)).map((d) => d.slice()); postMessage({ id, out }, out.map((d) => d.buffer)); };';
  WP.worker = new Worker(URL.createObjectURL(new Blob([code], { type: 'text/javascript' })));
  WP.worker.onmessage = (e) => { const j = WP.jobs.get(e.data.id); WP.jobs.delete(e.data.id); if (j) j(e.data.out); };
  WP.worker.onerror = () => { for (const j of WP.jobs.values()) j(null); WP.jobs.clear(); WP.worker = null; };
  return WP.worker;
}
// {sig, tl, ab (null = play the original as it is), p (promise), ready}
const wpMode = (a) => (S.stemAudio && a === S.stemAudio.drm ? 'beats' : 'tones');  // the drum stem warps like Live's Beats mode
function wpGet(a, pts) {
  const mode = wpMode(a), sig = mode + '|' + wpSig(pts), old = WP.cache.get(a); if (old && old.sig === sig) return old;
  const tl = wpTimeline(pts.map((q) => [+q[0], +q[1]]), a.dur), c = { sig, tl, ab: null, ready: false };
  if (wpIsStraight(tl)) { c.ready = true; c.p = Promise.resolve(c); }
  else c.p = new Promise((res) => { const id = ++WP.seq; WP.jobs.set(id, res);
    wpWorker().postMessage({ id, mode, pts: tl.pts, dur: a.dur, sr: a.sr, chans: a.data.map((d) => d.slice()) }); })
    .then((out) => { if (out && out.length) { const ab = actx.createBuffer(out.length, out[0].length, a.sr); out.forEach((d, k) => ab.copyToChannel(d, k)); c.ab = ab; } else c.tl = null; c.ready = true; return c; });
  WP.cache.set(a, c); return c;
}
// make the selected stem's warped copy soon after the warp map settles, so Play starts at once
function wpPrewarm() {
  const pts = wpPts(); if (!pts) return; const a = (S.clip && S.clip !== 'ful' && S.stemAudio[S.clip]) || S.full; if (!a) return;
  const c = WP.cache.get(a); if (c && c.sig === wpMode(a) + '|' + wpSig(pts)) return;
  clearTimeout(WP.preT); const go = () => { if (ptrDown) { WP.preT = setTimeout(go, 250); return; } const p2 = wpPts(); if (p2 && !S.playing) wpGet(a, p2); };  // never while a marker is being dragged
  WP.preT = setTimeout(go, 350);
}
