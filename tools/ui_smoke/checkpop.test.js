// Check runs in the Library health pop-up (Andy's grill Dec 26 2026, thread "Move Check into the health slide-out",
// DESIGN.md §36): "Check next test song" opens Check top right in the pop-up, which stays open until he stops; the
// left panel shows no Check, the list runs full width, the box ends above the waveform at his M1 size; the Lab is the
// simpler view and its test menu opens on top of the pop-up.
// Usage: node tools/ui_smoke/checkpop.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => r.fulfill({ json: { ok: true } }));  // nothing saved: the songs stay unchecked for later tests
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.hover('#hlbtn'); await p.waitForTimeout(500); await p.click('#hlpanel [data-hllab]'); await p.waitForTimeout(1500); await p.evaluate(() => hlHide(true));
  await p.click('#rpgo'); await p.waitForTimeout(6000); await p.mouse.move(700, 650); await p.waitForTimeout(800);
  const c = await p.evaluate(() => { const pn = $('#hlpanel'), sb = $('#songbar').getBoundingClientRect(), lib = $('#lib').getBoundingClientRect();
    return { tab: S.tab, open: !pn.hidden, inPop: !!$('#rptop').closest('#hlpanel'), left: !!$('#rpanel .scsong'), steps: pn.querySelectorAll('.scrow').length, q: !!pn.querySelector('#rlhint'),
      name: !!(pn.querySelector('.scname') && pn.querySelector('.scname').offsetParent), bottom: pn.getBoundingClientRect().bottom, sbTop: sb.top, libLeft: lib.left, w: pn.offsetWidth }; });
  ok('C3 Check opens in the pop-up, top right, with this song\'s steps and the question', c.tab === 'learn' && c.open && c.inPop && c.steps >= 2 && c.q, c);
  ok('C4 the left panel shows no Check; the song list runs full width', !c.left && c.libLeft < 5, c);
  ok('C5 wider, no song name line, and it ends above the waveform (Andy\'s card)', c.w >= 420 && !c.name && c.bottom <= c.sbTop, c);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/checkpop-open.png' });
  await p.mouse.move(300, 700); await p.waitForTimeout(800);
  ok('C6 moving away keeps it open while checking', await p.evaluate(() => !$('#hlpanel').hidden && S.tab === 'learn'));
  await p.keyboard.press('Enter'); await p.waitForTimeout(2500);
  const c2 = await p.evaluate(() => ({ open: !$('#hlpanel').hidden, inPop: !!$('#rptop').closest('#hlpanel'), bottom: $('#hlpanel').getBoundingClientRect().bottom, sbTop: $('#songbar').getBoundingClientRect().top }));
  ok('C7 answering a step keeps Check in the pop-up, still above the waveform', c2.open && c2.inPop && c2.bottom <= c2.sbTop, c2);
  await p.evaluate(() => { S.dirty = false; }); await p.click('#rpgo'); await p.waitForTimeout(2500);
  const ask = await p.$('#askbox, .waveask'); if (ask) { const t = await p.$('text=Throw away'); if (t) await t.click(); await p.waitForTimeout(1500); }
  await p.mouse.move(300, 700); await p.waitForTimeout(800);
  const d = await p.evaluate(() => ({ tab: S.tab, inLeft: !!$('#rptop').closest('#rpanel'), home: !!$('#rptophome'), open: !$('#hlpanel').hidden, view: S.hlView }));
  ok('C8 Stop checking: the panel goes home, the pop-up closes and is the Lab again', d.tab !== 'learn' && d.inLeft && !d.home && !d.open && d.view === 'lab', d);
  // the Lab, now that Check made the test
  await p.hover('#hlbtn'); await p.waitForTimeout(800);  // still on the Lab: the pop-up opens on it
  const lab = await p.evaluate(() => ({ txt: $('#hlpanel').innerText, tip: ($('#hlpanel .tname') || {}).title }));
  ok('C1 the Lab is simple: test name, "N of M checked", no empty score rows, no black tip on the name', /LAB\n/i.test(lab.txt) && /\d+ of \d+\s+checked/.test(lab.txt) && !/Intro|Drums/.test(lab.txt) && !lab.tip, lab);
  await p.click('#hlpanel .tname'); await p.waitForTimeout(400);
  const z = await p.evaluate(() => { const m = $('#ctx'), r = m.getBoundingClientRect(), at = document.elementFromPoint(r.left + 20, r.top + 10); return { shown: m.style.display === 'block', onTop: !!(at && at.closest('#ctx')) }; });
  ok('C2 the test menu opens on top of the pop-up (Andy Dec 26)', z.shown && z.onTop, z);
  await p.keyboard.press('Escape');
  ok('C9 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} check-in-pop-up checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
