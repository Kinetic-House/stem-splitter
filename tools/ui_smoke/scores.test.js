// Scores live on the Lab tab only (Andy's cards 04:13-04:15 Dec 20, thread "Find what in the app could be unified"):
// no Scores page, a tick on each score bar for the last test, the test name opens the past tests, and Fix songs sits on
// a folder's right-click menu.  Usage: node tools/ui_smoke/scores.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const ev = (f, a) => p.evaluate(f, a);
  await p.evaluate(() => setTab('tests'));  /* Lab opens from the health pop-up (Andy Dec 24) */ await p.waitForTimeout(1200);
  // the one Check test the server makes from every beat test (Andy's card Dec 26), plus the parked Parts test
  await ev(() => { const rels = (n, k) => Array.from({ length: n }, (_, i) => `x/${k}${i}.flac`);
    window.testsLoad = () => {}; window.testDone = () => false;
    S.tests = { current: 3, size: 50, runs: [
      { id: 3, name: 'Check test', made: '2026-12-16 11:34', rels: rels(110, 'c'), done: rels(76, 'c'), bar1: [], runs: [3, 2, 1], score: { beats: [5, 9], one: [6, 9], intro: [0, 0], parts: [0, 0], drums: [0, 0] } },
      { id: 4, kind: 'parts', name: 'Parts test', made: '2026-12-21 20:02', rels: rels(56, 'p'), done: rels(23, 'p'), bar1: [], score: { beats: [0, 0], one: [0, 0], intro: [0, 0], parts: [5, 20], drums: [0, 0] } }] };
    S.testsAt = Date.now(); shellRender(true); hlShow(); S.hlView = 'lab'; S.hlStep = null; $('#hlpanel').dataset.h = ''; hlRender(); });
  await p.waitForTimeout(400);
  const lab = await ev(() => ({ scoresBtn: !!document.querySelector('#hlpanel .tscores'), txt: $('#hlpanel').innerText, menu: !!document.querySelector('#hlpanel .tname, #hlpanel [data-tmenu]'),
    add: ($('#hlpanel [data-tnext]') || {}).textContent || '',
    ticks: [...document.querySelectorAll('#hlpanel .tsrow')].map((r) => { const t = r.querySelector('.tprev'); return [r.dataset.hlstep, !!t, t ? t.style.left : null]; }),
    drumsIn: (() => { const r = document.querySelector('#hlpanel .tsrow[data-hlstep=drums]'), box = document.querySelector('#hlpanel').getBoundingClientRect(); return !!r && r.getBoundingClientRect().bottom <= box.bottom + 1; })() }));
  ok('S1 no "Scores and past tests" button on the Lab tab', !lab.scoresBtn, lab);
  ok('S2 one Check test: its name is a plain label, no test menu, "76 of 110 checked"', /Check test/.test(lab.txt) && !lab.menu && /76 of 110\s+checked/.test(lab.txt) && !/Parts test/.test(lab.txt), lab);
  const tk = Object.fromEntries(lab.ticks.map(([k, t, l]) => [k, [t, l]]));
  ok('S3 the simpler Lab (Andy\'s card Dec 26): only the steps this test scored, no last-test ticks', lab.ticks.length === 2 && tk.beats && tk.one && !tk.beats[0] && !tk.one[0], tk);
  ok('S4 no empty Drums row (it wasn\'t scored in this test)', !lab.drumsIn, lab);
  ok('S5 "+ Add 50 more songs" at the bottom replaces Make the next test', /^\+ Add 50 more songs$/.test(lab.add.trim()), lab.add);
  await ev(() => { window.__made = 0; window.testsMakeNext = () => { window.__made++; }; });
  await p.click('#hlpanel [data-tnext]'); await p.waitForTimeout(500);
  ok('S6 clicking it makes 50 more songs and the Lab stays open', await ev(() => window.__made === 1 && !$('#hlpanel').hidden && S.hlView === 'lab'));
  await p.screenshot({ path: (process.env.SHOTS || '/tmp') + '/s-lab-one-test.png' });
  ok('S9 the old Scores page is gone (no scan page, no scores mode)', await ev(() => typeof scanPageHtml === 'undefined' && typeof learnHist === 'undefined' && !document.body.classList.contains('scores')));
  // Fix songs on a folder's right-click
  await ev(() => hlHide(true)); await p.click('#rphd [data-rp=home]'); await p.waitForTimeout(1000);
  await ev(() => { for (const x of S.tray || []) { x.st = 'done'; x.reviewed = false; delete x.pile; } });
  const rows = await p.$$('#rptop .rptr[data-open]'); const row = rows[rows.length - 1], bx = await row.boundingBox();
  await p.mouse.click(bx.x + 60, bx.y + bx.height / 2, { button: 'right' }); await p.waitForTimeout(800);
  const fm = await ev(() => [...document.querySelectorAll('#ctx button')].map((x) => x.textContent));
  const ri = fm.findIndex((t) => /^Rescan this folder/.test(t)), ki = fm.findIndex((t) => /^Check keys/.test(t)), si = fm.findIndex((t) => /^Sort .* into piles/.test(t));
  ok('S10 a folder\'s right-click has Check keys and Sort into piles under Rescan this folder', ri >= 0 && ki > ri && si > ki, fm);
  await p.screenshot({ path: (process.env.SHOTS || '/tmp') + '/s-folder-fix.png' });
  ok('S11 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} scores checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
