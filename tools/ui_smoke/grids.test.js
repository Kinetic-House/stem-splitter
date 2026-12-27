// Pick the closest beat grid in Check (Andy 19:32 UTC Dec 27; card 19:35: all three on the waveform): a song with other
// finders' grids (STATE/alt-grids, engine.alt_grids) opens Check on "Which beat grid is closest?", three rows of ticks on
// the waveform; 2 uses BeatNet+'s beats (Scan's tempo, they become the hits, no warp: he lines up the 1s), a click on the PLPDP row uses PLPDP's, 1 puts
// Scan's back, Enter goes on to the tempo. Needs grids seeded: python3 tools/ui_smoke/seed_grids.py "$SB"
// Usage: node tools/ui_smoke/grids.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]'); await p.waitForTimeout(1500); await p.evaluate(() => hlHide(true));
  await p.click('#rpgo'); await p.waitForTimeout(8000); await p.mouse.move(700, 650); await p.waitForTimeout(800);
  const a = await p.evaluate(() => ({ q: (rlQ() || {}).k, rows: gridRows().length, hint: ($('#rlhint') || {}).innerText || '', guess: S.hand.guess, b1: S.warp.find((m) => m[0] === 0)[1] }));
  ok('G1 Check opens on "Which beat grid is closest?" with Scan, BeatNet+ and PLPDP', a.q === 'grid' && a.rows === 3 && /Which beat grid/.test(a.hint) && /BeatNet\+/.test(a.hint) && /PLPDP/.test(a.hint), a);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/grids-ask.png' });
  await p.keyboard.press('2'); await p.waitForTimeout(800);
  const c = await p.evaluate(() => { const g = gridList().find((x) => x[0] === 'beatnet')[1], b1 = S.warp.find((m) => m[0] === 0)[1];
    return { pick: gridPicked(), guess: S.hand.guess, bpm: S.hand.bpm, b1, onBeat: g.beats.some((t) => Math.abs(t - b1) < 1e-3), q: (rlQ() || {}).k, w: handMine(S.warp).length, hits: hitList().length === g.beats.length && hitList()[5] === [...g.beats].sort((x, y) => x - y)[5] }; });
  ok('G2 2 uses BeatNet+\'s beats: Scan\'s tempo kept, Bar 1 on its nearest beat, its beats are the hits, warped onto them at once (Andy 20:11, 21:51)', c.pick === 'beatnet' && Math.abs(c.guess - a.guess) < 0.01 && c.bpm === c.guess && c.onBeat && c.hits && c.w > 1 && c.q === 'grid', { c, a });
  await p.keyboard.press('Space'); await p.waitForTimeout(2500);  // the play map (S.pm) is made when it plays
  const k = await p.evaluate(() => { const got = [], was = window.clickAt; window.clickAt = (w, acc) => got.push(w); try { clicksIn(0, 20, 0); } finally { window.clickAt = was; }
    const d = got.slice(1).map((x, i) => x - got[i]); return { n: got.length, spread: Math.max(...d) - Math.min(...d) }; });
  ok('G7 the click stays on one steady tempo on another finder\'s grid (Andy 20:43)', k.n > 10 && k.spread < 0.002, k);
  await p.keyboard.press('Space'); await p.waitForTimeout(300);
  const r = await p.evaluate(() => { const cv = $('#cv').getBoundingClientRect(), row = gridRows()[2]; return { x: cv.left + 300, y: cv.top + row.y + 8 }; });
  await p.mouse.click(r.x, r.y); await p.waitForTimeout(800);
  const d = await p.evaluate(() => ({ pick: gridPicked(), guess: S.hand.guess, hits: hitList().length === gridList().find((x) => x[0] === 'plpdp')[1].beats.length }));
  ok('G3 a click on the PLPDP row uses PLPDP\'s beats', d.pick === 'plpdp' && Math.abs(d.guess - a.guess) < 0.01 && d.hits, d);
  await p.keyboard.press('1'); await p.waitForTimeout(800);
  const e = await p.evaluate(() => ({ pick: gridPicked(), guess: S.hand.guess, b1: S.warp.find((m) => m[0] === 0)[1], noGh: gridHits() === null, w: handMine(S.warp).length }));
  const gridHitsOff = e.noGh && e.w > 2;
  ok('G4 1 puts Scan\'s grid back (tempo, Bar 1, its warp, its hits)', e.pick === 'scan' && Math.abs(e.guess - a.guess) < 0.01 && Math.abs(e.b1 - a.b1) < 0.01 && gridHitsOff, { e, a });
  const L = await p.evaluate(() => { RL.qs = RL.qs.filter((q) => q.k !== 'grid'); GR.asked = null; S.info.loose = false; gridMaybeAsk(); const k = gridPicked(); gridUse('scan'); return k; });
  ok('G9 a song with grids opens on PLPDP\'s beats, loose or not (Andy 20:10, 21:03)', L === 'plpdp', L);
  const Q = await p.evaluate(() => { gridUse('plpdp'); S.info.loose = true; const kind = wholeKind(), mode = warpMode(); quantizeWhole('beat');
    const pl = gridList().find((x) => x[0] === 'plpdp')[1].beats, mk = handMine(S.warp).filter((m) => m[0] > 0), on = mk.filter((m) => pl.some((t) => Math.abs(t - m[1]) < 1e-3)).length;
    S.info.loose = false; gridUse('scan'); return { kind, mode, back: warpMode(), n: mk.length, on }; });
  ok('G10 then Q pins a warp marker on PLPDP\'s beats, every beat (Andy 20:12, 20:25)', Q.kind === 'beat' && Q.mode === 'pin' && Q.back === 'bars2' && Q.n > 3 && Q.on === Q.n, Q);
  const F = await p.evaluate(() => { const was = S.info.grids, sc = gridList()[0][1], B = sc.beats.slice().sort((a, b) => a - b), P = [];
    B.forEach((t, i) => { P.push(t + 0.01); if (i >= 40 && i < 60 && B[i + 1]) P.push((t + B[i + 1]) / 2); });  // a stretch at double time
    S.info.grids = { ...was, plpdp: { ...was.plpdp, beats: P, downs: P.filter((_, i) => i % 4 === 0) } }; const f = gridList().find((x) => x[0] === 'plpdp')[1];
    S.info.grids = was; return { n: P.length, got: f.beats.length, want: B.length, bpm: f.bpm, sc: sc.bpm }; });
  const N = await p.evaluate(() => { const was = S.info.grids, sc = gridList()[0][1], B = sc.beats.slice().sort((a, b) => a - b), P = B.map((t) => t + 0.02);
    P.push((B[50] + B[51]) / 2 + 0.1); P.sort((a, b) => a - b);  // one extra beat where the band drags (Never Leave 2:37)
    S.info.grids = { ...was, plpdp: { ...was.plpdp, beats: P, downs: P.filter((_, i) => i % 4 === 0) } }; const f = gridList().find((x) => x[0] === 'plpdp')[1];
    S.info.grids = was; return { got: f.beats.length, want: B.length, off: Math.max(...f.beats.map((t, i) => Math.abs(t - B[i] - 0.02))) }; });
  const D = await p.evaluate(() => { const was = S.info.grids, sc = gridList()[0][1], B = sc.beats.slice().sort((a, b) => a - b);
    const sp = B[1] - B[0], P = B.map((t, i) => t + (i === 41 ? 0.28 : i === 42 ? -0.2 : i === 43 ? 0.25 : 0) * sp);  // a stretch where one beat runs 1.5x and the next 0.5x (Never Leave 2:37)
    S.info.grids = { ...was, plpdp: { ...was.plpdp, beats: P, downs: P.filter((_, i) => i % 4 === 0) } }; GR.fit = null; gridUse('plpdp'); quantizeWhole('beat');
    const H = gridHits(), b1 = S.warp.find((m) => m[0] === 0)[1], i1 = H.findIndex((t) => Math.abs(t - b1) < 1e-3), mk = handMine(S.warp).filter((m) => m[0] > 0 && m[0] <= 60);
    const bad = mk.filter((m) => Math.abs(H[i1 + m[0]] - m[1]) > 2e-3).length, n = mk.length, at42 = mk.some((m) => Math.abs(m[1] - P[42]) < 2e-3);
    S.info.grids = was; GR.fit = null; gridUse('scan'); return { i1, n, bad, at42 }; });
  const T = await p.evaluate(() => { const was = S.info.grids, sc = gridList()[0][1], B = sc.beats.slice().sort((a, b) => a - b), P = [];
    B.forEach((t, i) => { P.push(t); if (B[i + 1]) P.push((t + B[i + 1]) / 2); });  // PLPDP hears it twice as fast all through (Books)
    S.info.grids = { ...was, plpdp: { ...was.plpdp, beats: P, downs: P.filter((_, i) => i % 8 === 0), bpm: 2 * sc.bpm } }; const hb = S.hand.bpm;
    S.hand.bpm = null; const atScan = gridList().find((x) => x[0] === 'plpdp')[1].beats.length;
    S.hand.bpm = 2 * sc.bpm; const atDouble = gridList().find((x) => x[0] === 'plpdp')[1].beats.length;
    S.hand.bpm = hb; S.info.grids = was; GR.fit = null; return { n: P.length, B: B.length, atScan, atDouble }; });
  ok('G14 PLPDP follows the tempo he picks: at Scan\'s it\'s fitted to Scan\'s count, at its own double tempo all its beats stay (Andy 22:42, Books)', T.atScan === T.B && T.atDouble === T.n, T);
  ok('G13 Q pins each counted beat even where the band drags hard (Andy 20:50, Never Leave)', D.i1 >= 0 && D.n >= 3 && D.bad === 0 && D.at42, D);
  ok('G12 an extra finder beat inside Scan\'s count is dropped (Andy 20:50, Never Leave bar 53.5)', N.got === N.want && N.off < 1e-6, N);
  ok('G11 a stretch where PLPDP goes double time keeps one beat per Scan beat (Andy 20:40, Make Me Whole)', F.got === F.want && Math.abs(F.bpm - F.sc) / F.sc < 0.03, F);
  await p.keyboard.press('Enter'); await p.waitForTimeout(800);
  const f = await p.evaluate(() => ({ q: (rlQ() || {}).k, rows: gridAsking() }));
  ok('G5 Enter goes on to the tempo; the rows leave the waveform', f.q === 'count' && !f.rows, f);
  ok('G6 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} beat grid checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
