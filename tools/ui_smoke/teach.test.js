// One way Scan learns (Andy's card 16:46 Dec 20, thread "Find what in the app could be unified"): the last Teach Scan
// lesson shows under Teach Scan with Undo, each bar's page lists its lessons with Undo, Undo asks in the dark ask box.
// Usage: node tools/ui_smoke/teach.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let undos = 0; await p.route('**/api/learner/undo', (r) => { undos++; r.fulfill({ json: { back: 3, left: 0 } }); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const ev = (f, a) => p.evaluate(f, a);
  await p.evaluate(() => setTab('tests'));  /* Lab opens from the health pop-up (Andy Dec 24) */ await p.waitForTimeout(1200);
  const fake = () => { const rels = (n, k) => Array.from({ length: n }, (_, i) => `x/${k}${i}.flac`);
    window.testsLoad = () => {}; window.testDone = () => false;
    S.tests = { current: 1, size: 50, runs: [{ id: 1, name: 'Beats + Bar 1 test', made: '2026-12-19 21:11', rels: rels(25, 'c'), done: rels(9, 'c'), bar1: [], score: { beats: [5, 9], one: [6, 9], intro: [0, 0], parts: [0, 0], drums: [0, 0] } }] };
    S.testsAt = Date.now(); const t = new Date(), d = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`;
    window.loadTuning = async () => {};
    S.tuning = { learner: { due: 0, every: 5, run: {}, ready: {}, lessons: [
      { id: 5, at: `${d} 10:52:11`, changed: 3, applied: true, use: ['one-band'], results: [{ id: 'one-band', label: 'Bar 1 on band intros', marker: 'one', verdict: 'helping', said: '14 of 20 right, was 11' }],
        changes: [{ rel: 'a', marker: 'one' }, { rel: 'b', marker: 'one' }, { rel: 'c', marker: 'one' }] },
      { id: 4, at: '2026-12-19 03:40:02', changed: 0, applied: true, use: [], results: [{ id: 'one-x', label: 'Bar 1 from the drums', marker: 'one', verdict: 'neutral', said: 'no better' }], changes: [] }] } };
    shellRender(true); hlShow(); S.hlView = 'lab'; S.hlStep = null; $('#hlpanel').dataset.h = ''; hlRender(); };
  await ev(fake); await p.waitForTimeout(300);
  ok('L1 the simpler Lab (Andy\'s card Dec 26) shows no lesson line; lessons live on each step\'s page', !(await p.$('#hlpanel .tlesson')));
  await ev(() => { S.hlStep = 'one'; $('#hlpanel').dataset.h = ''; hlRender(); }); await p.waitForTimeout(300);
  const line = await ev(() => { const l = document.querySelector('#hlpanel .tlesson'); return l && { txt: l.innerText, undo: !!l.querySelector('[data-lnundo="5"]') }; });
  ok('L2 the Bar 1 page shows the last lesson first, with an Undo', !!line && /Moved Bar 1 on 3 songs/.test(line.txt) && line.undo, line);
  await p.screenshot({ path: (process.env.SHOTS || '/tmp') + '/l-lab.png' });
  await p.click('#hlpanel .tlesson [data-lnundo]'); await p.waitForTimeout(300);
  const box = await ev(() => { const el = document.querySelector('#askbox'); return el && { txt: el.innerText, shown: getComputedStyle(el).display, focus: document.activeElement && document.activeElement.id }; });
  ok('L3 Undo asks in the dark ask box, not a browser confirm', !!box && box.shown === 'flex' && /3 songs it moved go back/.test(box.txt), box);
  await p.screenshot({ path: (process.env.SHOTS || '/tmp') + '/l-ask.png' });
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  ok('L4 Esc cancels: nothing undone', !(await p.$('#askbox')) && undos === 0, undos);
  await p.click('#hlpanel .tlesson [data-lnundo]'); await p.waitForTimeout(300); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  ok('L5 Enter undoes the lesson once', !(await p.$('#askbox')) && undos === 1, undos);
  await ev(fake); await ev(() => { S.hlStep = 'one'; $('#hlpanel').dataset.h = ''; hlRender(); }); await p.waitForTimeout(300);
  const step = await ev(() => [...document.querySelectorAll('#hlpanel .tstep .tlesson')].map((l) => [l.innerText, l.querySelectorAll('[data-lnundo]').length]));
  ok('L6 the Bar 1 page lists each lesson, Undo once on the one that changed things', step.length === 2 && step[0][1] === 1 && step[1][1] === 0 && /Moved Bar 1 on 3 songs/.test(step[0][0]), step);
  await p.screenshot({ path: (process.env.SHOTS || '/tmp') + '/l-step.png' });
  ok('L7 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} teach checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
