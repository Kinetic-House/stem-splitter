// A Parts test (Andy's parts grill, 2026-12-22): SongFormer's parts on his bars, Check stops on every part change.
// Usage: node tools/ui_smoke/parts.test.js http://localhost:8771/ [shots dir]   (run.sh / parts_only.sh seed the songs)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.hover('#hlbtn'); await p.waitForTimeout(400); await p.click('#hlpanel [data-hllab]').catch(() => {}); await p.evaluate(() => hlHide(true));  // Lab opens from the health pop-up (Andy Dec 24) await p.waitForTimeout(1500);
  if (await p.evaluate(() => S.panel === 'tests')) { await p.click('#rpgo'); await p.waitForTimeout(5000); }
  await p.waitForFunction(() => S.partsFor === S.song && rlQ() && rlQ().k === 'pline', null, { timeout: 15000 }).catch(() => {});
  const s = await p.evaluate(() => ({ run: (testPartsRun() || {}).name, step: S.tstep, q: (rlQ() || {}).k, n: RL.qs.length, ps: partsNow().map((x) => [x.b, x.name, !!x.unsure]),
    warp: (S.warp || []).length, hand: !!(S.hand && S.hand.scan), unsure: document.querySelectorAll('#partsband .pt.unsure').length }));
  ok('P1 the Parts test opens on Parts only, one stop per part change', s.run === 'Parts test' && s.step === 2 && s.q === 'pline' && s.n === s.ps.length, s);
  ok('P2 SongFormer\'s parts on his bars: 2-bar lead-in is a pickup, starts on the 1s', JSON.stringify(s.ps.map((x) => [x[0], x[1]])) === JSON.stringify([[0, 'Verse'], [16, 'Chorus'], [32, 'Bridge'], [48, 'Outro']]), s.ps);
  ok('P3 the start that moved more than a beat is orange', s.ps[2] && s.ps[2][2] && !s.ps[1][2], s);
  ok('P4 his checked warp is kept (no fresh by-hand start, no Q)', !s.hand && s.warp >= 2, s);
  const t = await p.evaluate(() => ({ txt: ($('#rlhint .bq') || $('#rlhint .rlhq') || {}).textContent, loop: RL.loopArr, a: secAt(-barLen()), playing: S.playing }));
  ok('P5 it asks "Verse 1 starts here?" and plays from a bar before the line', /Verse 1 starts here\?/.test(t.txt || '') && t.playing && t.loop && Math.abs(t.loop[0] - Math.max(0, t.a)) < 0.01, t);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/parts-walk.png` });
  await p.keyboard.press('Enter'); await p.waitForTimeout(300);
  const e1 = await p.evaluate(() => ({ i: RL.i, b: rlQ().b, first: partsNow()[0] }));
  ok('P6 Enter keeps the line (now his) and jumps to the next part change', e1.i === 1 && e1.b === 16 && e1.first.by === 'andy' && !('src' in e1.first), e1);
  // the key names the part at the question's line, even while the play line is still in the bar before it (Andy 2026-12-22 04:12)
  const e1b = await p.evaluate(() => { const was = [S.playing, S.playBeat], q = rlQ(), ps = partsNow(); S.playing = true;
    S.playBeat = q.b - 2; const before = rlRenameIdx(q, ps); S.playBeat = q.b + 1; const after = rlRenameIdx(q, ps); [S.playing, S.playBeat] = was; return { before, after }; });
  ok('P6b a number key names the part at the line asked about, even in the bar before it', e1b.before === 1 && e1b.after === 1, e1b);
  await p.waitForFunction(() => S.playing && S.playBeat < rlQ().b - 0.5, null, { timeout: 15000 });  // in the bar before the line, as Andy pressed it
  await p.keyboard.press('6'); await p.waitForTimeout(300);
  const e2 = await p.evaluate(() => partsNow()[1]);
  ok('P7 a number renames the part on the line (6 = Bridge), his', e2.name === 'Bridge' && e2.by === 'andy', e2);
  // a post-chorus Scan missed: highlight bars 25-28 and press 8 = a new Post part, and the walk stops on it next
  await p.evaluate(() => { S.selRange = [24, 28]; draw(); }); await p.keyboard.press('5'); await p.waitForTimeout(300);
  const e2b = await p.evaluate(() => ({ ps: partsNow().map((x) => [x.b, x.name]) }));
  ok('P7b a highlight + 5 adds a Post part where Scan had none', e2b.ps.some((x) => x[0] === 24 && x[1] === 'Post'), e2b);
  await p.evaluate(() => { S.selRange = null; }); await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  const e2c = await p.evaluate(() => rlQ().b);
  ok('P7c Enter goes on to the Post he added', e2c === 24, e2c);
  await p.keyboard.press('Enter'); await p.waitForTimeout(400); await p.keyboard.press('Enter'); await p.waitForTimeout(400);  // the Bridge resuming after it (bar 29)
  const e3 = await p.evaluate(() => ({ b: rlQ().b, txt: ($('#rlhint .bq') || $('#rlhint .rlhq') || {}).textContent, orange: document.querySelectorAll('#partsband .pt.unsure').length }));
  ok('P3b on the orange line it says Scan isn\'t sure, and its edge is orange', e3.b === 32 && /isn.t sure/.test(e3.txt || '') && e3.orange === 1, e3);
  const rel = await p.evaluate(() => S.song);
  await p.evaluate(() => { window._toasts = []; const o = window.toast; window.toast = (...a) => { window._toasts.push(a[0]); return o(...a); }; });
  for (let i = 0; i < 2; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(400); }
  await p.waitForFunction((r) => S.song !== r, rel, { timeout: 20000 }).catch(() => {});
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/parts-next.png` });
  const d = await p.evaluate(async (r) => { const m = await api('/api/song?fast=1&rel=' + encodeURIComponent(r)); return { ov: ($("#overlay") || {}).innerText, dirty: S.dirty, toasts: window._toasts, now: S.song, mk: m.mark.parts, by: m.mark.parts_by_andy, g: (m.mark.app_guess || {}).parts, done: ((S.train.songs[r] || {}).done || [])[2] }; }, rel);
  ok('P8 the last Enter keeps his parts and Scan\'s guess, opens the next song', d.now !== rel && d.by && d.done && d.g && d.g.length === 4 && d.mk.map((x) => x.name).join() === 'Verse,Bridge,Post,Bridge,Bridge,Outro', d);
  const sc = await p.evaluate(async () => { const T = await api('/api/tests'); const r = T.runs.find((x) => x.kind === 'parts'); return { done: r.done.length, sc: r.score.part_lines }; });
  ok('P9 the Parts test scores each line: same bar + same name (3 of his 6 right: his Post counts too)', sc.done === 1 && sc.sc[0] === 3 && sc.sc[1] === 6, sc);
  // Andy 2026-12-22 04:48: dragging Bar 1 leaves every part on its audio, the one on Bar 1 too
  await p.waitForFunction(() => S.partsFor === S.song && partsNow().length > 1, null, { timeout: 15000 }).catch(() => {});
  const g0 = await p.evaluate(() => partsNow().map((x) => secAt(x.b)));
  const bx = await p.evaluate(() => { const r = $('#ruler').getBoundingClientRect(), w = $('#cv').getBoundingClientRect(); return { x: w.left + beatToX(0, w.width), y: r.top + r.height / 2, x2: w.left + beatToX(2, w.width) }; });
  await p.mouse.move(bx.x, bx.y); await p.mouse.down(); await p.mouse.move(bx.x + 10, bx.y, { steps: 3 }); await p.mouse.move(bx.x2, bx.y, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(3000);
  const g1 = await p.evaluate(() => ({ t: partsNow().map((x) => secAt(x.b)), bs: partsNow().map((x) => x.b), b1: S.warp.find((m) => m[0] === 0)[1], follow: !S.edit.parts_mine && partsNow().every((x) => x.by !== 'andy') }));
  const srv = await p.evaluate(async () => (await api('/api/song/parts', { rel: S.song })).parts.map((q) => q.b));
  ok('P11 moving Bar 1 leaves every part on its audio, the one on Bar 1 too, and the server keeps them (Scan\'s stay Scan\'s)', g0.length > 1 && g1.t.length === g0.length && g1.t.every((t, i) => Math.abs(t - g0[i]) < 0.02) && g1.follow && JSON.stringify(srv) === JSON.stringify(g1.bs), { g0, g1, srv });
  // Dec 22 idea 2: a part he names, then Bar 1 dragged before Set: the save keeps it his (it was saved as Scan's)
  await p.evaluate(() => { const ps = partsNow(); setParts(ps.map((q, i) => (i === 1 ? { ...q, name: 'Bridge', by: 'andy' } : q))); });
  { const c = await p.evaluate(() => { const r = $('#ruler').getBoundingClientRect(), w = $('#cv').getBoundingClientRect(); return { x: w.left + beatToX(0, w.width), y: r.top + r.height / 2, x2: w.left + beatToX(-2, w.width) }; });
    await p.mouse.move(c.x, c.y); await p.mouse.down(); await p.mouse.move(c.x - 10, c.y, { steps: 3 }); await p.mouse.move(c.x2, c.y, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(3000); }
  const own = await p.evaluate(async () => { const r = await api('/api/song/parts', { rel: S.song }); return { by: r.by, his: r.parts.filter((q) => q.by === 'andy').map((q) => q.name) }; });
  ok('P11b a part he named, then Bar 1 dragged before Set: the server keeps it his', own.by === 'andy' && own.his.includes('Bridge'), own);
  // Andy 2026-12-22 05:03: highlight the opening and press 1 (Intro): Bar 1 stays where it is
  const in0 = await p.evaluate(() => S.warp.find((m) => m[0] === 0)[1]);
  await p.evaluate(() => { S.selRange = [0, 8]; draw(); }); await p.keyboard.press('1'); await p.waitForTimeout(600);
  const in1 = await p.evaluate(() => ({ b1: S.warp.find((m) => m[0] === 0)[1], ps: partsNow().map((x) => [x.b, x.name]) }));
  ok('P12 naming a highlight Intro never moves Bar 1', Math.abs(in1.b1 - in0) < 0.001 && in1.ps.some((x) => x[0] === 0 && x[1] === 'Intro'), { in0, in1 });
  // Andy 2026-12-22 06:03: his highlight over Scan's guesses always takes, and the walk's stops follow
  await p.evaluate(() => { setParts([{ b: 0, name: 'Verse', src: 'songformer' }, { b: 16, name: 'Chorus', src: 'songformer' }, { b: 32, name: 'Bridge', src: 'songformer' }, { b: 48, name: 'Outro', src: 'songformer' }]); rlPartsEdited(); });
  await p.evaluate(() => { S.selRange = [-4, 8]; draw(); }); await p.keyboard.press('2'); await p.waitForTimeout(300);
  const iv = await p.evaluate(() => { const was = partsNow(); setParts([{ b: 0, name: 'Intro', src: 'songformer' }, { b: 16, name: 'Verse', src: 'songformer' }]); S.selRange = [-4, 8]; selToPart(-4, 8, 'Verse');
    const ps = partsNow().map((x) => [x.b, x.name]); setParts(was); return ps; });
  ok('P13b a Verse over Bar 1 and Scan\'s Intro takes; the rest of Scan\'s Intro becomes Instrumental', JSON.stringify(iv) === JSON.stringify([[-4, 'Verse'], [8, 'Instrumental'], [16, 'Verse']]), iv);
  await p.evaluate(() => { S.selRange = [40, 52]; draw(); }); await p.keyboard.press('8'); await p.waitForTimeout(300);
  const ov = await p.evaluate(() => ({ ps: partsNow().map((x) => [x.b, x.name]), stops: RL.qs.filter((q) => q.k === 'pline').map((q) => q.b) }));
  ok('P13 a highlight over Scan\'s parts always takes (across Bar 1, an Outro before Scan\'s), and the stops follow', JSON.stringify(ov.ps) === JSON.stringify([[-4, 'Verse'], [8, 'Verse'], [16, 'Chorus'], [32, 'Bridge'], [40, 'Outro']]) && JSON.stringify(ov.stops) === JSON.stringify([-4, 8, 16, 32, 40]), ov);
  ok('P10 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} parts-test checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
