// The Library's Sure column: how sure Scan is of one part at a time (Andy's cards Jan 1 2027, DESIGN.md §42).
// Usage: node tools/ui_smoke/sure.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fake = require('./search_fakelib.js');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage();
  const errs = []; p.on('pageerror', (e) => errs.push(e.message)); let fail = 0;
  const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  const L = fake(); L.forEach((d, i) => { d.sure = { beat: (i * 37) % 101, key: (i * 53) % 101, parts: (i * 41) % 101 }; if (i % 3) d.sure.warp = (i * 29) % 101; });
  L[1].sure = {}; L[2].locked = true; L[2].set = true;  // no number; his own song
  const load = () => p.evaluate((L) => { S.lib = L; S.libMapOf = null; S.trayKey = null; renderTray(); }, L);
  await load(); await p.waitForTimeout(300);
  const col = () => p.$$eval('#tray .lrow[data-rel] .c-sure', (a) => a.filter((e) => e.offsetParent).map((e) => e.textContent.trim()));
  const head = () => p.$eval('#tray .lhead .c-sure', (e) => e.textContent.trim());
  const pick = async (t) => { await p.click('[data-surehd]'); await p.click(`#ctx button:has-text("${t}")`); await p.waitForTimeout(250); };
  const nums = (c) => c.filter(Boolean).map((x) => parseInt(x)), up = (n) => n.every((v, i) => !i || n[i - 1] <= v), blanksLast = (c) => { const i = c.indexOf(''); return i > 0 && c.slice(i).every((x) => !x); };
  ok('S1 the column starts on Bar 1 and sorts nothing by itself', await head() === 'Sure: Bar 1' && !(await p.evaluate(() => S.lsort)), await head());
  await p.click('[data-surehd]'); const menu = await p.$$eval('#ctx button', (a) => a.map((e) => e.textContent.replace(/[\u00a0✓]/g, '').trim()));
  ok('S2 the heading opens the menu of parts', menu.join('|') === 'Tempo + Bar 1|Warp|Key|Sections|Least sure first|Most sure first', menu);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/sure-menu.png' });
  await p.click('[data-surehd]'); ok('S3 a second click shuts it', await p.$eval('#ctx', (e) => e.style.display) === 'none');
  await pick('Tempo + Bar 1'); let c = await col();
  ok('S4 least sure first, blanks last', up(nums(c)) && blanksLast(c) && c.length === L.length, c);
  ok('S5 his own song and the one with no number are blank', c.filter((x) => !x).length === 2, c);
  await pick('Most sure first'); c = await col(); ok('S6 most sure first, blanks still last', up(nums(c).reverse()) && blanksLast(c), c);
  await pick('Warp'); c = await col(); ok('S7 Warp keeps the direction, blanks last', await head() === 'Sure: Warp' && up(nums(c).reverse()) && blanksLast(c), c);
  await pick('Least sure first');
  await pick('Sections'); c = await col(); ok('S7b Sections', await head() === 'Sure: Sections' && up(nums(c)), c);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/sure-sections.png' });
  await pick('Key'); c = await col(); ok('S8 Key, least sure first', await head() === 'Sure: Key' && up(nums(c)), c);
  const fit = await p.evaluate(() => { const h = document.querySelector('#tray .lhead .c-sure'), b = document.querySelector('#tray .lbody'); return [Math.ceil(h.querySelector('button').getBoundingClientRect().right - h.getBoundingClientRect().right), b.scrollWidth - b.clientWidth]; });
  ok('S9 the heading fits and the list does not scroll sideways', fit[0] <= 0 && fit[1] <= 0, fit);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/sure-key.png' });
  await p.reload(); await p.waitForTimeout(3000); await load(); await p.waitForTimeout(300); ok('S10 the part is remembered', await head() === 'Sure: Key', await head());
  await p.focus('[data-surehd]'); await p.keyboard.press('Enter'); ok('S11 Enter opens the menu', await p.$eval('#ctx', (e) => e.style.display) === 'block');
  await p.evaluate(() => setTab('export')); await p.waitForTimeout(500); ok('S12 not on Exports', await p.evaluate(() => ![...document.querySelectorAll('.slist .c-sure')].some((e) => e.offsetParent)));
  ok('no page errors', !errs.length, errs); await b.close(); process.exit(fail ? 1 : 0); })();
