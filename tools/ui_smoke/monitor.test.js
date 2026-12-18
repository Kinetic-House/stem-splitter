// Big-monitor check (Andy 2026-12-18): the page scales up on a 2560x1440 window (app/ui/zoom.js). One shot plus a few sanity checks.
// Usage: node tools/ui_smoke/monitor.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '/tmp';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 2560, height: 1440 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(() => (S.lib || [])[0].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500);
  fs.mkdirSync(DIR, { recursive: true }); await p.screenshot({ path: `${DIR}/monitor-2560x1440.png` });
  const m = await p.evaluate(() => { const f = document.querySelector('#footbar').getBoundingClientRect(), cv = $('#cv').getBoundingClientRect(); return { z: UIZ.z, iw: innerWidth, scrollW: document.documentElement.scrollWidth, footW: f.width * UIZ.z, footBottom: f.bottom * UIZ.z, cvH: cv.height * UIZ.z }; });
  let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  ok('M1 the page is scaled up (about 1.7x at 2560x1440)', m.z > 1.5 && m.z < 2, m);
  ok('M2 nothing scrolls sideways', m.scrollW <= m.iw * m.z + 1, m);
  ok('M3 the footer fills the bottom of the window', Math.abs(m.footW - 2560) < 2 && Math.abs(m.footBottom - 1440) < 2, m);
  ok('M4 the waveform panel is on screen', m.cvH > 300, m);
  ok('M5 no page errors', errs.length === 0, errs); await b.close(); process.exit(fail ? 1 : 0); })();
