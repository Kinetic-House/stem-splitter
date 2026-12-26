// Drag the tempo box up / down to nudge the tempo 1 BPM, Bar 1 held where it is (Andy 19:01 + 19:05 Dec 24, "adjust the
// tempo by single digits but keep the bar 1 on the bar its at so we can see the song line up" / "by clicking and holding
// tempo box and dragging up or down"). In Check (by hand) the grid moves at once and the warp markers after Bar 1 go, so
// the song shows straight against the grid (⌘Z back); on other songs it is tried on (Set keeps it).
// Usage: node tools/ui_smoke/nudge.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const shot = async (n) => { if (SHOTS) { await p.evaluate(() => { const t = document.querySelector('#toast'); if (t) t.style.display = 'none'; }); await p.screenshot({ path: `${SHOTS}/${n}.png` }); } };
  await p.hover('#hlbtn'); await p.waitForTimeout(400); await p.click('#hlpanel [data-hllab]').catch(() => {}); await p.evaluate(() => hlHide(true));  // Lab opens from the health pop-up (Andy Dec 24)
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  // a Check song warped at a tempo (as a test song opens: Scan's tempo, Q's markers on every beat)
  await p.evaluate(() => { HAND_THIN = false; if (!S.hand.bpm) handSetTempo(S.hand.guess); quantizeWhole('beat'); S.undo = []; zoomTo(-1, 24); buildTrack(); draw(); updateHdr(); });
  const st = () => p.evaluate(() => ({ on: handOn(), bpm: S.hand && S.hand.bpm, t: Math.round(tfBpm(tfCur())), mine: handMine(S.warp).length, b1: secAt(0), bar: secAt(4) - secAt(0), list: !!$('#lvlist'), tf: $('#tfbtn').textContent, toast: ($('#toast') || {}).textContent || '', undo: S.undo.length, tftry: !!S.tf }));
  const drag = async (dy) => { const bx = await (await p.$('#tfbtn')).boundingBox(), x = bx.x + bx.width / 2, y = bx.y + bx.height / 2;
    await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x, y - dy, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(300); };
  const s0 = await st();
  ok('N1 a Check song by hand, warped at a tempo (many markers)', s0.on && s0.bpm > 0 && s0.mine > 8, s0);
  await shot('nudge-1-before');
  await drag(6);
  const s1 = await st();
  ok('N2 dragging the tempo box up a little = 1 BPM faster, Bar 1 exactly where it was, no list', s1.bpm === s0.bpm + 1 && Math.abs(s1.b1 - s0.b1) < 1e-9 && !s1.list && s1.tf.startsWith(`${s1.bpm} ·`), { s0, s1 });
  ok('N3 the warp markers after Bar 1 go, so the song shows straight against the grid at the new tempo', s1.mine === 1 && Math.abs(s1.bar - 240 / s1.bpm) < 1e-3 && /cleared/.test(s1.toast), s1);
  await drag(16); const s2 = await st();
  ok('N4 a longer drag up = 3 more; each drag is one undo step', s2.bpm === s0.bpm + 4 && Math.abs(s2.b1 - s0.b1) < 1e-9 && s2.undo === s1.undo + 1, { s1, s2 });
  await shot('nudge-2-after');
  await drag(-11); const s3 = await st();
  ok('N5 dragging down = slower (2 BPM), Bar 1 still held', s3.bpm === s0.bpm + 2 && Math.abs(s3.b1 - s0.b1) < 1e-9, s3);
  for (let i = 0; i < 3; i++) { await p.keyboard.press('Meta+z'); await p.waitForTimeout(250); } const s4 = await st();
  ok('N6 ⌘Z once per drag brings the warp markers and tempo back', s4.mine === s0.mine && s4.bpm === s0.bpm && Math.abs(s4.b1 - s0.b1) < 1e-9, { s0, s4 });
  await p.click('#tfbtn'); await p.waitForTimeout(200);
  ok('N7 a plain click still opens the tempo list', await p.evaluate(() => !!$('#lvlist'))); await p.click('#tfbtn'); await p.waitForTimeout(200);
  // a song outside Check: tried on, Bar 1 held, nothing kept until Set
  await p.evaluate(() => { S.hand = null; S.tf = null; S.edit = {}; buildTrack(); draw(); updateHdr(); });
  const o0 = await st(); await drag(11); await p.waitForTimeout(1700); const o1 = await st();
  const e1 = await p.evaluate(() => !!(S.edit.tempo || S.edit.regrid));
  ok('N8 any other song: the drag tries on 2 BPM faster (Set keeps it), Bar 1 held, nothing saved yet', !o1.on && o1.tftry && o1.t === Math.floor(o0.t + 1e-6) + 2 && Math.abs(o1.b1 - o0.b1) < 1e-6 && !e1, { o0, o1, e1 });
  ok('N9 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} tempo nudge checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
