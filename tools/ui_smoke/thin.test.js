// Fewest warp markers on Q and Regrid (Andy's grill 01:40-01:52 UTC Dec 26, "use as little warp markers as necessary"):
// a test song opens warped by Q with only the markers it needs; Regrid does the same; highlight > Quantize still adds a
// marker on every beat; right-click a warp marker > "Use fewer warp markers" thins Q's markers, ⌘Z puts them back.
// Usage: node tools/ui_smoke/thin.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved: the song stays unchecked for the next test
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const shot = async (n) => { if (SHOTS) await p.screenshot({ path: `${SHOTS}/${n}.png` }); };
  await p.hover('#hlbtn'); await p.waitForTimeout(400); await p.click('#hlpanel [data-hllab]').catch(() => {}); await p.evaluate(() => hlHide(true));
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  await p.waitForFunction(() => S.hand && S.hand.scan, null, { timeout: 15000 }).catch(() => {});
  // the dense map Q made before (a marker on every beat's hit), worked out without touching the song
  const dense = () => { const w = S.warp, q = JSON.stringify(S.handQ[S.song] || []); S.warp = S.warp.filter((m) => m[0] === 0 || handEdge(m)); quantize('beat', [0, beatAt(handDur()) - 0.01], true, false);
    const d = handMine(S.warp).map((m) => [m[0], m[1]]); S.warp = w; S.handQ[S.song] = JSON.parse(q); return d; };
  const s = await p.evaluate((dsrc) => { const dense = eval(dsrc); const d = dense(), mine = handMine(S.warp);
    const at = (b) => { const i = mine.findIndex((m) => m[0] >= b); if (i <= 0) return null; const a = mine[i - 1], z = mine[i]; return a[1] + (b - a[0]) * (z[1] - a[1]) / (z[0] - a[0]); };
    const off = d.map(([bb, t]) => { const x = at(bb); return x == null ? 0 : Math.abs(t - x); }), two = off.filter((e, i) => e > 0.005 && (off[i - 1] > 0.005 || off[i + 1] > 0.005)).length;
    return { on: handOn(), n: mine.length, dense: d.length, two, ticks: (S.handQ[S.song] || []).length, toast: ($('#toast') || {}).textContent || '' }; }, `(${dense})`);
  ok('F1 a test song opens warped by Q with far fewer markers than one on every beat', s.on && s.n >= 2 && s.n < s.dense / 2, s);
  ok('F2 every beat\'s hit still lands within 5 ms (no 2 beats in a row further off)', s.two === 0, s);
  ok('F3 Q\'s markers are kept as its own thin ticks (Bar 1 is not one)', s.ticks === s.n - 1, s);
  await shot('thin-1-q-opens');
  const rg = await p.evaluate(() => { handRegrid(false); return { n: handMine(S.warp).length, toast: ($('#toast') || {}).textContent || '' }; });
  ok('F4 Regrid from this 1 lines the song up with the same few markers, and says so', rg.n === s.n && /Lined up with \d+ warp marker/.test(rg.toast), { ...rg, was: s.n });
  const hq = await p.evaluate(() => { S.selRange = [0, 32]; S.sel = 'cursor'; quantMenuItems(S.selRange)[0][1](); S.selRange = null; S.sel = 'drop';
    return { n: handMine(S.warp).length }; });
  ok('F5 highlight > Quantize every beat still adds a marker on each beat (Andy\'s card 01:52)', hq.n >= rg.n + 6, { ...hq, was: rg.n });
  // right-click a warp marker: the menu offers "Use fewer warp markers (N → M)"
  await p.evaluate(() => { zoomTo(-2, 40); S.cursor = null; draw(); }); await p.waitForTimeout(200);
  const pt = await p.evaluate(() => { const r = $('#cv').getBoundingClientRect(), m = handMine(S.warp).find((x) => x[0] > 4 && !handHidden(x) && beatToX(x[0], r.width) > 40 && beatToX(x[0], r.width) < r.width - 40); return m && { x: r.left + beatToX(m[0], r.width), y: r.top + 6 }; });
  if (pt) { await p.evaluate((q) => $('#cv').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: q.x, clientY: q.y })), pt); await p.waitForTimeout(250); }
  const menu = await p.locator('#ctx >> text=/Use fewer warp markers/').allTextContents();
  ok('F6 right-click a warp marker offers "Use fewer warp markers (N → M)"', menu.length >= 1 && /\(\d+ → \d+\)/.test(menu[0]), { menu, pt });
  await shot('thin-2-menu');
  await p.keyboard.press('Escape');
  const th = await p.evaluate(() => { const it = thinWarpItem(); const before = handMine(S.warp).length, q0 = (S.handQ[S.song] || []).length; it[1](); return { before, after: handMine(S.warp).length, ticks: (S.handQ[S.song] || []).length, q0, kept: handMine(S.warp).map((m) => [m[0], m[1], handThin(m)]), one: !!S.warp.find((m) => m[0] === 0) }; });
  ok('F7 Use fewer warp markers thins them again, keeps Bar 1, ticks follow', th.after < th.before / 3 && th.ticks === th.after - 1 && th.one, th);
  await shot('thin-3-thinned');
  await p.keyboard.press(process.platform === 'darwin' ? 'Meta+z' : 'Control+z'); await p.waitForTimeout(300);
  const un = await p.evaluate(() => handMine(S.warp).length);
  ok('F8 ⌘Z puts the markers back', un === th.before, { un, before: th.before });
  // Andy 20:12 Dec 26: a Warp button in the song bar, its ▾ picks the way (2 bars default, 1 bar, pin every hit)
  const n2pre = await p.evaluate(() => { S.dirty = false; return handMine(S.warp).length; }); await p.click('#warpdd'); await p.waitForTimeout(250);
  const wm = await p.locator('#ctx button').allTextContents();
  ok('F10 Warp ▾ lists the three ways, Follow the band 2 bars first', wm.length === 3 && /2 bars/.test(wm[0]) && /1 bar/.test(wm[1]) && /Pin every hit/.test(wm[2]), wm);
  const cn = wm.map((t) => +((t.match(/· (\d+) marker/) || [])[1]));
  const unchanged = await p.evaluate(() => handMine(S.warp).length);
  ok('F10b each way shows how many markers it would add (2 bars ≤ 1 bar ≤ pin), and opening the menu changes nothing', cn.every((x) => x >= 1) && cn[0] <= cn[1] && cn[1] <= cn[2] && unchanged === n2pre && !(await p.evaluate(() => S.dirty)), { cn, unchanged, n2pre });
  await shot('thin-4-warp-menu');
  const n2 = await p.evaluate(() => handMine(S.warp).length);
  await p.locator('#ctx button', { hasText: 'Pin every hit' }).click(); await p.waitForTimeout(300);
  const pin = await p.evaluate(() => ({ n: handMine(S.warp).length, mode: localStorage.getItem('stemapp.warpMode'), toast: ($('#toast') || {}).textContent || '' }));
  ok('F11 picking Pin every hit warps the song again with more markers and is remembered', pin.n >= n2 && pin.mode === 'pin' && /Pin every hit/.test(pin.toast), { ...pin, n2 });
  await p.evaluate(() => localStorage.setItem('stemapp.warpMode', 'bars2')); await p.click('#warpbtn'); await p.waitForTimeout(300);
  const back = await p.evaluate(() => handMine(S.warp).length);
  ok('F12 the Warp button warps the whole song the picked way (2 bars again)', back <= pin.n && back >= 2, { back, pin: pin.n });
  ok('F9 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} fewest-markers checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
