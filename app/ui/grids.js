// Pick the closest beat grid (Andy 19:32 UTC Dec 27: "a check where i can see all checks and choose which one is closest
// then make modifications if i need to"; card 19:35: all three on the waveform). Songs that other beat finders were run
// on (engine.alt_grids: BeatNet+, PLPDP, worked out ahead of time on the Mac) open Check on a "Beat grid" question: three
// thin rows of ticks under the bar numbers, one per finder, the 1 of each bar taller. 1, 2, 3 or a click on a row uses
// that finder's grid: Scan's work is redone from it (its tempo, its Bar 1, Q's warp), and Enter goes on to Tempo, Bar 1
// and the warp as always. 1 puts Scan's back.
const GR = { scan: {}, pick: null };
const GR_ROW = 16, GR_GAP = 2, GR_TOP = 4;  // the rows' height, gap and top on the waveform (px)
function gridsOn() { return !!(S.song && S.info && S.info.grids && Object.keys(S.info.grids).length && typeof handOn === 'function' && handOn() && S.hand && S.hand.guess > 0); }
// [[key, grid]], Scan's first: its grid as the song opened (kept, so it can be picked again after another)
function gridList() {
  if (!gridsOn()) return [];
  const rel = S.song;
  if (!GR.scan[rel]) GR.scan[rel] = { name: 'Scan', beats: (S.info.beats || []).slice(), downs: (S.info.downs || []).slice(), bpm: S.hand.guess, bar1: S.info.suggested && S.info.suggested.t != null ? +S.info.suggested.t : ((S.warp || []).find((m) => m[0] === 0) || [])[1] };
  // Andy 22:42 UTC Dec 27 (Books, ~133 heard by Scan at 67): a finder row follows the tempo he picks. When his tempo is the
  // finder's own (and not Scan's), all its beats stay; otherwise they're fitted to Scan's count as before
  const sc = GR.scan[rel], t = S.hand.bpm || S.hand.guess, near = (a, b) => a > 0 && b > 0 && Math.abs(a / b - 1) < 0.04;
  const key = (t > 0 ? hR2(t) : 0) + '';
  if (!GR.fit || GR.fit.g !== S.info.grids || GR.fit.t !== key) GR.fit = { g: S.info.grids, t: key, l: Object.entries(S.info.grids).map(([k, g]) => [k, near(+g.bpm, t) && !near(sc.bpm, t) ? g : gridFit(g, sc)]) };
  return [['scan', sc], ...GR.fit.l];
}
// Andy 20:40 UTC Dec 27 (Amel Larrieux - Make Me Whole, 69: "why does plpdp go double time?"): PLPDP follows the strongest
// pulse a few seconds at a time, so a busy eighth-note stretch (1:30-2:00 there) or a whole song (BeatNet+ at 143) comes
// out at double Scan's tempo. Only the finder beat nearest each of Scan's beats stays (Scan's count, the finder's spots);
// a Scan beat with no finder beat of its own (the finder at half time there) keeps Scan's. Its 1s stay where they're still beats.
function gridFit(g, sc) {
  const B = (sc.beats || []).slice().sort((a, b) => a - b), P = g.beats.map(Number).sort((a, b) => a - b);
  if (B.length < 8 || P.length < 8) return g;
  const d = B.slice(1).map((x, i) => x - B[i]).sort((x, y) => x - y), spb = d[d.length >> 1];
  const idx = (a, t) => { let lo = 0, hi = a.length; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] < t) lo = m + 1; else hi = m; } return [lo - 1, lo].filter((k) => k >= 0 && k < a.length).sort((x, y) => Math.abs(a[x] - t) - Math.abs(a[y] - t))[0]; };
  // Andy 20:50 (Harry Nilsson - Never Leave, bar 53.5): where the band drags, PLPDP fit 3 beats in Scan's 2 and Q lost the
  // count for 2 bars. Scan keeps the count: inside Scan's beats, one finder beat each (the one nearest it)
  const lo = B[0] - 0.5 * spb, hi = B[B.length - 1] + 0.5 * spb, k = B.map((t) => idx(P, t)), own = new Map();
  B.forEach((t, j) => { const c = own.get(k[j]); if (c == null || Math.abs(P[k[j]] - t) < Math.abs(P[k[j]] - B[c])) own.set(k[j], j); });
  const inside = B.map((t, j) => (own.get(k[j]) === j ? P[k[j]] : t));  // a Scan beat with no finder beat of its own keeps Scan's
  let out = P.filter((t, i) => (t < lo || t > hi) && (i > 0 ? t - P[i - 1] : Infinity) >= 0.6 * spb && (i + 1 < P.length ? P[i + 1] - t : Infinity) >= 0.6 * spb).concat(inside).sort((a, b) => a - b);
  if (out.length === P.length && out.every((t, i) => t === P[i])) return g;
  const bs = new Set(out.map((t) => t.toFixed(4))), dn = g.downs.filter((t) => bs.has((+t).toFixed(4)));
  const downs = dn.length >= out.length / 8 ? dn : out.filter((_, i) => i % 4 === 0);
  const bar1 = out.reduce((a, t) => (Math.abs(t - g.bar1) < Math.abs(a - g.bar1) ? t : a), out[0]);
  const o = out.slice(1).map((x, i) => x - out[i]).sort((x, y) => x - y);
  return { ...g, beats: out, downs, bpm: 60 / o[o.length >> 1], bar1, fit: P.length - out.length };
}
const gridPicked = () => (GR.pick && GR.pick.rel === S.song ? GR.pick.k : 'scan');
const gridAsking = () => typeof railsOn === 'function' && railsOn() && typeof rlQ === 'function' && (rlQ() || {}).k === 'grid';
function gridUse(k) {
  const l = gridList(), e = l.find((x) => x[0] === k); if (!e) return;
  const g0 = e[1]; if (!(g0.bpm > 0) || g0.bar1 == null) return;
  // another finder's grid: Scan's Bar 1 moved onto its nearest beat (Scan keeps the count, its beats give the spots)
  const s1 = k !== 'scan' && l[0][1].bar1 != null ? +l[0][1].bar1 : null;
  const g = s1 == null ? g0 : { ...g0, bar1: g0.beats.reduce((a, t) => (Math.abs(t - s1) < Math.abs(a - s1) ? t : a), g0.beats[0]) };
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  partUndo();
  S.info.beats = g.beats.slice(); S.info.downs = g.downs.slice(); S.info.suggested = { ...(S.info.suggested || {}), t: +g.bar1 };
  S.warp = [[0, +g.bar1]]; S.wmulti = []; S.edit.markers = true; S.edit.drop = +g.bar1;
  // Andy 20:11 UTC Dec 27 ("PLPDP getting the hits and then i manually line up the downbeats"): another finder's grid
  // keeps Scan's tempo, its beats become the hits his markers snap to, and Q pins them from Scan's Bar 1 at once
  const sc = l[0][1], own = k !== 'scan';
  S.hand.guess = own && sc.bpm > 0 ? sc.bpm : g.bpm; S.hand.bpm = null; S.hand.scan = false; handFix();
  GR.pick = { rel: S.song, k }; GR.hits = null; S.dirty = true;
  handScanDone(0);  // Q runs at once (Andy 21:51: "some songs are loading off the grid"); he moves Bar 1 or a 1 and Q again
  if (typeof rlBar === 'function') rlBar();
  toast(own ? `${g.name}'s beats · Scan's tempo ${wpBpmTxt(hR2(S.hand.guess))} BPM` : `Scan's grid · ${wpBpmTxt(hR2(g.bpm))} BPM`, 3000,
    own ? `Its beats are the hit marks now. Drop a marker on each 1; it snaps to the nearest one. Press 1 for Scan\u2019s again.` : 'Tempo, Bar 1 and the warp redone from it.');
}
// the question joins Check's first step once the other grids arrive (they come with what Scan heard, after the song opens)
function gridMaybeAsk() {
  if (!gridsOn() || typeof railsOn !== 'function' || !railsOn() || RL.rel !== S.song || RL.step !== 0 || RL.i !== 0 || RL.qs.some((q) => q.k === 'grid')) return;
  if (reviewing()) return;  // his own grid stays
  if (GR.asked === RL.qs) return; GR.asked = RL.qs;  // once per opening of the song (Andy 21:03: reopened Dream of Sheep went straight to Tempo)
  RL.qs.unshift({ k: 'grid' }); RL.i = 0; rlBar();
  // songs with other finders' grids open on PLPDP's beats (Andy 20:10; they're only worked out for loose or drumless songs,
  // and "loose" itself flips once his own markers are saved)
  if (S.info.grids.plpdp && gridPicked() === 'scan') gridUse('plpdp');
}
// the picked finder's beats as the song's hits (song.js hitList), for the whole Check of that song
function gridHits() {
  if (!GR.pick || GR.pick.rel !== S.song || GR.pick.k === 'scan' || !S.info || !S.info.grids) return null;
  const e = gridList().find((x) => x[0] === GR.pick.k), g = e && e[1]; if (!g) return null;
  if (!GR.hits || GR.hits.g !== g) GR.hits = { g, l: g.beats.map(Number).sort((a, b) => a - b) }; return GR.hits.l;
}
function gridRows() { const W = ($('#cv') || {}).clientWidth || 0; return gridList().map(([k, g], i) => ({ k, g, y: GR_TOP + i * (GR_ROW + GR_GAP), W })); }
function gridDraw() {
  gridMaybeAsk(); if (!gridAsking()) return;
  const cv = $('#cv'); if (!cv) return; const c = cv.getContext('2d'), W = cv.clientWidth, on = gridPicked();
  const col = { scan: tok('grey-150'), beatnet: tok('vox'), plpdp: tok('ton') };
  c.save(); c.font = `12px ${tok('font')}`; c.textBaseline = 'middle';
  for (const { k, g, y } of gridRows()) {
    c.fillStyle = k === on ? 'rgba(255,255,255,.10)' : 'rgba(0,0,0,.35)'; c.fillRect(0, y, W, GR_ROW);
    if (k === on) { c.fillStyle = col.scan; c.fillRect(0, y, 3, GR_ROW); }
    c.fillStyle = col[k] || tok('grey-300'); const downs = new Set(g.downs.map((t) => t.toFixed(3)));
    for (const t of g.beats) { const x = Math.round(beatToX(beatAt(t), W)); if (x < 0 || x > W) continue; const big = downs.has(t.toFixed(3)); c.fillRect(x, y + (big ? 1 : 3), big ? 3 : 1.5, big ? GR_ROW - 2 : GR_ROW - 6); }
    const i = gridList().findIndex((x) => x[0] === k), lab = `${i + 1}  ${g.name}${k === on ? '  ✓' : ''}`, tw = c.measureText(lab).width;
    c.fillStyle = tok('grey-950'); c.fillRect(6, y + 1, tw + 10, GR_ROW - 2); c.fillStyle = col[k] || tok('grey-300'); c.fillText(lab, 11, y + GR_ROW / 2);
  }
  c.restore();
}
onAfter('draw', 'grids', 45, gridDraw);
// The click stays on the one fixed tempo grid (Andy 20:13 "itll all be on one tempo", 20:43 "why is the click changing
// speeds?"): PR 608's click on a finder's own beats wandered with the playing, so it's gone.
// a click on a row uses that grid (before the waveform's own click)
addEventListener('pointerdown', (e) => {
  if (!gridAsking() || e.button !== 0) return; const cv = $('#cv'); if (!cv || e.target !== cv) return;
  const y = e.clientY - cv.getBoundingClientRect().top, r = gridRows().find((x) => y >= x.y && y < x.y + GR_ROW); if (!r) return;
  e.preventDefault(); e.stopImmediatePropagation(); gridUse(r.k);
}, true);
