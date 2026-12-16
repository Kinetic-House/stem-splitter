// UI smoke test for the Home · Learn · Export frame. Run through run.sh (it starts a pretend library on :8771).
// Each check prints PASS/FAIL; any page error fails the run. Exit code = number of failures.
const { chromium } = require('playwright');
const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '/tmp/stemapp-sandbox/shots';
fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
const ok = (name, cond, info) => { results.push([name, !!cond, info]); console.log(`${cond ? 'PASS' : 'FAIL'}  ${name}${info !== undefined ? '  · ' + JSON.stringify(info) : ''}`); };
const api = (p, path, body) => p.evaluate(([path, body]) => fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Stem-App': '1' }, body: JSON.stringify(body || {}) }).then((r) => r.json()), [path, body]);

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1512, height: 900 } });
  const p = await ctx.newPage();
  const errs = [];
  p.on('dialog', (d) => d.accept());
  p.on('pageerror', (e) => errs.push(e.message));
  p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errs.push('console: ' + m.text()); });
  const st = () => p.evaluate(() => ({ tab: S.tab, song: S.song, hint: ((document.querySelector('#rlhint') || {}).innerText || '').split('\n')[0], batch: (S.batch || []).length, pv: !!S.pv }));
  const wait = (ms) => p.waitForTimeout(ms);
  const shot = (n) => p.screenshot({ path: `${SHOTS}/${n}.png` });
  const homeRows = () => p.$$eval('#tray .lrow[data-rel]', (rs) => rs.map((r) => r.dataset.rel));

  // ---- A. first load opens Learn with a question
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await wait(4000);
  let s = await st();
  ok('A1 three tabs on top', (await p.$$('#ttabs .ttab')).length === 3);
  ok('A2 opens on Learn', s.tab === 'learn', s.tab);
  ok('A3 Learn has a song open', !!s.song, s.song);
  ok('A4 the question bubble shows', !!s.hint, s.hint);
  ok('A5 only the open tab has a progress line', await p.$$eval('#ttabs .ttab', (ts) => ts.filter((t) => getComputedStyle(t.querySelector('.tpl')).display !== 'none').map((t) => t.dataset.tab).join()) === 'learn');
  ok('A6 old status line hidden', await p.$eval('#footbar', (e) => getComputedStyle(e).display === 'none'));
  await shot('a-learn');

  const hl = await p.evaluate(() => hookList());
  ok('A7 screen hooks run in their set order (draw: train, frame, rails)', JSON.stringify(hl.draw) === JSON.stringify(['after 10 train', 'after 30 shell', 'after 40 rails']), hl.draw);
  const other = await p.evaluate(() => (S.lib || []).map((d) => d.rel).find((r) => r !== S.song));
  await p.click(`#tray .lrow[data-rel="${other}"] span:nth-of-type(4)`, { force: true }).catch(() => {}); await wait(800);
  ok('A8 Learn stays on its song when another row is clicked', (await st()).song === s.song);
  await p.keyboard.press('Escape'); await wait(800); await p.click('.ttab[data-tab=learn]'); await wait(1500);
  const back = await st();
  ok('A9 Esc then the Learn tab comes back to the same song and question', back.song === s.song && !!back.hint, back);
  // ---- B. answer questions until two songs are set
  const seen = new Set([s.song]); let sets = 0, steps = 0, last = s.song;
  while (steps < 40 && sets < 2) { await p.keyboard.press('Enter'); await wait(900); steps++; s = await st(); if (s.song !== last) { sets++; last = s.song; seen.add(s.song); } }
  ok('B1 Enter walks to the next song (2 songs set)', sets >= 2, { steps, songs: seen.size });
  const lockedNow = await p.evaluate(() => (S.lib || []).filter((d) => d.locked).length);
  ok('B2 set songs carry the Set flag', lockedNow >= 2, lockedNow);
  for (let i = 0; i < 10 && !s.hint; i++) { await wait(500); s = await st(); }  // the next song loads in the background
  ok('B3 the bubble follows to the new song', !!s.hint, s.hint);

  // ---- C. Esc goes Home; Home lists finished songs only
  await p.keyboard.press('Escape'); await wait(1200); s = await st();
  ok('C1 Esc goes Home', s.tab === 'home', s.tab);
  ok('C2 no question bubble outside Learn', !(await p.$('#rlhint')));
  const hr = await homeRows();
  const fin = await p.evaluate((rs) => rs.filter((r) => isFinished(r)).length, hr);
  ok('C3 Home lists only finished songs', hr.length > 0 && fin === hr.length, { rows: hr.length, finished: fin });
  const statFin = await p.$eval('#tstat', (e) => +((e.innerText.match(/(\d+)\s+of\s+\d+\s+set/) || [])[1]));
  ok('C4 "N of M set" matches the Home list', statFin === hr.length, { stat: statFin, rows: hr.length });
  ok('C5 ■ is off while nothing plays', await p.$eval('#ubar [data-sh=stop]', (e) => e.disabled));
  await shot('c-home');

  // ---- D. a click picks (stays Home), Space plays and stops
  await p.click(`#tray .lrow[data-rel="${hr[0]}"] span:nth-of-type(4)`); await wait(600); s = await st();
  ok('D1 a click picks the row and stays Home', s.tab === 'home' && (await p.evaluate(() => S.ubarRel)) === hr[0]);
  await p.keyboard.press(' '); await wait(1200); s = await st();
  ok('D2 Space plays the picked song', s.pv);
  await p.keyboard.press(' '); await wait(500); s = await st();
  ok('D3 Space again stops it', !s.pv);

  // ---- E. double-click opens it in Learn, list scrolled to it
  await p.dblclick(`#tray .lrow[data-rel="${hr[0]}"] span:nth-of-type(4)`); await wait(2000); s = await st();
  ok('E1 double-click opens the song in Learn', s.tab === 'learn' && s.song === hr[0], s);
  ok('E2 the list shows that row', await p.evaluate((r) => { const e = document.querySelector(`#tray .lrow[data-rel="${CSS.escape(r)}"]`); if (!e) return false; const a = e.getBoundingClientRect(), t = document.querySelector('#tray').getBoundingClientRect(); return a.top >= t.top - 2 && a.bottom <= t.bottom + 2; }, hr[0]));

  const v = await p.evaluate(() => ({ filter: S.lfilter, order: S.lorder, asking: railsOn() }));
  ok('E3 Learn keeps its own list order for a finished song', v.filter === 'answer' && v.order === 'answer', v);
  ok('E4 Learn asks nothing about a finished song', !v.asking && !(await p.$('#rlhint .bq')), v);
  // ---- E5-E8 (Andy 00:07-00:18 Dec 16): no locks; the Set tag shows, an edit turns it orange, Enter sets it again
  const tag = () => p.evaluate(() => { const b = document.querySelector('#lockbtn'); return b ? { cls: b.className, txt: b.textContent } : null; });
  let tg = await tag(); const setRel = await p.evaluate(() => S.song);
  ok('E5 a set song shows the green ✓ Set tag (no padlock, no Save button)', !!tg && /\bon\b/.test(tg.cls) && /Set/.test(tg.txt) && !(await p.$('#savebtn')) && !(await p.$('.lkbtn')), tg);
  await p.evaluate(() => { S.edit.parts = partsNow().map((q, i) => (i ? q : Object.assign({}, q, { name: q.name === 'Verse 1' ? 'Chorus 1' : 'Verse 1', by: 'andy' }))); S.dirty = true; updateHdr(); });
  tg = await tag();
  ok('E6 editing a set song turns the tag orange "Set song ↵"', /\bchg\b/.test(tg.cls) && /Set song/.test(tg.txt), tg);
  let saved = null; const onReq = (r) => { if (r.method() === 'POST' && /\/api\/song\/save$/.test(r.url())) saved = JSON.parse(r.postData() || '{}'); }; p.on('request', onReq);
  await p.focus('#cv').catch(() => {}); await p.keyboard.press('Enter'); await wait(2500); p.off('request', onReq);
  const stillSet = await p.evaluate((r) => !!((S.lib || []).find((d) => d.rel === r) || {}).locked, setRel);
  ok('E7 Enter saves the edit and the song stays Set', !!saved && saved.rel === setRel && !!(saved.edit || {}).parts && !saved.edit.draft && stillSet, { saved: !!saved, stillSet });
  // ---- F. Export: add all, server keeps the batch, export empties it
  await p.click('.ttab[data-tab=export]'); await wait(1500); s = await st();
  ok('F1 Export tab opens', s.tab === 'export');
  const dropTxt = await p.$eval('#xbatch', (e) => e.innerText).catch(() => '');
  const ready = await p.evaluate(() => exportRels().length);
  ok('F2 drop zone count = songs ready to export', new RegExp(`\\b${ready} confirmed`).test(dropTxt), { dropTxt, ready });
  if (ready) await p.click('[data-sh=addall]'); await wait(1200); s = await st();
  ok('F3 Add all fills the batch', s.batch === ready, { batch: s.batch, ready });
  const srv = await api(p, '/api/export-batch', {});
  ok('F4 the server has the same batch', (srv.rels || []).length === s.batch, srv.rels && srv.rels.length);
  await p.reload(); await wait(3500); s = await st();
  ok('F5 after a reload: still on Export with the batch', s.tab === 'export' && s.batch === ready, s);
  await shot('f-export');
  const goBtn = await p.$('#tstat [data-sh=export]');
  ok('F6 Export button is on', goBtn && !(await goBtn.isDisabled()));
  if (goBtn) { await goBtn.click(); for (let i = 0; i < 40; i++) { await wait(1000); if (!(await p.evaluate(() => S.job && S.job.running))) break; } }
  await p.evaluate(() => refreshTray()); await wait(1500); s = await st();
  ok('F7 exported songs left the batch', s.batch === 0, s.batch);

  // ---- G. Learn again: no stuck state, nothing thrown anywhere
  await p.click('.ttab[data-tab=learn]'); await wait(2000); s = await st();
  ok('G1 Learn opens a song or says all learned', !!s.song || !!(await p.$('#ldone')), s);
  const agree = await p.evaluate(() => { const c = statusCounts(); return { learned: [c.learned, learnCounts().done], toExport: [c.toExport, exportRels().length], homeRows: [c.finished, libShown.call ? (S.tab = 'home', libShown().length) : -1] }; });
  await p.evaluate(() => { S.tab = 'learn'; });
  ok('G2 every count agrees (Learn ring, Export, Home list)', Object.values(agree).every(([a, b]) => a === b), agree);
  ok('G3 no page errors', errs.length === 0, errs.slice(0, 5));
  await shot('g-learn');
  await b.close();
  const bad = results.filter((r) => !r[1]).length;
  console.log(`\n${results.length - bad}/${results.length} passed`);
  process.exit(bad);
})().catch((e) => { console.error('CRASH', e); process.exit(99); });
