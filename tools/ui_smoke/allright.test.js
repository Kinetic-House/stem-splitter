// ⌘Enter on a test song = Scan is right on every step left: saves it and opens the next test song (Andy 19:08 Dec 24,
// "is there way to skip through all the steps or enter for all and save at once?").
// Usage: node tools/ui_smoke/allright.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  const saves = []; await p.route('**/api/song/save', (r) => { try { saves.push(JSON.parse(r.request().postData() || '{}')); } catch (x) { saves.push({}); } r.fulfill({ json: { ok: true } }); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.hover('#hlbtn'); await p.waitForTimeout(400); await p.click('#hlpanel [data-hllab]').catch(() => {}); await p.evaluate(() => hlHide(true));  // Lab opens from the health pop-up (Andy Dec 24) await p.waitForTimeout(1500);
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  const a = await p.evaluate(() => ({ song: S.song, on: railsOn(), wo: tWarpOnly(), q: (rlQ() || {}).k, tip: ($('#rlhint [data-rl=yes]') || {}).title || '' }));
  ok('A1 a test song is open in Check, on its first step', a.song && a.on && a.wo && !!a.q, a);
  ok('A2 the Next button tip names ⌘Enter', /⌘Enter/.test(a.tip), a.tip);
  await p.keyboard.press('Meta+Enter'); await p.waitForTimeout(7000);
  const z = await p.evaluate(() => ({ song: S.song, on: railsOn(), q: (rlQ() || {}).k }));
  ok('A3 ⌘Enter saves the song and opens the next test song', z.song && z.song !== a.song && saves.some((s) => s.rel === a.song), { a: a.song, z, saved: saves.map((s) => s.rel) });
  ok('A4 the next song starts on its first step', z.on && z.q === a.q, z);
  ok('A5 no page errors', !errs.length, errs);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
