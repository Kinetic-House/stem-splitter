// One Undo list (Andy's card 17:22 Dec 20, thread "Find what in the app could be unified"): footer > Undo… lists the open
// song's versions and everything app-wide that can be taken back; each Undo asks in the dark box first.
// Usage: node tools/ui_smoke/undo.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  const now = Date.now() / 1000, runs = [], uses = [];
  await p.route('**/api/undo/list', (r) => r.fulfill({ json: { items: [
    { id: 'remove:20261220-110500', kind: 'remove', at: now - 60, what: 'Deleted 2 songs (to the Trash)', how: 'The files come back out of the Trash.', undone: false },
    { id: 'rescan:20261219-223000', kind: 'rescan', at: now - 86400, what: 'Rescan R&B (12 songs)', how: 'Every song goes back.', undone: true }] } }));
  await p.route('**/api/undo/run', (r) => { runs.push(JSON.parse(r.request().postData() || '{}')); r.fulfill({ json: { ok: true, said: 'Put back 2 songs' } }); });
  const moved = [];  // Andy card 06:05 Dec 24 (idea 5): the song's whole life, one timeline (app/moves.py)
  await p.route('**/api/song/timeline*', (r) => r.fulfill({ json: { now: 1, rows: [
    { at: now - 100, who: 'You', what: 'Bar 1 moved', i: 1, now: true },
    { at: now - 3600, who: 'File', what: 'Renamed to “X [Am 124] (ful)”', op: 'named:1', undo: true },
    { at: now - 7200, who: 'Scan', what: 'Scan', i: 0, now: false },
    { at: now - 86400, who: 'File', what: 'Filed in 2020’s › Electronic', op: 'filed:1', why: 'it’s split already, so its stems would be left behind' },
    { at: now - 90000, who: 'File', what: 'Downloaded · complete › X' }] } }));
  await p.route('**/api/song/moveback', (r) => { moved.push(JSON.parse(r.request().postData() || '{}')); r.fulfill({ json: { ok: true, said: 'Put back', rel: null } }); });
  await p.route('**/api/song/version/use', (r) => { uses.push(JSON.parse(r.request().postData() || '{}')); r.fulfill({ json: { ok: true } }); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  ok('U1 the footer has one History button (Undo… and Log are one, Andy Dec 23)', (await p.$$('#undolistbtn')).length === 1 && /History/.test(await p.$eval('#undolistbtn', (e) => e.textContent)) && !(await p.$('#logbtn')));
  ok('U2 no old vanishing / one-off Undo buttons', !(await p.$('#undobtn, #rmundo, #tuundo, #redoundo, #refixundo, [data-sh="undosent"], [data-sh="undoexp"]')));
  await p.click('#undolistbtn'); await p.waitForTimeout(700);
  const txt = await p.$eval('#undolist', (e) => e.innerText).catch(() => '');
  ok('U3 the list shows the open song and the whole app', /⌘Z steps back/i.test(txt) && /Whole app/i.test(txt) && /Deleted 2 songs/.test(txt) && /Rescan R&B/.test(txt) && /Full log/.test(txt), txt);
  ok('U4 an undone entry has no Undo button', (await p.$$('#undolist [data-uid]')).length === 1);
  ok('U5 a saved version shows Go back; the current one says now', (await p.$$('#undolist [data-uver]')).length === 1 && /· now/.test(txt));
  await p.click('#undolist [data-uid]'); await p.waitForTimeout(400);
  ok('U6 Undo asks first in the dark box (no browser dialog)', !!(await p.$('#askbox')) && runs.length === 0);
  await p.keyboard.press('Enter'); await p.waitForTimeout(900);
  ok('U7 Enter runs that entry\'s undo', runs.length === 1 && runs[0].id === 'remove:20261220-110500', runs);
  ok('U8 the list stays open after an undo', !!(await p.$('#undolist')));
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  ok('U9 Esc closes the list', !(await p.$('#undolist')));
  await p.click('#undolistbtn'); await p.waitForTimeout(700); await p.click('#undolist [data-uver]'); await p.waitForTimeout(400); await p.keyboard.press('Enter'); await p.waitForTimeout(1200);
  ok('U10 Go back uses that version after asking', uses.length === 1 && uses[0].i === 0, uses);
  await p.mouse.click(700, 200); await p.waitForTimeout(300);
  ok('U11 a click outside closes it', !(await p.$('#undolist')));
  await p.waitForTimeout(800); if (await p.$('#rksong .nm, #songbar .nm')) { await p.click('#rksong .nm, #songbar .nm', { button: 'right' }).catch(() => {}); await p.waitForTimeout(400); }  // the name redraws after Go back: click by selector
  await p.click('#undolistbtn'); await p.waitForTimeout(700);
  const tl = await p.$eval('#undolist', (e) => e.innerText).catch(() => '');
  ok('U14 one timeline: downloaded, filed, renamed, Scan and your edits, each with its word', /Downloaded/.test(tl) && /File\s+Filed in/.test(tl) && /You\s+Bar 1 moved/.test(tl) && /its whole life/i.test(tl), tl);
  ok('U15 a move that can be taken back has Undo; one that cannot says why on hover', (await p.$$('#undolist [data-uop]')).length === 1 && !!(await p.$('#undolist .uw[title*="split already"]')));
  await p.click('#undolist [data-uop]'); await p.waitForTimeout(400); await p.keyboard.press('Enter'); await p.waitForTimeout(900);
  ok('U16 Undo on a move asks, then puts that step back', moved.length === 1 && moved[0].op === 'named:1', moved);
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  ok('U12 right-click on the song name no longer opens History', !(await p.$('#histpop')));
  ok('U13 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} one Undo list checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
