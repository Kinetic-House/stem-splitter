// Live / Alt cut marks (Andy Dec 27 2026, app/cuts.py): right-click a song to say what it is; the mark sits after its
// name, survives a reload, and Filters finds it. Usage: node tools/ui_smoke/cuts.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.waitForTimeout(3500);
  const row = p.locator('#tray .lrow[data-rel*="Getting Older"]'), marks = () => row.locator('.tg.cut').allTextContents();
  const pick = async (t) => { await row.click({ button: 'right', position: { x: 220, y: 10 } }); await p.locator('#ctx button', { hasText: t }).click(); await p.waitForTimeout(700); };
  await pick('Studio version'); ok('V1 a studio song has no mark', !(await marks()).length, await marks());
  await pick('Live version'); ok('V2 Live after the name', (await marks()).join() === 'Live', await marks());
  await p.reload(); await p.waitForTimeout(3500); ok('V3 kept after a reload', (await marks()).join() === 'Live', await marks());
  await p.click('#lsf'); await p.click('[data-sfg=Version]'); await p.locator('[data-sfv="Live version"]').click(); await p.waitForTimeout(500);
  ok('V4 Filters > Version shows only the live songs', (await p.locator('#tray .lrow[data-rel]').count()) >= 1 && (await p.locator('#tray .lrow[data-rel]').count()) === (await p.locator('#tray .lrow[data-rel] .tg.cut').count()));
  await p.reload(); await p.waitForTimeout(3500); await pick('Studio version'); ok('V5 his studio answer takes the mark off', !(await marks()).length, await marks());
  ok('V6 no page errors', !errs.length, errs); await b.close(); process.exit(fail ? 1 : 0); })();
