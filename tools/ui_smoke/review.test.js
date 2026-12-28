// A review round (Andy 00:17 UTC Dec 28: go through finished songs "and make sure they are the way i want them"): Check opens
// each song on HIS tempo, Bar 1 and markers, set songs too; Enter with no change writes nothing on the song; a change saves.
// Needs seed_grids.py and seed_review.py run on the sandbox. Usage: node tools/ui_smoke/review.test.js http://localhost:8770/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8770/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = [], posts = []; p.on('pageerror', (e) => errs.push(e.message));
  p.on('request', (r) => { if (r.method() === 'POST') posts.push([r.url().replace(/^.*?\/api/, ''), r.postDataJSON()]); });
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const writes = () => posts.filter(([u]) => /song\/(save|lock|tempo|key|time)|train\/(step|finish|skip)|parts-keep/.test(u)).map(([u, d]) => [u, d && d.rel, d && d.step, d && d.edit && Object.keys(d.edit)]);
  const look = () => p.evaluate(() => ({ song: S.song, set: isSet(), q: (rlQ() || {}).k, dirty: !!S.dirty, one: (S.warp.find((m) => m[0] === 0) || [])[1], same: S.info.warp.markers.every((m) => handEdge(m) || S.warp.some((w) => Math.abs(w[0] - m[0]) < 0.002 && Math.abs(w[1] - m[1]) < 0.002)), extra: handMine(S.warp).length > S.info.warp.markers.length, bpm: tempoNow(), pick: GR.pick, line: ($('.tline') || {}).innerText || '' }));
  const enter = async (n) => { for (let i = 0; i < n; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(700); } };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]'); await p.waitForTimeout(1500); await p.evaluate(() => hlHide(true));
  if (SHOTS) await p.screenshot({ path: SHOTS + '/review-lab.png' });
  await p.click('#rpgo'); await p.waitForTimeout(8000);
  const rels = await p.evaluate(() => testsShownRun().rels), a = await look();
  if (SHOTS) await p.screenshot({ path: SHOTS + '/review-check.png' });
  ok('R1 the first song opens on his own answer: nothing moved, no grid question, no Q', a.song === rels[0] && a.q === 'count' && !a.dirty && a.same && !a.extra && Math.abs(a.one - 4.8) < 0.002 && Math.abs(a.bpm - 100) < 0.05 && !a.pick, a);
  ok('R2 the top line names the round', /Scan disagrees · 1 of 3/.test(a.line), a.line);
  await enter(3); await p.waitForTimeout(5000); const c = await look();
  ok('R3 Enter through it with no change writes nothing on the song and opens the next', c.song === rels[1] && writes().length === 0, { c, w: writes() });
  ok('R4 the set song asks the same questions, showing his answer', c.set && c.q === 'count' && !c.dirty && c.same && !c.extra && !c.pick, c);
  await enter(1); await p.evaluate(() => { handMove1(5.4); }); await p.waitForTimeout(400);
  const m = await look(); await enter(2); await p.waitForTimeout(5000); const d = await look(), w = writes(), sv = posts.filter(([u]) => /song\/save/.test(u)).map((x) => x[1]);
  ok('R5 a changed set song is set again with his new answer, once', m.q === 'one' && m.dirty && sv.length === 1 && sv[0].rel === rels[1] && Math.abs(sv[0].edit.drop - 5.4) < 0.01 && !sv[0].edit.draft && w.length === 1, { m, w });
  await enter(1); await p.evaluate(() => { handMove1(5.4); }); await enter(2); await p.waitForTimeout(3000);
  const w2 = writes().slice(1), last = posts.filter(([u]) => /song\/save/.test(u)).pop()[1], n = await p.evaluate(() => ({ run: S.tests.runs.find((r) => r.name === 'Scan disagrees').done.length, cur: S.tests.current, name: testsShownRun().name }));
  ok('R6 a changed checked song is saved as a check, not set', d.song === rels[2] && last.rel === rels[2] && last.edit.draft === true && w2.filter(([u]) => /step/.test(u)).length === 2, w2);
  ok('R7 the round is done, the Check test is back', n.run === 3 && n.name !== 'Scan disagrees', n);
  const o = await p.evaluate(() => { const get = (k) => { S.handBpm[S.song] = k; handOpen(); return S.hand.bpm; }; S.handSongs.add(S.song); return [get(50), get(99.5), get(200)]; });
  ok('R9 a kept tempo an octave off the saved warp follows the warp; a close one stays his', o[0] === 100 && o[1] === 99.5 && o[2] === 100, o);
  const v = await p.evaluate(() => { const go = (note, dirty) => { delete S.handBpm[S.song]; S.info.tempo_note = ''; S.dirty = false; handOpen(); S.dirty = dirty; S.info.tempo_note = note; const r = handHisTempo(); S.dirty = false; return [r, S.hand.bpm]; };
    return [go('tempo x0.9 by Andy (90.00; was x)', false), go('tempo x0.9 by Andy (90.00; was x)', true), go('tempo ok (120)', false), go('tempo x2 by Andy (200.00; was x)', false)]; });
  ok('R10 no kept tempo: his saved tempo, not the map average; never over a change he is making', v[0][0] && v[0][1] === 90 && v.slice(1).every((x) => !x[0] && x[1] !== 90 && x[1] !== 200), v);
  ok('R8 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} review round checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
