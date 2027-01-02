// Songs with hardly any drums show their hit marks from the bars view on; songs with drums only once zoomed in to beats (Dec 28).
// Usage: node tools/ui_smoke/hitsfar.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  const rel = await p.evaluate(async () => { const r = (await api('/api/tray')).items || S.tray; openSong(r[0].rel); return r[0].rel; });
  await p.waitForFunction((r) => S.song === r && S.warp && S.info && S.info.beats && S.info.hits, rel, { timeout: 20000 });
  // counts the grey triangles really drawn at a zoom, with (or without) a drum hit on every beat
  const at = (px, drums) => p.evaluate(async ([px, drums]) => { const W = document.querySelector('#cv').clientWidth, I = S.info; I.hits = { ful: I.beats.slice(), drm: drums ? I.beats.slice() : [], ton: I.beats.slice(), vox: [] }; I.drum_hits = I.hits.ful;
    S.span = W / px; S.p0 = 8; let n = 0; const P = CanvasRenderingContext2D.prototype, f = P.moveTo; P.moveTo = function (x, y) { if (y === 13) n++; return f.call(this, x, y); };
    draw(); await new Promise((r) => setTimeout(r, 300)); P.moveTo = f; return { n, st: rulerStep(W), far: hitsFar(W) }; }, [px, drums]);
  const r = { beatsNo: await at(70, false), beatsYes: await at(70, true), barsNo: await at(20, false), barsYes: await at(20, true), farNo: await at(8, false) };
  ok('F1 zoomed in to beats: marks on both kinds of song', r.beatsNo.n > 0 && r.beatsYes.n > 0, r);
  ok('F2 bars view: marks on a song with no drums', r.barsNo.n > 0, r);
  ok('F3 bars view: none on a song with drums, as before', r.barsYes.n === 0, r);
  ok('F4 further out (every 4 bars): none', r.farNo.n === 0, r);
  // soft chords where the drums are quiet (hits.py soft_hits): shown and snapped to, but Q's hits stay as they were
  const sf = await p.evaluate(() => { const I = S.info; I.hits.drm = I.beats.slice(); I.soft_hits = []; const q = hitList().length, was = hitShown().length, t = (I.beats[2] + I.beats[3]) / 2; I.soft_hits = [t, I.beats[4] + 0.01];
    const out = { was, now: hitShown().length, q, q2: hitList().length, has: hitSnap().includes(t) }; S.clip = 'drm'; out.drm = hitSnap().length; S.clip = 'ful'; I.soft_hits = []; return out; });
  ok('F6 a soft chord shows, one right beside a hit does not', sf.now === sf.was + 1 && sf.has, sf);
  ok('F7 Q keeps to the same hits, and the Drums stem shows only drums', sf.q === sf.q2 && sf.drm === sf.q, sf);
  if (SHOTS) { await at(20, false); await p.screenshot({ path: `${SHOTS}/hits-bars-view.png` }); }
  ok('F5 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} hit marks zoom checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
