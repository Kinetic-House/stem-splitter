// Whole outline at once (Andy's card 06:07 Dec 24, thread "Keep playback going between preview and waveform"): a song opens
// with its whole shape drawn from the server's quick outline while the audio still unpacks, Play works from it (the quick
// player, then the waveform takes over), and the real waveform replaces the outline when it's ready.
// Usage: node tools/ui_smoke/outline.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] }), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const rels = await p.evaluate(() => listRels()), rel = await p.evaluate((r) => r.find((x) => x !== S.song), rels);
  const o = await p.evaluate((r) => api('/api/outline/fine?rel=' + encodeURIComponent(r)), rel);
  ok('O1 the server makes the quick outline (200 a second, whole song)', o && o.rate > 150 && atob(o.mn).length > o.dur * 150, o && { rate: o.rate, dur: o.dur });
  // the browser's own unpacking is slow (the audio file takes 3 s to come); the quick player's stream is not held up
  let hold = true; await p.route('**/audio?*', async (r) => { if (hold && !r.request().headers().range) await new Promise((z) => setTimeout(z, 3000)); r.continue().catch(() => {}); });
  await p.evaluate((r) => { for (const k of Object.keys(audioCache)) delete audioCache[k]; for (const k of Object.keys(preInfo)) delete preInfo[k]; openSong(r); }, rel);
  await p.waitForTimeout(900);
  const s1 = await p.evaluate((r) => ({ song: S.song === r, fake: !!(S.full && S.full.fake), cv: !!document.getElementById('cv'), lit: (() => { const cv = document.getElementById('cv'); if (!cv) return 0; const g = cv.getContext('2d'), d = g.getImageData(0, cv.height / 2 - 2, cv.width, 4).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 30 && d[i + 1] < 30 && d[i + 2] < 30) n++; return n; })() }), rel);
  ok('O2 the whole outline shows before the audio is unpacked', s1.song && s1.fake && s1.cv && s1.lit > 50, s1);
  await p.screenshot({ path: (process.argv[3] || '/tmp/shots') + '/outline-before.png' }).catch(() => {});
  await p.evaluate(() => play());
  await p.waitForTimeout(300);
  const s2 = await p.evaluate(() => ({ pv: !!(S.pv && S.pv.hand), playing: S.playing }));
  ok('O3 Play on the outline starts the sound at once', s2.pv || s2.playing, s2);
  hold = false;
  await p.waitForFunction(() => S.full && !S.full.fake && S.playing && !S.pv, null, { timeout: 15000 }).catch(() => {});
  const s3 = await p.evaluate(() => ({ fake: !!(S.full && S.full.fake), playing: S.playing, pv: !!S.pv }));
  ok('O4 the real waveform replaces the outline and takes over the playing', !s3.fake && s3.playing && !s3.pv, s3);
  await p.evaluate(() => stop());
  ok('O5 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} quick outline checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
