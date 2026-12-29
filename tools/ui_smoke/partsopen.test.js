// All of a song's parts are open at once in Check (Andy 20:14 UTC Dec 29: "changed or added in any order, all together not serial").
// Usage: node tools/ui_smoke/partsopen.test.js http://localhost:8771/ [shots dir]   (seed_partsagain.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(), errs = [], posts = []; p.on('pageerror', (e) => errs.push(e.message));
  p.on('request', (r) => { if (r.method() === 'POST') posts.push([r.url().replace(/^.*?\/api/, ''), r.postDataJSON()]); });
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const w = (t) => p.waitForTimeout(t), list = () => p.evaluate(() => partsNow().map((x) => x.b + ' ' + x.name).join(', ')), q = () => p.evaluate(() => ($('#rlhint .bq') || {}).innerText), key = async (k) => { await p.keyboard.press(k); await w(300); };
  const wave = async (beat) => { const m = await p.evaluate((x) => { const r = $('#cv').getBoundingClientRect(); return [r.left + beatToX(x, r.width), r.top + r.height * 0.5]; }, beat); await p.mouse.click(...m); await w(300); };
  const part = async (i) => { const m = await p.evaluate((k) => { const r = document.querySelectorAll('#partsband .pt')[k].getBoundingClientRect(); return [r.right - 6, r.top + 8]; }, i); await p.mouse.click(m[0] - 6, m[1]); await w(500); };
  const all = () => p.evaluate(() => { zoomTo(-1e9, 1e9); });
  const opened = async (rel) => { await p.waitForFunction((r) => S.song === r && RL.rel === r && rlQ() && rlQ().k === 'pline' && S.full, rel, { timeout: 20000 }).catch(() => {}); await w(1000); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await w(3500);
  await p.click('[data-rp=tests]'); await w(1200); await p.evaluate(() => hlHide(true)); const rels = await p.evaluate(() => testsShownRun().rels); await p.click('#rpgo'); await opened(rels[0]);
  const was = await list(); ok('O1 opens on the first part, Song done is there from the start', /^Intro starts here/.test(await q()) && await p.evaluate(() => !!$('#rlhint [data-rl=done]')), await q());
  await all(); await part(4); const c = await q(); ok('O2 a click on the Chorus puts the question on it', /^Chorus/.test(c) && /5 of 6/.test(c), c);
  await key('5'); ok('O3 a number names the part he clicked', await list() === was.replace('112 Chorus', '112 Post'), await list());
  await all(); await part(1); await key('6'); ok('O4 then an earlier one, in any order', await list() === was.replace('112 Chorus', '112 Post').replace('0 Verse', '0 Bridge'), await list());
  await all(); await wave(80); const t = await q(); ok('O5 a click on the waveform offers a new part there', /^Start a part at bar 21\?/.test(t), t); if (SHOTS) await p.screenshot({ path: `${SHOTS}/partsopen-spot.png` });
  await key('7'); ok('O6 a number starts it there; the rest stays', /64 Pre, 80 Instrumental, 112 Post/.test(await list()), await list());
  ok('O7 and the question is on it', /^Instrumental/.test(await q()), await q()); if (SHOTS) await p.screenshot({ path: `${SHOTS}/partsopen.png` });
  await key('4'); ok('O8 a second number corrects it', /80 Chorus/.test(await list()), await list());
  const before = await list(); await p.evaluate(() => { S.selRange = [84, 100]; S.sel = 'cursor'; draw(); }); await w(200); const h = await q(); await key('1');
  ok('O9 a highlight is named as one; Intro in the middle changes nothing', /^Name bars 22 to 26/.test(h) && await list() === before, { h, l: await list() });
  await p.evaluate(() => { S.selRange = null; S.sel = 'cursor'; RL.spot = null; draw(); }); await w(200);
  const seq = []; for (let i = 0; i < 3; i++) { await key('Enter'); await w(200); seq.push(await p.evaluate(() => [S.song, rlQ().b])); }
  ok('O10 Enter goes on to the parts he has not been on, and never ends the song early', seq.every((x) => x[0] === rels[0]) && new Set(seq.map((x) => x[1])).size === 3, seq);
  const end = await list(); posts.length = 0; await p.click('#rlhint [data-rl=done], #rlhint [data-rl=yes].go'); await opened(rels[1]);
  const sv = posts.filter(([u]) => /song\/(save|parts-save)/.test(u)); ok('O11 Song done: one save, the next song opens, the song counts as done', sv.length === 1 && sv[0][0] === '/song/parts-save' && await p.evaluate((r) => S.song === r[1] && S.tests.runs.find((x) => /with singing/.test(x.name)).done.includes(r[0]), rels), sv);
  ok('O12 what was saved is what he saw', await p.evaluate(async (r) => (await api('/api/song?fast=1&rel=' + encodeURIComponent(r))).mark.parts.map((x) => x.b + ' ' + x.name).join(', '), rels[0]) === end, end);
  await key('Enter'); await key('Enter'); await p.reload(); await w(3500); await p.evaluate(() => hlHide(true)); if (!(await p.evaluate(() => railsOn() && !!S.song))) { await p.click('[data-rp=tests]').catch(() => {}); await w(1000); await p.click('#rpgo'); } await opened(rels[1]);
  ok('O13 after a reload he is back on the same part of the same song', await p.evaluate((r) => S.song === r && RL.i === 2 && RL.qs[0].seen && RL.qs[1].seen, rels[1]), await p.evaluate(() => [S.song, RL.i, RL.qs]));
  await p.evaluate(() => stop());  // after a reload the browser holds the quick player back until a click
  posts.length = 0; await p.keyboard.press('Meta+Enter'); await opened(rels[2]); ok('O14 \u2318Enter with no change writes nothing and moves on', await p.evaluate((r) => S.song === r, rels[2]) && !posts.some(([u]) => /song\/(save|parts-save)/.test(u)), [posts.map((x) => x[0]), await p.evaluate(() => [S.song, RL.i, RL.busy, S.leave, S.dirty, ($('#rlhint') || {}).innerText, ($('#rlbatch') || { style: {} }).style.display, railsOn(), S.tests.runs.map((r) => r.done)])]);
  ok('O15 no page errors', !errs.length, errs);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
