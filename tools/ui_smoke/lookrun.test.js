// A checklist in the Lab (Andy 01:56 UTC Dec 30: "make these into a checklist in the lab with what to look for in a column").
// Usage: node tools/ui_smoke/lookrun.test.js http://localhost:8770/ [shots dir]   (seed_lookrun.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8770/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const list = () => p.evaluate(() => { const vis = (e) => !!e && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().width > 0;
    return { head: [...document.querySelectorAll('#tray .lhead>span')].filter(vis).map((e) => e.innerText.trim()).filter(Boolean), rows: [...document.querySelectorAll('#tray .lrow[data-rel]')].map((r) => ({ on: r.querySelector('.lktick') && r.querySelector('.lktick').getAttribute('aria-checked'), look: vis(r.querySelector('.c-look')) ? r.querySelector('.c-look').innerText : null, w: r.querySelector('.c-look').getBoundingClientRect().width, h: r.getBoundingClientRect().height, bpm: vis(r.querySelector('.c-bpm')) })), wide: document.querySelector('#tray .lbody').scrollWidth - document.querySelector('#tray .lbody').clientWidth }; });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const lib = await list(); ok('L1 the Library keeps its own columns', lib.head.includes('BPM') && !lib.head.includes('What to look for') && lib.rows.every((r) => r.look == null && r.on == null), lib);
  await p.click('[data-rp=tests]'); await p.waitForTimeout(1800);
  const a = await list(), rels = await p.evaluate(() => testsShownRun().rels);
  ok('L2 the Lab lists tick, song and What to look for, nothing else', a.head.join('|').toLowerCase() === 'song · artist|what to look for' && a.rows.length === 4 && a.rows.every((r) => r.look && !r.bpm && r.h === 30) && a.wide <= 0, a);
  ok('L3 the last song starts ticked, the others do not', a.rows.map((r) => r.on).join() === 'false,false,false,true', a.rows);
  const box = await p.evaluate(() => $('#hlpanel').innerText); ok('L4 the Lab box says how many are checked, and no Scan score', /Set songs: sections/.test(box) && /1 of 4/.test(box) && !/Scan right so far/i.test(box), box);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/lab.png' });
  await p.evaluate(() => hlHide(true)); await p.waitForTimeout(300);
  const song0 = await p.evaluate(() => S.song);
  await p.click('#tray .lrow[data-rel]:nth-of-type(4) .lktick').catch(() => {}); await p.waitForTimeout(1500);
  const t = await list(), d = await p.evaluate(async () => (await api('/api/tests')).runs.find((r) => r.look).done);
  ok('L5 a click ticks a song, is kept, and opens nothing', d.length === 2 && t.rows.filter((r) => r.on === 'true').length === 2 && await p.evaluate((s) => S.song === s, song0), { d, t: t.rows });
  const on = d.find((r) => r !== rels[3]); await p.click(`#tray .lktick[data-lktick="${on}"]`); await p.waitForTimeout(1500);
  ok('L6 a click again takes it off', (await p.evaluate(async () => (await api('/api/tests')).runs.find((r) => r.look).done)).join() === rels[3], 0);
  await p.click('#rpgo'); await p.waitForTimeout(1500); if (await p.$('[data-rlb=go]')) await p.click('[data-rlb=go]');
  await p.waitForFunction((r) => S.song === r && RL.rel === r && rlQ() && rlQ().k === 'pline', rels[0], { timeout: 20000 }).catch(() => {}); await p.waitForTimeout(800);
  const c = await p.evaluate(() => ({ song: S.song, qs: RL.qs.length, parts: partsNow().length, look: ($('.tlook') || {}).innerText, line: ($('.tline') || {}).innerText, next: $('#rlhint [data-rl=yes]').getBoundingClientRect().bottom, h: innerHeight }));
  ok('L7 Check opens the first unticked song with its text on top, and never stops on a part past the end', c.song === rels[0] && c.qs === 3 && c.parts === 4 && /past the end/.test(c.look) && /1 of 4/.test(c.line) && c.next < c.h, c);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/check.png' });
  for (let i = 0; i < 3; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(500); }
  await p.waitForFunction((r) => S.song === r && RL.rel === r, rels[1], { timeout: 20000 }).catch(() => {}); await p.waitForTimeout(2500);
  const e = await p.evaluate(() => ({ song: S.song, q: rlQ() && rlQ().k, txt: ($('#rlhint') || {}).innerText, done: testsShownRun().done })); 
  ok('L8 the last Enter ticks it and opens the next one, a song with no sections too', e.done.includes(rels[0]) && e.song === rels[1] && e.q && e.q !== 'wait', e);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/noparts.png' });
  ok('L9 no page errors', !errs.length, errs);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
