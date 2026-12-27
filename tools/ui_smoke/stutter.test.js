// The play line moves smoothly (Andy 02:02 Dec 27: "why does the play line not go forward in the song smoothly? the playback
// sounds fine"): the 2-second list poll redrew the whole library (5,000 rows, ~230 ms) while a song played, freezing the line.
// While playing, the poll only notes the change; Stop draws the list.
// Usage: node tools/ui_smoke/stutter.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] }), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));
  let v = 1000; await p.route('**/api/tray?v=*', async (r) => { const res = await r.fetch(); const j = await res.json(); j.same = false; j.v = ++v; r.fulfill({ json: j }); });  // every poll says the list changed
  await p.goto(URL); await p.waitForTimeout(4000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const r = await p.evaluate(async () => {
    if (!S.song) { const x = (S.lib || [])[0]; if (x) await openSong(x.rel); }
    for (let i = 0; i < 50 && !(S.full && !S.full.fake); i++) await new Promise((res) => setTimeout(res, 200));
    await wpWarm(wpSongAudio(), mapPts());
    let n = 0; const was = renderTray; renderTray = (...a) => { n++; return was(...a); };
    play('ful', secAt(0)); await new Promise((res) => setTimeout(res, 300)); const n0 = n;
    await new Promise((res) => setTimeout(res, 4500)); const playing = S.playing, during = n - n0, later = S.trayLater;
    stop(); await new Promise((res) => setTimeout(res, 300)); const after = n - n0 - during;
    renderTray = was; return { playing, during, later, after };
  });
  ok('S1 while a song plays, the list poll does not redraw the library (the play line never freezes)', r.playing && r.during === 0 && r.later, r);
  ok('S2 Stop draws the list it held back', r.after >= 1, r);
  ok('S3 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} smooth play line checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
