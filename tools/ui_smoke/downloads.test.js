// Downloads | Library | Exports (Andy's grill Dec 23): downloads file themselves, the tree lists each song's step, a song
// with no genre waits for his right-click pick, Lab opens from ⋯, the Library lists only songs heard by md_beat_this.
// Usage: node tools/ui_smoke/downloads.test.js http://localhost:8771/ [shots dir]   (run.sh seeds seed_downloads.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const tabs = await p.$$eval('#rphd [data-rp]', (bs) => bs.map((x) => x.textContent.trim()).join('|'));
  ok('W1 three word tabs: Downloads | Library | Exports', tabs === 'Downloads|Library|Exports', tabs);
  await p.click('#rphd [data-rp=downloads]'); await p.waitForTimeout(2500);
  await p.click('#dlview [data-dlfold="R&B"]'); await p.waitForTimeout(150); await p.click('#dlview [data-dlfold="R&B/New R&B"]'); await p.waitForTimeout(150);  // older folders start folded
  const t = await p.evaluate(() => ({ rows: [...document.querySelectorAll('#dlview .dlrow')].map((r) => r.textContent.replace(/\s+/g, ' ').trim()), tray: getComputedStyle(document.querySelector('#tray')).display }));
  const has = (s) => t.rows.some((r) => r.includes(s));
  ok('W2 the tree shows Still downloading, Needs a genre and the filed Era › Genre folders', has('Still downloading') && has('Needs a genre') && has("70's") && has('Soul') && t.tray === 'none', t);
  ok('W3 filed songs show their step (Renamed and filed); the older song waits for "scan"', has('Marvin Gaye - Inner City Blues') && has('Renamed and filed') && has('waiting for your'), t.rows);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/downloads.png` });
  const side = await p.$$eval('#rptop [data-dlstep]', (bs) => bs.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  ok('W4 the left panel counts each step', side.some((s) => /^Renamed and filed\s*3/.test(s)) && side.some((s) => /^Needs a genre\s*1/.test(s)), side);
  await p.click('#rptop [data-dlstep=renamed]'); await p.waitForTimeout(300);
  const only = await p.$$eval('#dlview .dlrow.song', (rs) => rs.length);
  ok('W5 clicking a step shows only those songs', only === 3, only);
  await p.click('#rptop [data-dlstep=""]'); await p.waitForTimeout(300);
  await p.click('#dlview .dlrow.song'); await p.waitForTimeout(2500);
  const open = await p.evaluate(() => S.song);
  ok('W6 clicking a song opens it below', /^70's\//.test(open || ''), open);
  await p.click('#dlview .dlrow.needs', { button: 'right' }); await p.waitForTimeout(300);
  const menu = await p.$$eval('#ctx button', (bs) => bs.map((x) => x.textContent.trim()));
  ok('W7 right-click on a song with no genre offers the six genres', ['Soul', 'R&B', 'Pop', 'Rock', 'Electronic', 'Hip Hop'].every((g) => menu.includes(g)), menu);
  await p.click('#ctx button:has-text("Rock")'); await p.waitForTimeout(3000); await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(800);
  const after = await p.evaluate(() => ({ needs: (S.dl.needs || []).length, rock: (S.dl.songs || []).some((s) => s.rel.startsWith("70's/Rock/Zzyzx")) }));
  ok('W8 his pick files it at once (70\'s › Rock)', after.needs === 0 && after.rock, after);
  await p.click('#rphd [data-rp=home]'); await p.waitForTimeout(2000);
  const lib = await p.evaluate(() => (S.lib || []).map((d) => d.rel));
  ok('W9 the Library lists only songs heard by md_beat_this (not the new or older ones)', lib.length === 5 && !lib.some((r) => r.includes('When I Think Of You') || r.startsWith("70's")), lib);
  await p.click('#rppref'); await p.waitForTimeout(300); await p.click('#ctx button:has-text("Lab")'); await p.waitForTimeout(1500);
  const lab = await p.evaluate(() => ({ panel: S.panel, tabs: [...document.querySelectorAll('#rphd [data-rp]')].map((x) => x.textContent.trim()).join('|') }));
  ok('W10 Lab opens from the ⋯ menu and shows as a fourth tab while open', lab.panel === 'tests' && lab.tabs === 'Downloads|Library|Exports|Lab', lab);
  // Andy 04:24 Dec 23: with filing off, Downloaded lists what Soulseek finished, in its own folders
  await p.evaluate(() => setTab('downloads')); await p.waitForTimeout(800);
  await p.click('#rppref'); await p.waitForTimeout(300); await p.click('#ctx button:has-text("File downloads by themselves")'); await p.waitForTimeout(600);
  const fs = require('fs'), path = require('path'), done = await p.evaluate(() => S.dl.complete);
  const f = path.join(done, 'newuser', 'Al Green - Call Me (1973)', '01 - Call Me.flac'); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, Buffer.alloc(2000));
  const old = new Date(Date.now() - 120000); fs.utimesSync(f, old, old);
  await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(16000); await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(800);
  const off = await p.evaluate(() => ({ auto: S.dl.auto, got: (S.dl.got || []).map((g) => g.rel), side: $('.dlside').textContent }));
  await p.click('[data-dlfold="#got/newuser"]'); await p.waitForTimeout(300); await p.click('[data-dlfold="#got/newuser/Al Green - Call Me (1973)"]'); await p.waitForTimeout(300);
  const row = await p.evaluate(() => [...document.querySelectorAll('#dlview .dlrow')].map((r) => r.textContent).find((t) => t.includes('Call Me') && t.includes('Downloaded')) || '');
  ok('W12 filing off: a finished Soulseek file shows under Downloaded in Soulseek, in its folders, and stays put', off.auto === false && off.got.includes('newuser/Al Green - Call Me (1973)/01 - Call Me.flac') && /Filing is off/.test(off.side) && row && fs.existsSync(f), { off, row });
  await p.screenshot({ path: '/tmp/shots/downloads-off.png' });
  ok('W11 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} downloads checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
