// A round that asks Beats, Bar 1 and then Parts on songs Scan only listened to (Andy 22:46 UTC Dec 28: check the parts of
// songs nobody sings on). Nothing is saved until the last Enter, which saves all three and opens the next song.
// Usage: node tools/ui_smoke/partsround.test.js http://localhost:8771/ <notebooks dir> [shots dir]   (seed_partsround.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[4] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const saves = []; p.on('response', async (r) => { if (/\/api\/(song|train)/.test(r.url()) && r.status() >= 400) console.log('  !', r.status(), r.url(), (await r.text().catch(() => '')).slice(0, 200)); }); p.on('request', (r) => { if (/\/api\/song\/save$/.test(r.url())) saves.push(JSON.parse(r.postData() || '{}')); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]').catch(() => {}); await p.waitForTimeout(400); await p.evaluate(() => hlHide(true)); await p.waitForTimeout(1000);
  await p.click('#rpgo').catch(() => {}); await p.waitForFunction(() => S.song && railsOn() && rlQ() && rlQ().k !== 'wait' && S.partsFor === S.song, null, { timeout: 20000 }).catch(() => {});
  const a = await p.evaluate(() => ({ song: S.song, parts: testRun().parts, q: rlQ().k}));
  ok('R1 the round opens on its first song and starts with the tempo', a.parts.length === 2 && a.song === a.parts[0] && a.q === 'count', a);
  for (let i = 0; i < 6 && await p.evaluate(() => S.tstep !== 7); i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(700); }
  // Bar 1 one bar later: Scan's parts stay on the same music, so each sits one bar earlier in the count
  const t0 = await p.evaluate(() => partsNow().map((x) => [x.name, +secAt(x.b).toFixed(1)]));
  await p.evaluate(async () => { S.edit.drop = secAt(barLen()); S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); }); await p.waitForTimeout(2500);
  for (let i = 0; i < 8 && await p.evaluate(() => S.tstep !== 2); i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(900); }
  await p.waitForFunction(() => rlQ() && rlQ().k === 'pline', null, { timeout: 10000 }).catch(() => {});
  const c = await p.evaluate(() => ({ song: S.song, step: S.tstep, q: (rlQ() || {}).k, n: RL.qs.length, ps: partsNow().map((x) => [x.name, +secAt(x.b).toFixed(1), x.b]), bar1: +secAt(0).toFixed(2), src: partsNow().every((x) => x.src === 'songformer'), btn: $('#rlhint [data-rl=yes]').textContent }));
  ok('R3 after Bar 1 it asks Parts on the same song, one stop per part', c.song === a.song && c.step === 2 && c.q === 'pline' && c.n === c.ps.length && c.n > 2, c);
  const rows = await p.evaluate(() => [...document.querySelectorAll('.scrow')].map((x) => [x.querySelector('.scl').textContent, x.className.replace('scrow', '').trim()]));
  ok('R2 the panel lists Parts last, as the question he is on', rows.length === 4 && rows[3][0] === 'Parts' && rows[3][1] === 'cur' && rows.slice(0, 3).every((r) => r[1] === 'ok'), rows);
  ok('R4 Scan\'s parts follow the new Bar 1, not the old finder', c.src && c.ps.filter(([n]) => n !== 'Intro').every(([n, t]) => t0.some(([m, u]) => m === n && Math.abs(u - t) < 1.3)), { t0, ps: c.ps, bar1: c.bar1 });
  ok('R5 nothing is saved before the last question', !saves.length, saves.length);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/parts-round.png` });
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  await p.waitForFunction(() => S.playing && S.playBeat < rlQ().b - 0.5, null, { timeout: 15000 }).catch(() => {});
  await p.keyboard.press('7'); await p.waitForTimeout(300);  // his own name on the second one
  const mine = await p.evaluate(() => partsNow().map((x) => [x.b, x.name, x.by || '']));
  for (let i = 0; i < 12 && await p.evaluate((s) => S.song === s, a.song); i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(700); }
  await p.waitForTimeout(5000);
  const z = await p.evaluate((s) => ({ song: S.song, step: S.tstep, q: (rlQ() || {}).k, done: trec(s).done, over: testDone(s) }), a.song);
  ok('R6 the last Enter opens the next song of the round, on its tempo', z.song === a.parts[1] && z.q === 'count', z);
  ok('R7 one save with his Bar 1 and his parts', saves.length === 1 && saves[0].rel === a.song && !!(saves[0].edit || saves[0]).parts, saves);
  const s = await p.evaluate(async (r) => ({ rec: ((await api('/api/train')).songs || {})[r], parts: await api('/api/song/parts', { rel: r }), run: (await api('/api/tests')).runs[0].done, info: await api('/api/song?fast=1&rel=' + encodeURIComponent(r)) }), a.song);
  ok('R8 Beats, Bar 1 and Parts are all ticked and the song counts as checked', s.rec && s.rec.done[0] && s.rec.done[7] && s.rec.done[2] && z.over && s.run.includes(a.song), s.rec);
  ok('R9 his parts are saved on the bars he saw', s.parts.by === 'andy' && JSON.stringify(s.parts.parts.map((x) => [x.b, x.name])) === JSON.stringify(mine.map((x) => [x[0], x[1]])), { mine, saved: s.parts });
  const g = ((s.info.mark || {}).app_guess || {}).parts || [];
  ok('R10 Scan\'s own guess is kept beside them for the score', g.length === c.ps.length && g[1].name === c.ps[1][0] && !(s.info.mark || {}).locked, g);
  ok('R11 no page errors', !errs.length, errs);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
