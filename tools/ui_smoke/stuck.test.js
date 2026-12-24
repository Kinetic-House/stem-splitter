// Andy 19:55 Dec 24 ("a song stuck playing when I opened Check's next song"): moving to another song must silence the last
// one, even when Play was pressed (or Check started its loop) more than once while the song was still unpacking, or while
// the next song is still loading. Usage: node tools/ui_smoke/stuck.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] }), c = await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } });
  // every <audio> the page ever plays, so one the app lost hold of still counts
  await c.addInitScript(() => { window.__aud = new Set(); const pl = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { window.__aud.add(this); return pl.call(this); }; });
  const p = await c.newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, k, x) => { if (k) pass++; else fail++; console.log((k ? 'ok   ' : 'FAIL ') + n + (k ? '' : '  ' + JSON.stringify(x))); };
  const sounding = () => p.evaluate(() => ({ els: [...window.__aud].filter((a) => !a.paused && !a.ended).map((a) => decodeURIComponent(a.src.split('rel=')[1] || '')), wave: S.playing ? S.song : null }));
  const clear = () => p.evaluate(() => { for (const k of Object.keys(audioCache)) delete audioCache[k]; for (const k of Object.keys(preInfo)) delete preInfo[k]; for (const k of Object.keys(pvInfo)) delete pvInfo[k]; });
  const rels = await p.evaluate(() => listRels().filter((r) => r !== S.song)); const [r1, r2, r3] = rels;
  let hold = true; await p.route('**/audio?*', async (r) => { if (hold && !r.request().headers().range) await new Promise((z) => setTimeout(z, 3000)); r.continue().catch(() => {}); });
  await p.route('**/api/song?fast=1*', async (r) => { await new Promise((z) => setTimeout(z, 120)); r.continue().catch(() => {}); });  // the quick details take a moment, as on the Mac
  // 1: Play twice on the outline (Check's loop starts more than once as a song arrives), then the next song
  await clear(); await p.evaluate((r) => openSong(r), r1); await p.waitForFunction((r) => S.infoRel === r && S.full && S.full.fake, r1, { timeout: 8000 }).catch(() => {});
  await p.evaluate(() => { play(); play(); }); await p.waitForTimeout(500);
  const a1 = await sounding(); ok('S1 something plays from the outline', a1.els.length >= 1 || a1.wave, a1);
  await p.evaluate((r) => openSong(r, false, true), r2); await p.waitForTimeout(600);
  const a2 = await sounding(); ok('S2 the last song stops when the next one opens', !a2.els.includes(r1) && a2.wave !== r1, a2);
  // 2: Play while the next song is still loading (the old song's audio is still in memory)
  hold = false; await p.evaluate(() => stop()); await p.evaluate(() => pvStop());
  await p.evaluate((r) => openSong(r, false, true), r1); await p.waitForFunction((r) => S.infoRel === r && S.full && !S.full.fake, r1, { timeout: 15000 }).catch(() => {});
  await clear(); hold = true;
  const a3 = await p.evaluate((r) => { openSong(r, false, true); play(); return { playing: S.playing, waits: S.playAsk === r }; }, r3);
  ok('S3 Play while the next song loads never plays the last song', !a3.playing && a3.waits, a3);
  hold = false; await p.waitForFunction((r) => S.infoRel === r && (S.playing || (S.pv && S.pv.rel === r)), r3, { timeout: 15000 }).catch(() => {});
  const a3b = await sounding(); ok('S3b ...and the new song plays once it is open', (a3b.wave === r3 || a3b.els.includes(r3)) && !a3b.els.includes(r1), a3b);
  await p.evaluate(() => stop()); await clear(); hold = true; const k3 = await p.evaluate((r) => { openSong(r, false, true); play(); return S.playAsk === r; }, r2); await p.keyboard.press('Space');
  const k3b = await p.evaluate(() => S.playAsk); hold = false; ok('S3c- the press arrived while it loaded', k3 && k3b == null, { k3, k3b });
  await p.waitForTimeout(2500); const a3c = await sounding(); ok('S3c Space again while it loads cancels the play', !a3c.wave && !a3c.els.length, a3c);
  hold = false; await p.evaluate(() => { stop(); pvStop(); });
  await p.waitForTimeout(300); const a4 = await sounding(); ok('S4 Stop silences everything', !a4.els.length && !a4.wave, a4);
  // 3: Check's question loop, started while the song still shows its quick outline, keeps looping and Stop works
  await clear(); hold = true; await p.evaluate((r) => openSong(r, false, true), r1); await p.waitForFunction((r) => S.infoRel === r && S.full && S.full.fake, r1, { timeout: 8000 }).catch(() => {});
  await p.evaluate(() => { const a = Math.max(0, secAt(0)); window.__L = [a, a + 1.5]; play(null, a, window.__L); }); await p.waitForTimeout(400);
  const q1 = await p.evaluate(() => ({ hand: !!(S.pv && S.pv.hand), loop: !!(S.pv && S.pv.loop) }));
  ok('S6 the quick player keeps Check\'s loop', q1.hand && q1.loop, q1);
  await p.click('#stopbtn'); await p.waitForTimeout(200); const q2 = await sounding(); ok('S7 Stop stops the quick player too', !q2.els.length && !q2.wave, q2);
  await p.evaluate(() => { const a = Math.max(0, secAt(0)); play(null, a, window.__L); }); hold = false;
  await p.waitForFunction(() => S.playing && !S.pv, null, { timeout: 15000 }).catch(() => {}); await p.waitForTimeout(2500);
  const q3 = await p.evaluate(() => ({ playing: S.playing, loop: S.playLoopArg, t: S.playBeat != null ? secAt(S.playBeat) : null, L: window.__L }));
  ok('S8 after the waveform takes over it still loops the question', q3.playing && q3.loop && q3.t >= q3.L[0] - 0.05 && q3.t <= q3.L[1] + 0.05, q3);
  await p.evaluate(() => stop());
  ok('S5 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} stuck-playing checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
