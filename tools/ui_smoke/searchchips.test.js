// Search chips + Filters (Andy's grill Dec 25 2026, thread "Make song search robust and extensive", ADR 0096, DESIGN.md §38).
// Usage: node tools/ui_smoke/searchchips.test.js http://localhost:8771/ [shots dir]   (VW/VH change the window, default his M1 1440x780)
const { chromium } = require('playwright'); const fake = require('./search_fakelib.js');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage();
  const errs = []; p.on('pageerror', (e) => errs.push(e.message)); let fail = 0;
  const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.evaluate((L) => { S.lib = L; S.libMapOf = null; renderTray(); }, fake()); await p.waitForTimeout(300);
  const shown = () => p.evaluate(() => libShown().map((d) => d.title));
  const chips = () => p.$$eval('#lschips .lschip', (a) => a.map((e) => e.innerText.replace(/\s*✕$/, '').replace(/\s+/g, ' ').trim()));
  const clear = async () => { await p.click('#lsx').catch(() => {}); await p.evaluate(() => { const q = $('#lsq'); q.value = ''; S.lchips = []; srChanged(); }); };
  const type = async (t) => { await p.click('#lsq'); await p.keyboard.type(t, { delay: 5 }); await p.waitForTimeout(250); };
  // 1 words turn into chips
  await type('funk horns 90 ');
  ok('C1 "funk horns 90 " -> chips Funk, Instrument Horns, Tempo 88–92', JSON.stringify(await chips()) === JSON.stringify(['Funk', 'Instrument Horns', 'Tempo 88–92']), await chips());
  ok('C2 ...and finds the funk songs with horns at 88-92', JSON.stringify((await shown()).sort()) === JSON.stringify(['Fire', 'Funky President', 'Pusherman', 'The Payback']), await shown());
  ok('C3 the box text is empty once its words became chips', (await p.inputValue('#lsq')) === '', await p.inputValue('#lsq'));
  if (SHOTS) await p.screenshot({ path: SHOTS + '/search-chips.png', clip: { x: 0, y: 0, width: +(process.env.VW || 1440), height: 300 } });
  await p.keyboard.press('Backspace'); await p.waitForTimeout(200);
  ok('C4 Backspace in an empty box removes the last chip', JSON.stringify(await chips()) === JSON.stringify(['Funk', 'Instrument Horns']), await chips());
  await p.click('#lschips .lschip button[data-chipx="0"]'); await p.waitForTimeout(200);
  ok('C5 a chip\'s ✕ removes it', JSON.stringify(await chips()) === JSON.stringify(['Instrument Horns']), await chips());
  await clear();
  // 2 tempo
  await type('90-100 '); ok('T1 "90-100" = Tempo 90–100', JSON.stringify(await chips()) === JSON.stringify(['Tempo 90–100']), await chips());
  ok('T2 only songs 90..100 BPM', (await p.evaluate(() => libShown().every((d) => d.bpm >= 90 && d.bpm <= 100))) && (await shown()).length === 9, await shown());
  await clear(); await type('90'); ok('T3 "90" still being typed already finds 88-92 (and titles with 90)', (await shown()).length === 8, await shown());
  await clear();
  // 3 keys
  await type('Am '); ok('K1 "Am" -> Key Am · C chip', JSON.stringify(await chips()) === JSON.stringify(['Key Am · C']), await chips());
  ok('K2 finds A minor and C major songs', JSON.stringify(await p.evaluate(() => [...new Set(libShown().map((d) => d.key))].sort())) === '["Am","C"]', await shown());
  await clear(); await type('Bbm'); ok('K3 "Bbm" finds A#m / Bbm songs (and their relative Db)', (await p.evaluate(() => libShown().map((d) => d.key))).every((k) => ['Bbm', 'A#m', 'Db', 'C#'].includes(k)) && (await shown()).length >= 3, await shown());
  await clear(); await type('am '); ok('K4 lower-case "am" stays a word (no Key chip)', (await chips()).length === 0, await chips());
  await clear();
  // 4 forgiving
  for (const [q, want] of [['dangelo', ['Brown Sugar']], ['marvn', ['Inner City Blues', "Let's Get It On", 'I Heard It Through the Grapevine']], ['kool and the gang', ['Jungle Boogie']], ['grapvine', ['I Heard It Through the Grapevine']], ['innervisions', ['Higher Ground']], ['1973', null], ['pete rock & cl smooth', ['They Reminisce Over You']]]) {
    await p.evaluate((q) => { $('#lsq').value = q; S.lchips = []; srChanged(); }, q); await p.waitForTimeout(150); const s = await shown();
    ok(`F "${q}" finds ${want ? want.join(', ') : 'the 1973 albums'}`, want ? JSON.stringify(s.sort()) === JSON.stringify(want.slice().sort()) : s.length === 4, s); }
  await clear();
  // 5 leave out
  await type('-horns '); ok('N1 "-horns" -> a Not Horns chip', JSON.stringify(await chips()) === JSON.stringify(['Not Horns']), await chips());
  ok('N2 no song with horns is left', await p.evaluate(() => libShown().length > 0 && libShown().every((d) => !d.inst.includes('Horns'))), await shown());
  await clear(); await type('no diggity'); ok('N3 "no" is a plain word (no Not chip)', (await chips()).length === 0, await chips());
  await clear();
  // 6 Esc
  await type('funk soul'); await p.keyboard.press('Escape'); ok('E1 Esc clears the words', (await p.inputValue('#lsq')) === '');
  // 7 Filters
  await clear(); await p.click('#lsf'); await p.waitForTimeout(250);
  const box = await p.evaluate(() => { const f = $('#lsfbox'), b = f.getBoundingClientRect(), s = $('#lsearch').getBoundingClientRect(); return { open: !f.hidden, mid: (b.left + b.right) / 2 - (s.left + s.right) / 2, below: b.top - s.bottom, groups: [...f.querySelectorAll('[data-sfg]')].map((e) => e.dataset.sfg), h: b.height, on: $('#lsf').classList.contains('on') }; });
  ok('P1 the Filters icon opens one box centred under the search bar', box.open && Math.abs(box.mid) <= 1 && box.below >= 2 && box.below <= 10 && box.on, box);
  ok('P2 groups: Genre, Era, Key, Tempo, Drums, Instrument, Vocals, Mood, Version', box.groups.join() === 'Genre,Era,Key,Tempo,Drums,Instrument,Vocals,Mood,Version', box.groups);
  await p.click('[data-sfg="Instrument"]'); await p.waitForTimeout(150);
  const h2 = await p.evaluate(() => $('#lsfbox').getBoundingClientRect().height), sc = await p.evaluate(() => { const v = $('#lsfbox .sfvals'); return v.scrollHeight > v.clientHeight; });
  ok('P3 the box keeps its size and the long tag list scrolls inside', Math.abs(h2 - box.h) < 1 && sc, { h2, h: box.h, sc });
  await p.click('[data-sfv="Horns"]'); await p.waitForTimeout(200);
  ok('P4 clicking a tag adds its chip and lights it', JSON.stringify(await chips()) === JSON.stringify(['Instrument Horns']) && await p.$eval('[data-sfv="Horns"]', (e) => e.classList.contains('on')), await chips());
  ok('P5 the group shows what\'s picked', /Horns/.test(await p.$eval('[data-sfg="Instrument"] em', (e) => e.textContent)));
  if (SHOTS) await p.screenshot({ path: SHOTS + '/search-filters.png', clip: { x: 0, y: 0, width: +(process.env.VW || 1440), height: 420 } });
  await p.click('[data-sfv="Horns"]'); await p.waitForTimeout(150); ok('P6 clicking it again takes it off', (await chips()).length === 0, await chips());
  await p.mouse.click(200, 600); await p.waitForTimeout(150); ok('P7 clicking away closes the box', await p.$eval('#lsfbox', (e) => e.hidden));
  // 8 # suggestions
  await clear(); await type('#clav'); const sug = await p.$$eval('#lsfbox [data-sug] span', (a) => a.map((e) => e.textContent));
  ok('H1 "#clav" suggests Clavinet', sug[0] === 'Clavinet', sug); await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok('H2 Enter makes the chip and closes the list', JSON.stringify(await chips()) === JSON.stringify(['Instrument Clavinet']) && await p.$eval('#lsfbox', (e) => e.hidden), await chips());
  await clear();
  // 9 Downloads / Exports rows use the same matcher
  const dl = await p.evaluate(() => { S.lchips = [{ g: 'Tempo', lo: 88, hi: 92 }]; S.lq = 'dangelo'; const d = S.lib.find((x) => x.title === 'Brown Sugar'); const r = [srMatch(d, { rel: d.rel, texts: ['Downloaded'] }), srMatch(null, { rel: "90's/R&B/D'Angelo - Brown Sugar (1995)/x.flac", texts: ["D'Angelo", 'Brown Sugar'] })]; S.lchips = []; S.lq = ''; return r; });
  ok('D1 a Downloads/Exports row matches like a Library row (no tempo for a song not in the Library)', dl[0] === true && dl[1] === false, dl);
  // 10 speed: 5,000 songs
  const ms = await p.evaluate(() => { const L = []; for (let i = 0; i < 5000; i++) L.push(Object.assign({}, S.lib[i % S.lib.length], { rel: S.lib[i % S.lib.length].rel + i })); S.lib = L; S.libMapOf = null;
    S.lq = 'marvn'; S.lchips = [{ g: 'Tempo', lo: 80, hi: 120 }]; let t = performance.now(); libShown(); const first = performance.now() - t; t = performance.now(); libShown(); const again = performance.now() - t; S.lq = ''; S.lchips = []; return { first, again }; });
  ok('S1 5,000 songs: a typo search takes under 150 ms the first time, under 60 ms after', ms.first < 150 && ms.again < 60, ms);
  ok('no page errors', errs.length === 0, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
