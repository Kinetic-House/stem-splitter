// Clicking the song's name in the waveform header jumps the Library list to that song's row (Andy 2026-12-24).
// Usage: node tools/ui_smoke/jumpsong.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(() => S.lib[S.lib.length - 1].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500);
  await p.evaluate(() => { const b = document.querySelector('.lbody'); if (b) b.scrollTop = 0; });
  await p.click('#rksong .nm, #songbar .nm'); await p.waitForTimeout(600);
  const r = await p.evaluate((r) => { const row = document.querySelector(`.lrow[data-rel="${CSS.escape(r)}"]`); if (!row) return null; const a = row.getBoundingClientRect(), l = document.querySelector('.lbody').getBoundingClientRect(); return { inView: a.top >= l.top - 1 && a.bottom <= l.bottom + 1, flash: row.classList.contains('lflash') }; }, rel);
  ok('J1 the song row is drawn and in view', r && r.inView, r);
  ok('J2 the row glows', r && r.flash, r);
  ok('J3 no page errors', !errs.length, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
