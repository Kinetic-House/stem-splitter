// The grid can be fixed inside a round that asks only his parts (Andy 18:28 UTC Dec 29: "some of the bpm and grids are wrong
// allow to change them there"): tempo, Bar 1, Warp; the parts stay on their music, a set song stays set, the walk goes on.
// Usage: node tools/ui_smoke/partsgrid.test.js http://localhost:8770/ [shots dir]   (seed_partsagain.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8770/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = [], posts = []; p.on('pageerror', (e) => errs.push(e.message));
  p.on('request', (r) => { if (r.method() === 'POST') posts.push([r.url().replace(/^.*?\/api/, ''), r.postDataJSON()]); });
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const saves = () => posts.filter(([u]) => /song\/(save|parts-save)/.test(u));
  const look = () => p.evaluate(() => ({ song: S.song, set: isSet(), hand: !!S.hand, dirty: !!S.dirty, bpm: tempoNow(), one: dropTime(), i: RL.i, q: ($('#rlhint .bq') || {}).innerText, qb: RL.qs.map((q) => q.b), b: partsNow().map((x) => x.b), names: partsNow().map((x) => x.name), t: partsNow().map((x) => secAt(x.b)), done: S.tests.runs.find((r) => /with singing/.test(r.name)).done.length }));
  const mark = (rel) => p.evaluate(async (r) => { const i = await api('/api/song?fast=1&rel=' + encodeURIComponent(r)); const w = i.warp && i.warp.markers; return { m: i.mark, w, t: w && i.mark.parts.map((x) => { let k = w.findIndex((q) => q[0] >= x.b); k = Math.max(1, k < 0 ? w.length - 1 : k); const [a, z] = [w[k - 1], w[k]]; return a[1] + (x.b - a[0]) * (z[1] - a[1]) / (z[0] - a[0]); }) }; }, rel);
  const enter = async (n) => { for (let i = 0; i < n; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(500); } };
  const opened = (rel) => p.waitForFunction((r) => S.song === r && RL.rel === r && rlQ() && rlQ().k === 'pline', rel, { timeout: 20000 }).catch(() => {});
  const near = (x, y, lim) => x.length === y.length && x.every((v, i) => Math.abs(v - y[i]) <= lim), beat = (bpm) => 30 / bpm + 0.02;  // a start lands on the nearest beat: half a beat at most
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]'); await p.waitForTimeout(1500); await p.evaluate(() => hlHide(true));
  const rels = await p.evaluate(() => testsShownRun().rels); await p.click('#rpgo'); await opened(rels[0]); await p.waitForTimeout(600);
  await enter(2); const a = await look();
  const lit = await p.evaluate(() => ['#tfbtn', '#warpbtn'].map((q) => { let o = 1; for (let x = $(q); x; x = x.parentElement) o *= +getComputedStyle(x).opacity; return o; }));
  ok('G0 the tempo box and Warp are not dimmed', lit.every((o) => o === 1), lit);
  // the tempo box dragged up, as he does it
  const drag = async (px) => { const r = await p.locator('#tfbtn').boundingBox(), x = r.x + r.width / 2, y = r.y + r.height / 2; await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x, y - px / 2, { steps: 4 }); await p.mouse.move(x, y - px, { steps: 4 }); await p.mouse.up(); await p.waitForTimeout(500); };
  await drag(25); const c = await look();
  ok('G1 dragging the tempo box moves the grid, Bar 1 stays on its hit', c.hand && c.dirty && c.bpm > a.bpm + 2 && Math.abs(c.one - a.one) < 0.002, { a, c });
  ok('G2 his parts stay on the music, on whole beats', near(c.t, a.t, beat(c.bpm)) && !near(c.b, a.b, 0.4) && c.b.every((x) => Math.abs(x * 2 - Math.round(x * 2)) < 1e-6), { a, c });
  ok('G3 the walk stays on the same part', c.i === a.i && c.q === a.q && near(c.qb, c.b, 0.01), { a: [a.i, a.q], c: [c.i, c.q, c.qb, c.b] });
  if (SHOTS) await p.screenshot({ path: SHOTS + '/partsgrid.png' });
  ok('G4 nothing is saved before the last Enter', !saves().length, saves());
  await p.keyboard.press('Meta+z'); await p.waitForTimeout(500); const z = await look();
  ok('G5 undo puts the tempo and the parts back', !z.hand && !z.dirty && Math.abs(z.bpm - a.bpm) < 0.02 && near(z.b, a.b, 0.001) && near(z.t, a.t, 0.01), { a, z });
  await p.evaluate(() => { S.selRange = null; }); await p.click('#warpbtn'); await p.waitForTimeout(500); const wq = await look(), nq = await p.evaluate(() => S.warp.length);
  ok('G5b Warp lines the song up there too, the parts stay on the music', wq.hand && wq.dirty && nq > 3 && near(wq.t, a.t, beat(a.bpm)) && wq.i === a.i, { nq, wq });
  while (await p.evaluate(() => S.undo.length > 0 && S.dirty)) { await p.keyboard.press('Meta+z'); await p.waitForTimeout(300); }
  await p.evaluate(() => { addWarpAt(40); S.sel = 'w' + S.warp.findIndex((m) => m[0] === 40); draw(); }); await p.keyboard.press('Shift+ArrowRight'); await p.waitForTimeout(500); const mk = await look();
  ok('G5c a warp marker moved by hand: the parts after it stay on the music', mk.hand && mk.dirty && near(mk.t, a.t, beat(a.bpm)) && mk.i === a.i, { mk, a });
  while (await p.evaluate(() => S.undo.length > 0 && S.dirty)) { await p.keyboard.press('Meta+z'); await p.waitForTimeout(300); }
  await p.evaluate(() => { if (S.dirty) { S.edit = {}; S.dirty = false; S.warp = S.info.warp.markers.map((m) => m.slice()); handSleep(); draw(); } });
  await drag(25); const c2 = await look(); await enter(4); await opened(rels[1]); await p.waitForTimeout(2500); const s1 = saves(), m1 = await mark(rels[0]), d = await look();
  ok('G6 the last Enter saves it once, as a check; the next song opens', s1.length === 1 && s1[0][0] === '/song/save' && s1[0][1].edit.draft === true && !m1.m.locked && d.song === rels[1] && d.done === 1, { s1, d });
  ok('G7 the saved parts sit on the same music, names and order kept, still his', near(m1.t, a.t, beat(c.bpm)) && m1.m.parts.map((x) => x.name).join() === a.names.join() && m1.m.parts.every((x) => x.by === 'andy'), { t: m1.t, was: a.t, p: m1.m.parts });
  ok('G8 the saved warp runs at his tempo', Math.abs(60 * (m1.w[m1.w.length - 1][0] - m1.w[0][0]) / (m1.w[m1.w.length - 1][1] - m1.w[0][1]) - c2.bpm) < 0.1, { w: m1.w, bpm: c2.bpm });
  // the set song: Bar 1 dropped a beat later, then a part renamed
  const e0 = await look(), was1 = await mark(rels[1]); await p.evaluate(() => { S.sel = 'drop'; }); await p.keyboard.press('Meta+Shift+ArrowRight'); await p.waitForTimeout(600); const e1 = await look();
  ok('G9 on a set song Bar 1 moves a beat later and the parts stay on the music', e1.set && Math.abs(e1.one - (e0.one + 60 / e0.bpm)) < 0.02 && near(e1.t, e0.t, beat(e0.bpm)) && near(e1.qb, e1.b, 0.01), { e0, e1 });
  await enter(1); await p.keyboard.press('7'); await p.waitForTimeout(400); await enter(5); await opened(rels[2]); await p.waitForTimeout(3000); const s2 = saves().slice(1), m2 = await mark(rels[1]);
  ok('G10 it is saved once and stays set, with the new Bar 1 and the new name', s2.length === 1 && s2[0][0] === '/song/save' && m2.m.locked && Math.abs(m2.m.drop - e1.one) < 0.03 && m2.m.parts[1].name === 'Instrumental' && near(m2.t, was1.t || e0.t, beat(e0.bpm)), { s2, m2, e1 });
  // no grid change: as before, only the parts
  await enter(1); await p.keyboard.press('7'); await p.waitForTimeout(300); await enter(5); await p.waitForTimeout(3000); const s3 = saves().slice(2), n = await p.evaluate(() => S.tests.runs.find((r) => /with singing/.test(r.name)).done.length);
  ok('G11 a song whose grid he leaves alone still saves only its parts', s3.length === 1 && s3[0][0] === '/song/parts-save' && n === 3, { s3, n });
  ok('G12 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} parts-grid checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
