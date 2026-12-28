// Tap offers a steady song's exact tempo (Andy "Build it" Dec 28: he tapped 167 on a song made at 164). Rules on made-up beats, then the box.
// Usage: node tools/ui_smoke/steady.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  const r = await p.evaluate(() => { const at = (bpm, n, f = (t) => t) => Array.from({ length: n }, (_, k) => +f(0.4 + k * 60 / bpm, k).toFixed(2));
    return { whole: steadyTempo(at(164, 700)), dec: steadyTempo(at(97.51, 420)), gaps: steadyTempo(at(164, 700).filter((_, k) => k % 50 !== 7 && !(k > 300 && k < 330))),
      drummer: steadyTempo(at(100, 400, (t, k) => t + 0.12 * Math.sin(k / 30))), faster: steadyTempo(at(100, 400, (t) => t - 0.0002 * t * t)), jump: steadyTempo(at(100, 400, (t, k) => t + (k > 200 ? 0.3 : 0))), few: steadyTempo(at(100, 30)) }; });
  ok('T1 a machine-steady song gives its tempo, missed beats or not', r.whole === 164 && r.dec === 97.51 && r.gaps === 164, r);
  ok('T2 a drummer who moves, a song that speeds up, half a beat slipped, too few beats: no suggestion', [r.drummer, r.faster, r.jump, r.few].every((x) => x === null), r);
  const rel = await p.evaluate(async () => { const q = (await api('/api/tray')).items || S.tray; openSong(q[0].rel); return q[0].rel; });
  await p.waitForFunction((x) => S.song === x && S.warp && S.full && S.info && S.info.beats && S.info.hits, rel, { timeout: 20000 });
  const tap = (bpm, now, steady) => p.evaluate(([bpm, now, steady]) => { tapPopClose(); S.info.beats = Array.from({ length: 700 }, (_, k) => 0.4 + k * 60 / 164 + (steady ? 0 : 0.15 * Math.sin(k / 30))); S.hand = { rel: S.song, bpm: now, guess: now }; handFix();
    const t = performance.now(), g = 60000 / bpm; tfTaps = Array.from({ length: 8 }, (_, i) => t - (8 - i) * g); tfTap(); const m = $('#tappop'); return m && { q: m.querySelector('.la-q').textContent, b: [...m.querySelectorAll('.la-card')].map((x) => x.querySelector('b').textContent), pri: m.querySelector('.pri b').textContent }; }, [bpm, now, steady]);
  const bpmNow = () => p.evaluate(() => S.hand.bpm), key = async (k) => { await p.keyboard.press(k); await p.waitForTimeout(200); return bpmNow(); };
  let x = await tap(167, 140, true); ok('B1 a close tap: the exact tempo first, what he tapped second, keep last', x && x.b.join() === 'Set to 164,Set to 167,Keep 140' && x.pri === 'Set to 164', x);
  if (SHOTS) { await p.waitForTimeout(300); await p.screenshot({ path: `${SHOTS}/tap-exact.png` }); }
  ok('B2 Enter sets the exact tempo', await key('Enter') === 164);
  x = await tap(167, 140, true); await p.click('#tappop [data-tp="167"]'); ok('B3 his own tap can still be set', await bpmNow() === 167);
  x = await tap(167, 167, true); ok('B4 the song already sits at the old tap: the exact tempo is still offered', x && x.b.join() === 'Set to 164,Keep 167', x); ok('B5 Esc keeps it', await key('Escape') === 167);
  x = await tap(82.5, 100, true); ok('B6 tapped at half time: half the exact tempo', x && x.b[0] === 'Set to 82', x); await key('Escape');
  x = await tap(120, 140, true); ok('B7 a tap far from it: as before', x && x.b.join() === 'Set to 120,Keep 140', x); await key('Escape');
  x = await tap(167, 140, false); ok('B8 a song that moves: as before', x && x.b.join() === 'Set to 167,Keep 140', x); if (SHOTS) await p.screenshot({ path: `${SHOTS}/tap-before.png` }); await key('Escape');
  x = await tap(165, 164, true); ok('B9 already at the exact tempo: no box', !x, x);
  ok('B10 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} exact tempo checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
