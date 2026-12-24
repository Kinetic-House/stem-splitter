// One player (Andy 05:18-05:21 Dec 24, thread "Keep playback going between preview and waveform"): a row's ▶ opens the song
// in the waveform and plays at once; the waveform takes over on the same spot when it can play; ↓ while playing plays the
// next song; the row's button shows the waveform playing and stops it.
// Usage: node tools/ui_smoke/playrow.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] }), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.evaluate(() => { if (S.song) closeSong(); }); await p.waitForTimeout(300);
  const rels = await p.evaluate(() => listRels().filter((r) => !!document.querySelector(`#tray .lrow[data-rel="${CSS.escape(r)}"] .pvplay`)));
  const rel = rels[0]; if (!rel) { ok('P0 a song row with a play button', false, rels); await b.close(); process.exit(1); }
  const btn = await p.$(`#tray .lrow[data-rel="${rel.replace(/"/g, '\\"')}"] .pvplay`); await btn.hover(); await btn.click();
  await p.waitForTimeout(60);
  const s1 = await p.evaluate((r) => ({ pv: !!(S.pv && S.pv.rel === r) || (S.playing && S.song === r), song: S.song }), rel);
  await p.evaluate(() => { const P = S.pv; window._pvt = 0; if (P) { const f = () => { if (S.pv === P) { window._pvt = P.a.currentTime; requestAnimationFrame(f); } }; f(); } });
  ok('P1 the ▶ makes sound at once and opens that song', s1.pv && s1.song === rel, s1);
  await p.waitForFunction(() => S.playing && !S.pv, null, { timeout: 15000 }).catch(() => {});
  const s2 = await p.evaluate((r) => ({ playing: S.playing, pv: !!S.pv, song: S.song, t0: S.playT0, bar1: S.warp ? secAt(0) : 0, pvt: window._pvt, row: !!document.querySelector(`#tray .lrow.pvrow[data-rel="${CSS.escape(r)}"]`) }), rel);
  ok('P2 the waveform takes over the playing', s2.playing && !s2.pv && s2.song === rel, s2);
  ok('P3 it carries on where the quick player was (no restart)', s2.t0 > s2.pvt - 0.05 && s2.t0 < s2.pvt + 0.6, s2);
  ok('P4 the song\'s row still shows it playing', s2.row, s2);
  // ↓ while playing: the next song opens and plays
  const nxt = await p.evaluate(() => { const r = listRels(); return r[r.indexOf(S.song) + 1]; });
  if (nxt) { await p.keyboard.press('ArrowDown'); await p.waitForFunction((n) => S.song === n && S.playing && !S.pv, nxt, { timeout: 15000 }).catch(() => {});
    const s3 = await p.evaluate(() => ({ song: S.song, playing: S.playing, pv: !!S.pv }));
    ok('P5 ↓ while playing opens and plays the next song', s3.song === nxt && s3.playing, { s3, nxt }); }
  else ok('P5 ↓ while playing opens and plays the next song', false, 'one song only');
  const cur = await p.evaluate(() => S.song), b2 = await p.$(`#tray .lrow[data-rel="${cur.replace(/"/g, '\\"')}"] .pvplay`); await b2.click(); await p.waitForTimeout(300);
  ok('P6 the row\'s button stops it', await p.evaluate(() => !S.playing && !S.pv && !document.querySelector('.lrow.pvrow')));
  await b2.click(); await p.waitForFunction(() => S.playing, null, { timeout: 8000 }).catch(() => {});
  ok('P7 the open song\'s ▶ plays it in the waveform straight away', await p.evaluate(() => S.playing && !S.pv && Math.abs(S.playT0 - (S.warp ? Math.max(0, secAt(0)) : 0)) < 0.05));
  await p.keyboard.press('Space'); await p.waitForTimeout(200);
  ok('P8 Space stops it', await p.evaluate(() => !S.playing && !S.pv));
  ok('P9 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} one-player checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
