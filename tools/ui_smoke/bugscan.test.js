// Bug scan Dec 24 evening (Andy "fix all"): song-name click from Downloads and with a search on, a parent's hint after a
// child's, a big Rescan asks first. Needs the seeded Downloads sandbox (seed_downloads.py).
// Usage: node tools/ui_smoke/bugscan.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(); let pass = 0, fail = 0; const ok = (n, c, x) => { c ? pass++ : fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const foot = () => p.evaluate(() => ($('#statusmsg') || {}).textContent || '');
  // #2 a Downloads song not in the Library yet: the name click stays on Downloads and lights its row
  await p.click('[data-rp="downloads"]'); await p.waitForTimeout(1500);
  const dl = await p.$('[data-dlrel]');
  if (dl) { await dl.click(); await p.waitForTimeout(2000); await p.click('#rksong .nm, #songbar .nm'); await p.waitForTimeout(400);
    const r = await p.evaluate(() => ({ tab: S.tab, inLib: !!libItem(S.song), flash: !!document.querySelector('.lflash') }));
    ok('B1 name click on a Downloads song not in the Library stays on Downloads and lights its row', r.tab === 'downloads' && !r.inLib && r.flash, r); }
  else ok('B1 a filed download to open', false, 'no [data-dlrel] row');
  // #4 the search hides the song: the footer says so
  await p.click('[data-rp="home"]'); await p.waitForTimeout(800);
  const last = await p.evaluate(() => S.lib[S.lib.length - 1]); await p.evaluate((r) => openSong(r), last.rel); await p.waitForTimeout(1800);
  await p.fill('#lsearch input, input[type=search]', 'zzzz-no-such-song'); await p.waitForTimeout(700);
  await p.click('#rksong .nm, #songbar .nm'); await p.waitForTimeout(1800);
  ok('B2 name click while the search hides the song says why', /search/.test(await foot()), await foot());
  await p.fill('#lsearch input, input[type=search]', ''); await p.waitForTimeout(700);
  // #3 back on a heading after its resize edge: the heading's hint shows again
  const hd = await p.evaluate(() => { const h = document.querySelector('#tray .lhead .c-bpm'), g = h.querySelector('.colgrip'), a = h.getBoundingClientRect(), c = g.getBoundingClientRect(); return { hx: a.left + 12, hy: a.top + a.height / 2, gx: c.left + c.width / 2, gy: c.top + c.height / 2 }; });
  const tip = () => p.evaluate(() => { const t = $('#tipbox'); return t && t.style.display === 'block' ? t.innerText : null; });
  await p.mouse.move(hd.hx, hd.hy); await p.waitForTimeout(800); const t1 = await tip();
  await p.mouse.move(hd.gx, hd.gy, { steps: 3 }); await p.waitForTimeout(800); const t2 = await tip();
  await p.mouse.move(hd.hx, hd.hy, { steps: 5 }); await p.waitForTimeout(900); const t3 = await tip();
  ok('B3 the heading hint comes back after the resize edge hint', t1 && t2 && t1 !== t2 && t3 === t1, [t1, t2, t3]);
  await p.mouse.move(700, 700); await p.waitForTimeout(300);
  // #6 a big rescan asks first; Esc sends nothing
  let sent = 0; p.on('request', (r) => { if (r.url().includes('/api/scan-songs')) sent++; });
  await p.evaluate(() => { mgRescanAsk(25, S.lib.map((d) => d.rel)); }); await p.waitForTimeout(500);
  const box = await p.evaluate(() => { const q = document.querySelector('#askbox'); return q && /Rescan 25 songs/.test(q.innerText) ? q.innerText.slice(0, 160) : null; });
  ok('B4 Rescan of more than 20 old songs asks first', !!box, box);
  if (box) await p.screenshot({ path: (process.argv[3] || '/tmp') + '/bugscan-rescan-ask.png' });
  await p.keyboard.press('Escape'); await p.waitForTimeout(500);
  ok('B5 Esc sends nothing', sent === 0, sent);
  ok('B6 no page errors', !errs.length, errs);
  console.log(`${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
