// Play hands over to the whole warped copy without a restart (Andy 02:09 Dec 27: a hitch ~1.5 s after Play). Play starts on the
// part warped around the play point; when the whole copy is made, the sources switch at one moment on the audio clock.
// Usage: node tools/ui_smoke/handoff.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] }), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));
  await p.goto(URL); await p.waitForTimeout(4000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const r = await p.evaluate(async () => {
    if (!S.song) { const x = (S.lib || [])[0]; if (x) await openSong(x.rel); }
    for (let i = 0; i < 50 && !(S.full && !S.full.fake); i++) await new Promise((res) => setTimeout(res, 200));
    S.hand = null; S.warp = S.warp.map((m) => [m[0], +(m[1] * 1.013).toFixed(4)]); buildTrack(); draw();  // a new map: nothing warped yet
    let plays = 0; const was = play; play = (...a) => { plays++; return was(...a); };
    play('ful', secAt(0)); const w = WP.cache.get(S.full);
    for (let i = 0; i < 100 && S.playWait; i++) await new Promise((res) => setTimeout(res, 50));
    plays = 0; const startedOnPart = !!(w && !w.ready), t0 = actx.currentTime, b0 = S.playBeat, gaps = []; let last = performance.now();
    await new Promise((res) => { const f = () => { const n = performance.now(); gaps.push(n - last); last = n; if (actx.currentTime - t0 < 4) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
    const rate = (S.playBeat - b0) / (actx.currentTime - t0), want = tempoNow() / 60;
    const out = { startedOnPart, ready: w.ready, whole: !!(w.ab), plays, rate: +rate.toFixed(3), want: +want.toFixed(3), playing: S.playing };
    stop(); play = was; return out; });
  ok('H1 Play starts on the part warped around Bar 1, then the whole copy is made', r.startedOnPart && r.ready && r.whole, r);
  ok('H2 it hands over without starting again (no new Play) and keeps playing', r.plays === 0 && r.playing, r);
  ok('H3 the play line moves at the song\'s tempo through the hand-over', Math.abs(r.rate / r.want - 1) < 0.02, r);
  // Andy 02:11 Dec 27: the line moves every frame (not in the audio clock's 5 ms steps) and starts on the playhead
  const q = await p.evaluate(async () => { const w = WP.cache.get(S.full); for (let i = 0; i < 100 && !(w && w.ready); i++) await new Promise((res) => setTimeout(res, 50));
    S.sel = 'cursor'; S.cursor = 8; play(); for (let i = 0; i < 100 && !S.playing; i++) await new Promise((res) => setTimeout(res, 10));
    const fr = []; let pbv = S.playBeat; delete S.playBeat;  // each value the play line gets, with the moment it got it
    Object.defineProperty(S, 'playBeat', { configurable: true, get: () => pbv, set: (v) => { pbv = v; if (v != null && S.playing) fr.push([v, performance.now()]); } });
    await new Promise((res) => setTimeout(res, 1600)); delete S.playBeat; S.playBeat = pbv;
    stop(); const sp = fr.slice(15).map((x, i, a) => (i ? (x[0] - a[i - 1][0]) / (x[1] - a[i - 1][1]) : null)).slice(1).filter((v) => v != null);
    const mean = sp.reduce((x, y) => x + y, 0) / sp.length, worst = Math.max(...sp.map((v) => Math.abs(v / mean - 1)));
    return { first: +fr[0][0].toFixed(3), still: sp.filter((v) => v <= 0).length, worst: +worst.toFixed(3) }; });
  ok('H5 the play line starts on the playhead', q.first >= 8 && q.first < 8.1, q);
  ok('H6 the play line moves smoothly, every frame at the same speed', q.still === 0 && q.worst < 0.25, q);
  ok('H4 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} hand-over checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
