// Drag the tempo box up / down to nudge the tempo 1 BPM, Bar 1 held where it is (Andy 19:01 + 19:05 Dec 24, "adjust the
// tempo by single digits but keep the bar 1 on the bar its at so we can see the song line up" / "by clicking and holding
// tempo box and dragging up or down"). In Check (by hand) the grid moves at once and the warp markers after Bar 1 go, so
// the song shows straight against the grid (⌘Z back); since Jan 2 2027 the same on every other song, Set songs included.
// Usage: node tools/ui_smoke/nudge.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const shot = async (n) => { if (SHOTS) { await p.evaluate(() => { const t = document.querySelector('#toast'); if (t) t.style.display = 'none'; }); await p.screenshot({ path: `${SHOTS}/${n}.png` }); } };
  await p.click('[data-rp=tests]').catch(() => {}); await p.waitForTimeout(400); await p.evaluate(() => hlHide(true));  // Lab opens from the health pop-up (Andy Dec 24)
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
  // Andy 23:28 Dec 26 ("tempos be able to be 88.23 ... shift drag the tempo to adjust finely"): Shift-drag = 0.01 BPM steps
  await p.keyboard.down('Shift'); await drag(10); await p.keyboard.up('Shift'); const f1 = await st();
  const want = Math.round((s0.bpm + 0.05) * 100) / 100;
  ok('N10 Shift-drag up 10 px = 0.05 BPM faster (hundredths kept), Bar 1 held, box shows the decimals', f1.bpm === want && Math.abs(f1.b1 - s0.b1) < 1e-9 && f1.tf.startsWith(`${want} ·`) && Math.abs(f1.bar - 240 / want) < 1e-3, { s0, f1, want });
  await drag(6); const f2 = await st();
  ok('N11 a plain drag from a decimal tempo goes to the next whole number', f2.bpm === s0.bpm + 1, { s0, f2 });
  await drag(-6); const f3 = await st();
  ok('N12 and back down to the whole number below', f3.bpm === s0.bpm, { s0, f3 });
  for (let i = 0; i < 3; i++) { await p.keyboard.press('Meta+z'); await p.waitForTimeout(250); }
  ok('N13 the regrid menu names the decimal tempo', await p.evaluate(() => { handSetTempo(88.234, true); return wpBpmTxt(tempoNow()) === '88.23' && S.hand.bpm === 88.23; }));
  await p.evaluate(() => handSetTempo(S.hand.guess, true));
  await p.click('#tfbtn'); await p.waitForTimeout(200);
  ok('N7 a plain click still opens the tempo list', await p.evaluate(() => !!$('#lvlist'))); await p.click('#tfbtn'); await p.waitForTimeout(200);
  // any other song (Andy Jan 2 2027, a Set song with its markers deleted: "its not realtime"): the picture moves during the drag
  await p.evaluate(() => { S.hand = null; S.tf = null; S.edit = {}; S.undo = []; S.dirty = false; S.info.mark = { ...(S.info.mark || {}), locked: true };
    const keep = (m) => m[0] === 0 || handHidden(m), w = S.warp.filter(keep); S.warp = delAllKeep(w.length > 1 ? [w.find((m) => m[0] === 0)] : w, 100); S.edit.markers = true; S.dirty = true; buildTrack(); draw(); updateHdr(); });
  const o0 = await st(), w0 = await p.evaluate(() => JSON.stringify(S.warp));
  const bx = await (await p.$('#tfbtn')).boundingBox(), px = bx.x + bx.width / 2, py = bx.y + bx.height / 2, pic = () => p.evaluate(() => $('#cv').toDataURL().length + ':' + $('#cv').toDataURL().slice(3000, 9000));
  const c0 = await pic(); await p.mouse.move(px, py); await p.mouse.down(); await p.mouse.move(px, py - 11, { steps: 4 }); await p.waitForTimeout(60);
  const o1 = await st(), c1 = await pic(); await p.mouse.up(); await p.waitForTimeout(200);
  ok('N8 a Set song: the grid is at the new tempo and the picture has moved while he still holds the mouse, Bar 1 held', o0.t === 100 && o1.on && o1.t === 102 && Math.abs(o1.bar - 240 / 102) < 1e-3 && Math.abs(o1.b1 - o0.b1) < 1e-6 && c0 !== c1, { o0, o1, same: c0 === c1 });
  await p.keyboard.down('Shift'); await drag(20); await p.keyboard.up('Shift'); const o2 = await st();
  ok('N14 a Set song: Shift-drag = 0.1 BPM more, at once', o2.bpm === 102.1, o2);
  const sent = await p.evaluate(() => { const e = handEdit({ ...S.edit }); return { bpm: e.hand_bpm, regrid: e.regrid, tempo: e.tempo, n: (e.markers || []).length }; });
  ok('N15 Set would save his tempo and straight grid, and rebuild nothing', sent.bpm === 102.1 && !sent.regrid && !sent.tempo && sent.n >= 2, sent);
  for (let i = 0; i < 2; i++) { await p.keyboard.press('Meta+z'); await p.waitForTimeout(250); } const o3 = await st();
  ok('N16 ⌘Z once per drag puts the song back as it was', !o3.on && o3.t === 100 && await p.evaluate((w) => JSON.stringify(S.warp) === w, w0), o3);
  await p.evaluate(() => tfPick({ ...tfCur(), mult: 1.05 })); const o4 = await st();
  ok('N17 a tempo from the list or Tap after deleting the markers: at once too, no rebuild', o4.on && o4.bpm === 105 && !o4.tftry, o4);
  // Andy 03:51 UTC Jan 2 2027 (Tuesday Afternoon, Set, a saved marker on every beat): a new Bar 1, then Q; a tempo adds no markers
  const full = () => p.evaluate(() => { const mk = S.info.beats.map((t, i) => [i - 4, t]); S.hand = null; S.tf = null; S.edit = {}; S.undo = []; S.dirty = false; S.handQ[S.song] = []; delete S.handBpm[S.song]; S.handSongs.delete(S.song); HAND_THIN = true;
    S.info.warp = { ...(S.info.warp || {}), markers: mk }; S.warp = mk.map((m) => [...m]); buildTrack(); draw(); updateHdr(); return mk.length; });
  const key = async (k) => { await p.evaluate(() => { S.railsOff = true; document.activeElement.blur(); S.rk = S.rk || { rack: { pads: [] } }; }); await p.keyboard.press(k); await p.waitForTimeout(300); };
  await full(); await p.evaluate(() => { handWake('one'); move111(S.info.beats[5]); bar1Regrid(); draw(); }); await key('q'); const q1 = await st();
  ok('N19 Set song, Bar 1 moved, Q key: the old markers go and it is warped from the new 1', q1.on && q1.mine < 20 && /Lined up/.test(q1.toast) && Math.abs(q1.b1 - await p.evaluate(() => S.info.beats[5])) < 1e-6, q1);
  const n0 = await full(); await key('q'); const q2 = await st();
  ok('N20 Bar 1 and tempo untouched: Q leaves the saved markers alone', q2.mine >= n0 - 2, q2);
  await full(); await p.evaluate(() => tfPick({ ...tfCur(), mult: 1.03 })); const q3 = await st();
  const sv = await p.evaluate(() => { const e = handEdit({ ...S.edit }); return !e.regrid && !e.tempo && !e.rebuild; });
  ok('N21 a near tempo from the list: straight at it at once, no marker added now or at Set', q3.on && q3.bpm === 103 && q3.mine === 1 && !q3.tftry && sv, { q3, sv });
  await p.evaluate(() => { S.hand = null; S.tf = null; S.edit = {}; buildTrack(); draw(); updateHdr(); tfPick({ ...tfCur(), mult: tfCur().mult / 2 }); }); const o5 = await st();
  ok('N18 half time from the list on an untouched song: still tried on, and shown at once', o5.tftry && await p.evaluate(() => !!S.tfOrig), o5);
  ok('N9 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} tempo nudge checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
