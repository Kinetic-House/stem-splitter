// One rule for a new 1 (Andy's card 17:01 Dec 20, thread "Find what in the app could be unified"): a new 1 redraws the
// grid from it (save sends rebuild); ⌥-drag and ⌥←/→ move only the 1. Andy 20:45 Dec 20 (Behind Blue Eyes): a 1 dropped
// ON a beat of the grid he sees (a snapped drag, ⌘⇧←/→, a guess on a beat) keeps that grid and only renumbers the bars;
// only a 1 between beats redraws it.  Usage: node tools/ui_smoke/bar1one.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  const saves = []; await p.route('**/api/song/save', (r) => { try { saves.push(JSON.parse(r.request().postData() || '{}').edit || {}); } catch (x) { saves.push({}); } r.fulfill({ json: { ok: true } }); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const one = async () => p.$eval('#ruler .bar1', (e) => { const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
  const drag = async (dx, alt) => { const o = await one(); if (alt) await p.keyboard.down('Alt'); await p.mouse.move(o.x, o.y); await p.mouse.down(); for (let i = 1; i <= 6; i++) await p.mouse.move(o.x + dx * i / 6, o.y); await p.mouse.up(); if (alt) await p.keyboard.up('Alt'); await p.waitForTimeout(900); };
  const fresh = async () => { saves.length = 0; await p.evaluate(() => { S.edit = {}; S.dirty = false; }); };
  // A set song (earlier smoke files may have set the open one) only saves at Set, so read the pending edit as well as the saves.
  const got = async () => saves.concat([await p.evaluate(() => Object.assign({}, S.edit))]);
  ok('B0 the song has a ruler 1 to drag', !!(await p.$('#ruler .bar1')));
  await fresh(); const times0 = await p.evaluate(() => S.warp.map((m) => m[1]).filter((t) => t > secAt(0) + 3).slice(0, 6)); await drag(90, false);
  const s1 = await got(); ok('B1 dropping the 1 on a beat of the grid keeps the grid (no redraw)', s1.some((e) => e.drop != null) && s1.every((e) => !e.rebuild), s1);
  const times1 = await p.evaluate((ts) => ts.map((t) => Math.min(...S.warp.map((m) => Math.abs(m[1] - t)))), times0);
  ok('B1b the grid lines after it stay where they were', times1.every((d) => d < 0.002), { times0, times1 });
  await fresh(); await p.evaluate(() => { const t = +(secAt(4.5)).toFixed(3); tTake({ k: 'drop', t }); }); await p.waitForTimeout(900);
  const s1c = await got(); ok('B1c a 1 between beats still redraws the grid from it', s1c.some((e) => e.rebuild === true && e.drop != null), s1c);
  await fresh(); await drag(-40, true);
  const s2 = await got(); ok('B2 ⌥-drag moves only the 1 (no full redraw)', s2.some((e) => e.drop != null) && s2.every((e) => !e.rebuild), s2);
  await fresh(); await p.evaluate(() => { S.sel = 'drop'; }); await p.evaluate(() => lineUpOne(1, false)); await p.waitForTimeout(900);  // ⌘⇧→ in Check
  const s3 = await got(); ok('B3 ⌘⇧→ (moving Bar 1 a whole beat) keeps the grid', s3.some((e) => e.drop != null) && s3.every((e) => !e.rebuild), s3);
  ok('B4 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} one-rule Bar 1 checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
