// Pick the closest beat grid in Check (Andy 19:32 UTC Dec 27; card 19:35: all three on the waveform): a song with other
// finders' grids (STATE/alt-grids, engine.alt_grids) opens Check on "Which beat grid is closest?", three rows of ticks on
// the waveform; 2 uses BeatNet+'s grid (its tempo and Bar 1, warp redone), a click on the PLPDP row uses PLPDP's, 1 puts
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
  const c = await p.evaluate(() => ({ pick: gridPicked(), guess: S.hand.guess, bpm: S.hand.bpm, b1: S.warp.find((m) => m[0] === 0)[1], q: (rlQ() || {}).k, w: S.warp.length }));
  ok('G2 2 uses BeatNet+\'s grid: its tempo and Bar 1, the song warped again, still on the question', c.pick === 'beatnet' && Math.abs(c.guess - S_BN) < 0.01 && c.bpm === c.guess && Math.abs(c.b1 - a.b1) > 0.01 && c.w > 2 && c.q === 'grid', { c, a });
  const k = await p.evaluate(() => { const got = [], was = window.clickAt; window.clickAt = (w, acc) => got.push([w, acc]); try { clicksIn(0, 20, 0); } finally { window.clickAt = was; }
    const g = S.info.grids.beatnet, u = (S.pm && S.pm.u) || ((x) => x), want = g.beats.map(u).filter((x) => x >= 0 && x < 20);
    return { n: got.length, want: want.length, acc: got.filter((x) => x[1]).length, off: Math.max(...got.map((x, i) => Math.abs(x[0] - want[i]))) }; });
  ok('G7 the click plays the picked grid\'s own beats, its 1s accented (Andy 19:49)', k.n === k.want && k.n > 10 && k.acc > 0 && k.acc < k.n && k.off < 1e-6, k);
  const r = await p.evaluate(() => { const cv = $('#cv').getBoundingClientRect(), row = gridRows()[2]; return { x: cv.left + 300, y: cv.top + row.y + 8 }; });
  await p.mouse.click(r.x, r.y); await p.waitForTimeout(800);
  const d = await p.evaluate(() => ({ pick: gridPicked(), guess: S.hand.guess }));
  ok('G3 a click on the PLPDP row uses PLPDP\'s grid', d.pick === 'plpdp' && Math.abs(d.guess - c.guess) > 0.01, d);
  await p.keyboard.press('1'); await p.waitForTimeout(800);
  const e = await p.evaluate(() => ({ pick: gridPicked(), guess: S.hand.guess, b1: S.warp.find((m) => m[0] === 0)[1] }));
  ok('G4 1 puts Scan\'s grid back (tempo and Bar 1)', e.pick === 'scan' && Math.abs(e.guess - a.guess) < 0.01 && Math.abs(e.b1 - a.b1) < 0.01, { e, a });
  await p.keyboard.press('Enter'); await p.waitForTimeout(800);
  const f = await p.evaluate(() => ({ q: (rlQ() || {}).k, rows: gridAsking() }));
  ok('G5 Enter goes on to the tempo; the rows leave the waveform', f.q === 'count' && !f.rows, f);
  ok('G8 past the question the click is the grid\'s own again', await p.evaluate(() => gridClickBeats() === null));
  ok('G6 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} beat grid checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
const S_BN = 98.04;
