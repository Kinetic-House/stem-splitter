// A song the library run was sure of (tools/library_run.py, mark scan_warp) opens with the run's Bar 1 and warp markers,
// saves nothing by opening, and Set keeps that warp as Scan's, not his (Dec 28). Needs the server with SANDBOX_NO_ASD=1.
// Usage: node tools/ui_smoke/runwarp.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = [], saves = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => { saves.push(r.request().postDataJSON()); return r.fulfill({ json: { ok: true } }); });
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(async () => { const l = (await api('/api/library?rel=')).songs; return (l.find((s) => !s.set && !s.locked) || l[0]).rel; });
  await p.evaluate((r) => openSong(r), rel); await p.waitForFunction(() => S.warp && S.info.beats, null, { timeout: 30000 });
  const a = await p.evaluate(() => ({ warp: S.warp, beats: S.info.beats, saved: !!(S.info.warp && S.info.warp.markers) }));
  ok('W1 a song Scan only listened to: a straight grid', a.warp.length === 2 && !a.saved, a.warp);
  await p.evaluate(() => setSong(true)); await p.waitForTimeout(800); const e0 = (saves.pop() || {}).edit || {};
  ok('W1b Set keeps the grid on screen when there is no saved warp yet (Pearls)', JSON.stringify(e0.markers) === JSON.stringify(a.warp) && (e0.auto_mk || []).length === 2 && !e0.regrid, e0); saves.length = 0;
  const B = a.beats, one = B[8], mk = [[-6, +(B[2] - 0.004).toFixed(3)], [0, one], [32, +(B[40] + 0.012).toFixed(3)], [B.length - 9, B[B.length - 1]]];
  const sw = { bar1: one, bpm: 100, trust: 0.97, markers: mk, beats: [B.length, B[0], B[B.length - 1]] };
  await p.route('**/api/song?*', async (r) => { const q = await r.fetch(), j = await q.json(); j.mark = { ...(j.mark || {}), scan_warp: sw }; await r.fulfill({ response: q, json: j }); });
  await p.evaluate((r) => openSong(r, true), rel); await p.waitForTimeout(500); await p.waitForFunction(() => S.warp && S.info.beats, null, { timeout: 30000 }); await p.waitForTimeout(800);
  const c = await p.evaluate(() => ({ warp: S.warp, sg: S.info.suggested && S.info.suggested.t, dirty: !!S.dirty, one: secAt(0) }));
  ok('W2 with the run\'s warp: its markers and its Bar 1', JSON.stringify(c.warp) === JSON.stringify(mk) && c.sg === one && Math.abs(c.one - one) < 1e-6, { c, mk });
  ok('W3 opening it saves nothing', !c.dirty && saves.length === 0, saves.length);
  await p.evaluate(() => setSong(true)); await p.waitForTimeout(800);
  const e = (saves[0] || {}).edit || {}; ok('W4 Set keeps the warp on screen, as Scan\'s markers', JSON.stringify(e.markers) === JSON.stringify(mk) && (e.auto_mk || []).length === mk.length && !e.regrid && !e.draft, e);
  // Andy Dec 31, Neighborhood #1: Scan's 1 half a beat off; he drags it onto the kick and presses Q: every beat from his 1, no rebuild on the server
  saves.length = 0; await p.evaluate((r) => openSong(r, true), rel); await p.waitForTimeout(500); await p.waitForFunction(() => S.warp && S.info.beats, null, { timeout: 30000 }); await p.waitForTimeout(800);
  const m = await p.evaluate(async (t) => { const w = (ms) => new Promise((r) => setTimeout(r, ms)); handWake('one'); handMove1(t); await w(400); const mid = S.warp.map((x) => x[0]); quantizeWhole(wholeKind()); await w(400);
    const off = Math.max(...S.info.beats.filter((x) => x > t && x < handDur() - 2).map((x) => { const b = beatAt(x); return Math.abs(b - Math.round(b)); })); const o = { hand: handOn(), one: secAt(0), off, mine: S.warp.filter((x) => x[0] !== 0 && !handEdge(x)).every((x) => Number.isInteger(x[0])) }; await saveSong(true); return o; }, B[11]);
  const e6 = (saves.pop() || {}).edit || {};
  ok('W6 his new 1 on a song Scan warped: the whole song counted from it', m.hand && Math.abs(m.one - B[11]) < 1e-3 && m.off < 0.05 && m.mine, m);
  ok('W7 saved as it looks: nothing for the server to rebuild, the beats stay as heard', e6.markers && !e6.regrid && !e6.rebuild && !e6.hand_bpm, Object.keys(e6));
  ok('W5 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} library run warp checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
