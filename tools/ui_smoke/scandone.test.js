// Test songs open with Scan's work done (Andy 21:43-21:44 Chicago Dec 20, "just check the beat 1 and auto warping is
// correct ... for the test songs"): the grid at Scan's tempo, the 1 on Scan's guess, the whole song warped by Q.
// Usage: node tools/ui_smoke/scandone.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved: the song stays unchecked for hand.test.js
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.click('[data-tab="tests"], #tabtests, button[title*="Lab"]').catch(() => {}); await p.waitForTimeout(1500);
  const cb = await p.$('.tcheck'); if (cb) { await cb.click(); await p.waitForTimeout(5000); }
  await p.waitForFunction(() => S.hand && S.hand.scan, null, { timeout: 15000 }).catch(() => {});
  const s = await p.evaluate(() => { const sg = S.info && S.info.suggested; const b1 = (S.warp.find((m) => m[0] === 0) || [])[1];
    return { test: inTestRun(S.song), on: handOn(), bpm: S.hand && S.hand.bpm, guess: S.hand && S.hand.guess, warpOff: S.warpOff, mine: handMine(S.warp).length, b1, sg: sg && sg.t, q: (rlQ() || {}).k, dirty: S.dirty }; });
  ok('D1 a test song opens by hand with the grid at Scan\'s tempo, Warp on', s.test && s.on && s.bpm > 0 && s.bpm === s.guess && !s.warpOff, s);
  ok('D2 the 1 sits on Scan\'s guess (or the first sound when the song has none)', s.sg == null ? s.b1 != null : Math.abs(s.b1 - s.sg) < 0.002, s);
  ok('D3 the whole song is warped by Q (markers on its hits)', s.mine > 8, s);
  ok('D4 Next would save it as his answer (unchanged = Scan right)', s.dirty, s);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/scandone-opens.png` });
  ok('D5 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} test-songs-open-done checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
