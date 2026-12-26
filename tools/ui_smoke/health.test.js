// The library health button (Andy's grill Dec 24 2026, thread "Design an overview button with a slide-out", DESIGN.md
// §36): a percent just left of the main button; hover opens the slide-out (Needs you > Running now > Songs by step >
// Finished); a line opens those songs; the orange dot = something new since he looked. Needs seed_downloads.py.
// Usage: node tools/ui_smoke/health.test.js http://localhost:8771/ [shots dir]   (SB = the sandbox folder)
const { chromium } = require('playwright');
const { execFileSync, spawn } = require('child_process');
const path = require('path');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '', SB = process.env.SB || '/tmp/stemapp-sandbox';
const APP = path.resolve(__dirname, '../../app');
const py = (code, pid) => execFileSync('python3', ['-c', `import sys; sys.path.insert(0, ${JSON.stringify(APP)}); import jobs\n${code}`],
  { env: { ...process.env, STEMAPP_HOME: SB + '/Stem App', PID: String(pid || '') } }).toString().trim();
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const pos = await p.evaluate(() => { const h = $('#hlbtn').getBoundingClientRect(), g = $('#rpgo').getBoundingClientRect(); return { gap: g.left - h.right, mid: Math.abs((h.top + h.bottom) / 2 - (g.top + g.bottom) / 2), t: $('#hlbtn .hlpct').textContent, tip: $('#hlbtn').getAttribute('title') }; });
  ok('H1 a percent sits left of the orange main button with a little room, level with it, no black tip (Andy Dec 24)', /^\d+%$/.test(pos.t) && pos.gap >= 8 && pos.gap < 16 && !pos.tip && pos.mid < 2, pos);
  const h = await p.evaluate(() => S.health);
  ok('H2 percent = songs scanned with no problems, of every song', h && h.pct === Math.floor(100 * h.healthy / h.total) && pos.t === h.pct + '%', h);
  ok('H3 no orange dot the first time', !(await p.$('#hlbtn .hldot')));
  await p.hover('#hlbtn'); await p.waitForTimeout(600);
  const txt = await p.$eval('#hlpanel', (e) => e.hidden ? '' : e.innerText);
  ok('H4 hover opens the slide-out', !!txt, txt);
  ok('H5 big number = songs scanned, percent under it', new RegExp(`^${h.healthy}\\s+songs scanned\\n${h.pct}% of ${h.total} songs`).test(txt), txt.slice(0, 80));
  const order = ['NEEDS YOU', 'RUNNING NOW', 'SONGS BY STEP'].map((w) => txt.toUpperCase().indexOf(w));
  ok('H6 problems first: Needs you > Running now > Songs by step', order[0] > 0 && order[0] < order[1] && order[1] < order[2], order);
  ok('H7 a Downloads problem shows by its plain name', /Needs a genre\n1/.test(txt), txt);
  await p.mouse.down(); await p.mouse.up(); await p.waitForTimeout(400);
  ok('H4b a click right after the hover keeps it open (walkthrough Dec 24)', await p.$eval('#hlpanel', (e) => !e.hidden));
  await p.mouse.move(400, 500); await p.waitForTimeout(500);
  ok('H8 moving away closes it', await p.$eval('#hlpanel', (e) => e.hidden));
  // a tool job running outside the app (catalog filing), then finishing
  const sleeper = spawn('sleep', ['60']);
  const jid = py('print(jobs.start("filing", "Filing Motown", 544, pid=int(__import__("os").environ["PID"])))', sleeper.pid);
  py(`jobs.update(${JSON.stringify(jid)}, done=200, song="My Girl")`);
  await p.hover('#hlbtn'); await p.waitForTimeout(1200);
  let t2 = await p.$eval('#hlpanel', (e) => e.innerText);
  ok('H9 a job outside the app shows under Running now', /Filing Motown 201 of 544 · My Girl/.test(t2) && / left|since /.test(t2), t2);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/health-running.png' });
  // the ✕ stops a job (Andy 14:57 Dec 24): here a stand-in tool (sleep) that the ✕ ends
  const sleeper2 = spawn('sleep', ['60']); py('jobs.start("cloud", "Cloud scan on Modal", pid=int(__import__("os").environ["PID"]))', sleeper2.pid);
  await p.evaluate(() => hlLoad()); await p.waitForTimeout(600);
  await p.click('#hlpanel .hljob:has-text("Cloud scan") .hlstop'); await p.waitForTimeout(1500);
  const gone = await p.$eval('#hlpanel', (e) => e.innerText);
  ok('H9b the ✕ on a Running now line stops that job', sleeper2.exitCode !== null || sleeper2.signalCode, [sleeper2.exitCode, sleeper2.signalCode]);
  ok('H9c and it leaves Running now', !/Cloud scan on Modal\n/.test(gone.split('Songs by step')[0].split('Running now')[1] || ''), gone);
  await p.mouse.move(400, 500); await p.waitForTimeout(400);
  py(`jobs.finish(${JSON.stringify(jid)}, n=544)`); sleeper.kill();
  await p.evaluate(() => hlLoad()); await p.waitForTimeout(400);
  ok('H10 a finished job lights the orange dot', !!(await p.$('#hlbtn .hldot')));
  await p.hover('#hlbtn'); await p.waitForTimeout(800);
  t2 = await p.$eval('#hlpanel', (e) => e.innerText);
  ok('H11 it moves to Finished with its count and time', /Filing Motown · 544 songs\n\d+:\d\d [AP]M/.test(t2), t2);
  await p.mouse.move(400, 500); await p.waitForTimeout(400);
  ok('H12 looking clears the dot', !(await p.$('#hlbtn .hldot')));
  // a line opens those songs
  await p.hover('#hlbtn'); await p.waitForTimeout(500);
  await p.click('#hlpanel [data-hlst="Problem"][data-hltab="downloads"]'); await p.waitForTimeout(2500);
  const go = await p.evaluate(() => ({ panel: S.panel, top: slStTop('downloads'), open: !$('#hlpanel').hidden }));
  ok('H13 clicking Needs a genre opens Downloads with Problem on top', go.panel === 'downloads' && go.top === 'Problem' && !go.open, go);
  await p.hover('#hlbtn'); await p.waitForTimeout(500);
  await p.click('#hlpanel [data-hlst="Old scan"]'); await p.waitForTimeout(1500);  // the old-tracker song says Old scan (PR 546)
  const lib = await p.evaluate(() => ({ panel: S.panel, top: slStTop('home') }));
  ok('H14 clicking Old scan opens the Library with Old scan on top', lib.panel === 'home' && lib.top === 'Old scan', lib);
  // the Lab is its own tab (Andy's card 23:14 UTC Dec 26): a flask after Exports, no Lab row in the health pop-up
  await p.mouse.move(400, 500); await p.waitForTimeout(400);
  await p.hover('#hlbtn'); await p.waitForTimeout(600);
  ok('L1 the health pop-up has no Lab row; the flask tab is always there', !(await p.$('#hlpanel [data-hllab]')) && !!(await p.$('#hlpanel .hlbig')) && !!(await p.$('#rphd [data-rp=tests]')));
  ok('L2 the ⋯ menu has no Lab', await p.evaluate(() => { moreMenu($('#rppref')); const t = $('#ctx').innerText; $('#ctx').style.display = 'none'; return !/Lab/.test(t); }));
  await p.mouse.move(400, 500); await p.waitForTimeout(600);
  await p.click('#rphd [data-rp=tests]'); await p.waitForTimeout(1500);
  const lb = await p.evaluate(() => ({ panel: S.panel, open: !$('#hlpanel').hidden, rows: document.querySelectorAll('#hlpanel .tsrow').length, big: /^lab/im.test($('#hlpanel').innerText), health: !!document.querySelector('#hlpanel .hlbig'),
    back: !!document.querySelector('#hlpanel [data-hlback]'), left: !!document.querySelector('#rptop .tnew'), go: $('#rpgo').textContent }));
  ok('L3 the Lab tab lists the test songs and opens the Lab box top right (no Back link)', lb.panel === 'tests' && lb.open && lb.rows === 0 && lb.big && !lb.health && !lb.back && !lb.left && lb.go === 'Check next test song', lb);
  await p.mouse.move(400, 500); await p.waitForTimeout(1200);
  ok('L3b on the Lab tab the box stays open with the mouse away', await p.evaluate(() => !$('#hlpanel').hidden && S.hlView === 'lab'));
  await p.evaluate(() => { window.testsLoad = () => {}; S.tests = { size: 50, current: 9, runs: [{ id: 9, name: 'Fake test', rels: ['a', 'b'], done: ['a'], score: { parts: [1, 2] } }] }; $('#hlpanel').dataset.h = ''; hlRender(); });  // a scored step shows (only scored ones do)
  await p.click('#hlpanel [data-hlstep=parts]'); await p.waitForTimeout(400);
  ok('L4 a score opens how Scan finds it, in the pop-up', await p.evaluate(() => !!document.querySelector('#hlpanel .tstep .stp') && !!document.querySelector('#hlpanel [data-hlback=lab]')));
  if (SHOTS) await p.screenshot({ path: SHOTS + '/health-lab-step.png' });
  await p.click('#hlpanel [data-hlback=lab]'); await p.waitForTimeout(300);
  await p.click('#rphd [data-rp=home]'); await p.waitForTimeout(1500);
  const bk = await p.evaluate(() => ({ panel: S.panel, open: !$('#hlpanel').hidden, view: S.hlView }));
  ok('L5 another tab leaves the Lab and closes its box', bk.panel === 'home' && !bk.open && bk.view === 'health', bk);
  await p.keyboard.press('Escape'); await p.evaluate(() => { const t = $('#tray'); if (t) t.focus(); S.libActive = true; });
  await p.keyboard.press(process.platform === 'darwin' ? 'Meta+4' : 'Control+4'); await p.waitForTimeout(1200);
  ok('L6 ⌘4 opens the Lab tab', await p.evaluate(() => S.panel === 'tests' && !$('#hlpanel').hidden && S.hlView === 'lab'));
  ok('H15 no page errors', !errs.length, errs);
  await b.close(); console.log(`${pass} passed, ${fail} failed`); process.exit(fail ? 1 : 0);
})();
