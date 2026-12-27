// Checking a song by hand (Andy, Dec 20 grill + UI cards): Check opens a song from scratch (Warp off, no tempo, Bar 1 on the
// first sound, nothing of Scan's), Tap sets the grid's whole-number tempo, the grid stays there while he warps, dropping
// the 1 moves only the 1, Quantize (right-click / Q) puts markers on hits, off-grid bars get an orange line, Next asks once
// while bars are off, and the save sends his markers as they are (the end markers as the app's own).
// Usage: node tools/ui_smoke/hand.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message)); if (process.env.DBG) { p.on('console', (m) => console.log('C', m.text().slice(0, 200))); p.on('response', (r) => { if (r.url().includes('/api/song/save')) r.text().then((t) => console.log('SAVE', r.status(), t.slice(0, 300))); }); }
  const saves = []; await p.route('**/api/song/save', (r) => { try { saves.push(JSON.parse(r.request().postData() || '{}').edit || {}); } catch (x) { saves.push({}); } r.fulfill({ json: { ok: true } }); });
  // the sandbox can't write .asd files: the song read after a save gets the markers that save sent, as the real server would
  await p.route(/\/api\/song\?/, async (r) => { const res = await r.fetch(), j = await res.json(); const last = saves.filter((x) => x.markers).pop(); if (last && j.warp) j.warp.markers = last.markers; r.fulfill({ response: res, json: j }); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const shot = async (n) => { if (SHOTS) { await p.evaluate(() => { const t = document.querySelector('#toast'); if (t) t.style.display = 'none'; }); await p.screenshot({ path: `${SHOTS}/${n}.png` }); } };
  await p.click('[data-rp=tests]').catch(() => {}); await p.waitForTimeout(400); await p.evaluate(() => hlHide(true));  // Lab opens from the health pop-up (Andy Dec 24) await p.waitForTimeout(1500);
  await p.evaluate(() => { HAND_SCAN_FIRST = false; HAND_THIN = false; });  // HAND_THIN: these checks walk Q's every-beat markers; thin.test.js checks the fewest-markers Q  // these checks walk the from-scratch way (scandone.test.js: test songs open done)
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  const s0 = await p.evaluate(() => ({ on: handOn(), bpm: S.hand && S.hand.bpm, warpOff: S.warpOff, mine: handMine(S.warp).length, tf: $('#tfbtn').textContent, q: (rlQ() || {}).k, btn: true }));
  ok('H1 Check opens from scratch: by hand, Warp off, tempo empty, only Bar 1', s0.on && s0.bpm == null && s0.warpOff && s0.mine === 1 && s0.tf === '– · 4/4' && s0.q === 'count' && s0.btn, s0);
  await shot('hand-1-opens');
  // Andy 01:24 Dec 21 ("show scan tempo"): pick Scan's tempo or a slip of it (½ ×2 ⅔ 3/2) instead of tapping
  const sp = await p.evaluate(() => ({ g: S.hand.guess, picks: handPicks(), hint: ($('#rlhint') || {}).innerText || '' }));
  // Andy's grill Dec 23: the picks are tempo + time pairs, Scan's first (waltz, 12/8 big beat, half, double, ⅔, 3/2)
  ok('H2 the tempo step offers Scan\'s tempo + time first, then the other readings, plus Tap', sp.picks.length >= 4 && sp.picks[0].bpm === sp.g && sp.hint.includes(`Scan hears ${sp.g} · 4/4`) && /· 3\/4/.test(sp.hint) && /· 12\/8/.test(sp.hint) && /Tap/.test(sp.hint), sp);
  await p.keyboard.press('4'); await p.waitForTimeout(300);
  const h2b = await p.evaluate(() => ({ bpm: S.hand.bpm, warpOff: S.warpOff, q: rlQ().k }));
  ok('H2b a pick (4 = half) sets the grid there, Warp on, still on the tempo step', h2b.bpm === Math.round(sp.g / 2 * 100) / 100 && !h2b.warpOff && h2b.q === 'count', h2b);
  await p.evaluate(() => { S.hand.bpm = null; handBpmKeep(S.song, null); tapWarpOff(); rlBar(); });  // back to no tempo for the Tap checks below
  await p.evaluate(() => { const b0 = S.hand.guess; S.hand.guessWas = b0; });
  for (let i = 0; i < 6; i++) { await p.keyboard.press('t'); await p.waitForTimeout(600); }
  await p.waitForTimeout(100); ok('H3 Tap asks "Set to N" even when it matches the empty grid', !!(await p.$('#tappop')));
  await shot('hand-2-tap');
  await p.keyboard.press('Enter'); await p.waitForTimeout(300);
  const s1 = await p.evaluate(() => ({ bpm: S.hand.bpm, t: tempoNow(), warpOff: S.warpOff, tf: $('#tfbtn').textContent, mine: handMine(S.warp).length }));
  ok('H4 Set to N: grid at a whole-number tempo, Warp back on, markers kept', Number.isInteger(s1.bpm) && Math.abs(s1.bpm - 100) <= 6 && s1.t === s1.bpm && !s1.warpOff && s1.tf === `${s1.bpm} · 4/4` && s1.mine === 1, s1);
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  await p.waitForTimeout(1500); const s5 = await p.evaluate(() => ({ q: (rlQ() || {}).k, song: S.song, step: S.tstep, qs: RL.qs, hand: S.hand })); ok('H5 Enter goes to Bar 1', s5.q === 'one', s5);
  // drop the 1 on the first drum hit: only the 1 moves, nothing rebuilt
  saves.length = 0;
  const m1 = await p.evaluate(() => { const h = (S.info.drum_hits || hitList()).find((t) => t > 0.5); const before = S.warp.length; handMove1(h); return { h, b1: S.warp.find((m) => m[0] === 0)[1], n: handMine(S.warp).length, ed: S.edit, before }; });
  ok('H6 dropping the 1 moves only the 1, no regrid', Math.abs(m1.b1 - m1.h) < 0.002 && m1.n === 1 && !m1.ed.regrid && !m1.ed.rebuild, m1);
  await shot('hand-3-bar1');
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  ok('H7 Enter goes to the warp step', (await p.evaluate(() => rlQ().k)) === 'end');
  const off0 = await p.evaluate(() => { buildTrack(); draw(); return { html: document.querySelectorAll('#ruler .offbar').length }; });
  if (SHOTS) { await p.evaluate(() => { zoomTo(-2, 40); S.selRange = [16, 32]; S.sel = 'cursor'; draw(); updateHdr(); }); await p.evaluate(() => stop()); await p.waitForTimeout(400); await p.evaluate(() => { zoomTo(-2, 40); S.selRange = [16, 32]; S.sel = 'cursor'; draw(); updateHdr(); }); const bx = await p.evaluate(() => { const r = $('#cv').getBoundingClientRect(); return { x: r.left + beatToX(24, r.width), y: r.top + r.height * 0.5 }; });
    await p.mouse.click(bx.x, bx.y, { button: 'right' }); await p.waitForTimeout(200); await shot('hand-4a-quantize-menu'); await p.keyboard.press('Escape'); }
  // Andy's card 05:1x Dec 21: where the drums are quiet, Q follows Scan's beats (nudged onto a hit within 30 ms), not every note
  const qh = await p.evaluate(() => { const I = S.info, keep = I.hits; const all = hitList(), cut = (I.beats[Math.floor(I.beats.length / 2)]);
    I.hits = { ...(keep || {}), drm: all.filter((t) => t > cut) }; const q = quantHits(), early = q.filter((t) => t < cut - 2.5), bts = I.beats.filter((t) => t < cut - 2.5);
    const ok = early.length === bts.length && early.every((t, i) => Math.abs(t - bts[i]) <= 0.0301); I.hits = keep; delete I._hl;
    return { ok, n: early.length, beats: bts.length, has: !!(keep && keep.drm) }; });
  ok('H7b with no drums, Q lines up to Scan\'s beats (a hit only within 30 ms of one)', qh.ok && qh.n > 4, qh);
  // Quantize a stretch from the right-click menu
  const qz = await p.evaluate(() => { S.selRange = [0, 16]; S.sel = 'cursor'; const it = quantMenuItems(S.selRange); it[0][1](); return { n: handMine(S.warp).length, ticks: (S.handQ[S.song] || []).length, last: S.quantLast, labels: it.map((x) => x[0]) }; });
  ok('H8 right-click Quantize every beat adds markers on hits (thin ticks), ⌘U remembers it', qz.n > 5 && qz.ticks === qz.n - 1 && qz.last === 'beat' && /every beat/.test(qz.labels[0]), qz);
  await p.evaluate(() => { S.selRange = null; S.sel = 'drop'; }); await p.keyboard.press('q'); await p.waitForTimeout(300);
  const qw = await p.evaluate(() => ({ n: handMine(S.warp).length, bpm: tempoNow(), hint: ($('#handhint') || {}).textContent, mono: S.warp.every((m, i) => !i || (m[0] > S.warp[i - 1][0] && m[1] > S.warp[i - 1][1])) }));
  ok('H9 Q quantizes the whole song; the grid stays at his tempo; markers stay in order', qw.n > qz.n && qw.bpm === s1.bpm && qw.mono, qw);
  ok('H10 his markers\' own tempo shows as a grey hint', /^markers: \d+\.\d$/.test(qw.hint || ''), qw);
  // Andy 04:57 Dec 21: "i chose 101 and regrid from this 1" and the intro stayed off: by hand, Regrid re-warps the whole song onto his grid
  const rg = await p.evaluate(() => { const b0 = S.hand.bpm, one = S.warp.find((m) => m[0] === 0)[1]; handSetTempo(b0 - 2); S.warp = S.warp.filter((m, i) => m[0] === 0 || i % 3); handRegrid(false);
    const n = handMine(S.warp).length; S.warp = S.warp.slice(); const r = { b0, bpm: S.hand.bpm, n, ticks: (S.handQ[S.song] || []).length, one2: S.warp.find((m) => m[0] === 0)[1], one, mono: S.warp.every((m, i) => !i || (m[0] > S.warp[i - 1][0] && m[1] > S.warp[i - 1][1])) };
    handSetTempo(b0); handRegrid(false); return r; });
  ok('H10a by hand, Regrid from this 1 warps the whole song again at his tempo from the same 1', rg.bpm === rg.b0 - 2 && rg.n >= 0.8 * qw.n && rg.ticks === rg.n - 1 && rg.one2 === rg.one && rg.mono, { ...rg, qn: qw.n });
  // Andy 01:11 Dec 27 ("regrid ... its showing 102 after the tempo on the toolbar says 97"): a kept marker counted at an old tempo is counted again at his
  const rb = await p.evaluate(() => { const b0 = S.hand.bpm, one = S.warp.find((m) => m[0] === 0)[1], old = b0 + 5, n = Math.floor((handDur() - one - 2) * old / 60 * 0.9);
    const was = S.warp; S.warp = [[0, one], [n, one + n * 60 / old]]; handQKeep(new Set()); handRegrid(false);
    const t = handTempoOf(handMine(S.warp).filter((m) => m[0] === 0 || Math.abs(m[1] - (one + n * 60 / old)) < 1e-6)), r = { b0, old, n, t, mono: S.warp.every((m, i) => !i || (m[0] > S.warp[i - 1][0] && m[1] > S.warp[i - 1][1])) };
    S.warp = was; handFix(); return r; });
  ok('H10r Regrid counts a marker kept from an old tempo again at his tempo (the song no longer adds up to the old one)', Math.abs(rb.t / rb.b0 - 1) < 0.01 && rb.mono, rb);
  // Andy 05:17 Dec 21: drum fills play as recorded: Q puts no markers inside a fill, the 1 after it still gets one
  const fq = await p.evaluate(() => { const keep = fillsNow, b8 = secAt(8 * barLen()), b9 = secAt(9 * barLen()), a = secAt(8 * barLen() + 2);
    fillsNow = () => [{ kind: 'fill', t: [a, b9], by: 'andy' }]; handRegrid(false); fillsNow = keep;
    const inside = S.warp.filter((m) => m[1] > a + 0.03 && m[1] < b9 - 0.03).length, after = S.warp.some((m) => Math.abs(m[0] - 9 * barLen()) < 1e-6), start = S.warp.some((m) => Math.abs(m[0] - (8 * barLen() + 2)) < 1e-6);
    handRegrid(false); return { inside, after, start, b8 }; });
  ok('H10e Q leaves a drum fill unwarped (no markers inside) and still pins the 1 after it', fq.inside === 0 && fq.after && fq.start, fq);
  // Andy 06:31 Dec 21: "after the fill on beat 40 its not on the downbeat": the 1 after a long fill is pinned to Scan's 1 there
  const fp = await p.evaluate(() => { const keep = fillsNow, I = S.info, kd = I.downs, bl = barLen(), a = secAt(8 * bl), z = secAt(13 * bl);
    I.downs = []; for (let n = 1; n < 20; n++) I.downs.push(+secAt(n * bl).toFixed(4));
    fillsNow = () => [{ kind: 'fill', t: [a, z], by: 'andy' }]; handRegrid(true); fillsNow = keep;
    const m = S.warp.find((x) => Math.abs(x[0] - 13 * bl) < 1e-6), nx = S.warp.find((x) => Math.abs(x[0] - (13 * bl + 1)) < 1e-6);
    const r = { pin: m && +(m[1] - z).toFixed(3), next: nx && +(nx[1] - secAt(13 * bl + 1)).toFixed(3) }; I.downs = kd; handRegrid(true); return r; });
  ok('H10i after a 5-bar fill the next 1 is counted at his tempo and lands on the bar line; the beats after it stay on the beat', fp.pin != null && Math.abs(fp.pin) < 0.035 && (fp.next == null || Math.abs(fp.next) < 0.06), fp);
  // Andy's card 05:28 Dec 21: right-click a warp marker > This is a 1, and Q checks its bars against Scan's 1s
  const one = await p.evaluate(() => { const bl = barLen(), k = S.warp.findIndex((m) => Math.abs(m[0] - (10 * bl - 1)) < 1e-6); if (k < 0) return { k };
    const t = S.warp[k][1], n0 = S.warp.length; handThisIsOne(k); const m = S.warp.find((x) => Math.abs(x[1] - t) < 1e-6);
    const r = { k, beat: m && m[0], his: m && !handThin(m), mono: S.warp.every((x, i) => !i || (x[0] > S.warp[i - 1][0] && x[1] > S.warp[i - 1][1])), after: S.warp.filter((x) => x[1] > t + 0.01 && handThin(x)).length,
      next: (S.warp.find((x) => Math.abs(x[0] - (10 * bl + 1)) < 1e-6) || [])[1], st: handStretches().filter((x) => x.b1 === 10 * bl), b38: !!S.warp.find((x) => Math.abs(x[0] - (10 * bl - 2)) < 1e-6) };
    const dt = r.next != null ? +(r.next - t).toFixed(3) : null; r.dt = dt;
    handRegrid(true); return r; });
  ok('H10f This is a 1 moves a marker on a 4 to the next bar line, his own, and Q warps the bars after it again from there', one.beat === 10 * 4 && one.his && one.mono && one.after > 8 && one.dt > 0.2, one);
  ok('H10k a 3-beat bar keeps its beats; only its last beat is stretched up to his 1, and the warp strip marks it', one.b38 && one.st.length === 1 && one.st[0].kind === 'Stretched' && one.st[0].b0 === 10 * 4 - 2, one);
  const own = await p.evaluate(() => { const bl = barLen(); S.info.unsure = [{ t: secAt(6 * bl), why: 'Tempo moves' }]; draw(); return { scan: !!S.hand.scan, l: handUnsure().map((x) => x.n), flags: document.querySelectorAll('#ruler .unsure').length }; });
  ok('H10l his own song (from scratch) shows Scan\'s unsure flags too once the tempo is set', !own.scan && own.l.join() === '6', own);
  await p.evaluate(() => { S.info.unsure = []; draw(); });
  // Andy 16:39 Dec 21 (Sealand: no snare, steady 8ths): Q drifted onto the "and"s and its beat length crept up until every beat
  // after his 1 was Squeezed. Q now comes back onto Scan's beats in a steady stretch and never makes a beat over 1.33x / under 0.75x.
  const sea = await p.evaluate(() => { const I = S.info, keep = { hits: I.hits, beats: I.beats, fills: I.fills_all }, bl = barLen(), spb = 60 / handGridBpm(), w0 = S.warp.map((m) => m.slice()), q0 = [...handQSet()];
    const t0 = secAt(0), e8 = []; for (let k = 0; k < 2 * 200; k++) e8.push(+(t0 + k * spb / 2).toFixed(4));
    I.hits = Object.assign({}, I.hits, { drm: e8, ful: e8 }); I.beats = e8.filter((x, k) => k % 2 === 0); I.fills_all = []; S._hob = null;
    const off = +(secAt(6 * bl) + spb / 2).toFixed(4); S.warp = [[0, t0], [6 * bl, off]]; handQKeep(new Set([off])); handFix();
    quantize('beat', [6 * bl, 20 * bl], true);
    const after = S.warp.filter((m) => m[0] >= 7 * bl && m[0] <= 20 * bl), onBeat = after.filter((m) => I.beats.some((b) => Math.abs(b - m[1]) < 0.04)).length;
    const r = { n: after.length, onBeat, st: handStretches().length };
    Object.assign(I, { hits: keep.hits, beats: keep.beats, fills_all: keep.fills }); S._hob = null; S.warp = w0; handQKeep(new Set(q0)); handFix(); return r; });
  ok('H10m steady 8ths, no snare: Q comes back onto Scan\'s beats and no beat is Squeezed or Stretched', sea.n > 40 && sea.onBeat >= sea.n - 2 && sea.st === 0, sea);
  // Andy 2026-12-22 "let it pass": Bar 1 dragged past his markers removes the ones it crosses, ⌘Z brings them back
  const pass1 = await p.evaluate(() => { const w0 = S.warp.map((m) => m.slice()), q0 = [...handQSet()], u0 = S.undo.length, b1 = S.warp.find((m) => m[0] === 0)[1], spb = 60 / S.hand.bpm;
    S.warp = handMine(S.warp).filter((m) => m[0] <= 0).concat([[4, +(b1 + 4 * spb).toFixed(3)], [8, +(b1 + 8 * spb).toFixed(3)], [16, +(b1 + 16 * spb).toFixed(3)]]).sort((x, y) => x[1] - y[1]);
    handMove1(b1 + 9 * spb); const after = handMine(S.warp).map((m) => m[0]), one = S.warp.find((m) => m[0] === 0)[1], undo = S.undo.length > u0;
    S.warp = w0; handQKeep(new Set(q0)); return { after, one, want: b1 + 9 * spb, undo }; });
  const stay = await p.evaluate(() => { const w0 = S.warp.map((m) => m.slice()), e0 = S.edit.parts, b1 = S.warp.find((m) => m[0] === 0)[1], spb = 60 / S.hand.bpm;
    S.warp = [[0, b1], [200, +(b1 + 200 * spb).toFixed(3)]]; handFix(); S.edit.parts = [{ b: 0, name: 'Intro' }, { b: 16, name: 'Verse' }, { b: 48, name: 'Chorus' }]; S.wfSkip = true; draw();
    const t0 = partsNow().map((q) => secAt(q.b)); handMove1(b1 + 3 * spb); draw(); const t1 = partsNow().map((q) => secAt(q.b)); S.warp = w0; S.edit.parts = e0; S.wfSkip = true; draw(); return { t0, t1 }; });
  ok('H10q by hand, moving Bar 1 leaves every part on its audio (the one on Bar 1 too)', stay.t1.length === 3 && stay.t1.every((t, i) => Math.abs(t - stay.t0[i]) < 0.6), stay);
  ok('H10o Bar 1 can pass warp markers: the 2 it crosses go, the one after stays, one undo', Math.abs(pass1.one - pass1.want) < 0.002 && pass1.after.filter((b) => b > 0).length === 1 && pass1.undo, pass1);
  // Andy 19:3x Dec 21 (My Boy: opening at 68, then 90, all set at 90): where Scan hears a steady stretch at another speed,
  // Q follows it (one marker per beat played) instead of adding beats that aren't there
  const boy = await p.evaluate(() => { const I = S.info, keep = { hits: I.hits, beats: I.beats, fills: I.fills_all }, w0 = S.warp.map((m) => m.slice()), q0 = [...handQSet()], bpm0 = S.hand.bpm;
    S.hand.bpm = 90; const t0 = secAt(0), bt = []; let t = t0; for (let k = 0; k < 160; k++) { bt.push(+t.toFixed(4)); t += k < 64 ? 60 / 68 : 60 / 90; }
    I.hits = Object.assign({}, I.hits, { drm: bt, ful: bt }); I.beats = bt; I.fills_all = []; S._hob = null;
    S.warp = [[0, t0]]; handQKeep(new Set()); handFix(); quantize('beat', [0, 150], true);
    const m = S.warp.filter((x) => x[0] >= 1 && x[0] <= 140), onBeat = m.filter((x) => bt.some((b) => Math.abs(b - x[1]) < 0.03)).length;
    const at64 = (S.warp.find((x) => Math.abs(x[0] - 64) < 1e-6) || [])[1], r = { n: m.length, onBeat, at64, want: bt[64] };
    Object.assign(I, { hits: keep.hits, beats: keep.beats, fills_all: keep.fills }); S.hand.bpm = bpm0; S._hob = null; S.warp = w0; handQKeep(new Set(q0)); handFix(); return r; });
  ok('H10n a 68 opening in a song set at 90: Q puts one marker per played beat (beat 64 = the 64th hit), none made up', boy.n > 120 && boy.onBeat >= boy.n - 2 && Math.abs(boy.at64 - boy.want) < 0.03, boy);
  // Andy's pickup grill 20:06-20:11 Dec 21: a lead-in before Bar 1 gets one marker on its first note (nearest 16th); if its
  // other hits then sit off, each is lined up to its nearest 1/32
  const pu = await p.evaluate(() => { const I = S.info, keep = I.hits, keepAll = I.drm_all, w0 = S.warp.map((m) => m.slice()), spb = 60 / handGridBpm(), b1 = secAt(0);
    const run = (offs) => { I.hits = Object.assign({}, keep, { vox: [], ton: [], drm: offs.map(([b, e]) => +(b1 + b * spb + e).toFixed(4)).concat((keep.drm || []).filter((t) => t > b1 - 0.01)) });
      I.drm_all = I.hits.drm; S.warp = w0.map((m) => m.slice()); handRegrid(true); return S.warp.filter((m) => m[0] < 0 && !handEdge(m)).map((m) => [m[0], +m[1].toFixed(3)]); };
    const tight = run([[-0.75, -0.02], [-0.5, -0.015], [-0.25, -0.02]]);
    const loose = run([[-0.75, -0.02], [-0.5, 0.05], [-0.25, -0.06]]);
    I.hits = keep; I.drm_all = keepAll; S.warp = w0; handRegrid(true); return { tight, loose, b1 }; });
  ok('H10p a pickup into Bar 1: one marker on its first note (16th), and each hit lined up to its 1/32 only when they sit off', pu.tight.length === 1 && pu.tight[0][0] === -0.75 && pu.loose.length >= 2 && pu.loose.every((m) => Math.abs(8 * m[0] - Math.round(8 * m[0])) < 1e-6), pu);
  // Andy 06:41 Dec 21: "im not seeing a this is a 1 in the right click of a warp marker"
  const cm = await p.evaluate(() => { const cv = $('#cv'), r = cv.getBoundingClientRect(), k = S.warp.findIndex((m) => m[0] > 20 && handThin(m)), m = S.warp[k];
    const x = r.left + beatToX(m[0], r.width), y = r.top + 4; cv.dispatchEvent(new MouseEvent('contextmenu', { clientX: x, clientY: y, bubbles: true, cancelable: true }));
    const c = $('#ctx'), txt = c && c.style.display === 'block' ? c.textContent : ''; if (c) c.style.display = 'none'; return { k, txt: txt.slice(0, 200) }; });
  ok('H10j right-click on one of Q\'s thin ticks offers This is a 1, with the BPM it sets', /This is a 1 .*at \d+ BPM/.test(cm.txt), cm);
  // Andy's grill 18:10-18:13 Dec 21: Q never bends his bars to Scan's 1s; where they start to disagree an orange
  // "Scan hears a 1 here" flag asks him: Enter = his count, 1 = Scan's (This is a 1 there). Answers go with the save.
  const cl = await p.evaluate(() => { const I = S.info, keep = { downs: I.downs, unsure: I.unsure }, w0 = S.warp.map((m) => m.slice()), bl = barLen(), spb = 60 / handGridBpm();
    I.unsure = []; I.downs = []; for (let n = 1; n < 30; n++) I.downs.push(+(secAt(n * bl) + (n >= 12 ? spb : 0)).toFixed(4));  // Scan's 1s a beat late from bar 13
    S._hcl = null; handRegrid(true); const n0 = S.warp.length, mono = S.warp.every((x, i) => !i || x[0] > S.warp[i - 1][0]);
    const gaps = S.warp.slice(1).map((m, i) => (S.warp[i][0] < 0 ? 1 : (m[1] - S.warp[i][1]) / (m[0] - S.warp[i][0]) / spb)).filter((r) => r < 0.75 || r > 1.33).length;  // the lead-in before Bar 1 stretches to its pickup
    const fl = handUnsure().filter((u) => u.why === 'Scan hears a 1 here').map((u) => u.n);
    S.hand.useen = new Set(); S.hand.flag = null; S.hand.answers = []; handNextUnsure(); const at = S.hand.flag && S.hand.flag.n;
    handNextUnsure(); const a1 = S.hand.answers.map((x) => x.pick).join();
    S.hand.useen = new Set(); S.hand.flag = null; handNextUnsure(); const t = S.hand.flag.t; document.body.dispatchEvent(new KeyboardEvent('keydown', { key: '\\', bubbles: true, cancelable: true }));
    const m = S.warp.find((x) => Math.abs(x[1] - t) < 0.04), ed = handEdit({});
    const r = { fl, at, a1, one: m && m[0] / bl, his: m && !handThin(m), picks: S.hand.answers.map((x) => x.pick).join(), saved: (ed.flag_answers || []).length, gaps, mono };
    Object.assign(I, keep); S._hcl = null; S.hand.answers = []; S.hand.flag = null; S.warp = w0; handRegrid(true); return r; });
  ok('H10g Scan\'s 1s a beat off his bars: Q keeps counting at his tempo (no beat stretched) and one orange flag says "Scan hears a 1 here"', cl.fl.join() === '12' && cl.gaps === 0 && cl.mono, cl);
  ok('H10h Enter on that flag = his count is right; \\ = Scan\'s right: its spot becomes the 1, and both answers go with the save', cl.at === 12 && cl.a1 === 'mine' && cl.one === Math.round(cl.one) && cl.his && cl.picks === 'mine,scan' && cl.saved === 2, cl);
  // Andy 00:31 Dec 21: "the click bpm changes" while warping; the song and the click play at the BPM he set, not his markers'
  await p.evaluate(() => { S.click = true; play('ful', secAt(8)); }); await p.waitForTimeout(4000);
  const pk = await p.evaluate(() => ({ bpm: S.hand.bpm, step: S.pm ? 60 / (S.pm.ub(13) - S.pm.ub(12)) : null, tls: [S.full].filter(Boolean).map((a) => { const c = wpGet(a, wpPts()); return c.tl && c.tl.bpm; }), hint: handHint() }));
  await p.evaluate(() => { stop(); S.click = false; });
  ok('H10b playback and the click run at his set BPM while his markers add up to another', pk.step && Math.abs(pk.step - pk.bpm) < 0.01 && pk.tls.length && pk.tls.every((t) => t === pk.bpm), pk);
  // Andy 01:07 Dec 21: "at bar 62 the whole play line slows down": past his last marker the song plays on as recorded
  const tail = await p.evaluate(() => { partUndo(); const m = handMine(S.warp).filter((x) => x[1] < handDur() - 0.5), q = m[m.length - 1]; S.warp = m.slice(0, -1).concat([[q[0], q[1] - 0.3]]); handFix();  /* the band sped up: his last marker sits 0.3 s early */
    const w = S.warp, z = w[w.length - 1], y = w[w.length - 2]; const r = { n: w.length, y, z, rate: 60 * (z[0] - y[0]) / (z[1] - y[1]), bpm: S.hand.bpm, edge: handEdge(z) }; undoStep(true); return r; });
  ok('H10c after his last marker the song plays at its own speed (the end isn\'t pinned to a line from Bar 1)', tail.edge && Math.abs(tail.rate - tail.bpm) < 0.05, tail);
  // Andy 01:38 Dec 21: "the grid and click should just be 1 tempo per song": with Warp off the click followed his markers
  const wo = await p.evaluate(async () => { if (!S.warpOff) toggleWarp(); const k = S.warp.findIndex((m) => m[0] > 4 && !handEdge(m)); S.dragWarpK = null;
    handWarpOn(); S.click = true; play('ful', secAt(8)); await new Promise((r) => setTimeout(r, 3000));
    const r = { off: S.warpOff, bpm: S.hand.bpm, step: S.pm ? 60 / (S.pm.ub(13) - S.pm.ub(12)) : null }; stop(); S.click = false; return r; });
  ok('H10d warping by hand plays warped even after Warp was off: one click tempo, the audio stretches', !wo.off && wo.step && Math.abs(wo.step - wo.bpm) < 0.01, wo);
  ok('H11 no orange off-grid line on the ruler (Andy 18:52 Dec 21)', off0.html === 0 && !(await p.$('#ruler .offbar')), { off0 });
  await shot('hand-4-quantized');
  await p.evaluate(() => stop());
  saves.length = 0; await p.keyboard.press('Enter'); await p.waitForTimeout(1500);
  ok('H12 Next saves straight away (no "bars still off" ask)', !(await p.$('#offask')) && saves.length > 0, { n: saves.length });
  const sv = saves[saves.length - 1] || {}, dur = await p.evaluate(() => S.full ? S.full.dur : 0);
  ok('H14 S saves his markers as they are, end markers as the app\'s own, no regrid', sv.markers && sv.markers.length > 10 && !sv.regrid && !sv.rebuild && !sv.tempo, { n: (sv.markers || []).length, regrid: sv.regrid, tempo: sv.tempo });
  ok('H14b the save carries his tapped tempo (the song\'s beat grid, not the file name\'s BPM)', Number.isInteger(sv.hand_bpm) && sv.hand_bpm > 40, { hand_bpm: sv.hand_bpm });
  ok('H15 no By hand button and no Warp on/off switch in the song bar (the Warp button warps the song, Andy Dec 26)', !(await p.$('#handbtn')) && !(await p.$('#warpbtn[aria-pressed]')) && !!(await p.$('#warpdd')));
  // Andy 19:01 Dec 21: labels where the band really changes (speed, half-time / double time)
  const ch = await p.evaluate(() => { const keep = { b: S.info.beats, s: S.info.snares }, sn = [];
    for (let n = 0; n < 40; n++) { const half = n >= 16 && n < 24; for (const k of half ? [2] : [1, 3]) sn.push(secAt(n * 4 + k)); }
    const bt = []; let t = secAt(0); for (let i = 0; i < 200; i++) { bt.push(t); t += i < 100 ? 0.6 : 0.5; }  // 100 BPM, then 120
    S.info.snares = sn; S.info.beats = bt; S._hch = null; const l = handChanges().map((o) => o.t); buildTrack(); draw(); const html = document.querySelectorAll('#ruler .tchg').length;
    S._keep = keep; return { l, html }; });
  ch.shown = await p.evaluate(() => { zoomTo(56, 48); S._hch = null; draw(); return document.querySelectorAll('#ruler .tchg').length; });
  await p.evaluate(() => { stop(); zoomTo(56, 48); S._hch = null; draw(); }); await shot('hand-6-changes');
  await p.evaluate(() => { S.info.beats = S._keep.b; S.info.snares = S._keep.s; S._hch = null; draw(); });
  ok('H17 the waveform bottom line (not the ruler) labels where the band goes half-time, back, and speeds up', ch.l.includes('Half-time') && ch.l.includes('Normal time') && ch.l.some((x) => /^Speeds up · 12\d/.test(x)) && ch.shown === 0 && ch.l.length > 0, ch);
  ok('H16 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} by-hand checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
