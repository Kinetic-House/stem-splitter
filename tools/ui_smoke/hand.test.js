// Warp by hand (Andy 21:58 Dec 20: "manually set everything for a song, the tempo updates as beats are warped in").
// Usage: node tools/ui_smoke/hand.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  const saves = []; await p.route('**/api/song/save', (r) => { try { saves.push(JSON.parse(r.request().postData() || '{}').edit || {}); } catch (x) { saves.push({}); } r.fulfill({ json: { ok: true } }); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const shot = async (n) => { if (SHOTS) await p.screenshot({ path: `${SHOTS}/${n}.png` }); };
  await p.evaluate(() => { S.locked = false; if (S.info && S.info.mark) S.info.mark.locked = false; });
  ok('H0 a By hand button next to Warp', !!(await p.$('#warpbtn + #handbtn')));
  await shot('hand-0-before');
  const w0 = await p.evaluate(() => S.warp.length);
  await p.click('#handbtn'); await p.waitForTimeout(400);
  const st = await p.evaluate(() => ({ on: handOn(), w: S.warp.map((m) => m.slice()), dur: S.full.dur, t: tempoNow(), btn: document.querySelector('#handbtn').classList.contains('on') }));
  ok('H1 By hand leaves only Bar 1 (+ the hidden tail on the last sample)', st.on && st.btn && w0 > 2 && st.w.length === 2 && st.w[0][0] === 0 && Math.abs(st.w[1][1] - st.dur) < 1e-3, st);
  await shot('hand-1-only-bar1');
  // warp a beat in: a hit 0.3 s later than the grid's bar 5, dragged onto bar 5 -> the tempo slows to fit
  const r = await p.evaluate(() => { const t0 = S.warp[0][1], t16 = secAt(16) + 0.3, bpm0 = tempoNow(); addWarpAt(beatAt(t16)); const k = S.warp.findIndex((m) => Math.abs(m[1] - t16) < 0.002);
    S.warp = S.warp.map((m, i) => (i === k ? [16, m[1]] : m)); draw(); updateHdr();
    return { bpm0, bpm1: tempoNow(), want: 60 * 16 / (t16 - t0), txt: document.querySelector('#tfbtn').textContent, n: S.warp.length, tail: S.warp[S.warp.length - 1], at32: secAt(32), want32: t0 + 32 * (t16 - t0) / 16 }; });
  ok('H2 the tempo follows his marker (two decimals) and shows in the tempo box', Math.abs(r.bpm1 - r.want) < 0.01 && r.bpm1 < r.bpm0 && r.txt === String(+r.want.toFixed(2)), r);
  ok('H3 past his last marker the song carries on at that tempo', r.n === 3 && Math.abs(r.at32 - r.want32) < 0.002, r);
  await p.evaluate(() => { S.sel = 'w1'; updateHdr(); });
  ok('H4 the picked marker says its own tempo', /BPM here/.test(await p.$eval('#seltxt', (e) => e.textContent)));
  await shot('hand-2-one-beat-warped');
  // no drift markers, no regrid
  const am = await p.evaluate(() => { const n = S.warp.length; S.info.drift_markers = [[24, secAt(24) + 0.05]]; S.autoMk = new Set(); autoMarkers(); return S.warp.length - n; });
  ok('H5 Scan\'s drift markers stay away', am === 0, am);
  saves.length = 0; await p.evaluate(() => { S.edit.drop = S.warp[0][1]; S.edit.regrid = true; S.edit.rebuild = true; bar1Regrid(); }); await p.waitForTimeout(500);
  ok('H6 dropping the 1 does not regrid', saves.length === 0, saves);
  await p.evaluate(() => saveSong(true, false, true)); await p.waitForTimeout(300);
  const sv = saves[saves.length - 1] || {}, dur = st.dur;
  ok('H7 Set saves his markers as they are, the tail as the app\'s own', sv.markers && sv.markers.length === 3 && !sv.regrid && !sv.rebuild && (sv.auto_mk || []).some((t) => Math.abs(t - dur) < 1e-3), sv);
  // Tap with markers down starts over at that tempo; with only Bar 1, sets the start tempo
  const tp = await p.evaluate(() => { tfPick({ ...tfCur(), mult: 100 * tfPend() / tfRaw() }); const a = { n: S.warp.length, t: tempoNow() }; tfPick({ ...tfCur(), mult: 90 * tfPend() / tfRaw() }); return [a, { n: S.warp.length, t: tempoNow() }]; });
  ok('H8 a tapped tempo starts over from Bar 1 at it', tp[0].n === 2 && Math.abs(tp[0].t - 100) < 0.01 && tp[1].n === 2 && Math.abs(tp[1].t - 90) < 0.01, tp);
  await p.click('#handbtn'); await p.waitForTimeout(300);
  ok('H9 clicking again turns it off and keeps the map', !(await p.evaluate(() => handOn())) && (await p.evaluate(() => S.warp.length)) === 2);
  ok('H10 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} by-hand checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
