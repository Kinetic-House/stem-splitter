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
  // three made-up tests, newest first (the sandbox has none)
  await ev(() => { const rels = (n, k) => Array.from({ length: n }, (_, i) => `x/${k}${i}.flac`);
    window.testsLoad = () => {}; window.testDone = () => false;
    S.tests = { current: 3, size: 50, runs: [
      { id: 3, name: 'Beats + Bar 1 test', made: '2026-12-19 21:11', rels: rels(25, 'c'), done: rels(9, 'c'), bar1: [], score: { beats: [5, 9], one: [6, 9], intro: [0, 0], parts: [0, 0], drums: [0, 0] } },
      { id: 2, name: 'AI tools test', made: '2026-12-17 22:27', rels: rels(49, 'b'), done: rels(31, 'b'), bar1: [], score: { beats: [0, 0], one: [13, 31], intro: [9, 22], parts: [5, 20], drums: [6, 18] } },
      { id: 1, name: 'Test Mixed 4', made: '2026-12-16 11:34', rels: rels(36, 'a'), done: rels(36, 'a'), bar1: [], score: { beats: [0, 0], one: [14, 36], intro: [11, 30], parts: [6, 36], drums: [9, 30] } }] };
    S.testsAt = Date.now(); shellRender(true); hlShow(); S.hlView = 'lab'; S.hlStep = null; $('#hlpanel').dataset.h = ''; hlRender(); });
  await p.waitForTimeout(400);
  const lab = await ev(() => ({ scoresBtn: !!document.querySelector('#hlpanel .tscores'), name: (document.querySelector('#hlpanel .tname') || {}).textContent || '',
    ticks: [...document.querySelectorAll('#hlpanel .tsrow')].map((r) => { const t = r.querySelector('.tprev'); return [r.dataset.hlstep, !!t, t ? t.style.left : null]; }),
    drumsIn: (() => { const r = document.querySelector('#hlpanel .tsrow[data-hlstep=drums]'), box = document.querySelector('#hlpanel').getBoundingClientRect(); return !!r && r.getBoundingClientRect().bottom <= box.bottom + 1; })() }));
  ok('S1 no "Scores and past tests" button on the Lab tab', !lab.scoresBtn, lab);
  ok('S2 the test name shows above the bar, as a menu button', /Beats \+ Bar 1 test/.test(lab.name), lab);
  const tk = Object.fromEntries(lab.ticks.map(([k, t, l]) => [k, [t, l]]));
  ok('S3 the simpler Lab (Andy\'s card Dec 26): only the steps this test scored, no last-test ticks', lab.ticks.length === 2 && tk.beats && tk.one && !tk.beats[0] && !tk.one[0], tk);
  ok('S4 no empty Drums row (it wasn\'t scored in this test)', !lab.drumsIn, lab);
  await p.click('#hlpanel .tname'); await p.waitForTimeout(300);
  const menu = await ev(() => [...document.querySelectorAll('#ctx button')].map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  ok('S5 the menu lists every test with its score, then Rename and Make the next test', menu.length === 5 && /AI tools test.*31 of 49.*36%/.test(menu[1]) && /Rename/.test(menu[3]) && /Make the next test/.test(menu[4]), menu);
  await p.screenshot({ path: (process.env.SHOTS || '/tmp') + '/s-lab-test-menu.png' });
  await ev(() => [...document.querySelectorAll('#ctx button')][1].click()); await p.waitForTimeout(500);
  ok('S6 picking a test shows its scores', await ev(() => testsShownRun().id === 2 && /AI tools test/.test(document.querySelector('#hlpanel .tname').textContent)));
  await p.click('#hlpanel .tname'); await p.waitForTimeout(300); await ev(() => [...document.querySelectorAll('#ctx button')].find((x) => /Rename/.test(x.textContent)).click()); await p.waitForTimeout(300);
  ok('S7 Rename puts a name box in place of the name', await ev(() => !!document.querySelector('#hlpanel .tren') && document.activeElement === document.querySelector('#hlpanel .tren')));
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  ok('S8 Esc leaves the name as it was', await ev(() => !document.querySelector('#hlpanel .tren') && !!document.querySelector('#hlpanel .tname')));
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
