// Right-click any warp marker > "Delete all warp markers" (Andy Dec 24): Bar 1 and the last two stay, ⌘Z brings them back.
// Usage: node tools/ui_smoke/delwarp.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage();
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.click('#rppref'); await p.click('#ctx button:has-text("Lab")').catch(() => {});
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  await p.evaluate(() => { HAND_THIN = false; if (!S.hand.bpm) handSetTempo(S.hand.guess); quantizeWhole('beat');  /* a marker on every beat, so there are plenty to delete */ S.undo = []; zoomTo(-1, 24); buildTrack(); draw(); updateHdr(); });
  const n0 = await p.evaluate(() => S.warp.length);
  const pos = await p.evaluate(() => { const cv = $('#cv'), r = cv.getBoundingClientRect(); const k = S.warp.findIndex((m) => m[0] > 0 && !handHidden(m) && beatToX(m[0], r.width) > 20 && beatToX(m[0], r.width) < r.width - 20); return k < 0 ? null : { x: r.left + beatToX(S.warp[k][0], r.width), y: r.top + 6 }; });
  ok('D1 a warp marker is on screen', !!pos && n0 > 6, { n0, pos });
  await p.evaluate((q) => $('#cv').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: q.x, clientY: q.y })), pos); await p.waitForTimeout(200);
  const item = p.locator('#ctx >> text=/Delete all warp markers/');
  ok('D2 the marker menu offers Delete all warp markers', await item.count() === 1);
  await item.click(); await p.waitForTimeout(300);
  const n1 = await p.evaluate(() => ({ n: S.warp.length, b1: S.warp.some((m) => m[0] === 0), mine: handMine(S.warp).length }));
  ok('D3 only Bar 1 remains', n1.mine === 1 && n1.b1 && n1.n < n0, { n0, n1 });
  await p.keyboard.press('Meta+z'); await p.waitForTimeout(300);
  ok('D4 ⌘Z brings them all back', await p.evaluate(() => S.warp.length) === n0);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
