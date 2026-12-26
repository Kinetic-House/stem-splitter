// Test songs open with Scan's work done (Andy 21:43-21:44 Chicago Dec 20, "just check the beat 1 and auto warping is
// correct ... for the test songs"): the grid at Scan's tempo, the 1 on Scan's guess, the whole song warped by Q.
// Usage: node tools/ui_smoke/scandone.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved: the song stays unchecked for hand.test.js
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.hover('#hlbtn'); await p.waitForTimeout(400); await p.click('#hlpanel [data-hllab]').catch(() => {}); await p.evaluate(() => hlHide(true));  // Lab opens from the health pop-up (Andy Dec 24) await p.waitForTimeout(1500);
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  await p.waitForFunction(() => S.hand && S.hand.scan, null, { timeout: 15000 }).catch(() => {});
  const s = await p.evaluate(() => { const sg = S.info && S.info.suggested; const b1 = (S.warp.find((m) => m[0] === 0) || [])[1];
    return { test: inTestRun(S.song), on: handOn(), bpm: S.hand && S.hand.bpm, guess: S.hand && S.hand.guess, warpOff: S.warpOff, mine: handMine(S.warp).length, ticks: (S.handQ[S.song] || []).length, last: Math.max(...handMine(S.warp).map((m) => m[0])), end: beatAt(handDur()), b1, sg: sg && sg.t, q: (rlQ() || {}).k, dirty: S.dirty }; });
  ok('D1 a test song opens by hand with the grid at Scan\'s tempo, Warp on', s.test && s.on && s.bpm > 0 && s.bpm === s.guess && !s.warpOff, s);
  ok('D2 the 1 sits on Scan\'s guess (or the first sound when the song has none)', s.sg == null ? s.b1 != null : Math.abs(s.b1 - s.sg) < 0.002, s);
  ok('D3 the whole song is warped by Q, with only the markers it needs, up to its last beat (Andy Dec 26)', s.mine >= 2 && s.ticks === s.mine - 1 && s.last > s.end - 8, s);
  ok('D4 Next would save it as his answer (unchanged = Scan right)', s.dirty, s);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/scandone-opens.png` });
  // Andy's grill Dec 21 09:27: Scan's unsure bars get an orange flag; Enter jumps to each, then Enter is Next again
  const u = await p.evaluate(() => { const bl = barLen(); S.info.unsure = [{ t: secAt(8 * bl), why: 'Tempo moves' }, { t: secAt(20 * bl + 0.5), why: 'Drums come in' }]; draw(); return { flags: document.querySelectorAll('#ruler .unsure').length, l: handUnsure().map((x) => x.n) }; });
  ok('D5 the unsure bars show orange flags at bars 9 and 21', u.l.join() === '8,20', u);
  await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  const u1 = await p.evaluate(() => ({ cur: S.cursor, bl: barLen(), song: S.song, seen: [...(S.hand.useen || [])] }));
  ok('D6 Enter jumps to the first flagged bar (song stays)', Math.abs(u1.cur - 8 * u1.bl) < 1e-6 && u1.seen.join() === '8', u1);
  await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  const u2 = await p.evaluate(() => ({ cur: S.cursor, bl: barLen(), next: handNextUnsure() }));
  ok('D7 Enter jumps to the next one; after the last, Enter is Next again', Math.abs(u2.cur - 20 * u2.bl) < 1e-6 && u2.next === false, u2);
  ok('D8 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} test-songs-open-done checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
