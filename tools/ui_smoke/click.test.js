// Waveform clicks: a plain click (top or bottom half) only sets the play point; double-click inside a part picks it.
// Usage: node tools/ui_smoke/click.test.js http://localhost:8771/
const { chromium } = require('playwright');
const zoomMouse = require('./zoommouse');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); zoomMouse(p); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(() => (S.lib || [])[0].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const ev = (f, a) => p.evaluate(f, a);
  await ev(() => { S.p0 = -4; S.span = 40; draw(); }); await p.waitForTimeout(300);
  const g = await ev(() => { const r = $('#cv').getBoundingClientRect(); return { l: r.left, t: r.top, w: r.width, h: r.height, lane: WARP_LANE }; });
  const xAt = (beat) => ev((b) => { const r = $('#cv').getBoundingClientRect(); return r.left + beatToX(b, r.width); }, beat);
  const yb = g.t + g.lane + (g.h - g.lane) * 0.8, yt = g.t + g.lane + (g.h - g.lane) * 0.25;
  const x = await xAt(18); const sel0 = await ev(() => S.selPart);
  await p.mouse.click(x, yb); await p.waitForTimeout(300);
  const a = await ev(() => ({ cur: S.cursor, sel: S.sel, part: S.selPart, range: S.selRange }));
  ok('W1 a bottom-half click sets the play point', a.sel === 'cursor' && a.cur != null && !a.range, a);
  ok('W2 and does not pick a part', a.part === sel0 && a.sel !== 'part', a);
  await p.mouse.click(await xAt(26), yt); await p.waitForTimeout(300);
  ok('W3 top-half click does the same', await ev(() => S.sel === 'cursor' && Math.abs(S.cursor - 26) < 1.5), await ev(() => [S.sel, S.cursor]));
  await p.mouse.dblclick(x, yb); await p.waitForTimeout(400);
  ok('W4 double-click still picks the part', await ev(() => S.sel === 'part'), await ev(() => [S.sel, S.selPart]));
  // PR 246: highlight, then drag up into the warp strip
  await p.mouse.move(await xAt(8), yb); await p.mouse.down(); await p.mouse.move(await xAt(12), yb, { steps: 5 }); await p.mouse.move(await xAt(12), g.t + 8, { steps: 5 });
  const dur = await ev(() => ({ range: S.selRange, multi: (S.wmulti || []).length })); await p.mouse.up(); await p.waitForTimeout(300);
  ok('W5 highlight then drag into the warp strip still highlights', !!(await ev(() => S.selRange)) || dur.multi > 0, dur);
  ok('W6 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} click checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
