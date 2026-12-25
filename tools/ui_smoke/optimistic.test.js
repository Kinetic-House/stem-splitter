// Toggles and saves show at once (Andy 01:42 Dec 25): the screen changes before the server answers, the save runs behind,
// and a failed save puts the screen back with a waveform pop-up. Uses Playwright's route() to slow down or fail the saves.
// Usage: node tools/ui_smoke/optimistic.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  // the server is slow (1.5 s) or says no, only for saves (POST)
  let mode = 'slow'; const slowOrFail = async (route) => { if (route.request().method() !== 'POST') return route.continue();
    if (mode === 'fail') { await new Promise((r) => setTimeout(r, 300)); return route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'disk is full' }) }); }
    await new Promise((r) => setTimeout(r, 1500)); return route.continue(); };
  await p.route('**/api/settings', slowOrFail); await p.route('**/api/song/tags', slowOrFail); await p.route('**/api/song/key', slowOrFail);

  // Preferences switch
  await p.keyboard.press('Meta+,'); await p.waitForTimeout(1000);
  await p.click('#settings .pnb[data-psec=chords]'); await p.waitForTimeout(200);
  const sw = (n) => `#settings .card.on .psect .seg button:nth-child(${n})`, isOn = (n) => p.evaluate((s) => document.querySelector(s).classList.contains('on'), sw(n));
  await p.click(sw(2)); await p.waitForTimeout(100);
  const o1 = { on: await isOn(2), busy: await p.evaluate(() => { const x = document.querySelector('#busy'); return x && !x.hidden ? x.textContent : ''; }) };
  ok('O1 a switch flips at once, before the save answers, with no busy sign', o1.on && !o1.busy, o1);
  await p.waitForTimeout(1800);
  ok('O2 ...and the save went through', (await p.evaluate(() => fetch('/api/settings').then((r) => r.json()))).chordsOn === false);
  mode = 'fail'; await p.click(sw(1)); await p.waitForTimeout(100);
  const flipped = await isOn(1); await p.waitForTimeout(600);
  const tst = await p.evaluate(() => { const t = document.querySelector('#toast'); return t && t.style.display !== 'none' ? t.textContent : ''; });
  ok('O3 a failed save flips the switch back', flipped && await isOn(2) && !(await isOn(1)), { flipped });
  ok('O4 ...and a waveform pop-up says it didn\'t save', /didn't save/.test(tst) && /disk is full/.test(tst), tst);
  if (DIR) { fs.mkdirSync(DIR, { recursive: true }); await p.screenshot({ path: `${DIR}/optimistic-failed-switch.png` }); }
  mode = 'slow'; await p.click(sw(1)); await p.waitForTimeout(1800);
  ok('O5 the server kept what was saved', (await p.evaluate(() => fetch('/api/settings').then((r) => r.json()))).chordsOn === true);
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);

  // a newer change wins over an older failure
  const race = await p.evaluate(async () => { let n = 0; const fails = () => new Promise((_, no) => setTimeout(() => no(new Error('x')), 300)), oks = () => new Promise((y) => setTimeout(() => y({}), 100));
    let v = 'a'; const a = optimistic('t', 'T', () => { v = 'b'; }, fails, () => { v = 'a'; n++; }); const c = optimistic('t', 'T', () => { v = 'c'; }, oks, () => { v = 'b'; n++; });
    await Promise.all([a, c]); return { v, n }; });
  ok('O6 an older failed save never undoes a newer change', race.v === 'c' && race.n === 0, race);

  // song tags
  const rel = await p.evaluate(() => S.lib[0].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500);
  await p.click('#tagsbtn'); await p.waitForTimeout(400);
  const inp = '#stpop .st-in[data-kind="mood"]', tags = () => p.evaluate(() => [...document.querySelectorAll('#stpop .st-row[data-kind="mood"] .st-tg')].map((t) => t.firstChild.textContent));
  await p.click(inp); await p.keyboard.type('Dreamy'); await p.keyboard.press('Enter'); await p.waitForTimeout(100);
  ok('O7 a song tag shows at once', (await tags()).join() === 'Dreamy', await tags());
  await p.waitForTimeout(1800);
  mode = 'fail'; await p.click(inp); await p.keyboard.type('Gritty'); await p.keyboard.press('Enter'); await p.waitForTimeout(100);
  const t1 = (await tags()).join(); await p.waitForTimeout(600);
  ok('O8 a failed tag save takes it back off', t1 === 'Dreamy,Gritty' && (await tags()).join() === 'Dreamy', { t1, now: await tags() });
  const m = await p.evaluate(async (r) => (await (await fetch('/api/song?fast=1&rel=' + encodeURIComponent(r))).json()).mark, rel);
  ok('O9 the saved tags are what the screen shows', JSON.stringify(m.mood) === '["Dreamy"]', m.mood);
  mode = 'slow'; await p.click('#stpop .st-row[data-kind="mood"] .st-x[data-x="Dreamy"]'); await p.waitForTimeout(1800);
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);

  // song flags (the warp % line): the flag shows before the server answers
  await p.route('**/api/song/flag', slowOrFail);
  const fl = await p.evaluate(() => { const n0 = (S.info.andy_flags || []).length; flagSong([0, 4], 'Fill'); return { n0, n1: (S.info.andy_flags || []).length }; });
  ok('O10 a flag shows at once', fl.n1 === fl.n0 + 1, fl);
  await p.waitForTimeout(1800);
  mode = 'fail'; const fl2 = await p.evaluate(() => { const n0 = S.info.andy_flags.length; flagSong([4, 8], 'Fill'); return { n0, n1: S.info.andy_flags.length }; }); await p.waitForTimeout(600);
  ok('O11 a failed flag goes away again', fl2.n1 === fl2.n0 + 1 && (await p.evaluate(() => S.info.andy_flags.length)) === fl2.n0, fl2);
  mode = 'slow'; await p.route('**/api/song/unflag', slowOrFail); await p.evaluate(() => unflagSong(0)); await p.waitForTimeout(1800);
  ok('O12 no page errors', !errs.length, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
