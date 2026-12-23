// The footer (Andy's grill Dec 23, thread "Make the footer easier to read", DESIGN.md §34): notes + busy sign left,
// Scan / Check progress centred with a thin ✕, ⚠ N (problems list) and History (undo + what the app did) right.
// Usage: node tools/ui_smoke/footer.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/undo/list', (r) => r.fulfill({ json: { items: [{ id: 'remove:1', kind: 'remove', at: Date.now() / 1000 - 30, what: 'Deleted 2 songs (to the Trash)', how: '', undone: false }] } }));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const t0 = new Date(), hh = (m) => { const d = new Date(t0.getTime() - m * 60000); return [d.getHours(), d.getMinutes(), d.getSeconds()].map((v) => String(v).padStart(2, '0')).join(':'); };
  const LOG = [`${hh(9)} R&B: 6 songs`, `${hh(8)} 123.95 - The Beach Boys - Here Today.flac: beat grid ahead failed (ValueError: tempo out of range)`,
    `${hh(7)} skip Janet Jackson - Escapade.flac: can't decode (LibsndfileError)`, `${hh(6)} Electric Khalid: low Tonal hits skipped (x)`];
  const setLog = (log, running) => p.evaluate(([log, running]) => { window.refreshTray = async () => {}; S.job = { running: !!running, log }; renderJob(); }, [log, running]);
  // a finished run: the plain words, the ⚠ count, no lingering line
  await setLog(LOG);
  const jl = await p.$eval('#jobline', (e) => e.innerText);
  ok('F1 no old line stays in the footer; only ⚠ 2 and History', /⚠ 2/.test(jl) && /History/.test(jl) && !/failed|beat grid/.test(jl) && !(await p.$('#logbtn')), jl);
  ok('F2 Andy\'s line reads "Here Today · no beat grid"', await p.evaluate((l) => plainLog(l), LOG[1]) === 'Here Today · no beat grid');
  // a new "Scan finished" line shows once as a note
  await setLog(LOG.concat([`${hh(1)} Scan finished: 4 done, 2 failed (they are in the Problems tab).`]));
  ok('F3 "6 songs scanned" shows as a note when the run ends', /^6 songs scanned$/.test(await p.$eval('#statusmsg', (e) => e.textContent)));
  await p.click('#probbtn'); await p.waitForTimeout(300);
  const pl = await p.$eval('#problist', (e) => e.innerText).catch(() => '');
  ok('F4 ⚠ opens a small list: song and a plain reason', /Here Today/.test(pl) && /no beat grid/.test(pl) && /Escapade/.test(pl) && /damaged file/.test(pl) && !/Electric Khalid/.test(pl), pl);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/footer-problems.png', clip: { x: 760, y: 560, width: 680, height: 220 } });
  await p.click('#probclear'); await p.waitForTimeout(300);
  ok('F5 Clear empties the list and the ⚠ goes', !(await p.$('#problist')) && !(await p.$('#probbtn')));
  await p.reload(); await p.waitForTimeout(2500); await setLog(LOG);
  ok('F6 cleared problems stay cleared after a reload', !(await p.$('#probbtn')));
  await p.click('#undolistbtn'); await p.waitForTimeout(800);
  const hl = await p.$eval('#undolist', (e) => e.innerText).catch(() => '');
  ok('F7 History lists undo rows and what the app did, newest first', /Deleted 2 songs/.test(hl) && /Scan started · R&B, 6 songs/.test(hl) && /Here Today · no beat grid/.test(hl) && hl.indexOf('Deleted 2') < hl.indexOf('Scan started'), hl);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/footer-history.png', clip: { x: 760, y: 420, width: 680, height: 360 } });
  await p.click('#fulllog'); await p.waitForTimeout(300);
  ok('F8 Full log… shows the raw lines', await p.$eval('#log', (e) => getComputedStyle(e).display === 'block' && /ValueError/.test(e.textContent)));
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  ok('F9 Esc hides the log again', await p.$eval('#log', (e) => getComputedStyle(e).display === 'none'));
  // a running scan: centred, plain words, thin ✕
  await p.evaluate(() => { window.refreshTray = async () => {}; S.job = { running: true, kind: 'scan', total: 6, done: 2, song: 'R&B/123.95 - Billie Eilish - Getting Older.flac', log: [] }; renderJob(); busyShow('Loading songs'); });
  await p.waitForTimeout(200);
  const st = await p.evaluate(() => { const f = $('#footbar').getBoundingClientRect(), s = $('#rpstrip .strow').getBoundingClientRect(), b = $('#busy').getBoundingClientRect(), h = $('#undolistbtn').getBoundingClientRect(); return { txt: $('#rpstrip').innerText.trim(), mid: Math.abs((s.left + s.right) / 2 - (f.left + f.right) / 2), x: !!$('#rpstrip .stopx svg'), busyL: b.left - f.left, histR: f.right - h.right }; });
  ok('F10 Scan progress reads "Scanning 3 of 6 · Getting Older", centred', st.txt === 'Scanning 3 of 6 · Getting Older' && st.mid < 4, st);
  ok('F11 Stop is a thin ✕ with no box', st.x, st);
  ok('F12 busy sign at the left, History at the right', st.busyL < 40 && st.histR < 40, st);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/footer-running.png', clip: { x: 0, y: 700, width: 1440, height: 80 } });
  ok('F13 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} footer checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
