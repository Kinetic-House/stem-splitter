// Right-click the Status heading: a menu of every status; pick one and it goes to the top (Andy Dec 24).
// Usage: node tools/ui_smoke/statusmenu.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1512), height: +(process.env.VH || 820) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.click('#tray .sthd', { button: 'right' }); await p.waitForTimeout(200);
  const m = await p.$eval('#ctx', (e) => e.style.display === 'block' ? e.innerText : '');
  ok('S1 right-click lists every Library status', /Ready/.test(m) && /Not scanned/.test(m) && /Set/.test(m) && /Exported/.test(m) && /Problem/.test(m), m);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/status-menu.png' });
  await p.click('#ctx button:has-text("Exported")'); await p.waitForTimeout(400);
  ok('S2 picking one puts it on top', /exported/i.test(await p.$eval('#tray .sthd', (e) => e.innerText)));
  await p.keyboard.press('Escape'); await p.mouse.click(700, 400); await p.waitForTimeout(200);
  const hd = await p.$('[data-rp="home"]'), bx = await hd.boundingBox();
  await p.mouse.move(bx.x + 10, bx.y + 8); await p.waitForTimeout(150); await p.mouse.move(700, 400); await p.waitForTimeout(700);
  ok('S3 a quick pass over the Library tab opens nothing', await p.$eval('#ctx', (e) => e.style.display !== 'block'));
  await p.mouse.move(bx.x + 10, bx.y + 8); await p.waitForTimeout(800);
  ok('S4 resting on the Library tab for a beat opens the menu', await p.$eval('#ctx', (e) => e.style.display === 'block' && /Not scanned/.test(e.innerText)));
  ok('S5 no page errors', !errs.length, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
