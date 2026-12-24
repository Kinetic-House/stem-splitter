// One look per status word on all three tabs (Andy's grill Dec 24 19:47-20:30, thread "Unify the status words and
// colours", docs/DESIGN.md §37): orange = your move, a green icon only = finished (Set ✓, Exported ↑), busy words fill
// and pulse, rose = broken file, the rest one grey; hover = what it waits on, then details; orange dots on the tabs;
// the health slide-out's Needs you = every orange status; no ⚠ problems button in the footer.
// Needs the sandbox with seed_downloads.py (run.sh). Usage: node tools/ui_smoke/statuslook.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage();
  const errs = []; p.on('pageerror', (e) => errs.push(String(e)));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL);
  await p.evaluate(() => fetch('/api/song/lock', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Stem-App': '1' },
    body: JSON.stringify({ rel: 'R&B/New R&B/Alina Baraz - Night and Morning - A#m.flac', on: true }) }));  // one Set song, not sent to Live
  await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const cells = () => p.$$eval('.lrow:not(.lhead) .c-status', (es) => es.filter((e) => e.offsetParent).map((e) => ({ t: e.textContent.trim(), cls: e.className, tip: e.title || e.dataset.ttl || '',
    color: getComputedStyle(e).color, svg: !!e.querySelector('svg'), fill: !!e.querySelector('.stfill'), song: (e.closest('.lrow').querySelector('.c-song b') || {}).textContent || '' })));
  const tab = async (k) => { await p.click(`[data-rp="${k}"]`); await p.waitForTimeout(2500); await p.keyboard.press('Escape'); await p.mouse.move(700, 700); };
  const orange = await p.evaluate(() => { const d = document.createElement('i'); d.style.color = 'var(--needs)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; });
  const grey = await p.evaluate(() => { const d = document.createElement('i'); d.style.color = 'var(--text-quiet)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; });

  await tab('downloads'); let c = await cells(); const by = (s) => c.find((x) => x.song === s) || {};
  ok('S1 Downloads: Filed in R&B waits on you (orange), says "press Split and scan" first on hover', by('Inner City Blues').color === orange && /st-wait/.test(by('Inner City Blues').cls)
    && /^Waiting for you: press Split and scan\n/.test(by('Inner City Blues').tip) && /Quality: FLAC/.test(by('Inner City Blues').tip), by('Inner City Blues'));
  ok('S2 Downloads: Needs a genre orange; Downloading fills and pulses (the app at work)', by('Lost Tape').color === orange && by('Use Me').fill && /st-busy/.test(by('Use Me').cls)
    && /^Soulseek is downloading it/.test(by('Use Me').tip), [by('Lost Tape'), by('Use Me')]);
  ok('S3 no leftover words (Scanning, Working on it, Waiting for "scan")', !c.some((x) => /^Scanning$|Working on it|Waiting for “scan”/.test(x.t)), c.map((x) => x.t));
  const anim = await p.$eval('.stfill', (e) => getComputedStyle(e).animationName).catch(() => '');
  ok('S4 the busy word fills (stfill) and pulses (stpulse)', /stfill/.test(anim) && /stpulse/.test(anim), anim);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/status-downloads.png', clip: { x: 0, y: 0, width: 1440, height: 340 } });

  await tab('home'); c = await cells();
  const set = c.find((x) => /st-set/.test(x.cls)) || {}, old = c.find((x) => x.t === 'Old scan') || {}, ready = c.filter((x) => x.t === 'Ready').pop() || {};
  ok('S5 Library: Set = a green ✓ only (no word shows), Old scan orange, Ready plain grey', set.svg && set.t === 'Set' && /st-done/.test(set.cls)
    && await p.$eval('.lrow .c-status.st-set .sr', (e) => e.getBoundingClientRect().width <= 1) && old.color === orange && ready.color === grey && /^Scanned · Check it/.test(ready.tip), [set, old, ready]);
  ok('S6 Set says it\'s finished on hover', /^Set · finished, nothing to do/.test(set.tip), set.tip);
  await p.fill('#lsq', 'set').catch(() => {}); await p.waitForTimeout(800);
  const found = await p.$$eval('#tray .lrow[data-rel]', (rs) => rs.filter((r) => r.offsetParent).length).catch(() => -1);
  ok('S7 search still finds songs by status ("set")', found === 1, found);
  await p.fill('#lsq', '').catch(() => {}); await p.waitForTimeout(500);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/status-library.png', clip: { x: 0, y: 0, width: 1440, height: 340 } });

  await tab('export'); c = await cells();
  ok('S8 Exports: Set waits for the Export button (orange word, no icon)', c.length && c.every((x) => x.t === 'Set' && x.color === orange && !x.svg && /^Waiting for you: press Export/.test(x.tip)), c);
  await p.waitForTimeout(2200);
  const dots = await p.$$eval('.rptabs [data-rp]', (bs) => Object.fromEntries(bs.map((x) => [x.dataset.rp, !!x.querySelector('.tabdot')])));
  ok('S9 an orange dot on each tab with songs waiting on you', dots.downloads && dots.home && dots.export, dots);

  await p.hover('#hlbtn'); await p.waitForTimeout(2500);
  const needs = await p.$$eval('#hlpanel .hlrow.prob', (rs) => rs.map((r) => ({ t: r.querySelector('span').textContent, bad: r.classList.contains('bad'), color: getComputedStyle(r).color })));
  const nt = needs.map((x) => x.t);
  ok('S10 health Needs you = every orange status (Waiting for Split and scan, Old scan, Needs a genre, Set, not exported), all orange',
    ['Waiting for Split and scan', 'Old scan', 'Needs a genre', 'Set, not exported'].every((w) => nt.includes(w)) && needs.filter((x) => !x.bad).every((x) => x.color === orange), needs);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/status-health.png', clip: { x: 1000, y: 40, width: 440, height: 300 } });
  ok('S11 no ⚠ problems button in the footer', !(await p.$('#probbtn')));
  ok('S12 no page errors', !errs.length, errs);
  console.log(`${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
