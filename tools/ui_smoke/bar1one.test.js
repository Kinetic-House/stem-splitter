// One rule for a new 1 (Andy's card 17:01 Dec 20, thread "Find what in the app could be unified"): dropping the 1, a
// guess A/B, a Check guess or ⌘⇧←/→ ALWAYS redraws the grid from it (save sends rebuild). Andy 20:56 Dec 20: ⌥-drag
// slides the waveform under the 1 (its beat stays 0, no regrid); ⌥←/→ still nudges only the 1.  Usage: node tools/ui_smoke/bar1one.test.js http://localhost:8771/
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
  await fresh(); await drag(90, false);
  const s1 = await got(); ok('B1 dropping the 1 (not in Check) redraws the grid from it', s1.some((e) => e.rebuild === true && e.drop != null), s1);
  await fresh(); const w0 = await p.evaluate(() => S.warp.map((m) => m.slice())); await drag(-40, true);
  const s2 = await got(), w1 = await p.evaluate(() => S.warp.map((m) => m.slice()));
  const k0 = w0.findIndex((m) => m[0] === 0), k1 = w1.findIndex((m) => m[0] === 0);
  ok('B2 ⌥-drag slides the waveform under the 1 (its beat stays 0, no redraw)', s2.every((e) => !e.rebuild) && k0 >= 0 && k1 === k0 && Math.abs(w1[k1][1] - w0[k0][1]) > 0.005 && w1.length === w0.length, { s2, b: w0[k0], a: w1[k1] });
  await fresh(); await p.evaluate(() => { S.sel = 'drop'; }); await p.evaluate(() => lineUpOne(1, false)); await p.waitForTimeout(900);  // ⌘⇧→ in Check
  const s3 = await got(); ok('B3 ⌘⇧→ (moving Bar 1 a beat) redraws the grid from the new 1', s3.some((e) => e.rebuild === true), s3);
  // Andy 21:04 Dec 20 (Behind Blue Eyes): the app's drift markers stay off a song he warped by hand, and are sent as the app's own
  const am = await p.evaluate(() => { const lk = S.locked, vr = S.version; S.locked = false; S.version = null; let b = 5; while (S.warp.some((w) => Math.abs(w[0] - b) < 0.5)) b++; const dm = [[b, +(secAt(b) + 0.04).toFixed(3)]], w0 = S.warp.length, m0 = S.info.mark;
    S.info.drift_markers = dm; S.edit = {}; S.autoMk = new Set(); S.info.mark = Object.assign({}, m0, { my_markers: [secAt(2)], locked: false }); autoMarkers(); const hand = S.warp.length - w0;
    S.warp = S.warp.filter((w) => Math.abs(w[0] - b) > 0.05); S.info.mark = Object.assign({}, m0, { my_markers: [], locked: false }); S.autoMk = new Set(); S.edit = {}; autoMarkers(); const r = { hand, app: S.warp.length - w0, auto: S.edit.auto_mk }; S.info.mark = m0; S.locked = lk; S.version = vr; return r; });  // an earlier smoke file may have set the open song
  ok('B5 app drift markers still come on a song with his own markers, and are sent as the app\'s (auto_mk)', am.hand === 1 && am.app === 1 && am.auto && am.auto.length === 1, am);
  ok('B4 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} one-rule Bar 1 checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
