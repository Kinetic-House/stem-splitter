// Delete all warp markers outside Check (Andy 01:52 Dec 27: "why when i delete all warp markers does the bar 1 marker move?",
// and Ooh Boy's tempo box read 11538462): Bar 1 stays on its second and the song keeps its tempo on a straight line.
// Usage: node tools/ui_smoke/delall.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved
  await p.goto(URL); await p.waitForTimeout(4000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const r = await p.evaluate(async () => {
    if (!S.song) { const x = (S.lib || [])[0]; if (x) await openSong(x.rel); }
    for (let i = 0; i < 50 && !(S.full && !S.full.fake); i++) await new Promise((res) => setTimeout(res, 200));
    S.hand = null; const one = S.warp.find((m) => m[0] === 0)[1], spb = 60 / tempoNow();
    S.warp = [[-8, one - 8 * spb], [0, one], [5, one + 5.1 * spb], [16, one + 16 * spb], [40, one + 40.2 * spb]]; buildTrack(); draw(); updateHdr();
    const t0 = tempoNow(); delAllWarpItem()[1](); await new Promise((res) => setTimeout(res, 300));
    return { one, b1: secAt(0), t0, t1: tempoNow(), n: S.warp.length, box: $('#tfbtn').textContent, mono: S.warp.every((m, i) => !i || (m[0] > S.warp[i - 1][0] && m[1] > S.warp[i - 1][1])) };
  });
  ok('D1 deleting all warp markers leaves Bar 1 on its second', Math.abs(r.b1 - r.one) < 1e-6, r);
  ok('D2 the song keeps its tempo (a straight line through Bar 1, no wild number in the tempo box)', Math.abs(r.t1 - r.t0) <= 1 && r.n >= 2 && r.mono && r.box.startsWith(`${r.t1} ·`), r);
  ok('D3 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} delete-all checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
