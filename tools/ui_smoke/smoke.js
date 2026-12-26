// UI smoke test for the frame (Andy 2026-12-16 v21: right panel Home | Export + lightbulb, song rack pads). Run through run.sh (it starts a pretend library on :8771).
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
  const ctx = await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } });
  const p = await ctx.newPage();
  const errs = [];
  p.on('dialog', (d) => d.accept());
  p.on('pageerror', (e) => errs.push(e.message));
  p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errs.push('console: ' + m.text()); });
  const st = () => p.evaluate(() => ({ tab: S.tab, song: S.song, hint: ((document.querySelector('#rlhint') || {}).innerText || '').split('\n')[0], batch: (S.batch || []).length, pv: !!S.pv }));
  const wait = (ms) => p.waitForTimeout(ms);
  const shot = (n) => p.screenshot({ path: `${SHOTS}/${n}.png` });
  const homeRows = () => p.$$eval('#tray .lrow[data-rel]', (rs) => rs.map((r) => r.dataset.rel));

  // ---- A. first load opens Home; the lightbulb starts Learn with a question
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await wait(4000);
  await p.evaluate(() => { HAND_SCAN_FIRST = false; });  // these checks walk the from-scratch Check (scandone.test.js covers test songs that open with Scan done); the old hum-only Tonal stems never had hits, so this path never ran here
  let s = await st();
  ok('A1 left panel: Downloads | Library | Exports icon tabs (word on hover, Andy Dec 24; Lab in ⋯) + one orange button, no tabs on top', (await p.$$eval('#rphd [data-rp]', (b) => b.map((x) => x.getAttribute('aria-label') + (x.querySelector('svg') && !x.textContent.trim() ? '' : '?')).join('|'))) === 'Downloads|Library|Exports' && !!(await p.$('#rpgo')) && (await p.$$('#ttabs .ttab')).length === 0);
  ok('T0 the main button sits top right on Home, in the top bar (Andy\'s grill Dec 24)', await p.$eval('#rpgo', (e) => !e.hidden && !!e.closest('#topbar')));
  ok('A2 opens on Home', s.tab === 'home', s.tab);
  await shot('a-home');
  await p.evaluate(() => setTab('tests'));  /* Lab opens from the health pop-up's Lab button (Andy Dec 24) */ await wait(1200);
  await p.evaluate(() => { hlShow(); S.hlView = 'lab'; S.hlStep = null; $('#hlpanel').dataset.h = ''; hlRender(); }); await wait(300);
  ok('T1 Lab: the main button says Check next test song; no Check button in the test box (Andy\'s card 06:33 Dec 24)', await p.evaluate(() => document.getElementById('rpgo').textContent === 'Check next test song' && !document.querySelector('#rptop .tcheck')));
  const lab = await p.evaluate(() => ({ btns: document.querySelectorAll('#hlpanel .tcheck').length, big: !!document.querySelector('#hlpanel .tbig'), sub: (document.querySelector('#hlpanel .tsub') || {}).textContent, sc: !!document.querySelector('#hlpanel .tscores'), teach: !!document.querySelector('#hlpanel .tlabrow .tteach'), idle: document.getElementById('rpstrip').hidden, live: /goes to Live/.test(document.querySelector('#hlpanel').textContent), left: !!document.querySelector('#rptop .tnew') }));
  await p.evaluate(() => hlHide(true));
  ok('A1b Lab (in the health pop-up, none on the left): ONE Check (the main button, one count, test songs first), no Teach Scan (Andy 02:10 Dec 21), no Scores page button (Andy 04:13 Dec 20), quiet strip (Andy 23:32-23:33 Dec 18)', lab.btns === 0 && lab.big && !!lab.sub && !lab.sc && !lab.teach && lab.idle && !lab.live && !lab.left, lab);
  await p.click('#rpgo'); await wait(3000); s = await st();
  ok('A3 the lightbulb starts Learn with a song open', s.tab === 'learn' && !!s.song, s);
  ok('A4 the question bubble shows', !!s.hint, s.hint);
  ok('A5 the main button says Stop checking while checking', await p.$eval('#rpgo', (e) => /^Stop checking/.test(e.textContent) && !e.disabled));
  ok('A6 the status footer runs the full width of the window, under everything (Andy 23:44 Dec 17)', await p.$eval('#footbar', (e) => { const r = e.getBoundingClientRect(); return getComputedStyle(e).display !== 'none' && r.left === 0 && Math.abs(r.width - innerWidth) < 1 && Math.abs(r.bottom - innerHeight) < 1; }));
  ok('A6b a song note sits over the waveform; an app note goes in the footer', await p.evaluate(() => { toast('x', 1000, 'tip'); status('y'); const t = document.querySelector('#toast'); return t.style.display === 'block' && t.querySelector('.tip') && document.querySelector('#statusmsg').textContent === 'y'; }));
  await shot('a-learn');
  ok('P1 in Learn, volume, metronome, Play/Stop and the bar count are not dimmed', await p.evaluate(() => ['#lvvol', '#lvmet', '#trslot', '#barctr'].every((q) => { const e = document.querySelector('#sbmid > ' + q); return !e || getComputedStyle(e).opacity === '1'; })));
  // ---- M. Audit Dec 16: a Learn song nobody touched shows no "1 change" tag (the Scores page and its Esc went Dec 20)
  { const fresh = await p.evaluate(() => ({ dirty: !!S.dirty, tag: ($('#lockbtn') || {}).textContent || '' }));
    ok('M1 a fresh Learn song has no change tag', !fresh.dirty && !/change/.test(fresh.tag), fresh); }

  const hl = await p.evaluate(() => hookList());
  ok('A7 screen hooks run in their set order (draw: train, frame, rails, results, play line)', JSON.stringify(hl.draw) === JSON.stringify(['after 10 train', 'after 30 shell', 'after 40 rails', 'after 50 results', 'after 99 playline']), hl.draw);
  const other = await p.evaluate(() => (S.lib || []).map((d) => d.rel).find((r) => r !== S.song));
  await p.click(`#tray .lrow[data-rel="${other}"] .c-song`, { force: true }).catch(() => {}); await wait(800);
  ok('A8 another library row opens when clicked in Learn (Andy Dec 19: rows stay clickable)', (await st()).song === other);
  await p.evaluate((r) => openSong(r, false, true), s.song); await wait(1500);  // back to the Learn song for the steps below
  const n0 = await p.evaluate(() => ((S.info && S.info.mark && S.info.mark.parts) || []).length);
  await p.keyboard.press('Escape'); await wait(800);
  { const n = await p.evaluate(() => partsNow().length); ok('M3 Esc before any tap keeps the app\'s parts', n === n0, { n0, n }); }
  await p.click('#rpgo'); await wait(1500);
  const back = await st();
  ok('A9 Esc then the lightbulb comes back to the same song and question', back.song === s.song && !!back.hint, back);
  // ---- B. answer questions until two songs are set
  const seen = new Set([s.song]); let sets = 0, steps = 0, last = s.song;
  const handStep = () => p.evaluate(() => { if (!handOn()) return 'Enter'; if ($('#offask')) return 's'; if (!S.hand.bpm) handSetTempo(100); return 'Enter'; });  // Check by hand (Andy Dec 20): tap first; Next asks once about off-grid bars
  const fakeSave = (r) => r.fulfill({ json: { ok: true } });  // the sandbox can't write his markers (no asdtool); the walk is what's tested
  await p.route('**/api/song/save', fakeSave);
  while (steps < 40 && sets < 2) { await p.keyboard.press(await handStep()); await wait(900); steps++; s = await st(); if (s.song !== last) { sets++; last = s.song; seen.add(s.song); } }
  await p.unroute('**/api/song/save', fakeSave);
  ok('B1 Enter walks to the next song (2 songs set)', sets >= 2, { steps, songs: seen.size });
  const lockedNow = await p.evaluate(() => (S.lib || []).filter((d) => d.locked).length);
  ok('B2 set songs carry the Set flag', lockedNow >= 2, lockedNow);
  for (let i = 0; i < 10 && !s.hint; i++) { await wait(500); s = await st(); }  // the next song loads in the background
  ok('B3 the bubble follows to the new song', !!s.hint, s.hint);

  // ---- C. Esc goes Home; Home lists the whole folder; volume + metronome sit in the song bar
  await p.keyboard.press('Escape'); await wait(1200); s = await st();
  ok('C1 Esc goes back to Tests (where the lightbulb is)', s.tab === 'tests', s.tab);
  await p.click('#rphd [data-rp=home]'); await wait(1200); s = await st();
  ok('C2 no question bubble outside Learn', !(await p.$('#rlhint')));
  const hr = await homeRows(), nLib = await p.evaluate(() => (S.lib || []).length);
  ok('C3 Home lists the whole folder', hr.length > 0 && hr.length === nLib, { rows: hr.length, lib: nLib });
  const treeSet = await p.$eval('#rptop .rptr .st', (e) => +e.textContent.replace(/\D/g, '')), fin = await p.evaluate(() => statusCounts().finished);
  ok('C4 the folder tree\'s "N set" matches', treeSet === fin, { tree: treeSet, finished: fin });
  ok('C5 volume and metronome sit in the song bar, left of play', await p.evaluate(() => { const v = document.querySelector('#songbar #volbtn'), m = document.querySelector('#songbar #metbtn'), pl = document.querySelector('#songbar #playbtn'); return !!(v && m && pl) && v.getBoundingClientRect().left < pl.getBoundingClientRect().left; }));
  ok('C6 the stem column is on the waveform\'s right edge, only its coloured lines until hovered', await p.evaluate(() => (() => { const s = document.querySelector('#stemcol').getBoundingClientRect(), c = document.querySelector('#cv').getBoundingClientRect(); return Math.abs(s.right - c.right) < 2 && s.width < 10 && s.top > c.top; })()));
  ok('C6b mirrored: Home/Tests/Export + pads on the left, list + waveform on the right', await p.evaluate(() => document.querySelector('#rpanel').getBoundingClientRect().right <= document.querySelector('#lcol').getBoundingClientRect().left + 1));
  await shot('c-home');
  { const L = await p.evaluate(() => ({ heads: [...document.querySelectorAll('#tray .lgh')].map((h) => h.dataset.head), hd: [...document.querySelectorAll('#tray .lhead > span')].map((x) => x.textContent.trim()).filter(Boolean),
      song: (document.querySelector('#tray .lrow[data-rel] .c-song') || {}).textContent || '' }));
    ok('W1 the song list is one flat list (no stage headings), Status first, then Song · Artist, then the tags (BPM before Key), no Start, Tags, Era or Vocals', L.heads.length === 0 && L.hd[0] === 'Status' && L.hd.indexOf('Song · Artist') < L.hd.indexOf('BPM') && L.hd.indexOf('BPM') < L.hd.indexOf('Key') && !L.hd.some((h) => /^(Start|Tags|Era|Vocals)/.test(h)) && / · /.test(L.song), L); }

  // ---- D. a click opens the song in the waveform below (stays Home), Space plays and stops
  await p.click(`#tray .lrow[data-rel="${hr[0]}"] .c-song`); await wait(2000); s = await st();
  ok('D1 a click opens the song below and stays Home', s.tab === 'home' && s.song === hr[0], s);
  await p.keyboard.press(' '); await wait(800);
  ok('D2 Space plays it', await p.evaluate(() => S.playing));
  await p.keyboard.press(' '); await wait(500);
  ok('D3 Space again stops it', !(await p.evaluate(() => S.playing)));
  { // Andy 23:08 Dec 19: Warp off plays the song as recorded; turning it off while playing must not restart playback on every frame
    await p.keyboard.press(' '); await wait(800); const t0 = await p.evaluate(() => playTok); await p.evaluate(() => toggleWarp()); await wait(1000);
    const w = await p.evaluate(() => ({ n: playTok, playing: S.playing, off: S.warpOff, gone: !document.getElementById('warpbtn') && !document.getElementById('handbtn') }));
    await p.keyboard.press(' '); await wait(300); await p.evaluate(() => toggleWarp()); await wait(300);
    ok('D3b Warp off while playing (no Warp / By hand buttons) plays on (one restart, not one per frame)', w.playing && w.off && w.gone && w.n - t0 <= 2, { restarts: w.n - t0, ...w }); }

  // ---- R. the song rack
  ok('R1 16 square pads', await p.$$eval('#rpbot .rkpad', (ps) => ps.length === 16 && ps.every((e) => Math.abs(e.offsetWidth - e.offsetHeight) <= 1)));
  const bottom = await p.$$eval('#rpbot .rkpad', (ps) => ps.slice(12).map((e) => e.textContent.trim()));
  ok('R2 default bottom row: Intro, Verse, Pre, Chorus', bottom.join() === 'Intro,Verse,Pre,Chorus' || bottom.every((t, k) => t.startsWith(['Intro', 'Verse', 'Pre', 'Chorus'][k])), bottom);
  { const pt = await p.$('#partsband .pt:not(.blank)'); const bb = await pt.boundingBox(); const pb = await (await p.$('#rpbot .rkpad[data-pad="12"]')).boundingBox();
    const lb = await p.evaluate(() => partLabels(partsNow()).find(Boolean));
    await p.mouse.move(bb.x + 20, bb.y + 8); await p.mouse.down(); await p.mouse.move(bb.x + 40, bb.y + 8, { steps: 3 }); await p.mouse.move(pb.x + pb.width / 2, pb.y + pb.height / 2, { steps: 10 }); await p.mouse.up(); await wait(900);
    const r = await api(p, '/api/rack', { rel: hr[0] });
    ok('R3 dragging a part onto a pad puts it there (saved)', r.own && (r.rack.pads[12] || []).includes(lb), { lb, pad: r.rack.pads[12] }); }
  { const pb = await (await p.$('#rpbot .rkpad:not(.off):not(.miss)')).boundingBox(); await p.mouse.click(pb.x + 20, pb.y + 20); await wait(500);
    const on = await p.evaluate(() => S.playing); await wait(300); const still = await p.evaluate(() => S.playing);
    await p.mouse.click(pb.x + 20, pb.y + 20); await wait(300); const off = !(await p.evaluate(() => S.playing));
    ok('R4 clicking a pad plays its part, clicking it again stops', on && still && off, { on, still, off }); }
  { await p.keyboard.press('Escape'); await p.click('#stemcol .stem[data-clip="ton"]'); await wait(6000);
    const n = await p.$$eval('#partsband .sb', (e) => e.length), pts = await p.$$eval('#partsband .pt', (e) => e.length), warp = await p.evaluate(() => !!S.warp);
    await shot('k-tonal-bar');
    ok('C7 with Tonal picked the parts bar shows chord blocks instead of part names', !warp || (n > 0 && pts === 0), { n, pts, warp });
    for (const st of ['drm', 'vox']) { await p.click(`#stemcol .stem[data-clip="${st}"]`); await wait(6000);
      const r = await p.evaluate((st) => ({ n: document.querySelectorAll('#partsband .sb').length, pts: document.querySelectorAll('#partsband .pt').length, d: SB[st] && SB[st].rel === S.song }), st);
      await shot('k-lane-' + st); ok(`C9 the Lane loads for ${st} (blocks or none, never part names)`, !warp || (r.d && r.pts === 0), r); }
    await p.click('#stemcol .stem[data-clip="ful"]'); await wait(400);
    ok('C8 back on Full the parts bar shows the parts', !warp || (await p.$$eval('#partsband .sb', (e) => e.length)) === 0); }
  await p.click('#stemcol .stem[data-clip="drm"]', { button: 'right' }); await wait(300);
  ok('R5 right-click a stem icon: Volume, High-pass, Warp, Play, Priority', (await p.$$('#rkstem [data-rs]')).length === 5);
  await shot('r-stem');
  await p.check('#rkstem [data-rs="prio"]'); await wait(800);
  { const r = await api(p, '/api/rack', { rel: hr[0] }); ok('R6 Priority stem is saved with the song\'s rack', r.rack.stems.drm.prio === true); }
  await p.keyboard.press('Escape'); await wait(200);
  ok('R7 no This song | Default buttons on the pads (Andy Dec 17)', !(await p.$('#rpbot [data-rkv]')) && await p.$$eval('#rpbot .rkpad', (ps) => ps.length === 16));
  await shot('r-rack');

  // ---- E. opening a finished song in Learn asks nothing
  // the library now groups rows by stage (To learn first, Dec 16), so pick a finished song by its status
  const finRel = (await p.evaluate(() => (S.lib || []).map((d) => d.rel).find((r) => songStatus(r).finished))) || hr[0];
  await p.evaluate((r) => openInLearn(r), finRel); await wait(2000); s = await st();
  ok('E1 a finished song opens in Learn', s.tab === 'learn' && s.song === finRel, s);
  ok('E2 the list shows that row', await p.evaluate((r) => { const e = document.querySelector(`#tray .lrow[data-rel="${CSS.escape(r)}"]`); if (!e) return false; const a = e.getBoundingClientRect(), t = document.querySelector('#tray').getBoundingClientRect(); return a.top >= t.top - 2 && a.bottom <= t.bottom + 2; }, finRel));

  const v = await p.evaluate(() => ({ filter: S.lfilter, order: S.lorder, asking: railsOn() }));
  ok('E3 Learn keeps its own list order for a finished song', v.filter === 'answer' && v.order === 'answer', v);
  ok('E4 Learn asks nothing about a finished song', !v.asking && !(await p.$('#rlhint .bq')), v);
  // ---- E5-E8 (Andy 00:07-00:18 Dec 16): no locks; the Set tag shows, an edit turns it orange, Enter sets it again
  const tag = () => p.evaluate(() => { const b = document.querySelector('#lockbtn'); return b ? { cls: b.className, txt: b.textContent, aria: b.getAttribute('aria-label') || '' } : null; });
  let tg = await tag(); const setRel = await p.evaluate(() => S.song);
  ok('E5 a set song shows the yellow Set lock (Andy 22:08 Dec 16; no Save button)', !!tg && /\bon\b/.test(tg.cls) && /\blk\b/.test(tg.cls) && /Set/.test(tg.aria) && !(await p.$('#savebtn')) && !(await p.$('.lkbtn')), tg);
  await p.evaluate(() => { S.edit.parts = partsNow().map((q, i) => (i ? q : Object.assign({}, q, { name: q.name === 'Verse' ? 'Chorus' : 'Verse', by: 'andy' }))); S.dirty = true; updateHdr(); });
  tg = await tag();
  const tgi = await p.evaluate(() => { const b = document.getElementById('lockbtn'); return { svg: !!b.querySelector('svg'), title: b.title }; });
  ok('E6 editing a set song turns the tag into one orange save icon, hover lists the change', /\bchg\b/.test(tg.cls) && tgi.svg && /Set song/.test(tgi.title) && /• /.test(tgi.title), { tg, tgi });
  let saved = null; const onReq = (r) => { if (r.method() === 'POST' && /\/api\/song\/save$/.test(r.url())) saved = JSON.parse(r.postData() || '{}'); }; p.on('request', onReq);
  await p.focus('#cv').catch(() => {}); await p.keyboard.press('Enter'); await wait(2500); p.off('request', onReq);
  const stillSet = await p.evaluate((r) => !!((S.lib || []).find((d) => d.rel === r) || {}).locked, setRel);
  ok('E7 Enter saves the edit and the song stays Set', !!saved && saved.rel === setRel && !!(saved.edit || {}).parts && !saved.edit.draft && stillSet, { saved: !!saved, stillSet });
  // ---- F. Export (Andy 02:56 Dec 18): Set sends the song to Live; the tab lists what went, with Undo last
  await p.click('#rphd [data-rp=export]'); await wait(1500); s = await st();
  ok('F1 Export opens on the Sent to Live list (no tray)', s.tab === 'export' && !!(await p.$('#rptop .xshead')) && !(await p.$('#rptop #xbatch')));
  { const unsetRel = await p.evaluate(() => ((S.lib || []).find((d) => !d.locked) || {}).rel);
    if (unsetRel) await api(p, '/api/song/lock', { rel: unsetRel, on: true });
    let sv = null; for (let i = 0; i < 40; i++) { await wait(500); sv = await api(p, '/api/rack/sent', {}); if ((sv.sent || []).some((x) => x.rel === unsetRel)) break; }
    const row = (sv.sent || []).find((x) => x.rel === unsetRel);
    ok('F2 setting a song writes its rack by itself (.adg in the export folder)', !!row && /\.adg$/.test(row.path), sv && { sent: (sv.sent || []).length, queue: sv.queue });
    await p.evaluate(() => sentLoad(true)); await wait(1200);
    ok('F3 the Export tab lists it', await p.$$eval('#xview .lrow[data-brel]', (rs, r) => rs.some((x) => x.dataset.brel === r), unsetRel));
    await shot('f-export');
    if (row) { await p.click('#rptop [data-sh=undosent]'); await wait(1500); }
    const after = await api(p, '/api/rack/sent', {});
    ok('F4 Undo last takes the rack back out', !!row && !(after.sent || []).some((x) => x.rel === unsetRel));
    if (unsetRel) { await api(p, '/api/song/lock', { rel: unsetRel, on: false }); await p.evaluate(() => refreshTray()); await wait(800); } }  // leave the library as the later checks expect
  ok('F6a no footer on Export: no Settings toggle, no Empty the tray', !(await p.$('#rptop .rpft')) && !(await p.$('#rptop [data-sh=clear]')) && !(await p.$('#rptop .rpbody [data-sh=xset]')));
  ok('F6b the main button on Exports names the export or is grey (Andy\'s grill Dec 24)', await p.$eval('#rpgo', (b) => /^(Export \d+ (picked )?songs?|Nothing to export|Exporting .*)$/.test(b.textContent)));

  // ---- G. Learn again: no stuck state, nothing thrown anywhere
  await p.evaluate(() => setTab('tests'));  /* Lab opens from ⋯ (Andy Dec 23) */ await wait(500); await p.click('#rpgo'); await wait(2000); s = await st();
  ok('G1 Learn opens a song or says all learned', !!s.song || !!(await p.$('#ldone')), s);
  const agree = await p.evaluate(() => { const c = statusCounts(); return { learned: [c.learned, learnCounts().done], toExport: [c.toExport, exportRels().length], homeRows: [c.n, libShown.call ? (S.tab = 'home', libShown().length) : -1] }; });
  await p.evaluate(() => { S.tab = 'learn'; });
  ok('G2 every count agrees (Learn ring, Export, Home list)', Object.values(agree).every(([a, b]) => a === b), agree);
  await shot('g-learn');

  // ---- H. Remove the song being learned from its library row (Andy 2026-12-16 05:30): it shows lit in the list, right-click > Remove, Learn goes on
  if (s.song) {
    const gone = s.song, sel = `#tray .lrow.cur[data-rel="${gone}"]`;
    const lit = await p.$eval(sel, (e) => +getComputedStyle(e).opacity).catch(() => 0);
    ok('H1 the song being learned is lit in the library', lit === 1, lit);
    const vis = await p.$eval(sel, (e) => { const r = e.getBoundingClientRect(), b = e.closest('.lbody').getBoundingClientRect(); return r.top >= b.top && r.bottom <= b.bottom; }).catch(() => false);
    ok('H1b its row is scrolled into view', vis, vis);
    await p.click(sel, { button: 'right', position: { x: 200, y: 8 } }).catch(() => {}); await wait(300);
    const rm = await p.$$eval('#ctx button', (bs) => bs.findIndex((b) => /Delete .* from everywhere/.test(b.textContent)));
    ok('H2 right-click offers Delete from everywhere', rm >= 0, rm);
    if (rm >= 0) { await p.click(`#ctx button:nth-of-type(${rm + 1})`).catch(() => p.evaluate((i) => document.querySelectorAll('#ctx button')[i].click(), rm)); await wait(600);
      if (await p.$('#askbox')) await p.keyboard.press('Enter'); await wait(3000); }  // the dark box asks first (Andy's card 17:45 Dec 20)
    s = await st();
    const inLib = await p.evaluate((r) => (S.lib || []).some((d) => d.rel === r), gone);
    ok('H3 the song leaves the library and Learn moves on', !inLib && s.song !== gone && s.tab === 'learn', { gone, s });
    const tr = process.env.STEMAPP_TRASH ? require('fs').readdirSync(process.env.STEMAPP_TRASH) : null, nm = gone.split('/').pop();
    ok('H4 its files went to the Trash', !tr || tr.includes(nm), { tr });
  } else ok('H1 a song to learn (none left)', false, s);
  // ---- I. A slow save shows "Saving…" on the button and dims the box, then clears (Andy 2026-12-16 05:38-05:39)
  const sv = await p.evaluate(async () => { if (!S.song || !document.querySelector('#rlhint [data-rl=yes]')) return { skip: 'no question box' };
    const go = rlSaving(() => new Promise((r) => setTimeout(r, 900))); await new Promise((r) => setTimeout(r, 400)); const btn = document.querySelector('#rlhint [data-rl=yes]');
    const mid = { txt: btn && btn.textContent, busy: document.body.classList.contains('rlbusy'), op: +getComputedStyle(document.querySelector('#rlhint')).opacity };
    await go; const b2 = document.querySelector('#rlhint [data-rl=yes]');
    return { mid, after: { busy: document.body.classList.contains('rlbusy'), txt: b2 && b2.textContent } }; });
  ok('I1 a slow save shows Saving… and dims the question box', sv.skip ? false : sv.mid.txt === 'Saving…' && sv.mid.busy && sv.mid.op < 1, sv);
  ok('I2 it clears once the save is done', sv.skip ? false : !sv.after.busy && sv.after.txt !== 'Saving…', sv.after);
  // ---- J. No Live tempo (Andy 2026-12-18 08:27); Triplet shows the triplet grid (Andy 2026-12-16 05:46)
  const lv = await p.evaluate(() => { if (!S.song || typeof tfPick !== 'function') return { skip: 1 }; const c = tfCur();
    tfPick({ ...c, feel: 'slow128' }); clearTimeout(S.tfT); tfPreview(); stop();
    const r = { feel: tfCur().feel, base: tfBase().live, trip: S.triplet, lab: tfLabel(tfCur()), grid: gridLabel() }; tfClear(); return r; });
  ok('J1 no Live tempo: the label has no Live', !lv.skip && lv.feel === 'slow128' && lv.base === false && !/Live/.test(lv.lab), lv);
  ok('J2 a Triplet feel shows the triplet grid', !lv.skip && lv.trip === true && /T$|Off/.test(lv.grid), lv);
  // ---- K. No help text in the question box (Andy 2026-12-16 06:25: it made Next jump)
  ok('K1 no "Not right" help text in the question box', !(await p.$('#rlhint .rlfix, #rlhint .bfix')), 'fix line found');
  // ---- L. One bar counter, toolbar only (Andy 2026-12-16 22:33-22:43): no tag on the line, no mouse tip
  const rd = await p.evaluate(() => { const cv = document.querySelector('#cv'); if (!cv || !S.warp) return { skip: 1 };
    S.lastPlayed = null; S.cursor = S.p0 + S.span / 2; const g = cv.getContext('2d'), rr = g.roundRect.bind(g); let tag = false; g.roundRect = (x, y, w, h, r) => { if (h === 14) tag = true; return rr(x, y, w, h, r); }; draw(); g.roundRect = rr;
    const c = () => (document.querySelector('#barctr') || {}).textContent || '', bl = barLen(), was = [S.selRange, S.sel];
    S.selRange = null; S.sel = 'cursor'; draw(); const idle = c();
    S.selRange = [S.cursor, S.cursor + bl * 2 + 1]; draw(); const hl = c();
    const x = S.cursor; S.selRange = null; S.playing = true; S.playT0 = secAt(x); S.playBeat = x + bl + 2; barCounter(); const run = c();
    S.selRange = [x, x + bl * 4]; barCounter(); const inHl = c(); S.playing = false; S.playBeat = null;
    S.selRange = was[0]; S.sel = was[1]; draw(); return { tag, idle, hl, run, inHl, bl, tip: !!document.querySelector('#dragctr') }; });
  ok('L1 no bar.beat tag on the play line and no mouse tip; stopped with nothing picked the counter is empty', !rd.skip && !rd.tag && !rd.tip && rd.idle === '', rd);
  ok('L4 playing counts how far since the line ("1.2 bars"), inside a 4-bar highlight "1.2 of 4 bars" (Andy\'s card 2026-12-26, was numbers only)', !rd.skip && (rd.bl !== 4 || (rd.run === '1.2 bars' && rd.inHl === '1.2 of 4 bars')), rd);
  ok('L3 a highlight of 2 bars and 1 beat reads "2.1 bars" in the toolbar', !rd.skip && rd.hl === (rd.bl === 4 ? '2.1 bars' : rd.hl), rd);
  const ln = await p.evaluate(async () => { const bx = document.querySelector('#wavewrap>#rlhint.bubble'), cv = document.querySelector('#cv'); if (!bx || !cv) return { skip: 1 };
    stop(); const L = bx.offsetLeft - cv.offsetLeft, W = cv.clientWidth; S.cursor = S.p0 + S.span * ((L + 80) / W); draw(); await new Promise((r) => setTimeout(r, 100));
    return { L: bx.offsetLeft - cv.offsetLeft, x: beatToX(S.cursor, W) }; });
  ok('L2 the play-from line stays left of the question box', !ln.skip && ln.x < ln.L, ln);
  // ---- M. While something saves, the waveform greys out and says what (Andy 2026-12-16 06:33)
  const so = await p.evaluate(async () => { const go = withSaving('Saving this step…', () => new Promise((r) => setTimeout(r, 500))); await new Promise((r) => setTimeout(r, 100));
    const o = document.getElementById('saveov'), mid = o && { txt: o.textContent, pe: getComputedStyle(o).pointerEvents, cover: o.offsetWidth === document.getElementById('wavewrap').offsetWidth };
    await go; return { mid, gone: !document.getElementById('saveov'), wrapped: /withSaving/.test(String(saveSong)) }; });
  ok('M1 saving greys the waveform with what is saving, then clears', so.mid && so.mid.txt === 'Saving this step…' && so.mid.pe !== 'none' && so.mid.cover && so.gone && so.wrapped, so);
  // ---- O. The Intro can start ON the Groove (Andy 2026-12-16 06:34)
  const io = await p.evaluate(() => { if (!S.warp || typeof tTake !== 'function') return { skip: 1 }; const keep = JSON.stringify(S.edit.parts || null), ki = [S.edit.intro, S.edit.intro_time];
    tTake({ k: 'intro', t: secAt(0), exact: true }); const r = { ib: introBeat(), part: partsNow().find((p) => Math.abs(p.b) < 0.01), intro: S.edit.intro, t: S.edit.intro_time, g: secAt(0) };
    S.edit.parts = JSON.parse(keep); S.edit.intro = ki[0]; S.edit.intro_time = ki[1]; if (S.edit.parts == null) delete S.edit.parts; return r; });
  ok('O1 the Intro is a part, set on the Groove, no Intro mark written', !io.skip && io.ib != null && Math.abs(io.ib) < 0.01 && io.part && io.part.name === 'Intro' && io.intro == null && io.t == null, io);
  // ---- N. Groove re-check songs come first in Learn (Andy 2026-12-16 06:37)
  const rc = await p.evaluate(() => { const T = S.train.songs || (S.train.songs = {}), rows = trainRows(S.lib || [], 'todo'); if (rows.length < 2) return { skip: rows.length };
    const last = rows[rows.length - 1].rel, was = T[last]; T[last] = { ...(was || {}), why: 'Groove re-check: yours vs new rule' };
    const first = trainRows(S.lib || [], 'todo')[0].rel, nx = rlNext('__none__'); if (was) T[last] = was; else delete T[last]; return { last, first, nx }; });
  ok('N1 a Groove re-check song comes first in Learn', !rc.skip && rc.first === rc.last && rc.nx === rc.last, rc);
  // ---- P. Learn asks before moving on to another batch (Andy 2026-12-16 06:40)
  const ba = await p.evaluate(async () => { const T = S.train.songs || (S.train.songs = {}), cur = S.song, nx = trainRows(S.lib || [], 'todo').map((d) => d.rel).find((r) => r !== cur);
    if (!cur || !nx) return { skip: 1 }; const was = T[nx]; T[nx] = { ...(was || {}), why: 'Groove re-check: yours vs new rule' };
    rlOpen(nx); await new Promise((r) => setTimeout(r, 300)); const el = document.getElementById('rlbatch'), r = { asked: !!(el && el.style.display === 'flex'), txt: el && el.textContent, stayed: S.song === cur };
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await new Promise((r2) => setTimeout(r2, 300));
    r.gone = !el || el.style.display === 'none'; if (was) T[nx] = was; else delete T[nx]; return r; });
  ok('P1 Learn asks before a new batch, names it, Esc stays', !ba.skip && ba.asked && /Groove re-check/.test(ba.txt) && ba.stayed && ba.gone, ba);
  const io2 = await p.evaluate(() => { if (!S.warp || typeof rlIntroTap !== 'function') return { skip: 1 }; const keep = JSON.stringify(S.edit.parts || null), ki = [S.edit.intro, S.edit.intro_time]; stop(); S.cursor = 0;
    rlIntroTap(); const r = { ib: introBeat(), p0: partsNow().find((p) => Math.abs(p.b) < 0.01) };
    S.edit.parts = JSON.parse(keep); S.edit.intro = ki[0]; S.edit.intro_time = ki[1]; if (S.edit.parts == null) delete S.edit.parts; return r; });
  ok('O2 ` on the Groove sets the Intro there', !io2.skip && io2.ib != null && Math.abs(io2.ib) < 0.01 && io2.p0 && io2.p0.name === 'Intro', io2);
  // ---- S. Rescan from right-click (Andy 2026-12-16 08:07-08:09) + the scan setup shows (was drawn into the hidden docked tray)
  await p.evaluate(() => document.querySelectorAll('#ctx').forEach((e) => e.style.display = 'none'));
  await p.evaluate(() => { if (S.tab === 'learn') setTab('tests'); }); await p.click('#rphd [data-rp=home]'); await wait(800);
  const fr = await p.$('#rptop .rptr[data-open]:not([data-open=""])');
  let fm = ''; if (fr) { await fr.click({ button: 'right' }); await p.waitForTimeout(600); fm = await p.$eval('#ctx', (e) => e.innerText).catch(() => ''); await p.keyboard.press('Escape'); }
  ok('S1 folder right-click has Rescan this folder, Rescan drive, Change folder, Problems', /Rescan this folder/.test(fm) && /Rescan drive/.test(fm) && /Change folder/.test(fm) && /Problems and scan log/.test(fm), fm);
  ok('S4 no footer under the folder tree', !(await p.$('#rptop .rpbody + .rpft')));
  await p.evaluate(() => { const r = document.querySelector('#tray .lrow[data-rel]'); if (r) { const b = r.getBoundingClientRect(); r.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: (b.left + 40) * UIZ.z, clientY: (b.top + 5) * UIZ.z })); } });
  await p.waitForTimeout(500); const sm = await p.$eval('#ctx', (e) => e.innerText).catch(() => ''); await p.keyboard.press('Escape');
  ok('S2 song right-click has Rescan from scratch', /Rescan (this song|\d+ songs) from scratch/.test(sm), sm);
  const sd = await p.evaluate(async () => { S.startList = [S.song]; ask('start'); await new Promise((r) => setTimeout(r, 800)); const d = document.getElementById('dialog'), o = document.getElementById('overlay');
    const r = { shown: !!(o && getComputedStyle(o).display !== 'none' && d && d.offsetHeight > 50), txt: d && d.innerText.slice(0, 80) }; const c = d && d.querySelector('[data-a="cancel"]'); if (c) c.click(); S.startList = null; return r; });
  ok('S3 the scan setup pop-up is visible', sd.shown, sd);
  // ---- T. Tests tab (Andy 2026-12-16 16:30-17:00): make a run, its songs lead Learn with a lightbulb, the score is live
  { await p.evaluate(() => { if (S.tab === 'learn') setTab('tests'); }); await p.evaluate(() => setTab('tests'));  /* Lab opens from ⋯ (Andy Dec 23) */ await wait(1200);
    // Andy 01:49 Dec 17: no "Make the next run" button; the lightbulb makes the run when none is open (A3 already did)
    ok('T6 no Make the next run button (the lightbulb does it)', !(await p.$('#rptop [data-ts=next]')));
    const T = await p.evaluate(() => { const r = testRun(); return r && { n: r.rels.length, done: r.done.length, rels: r.rels, top: listRels().slice(0, r.rels.length - r.done.length) }; });
    await p.evaluate(() => { hlShow(); S.hlView = 'lab'; S.hlStep = null; $('#hlpanel').dataset.h = ''; hlRender(); }); await wait(300);
    ok('T2 Check made a run: big songs done number and 5 score bars (Beats first)', !!T && T.n > 0 && !!(await p.$('#hlpanel .tnew .tbig')) && (await p.$$('#hlpanel .tnew .tsrow')).length === 5, T);
    await shot('t-tests');
    // Andy 20:00 Dec 18: a score bar opens how Scan finds that step in the same left panel; Back returns
    { await p.click('#hlpanel .tsrow[data-hlstep=one]'); await wait(400);
      const o = await p.evaluate(() => ({ back: !!document.querySelector('#hlpanel [data-hlback=lab]'), steps: document.querySelectorAll('#hlpanel .tstep .stp').length, bars: document.querySelectorAll('#hlpanel .tsrow').length }));
      await p.click('#hlpanel [data-hlback=lab]'); await wait(400);
      const b = await p.evaluate(() => ({ bars: document.querySelectorAll('#hlpanel .tsrow').length, step: !!document.querySelector('#hlpanel .tstep') }));
      await p.evaluate(() => hlHide(true));
      ok('T10 clicking Bar 1 opens its steps in the pop-up; Back returns to the 5 bars', o.back && o.steps >= 3 && o.bars === 0 && b.bars === 5 && !b.step, { o, b }); }
    if (T && T.n > T.done) {
      const lib = await p.evaluate(() => ({ rels: [...document.querySelectorAll('#tray .lrow[data-rel]')].map((r) => r.dataset.rel), heads: document.querySelectorAll('#tray .lrow.lgh').length }));
      ok('T3 on Tests the library lists the run\'s songs in run order, no To check / Ready to export headings', lib.heads === 0 && JSON.stringify(lib.rels) === JSON.stringify(T.rels), { lib, want: T.rels });
      // Andy 16:59 Dec 17: the song's steps moved to the Results view over the waveform; the panel keeps the test results at its bottom
      await p.evaluate(() => { hlShow(); S.hlView = 'lab'; S.hlStep = null; $('#hlpanel').dataset.h = ''; hlRender(); }); await wait(300);
      const tp = await p.evaluate(() => { const b = document.querySelector('#hlpanel .rpbody.tnew'), r = document.querySelector('#resview'), sw = document.querySelector('#wvsw');
        return { tsongs: document.querySelectorAll('#rptop .tsong').length, steps: document.querySelectorAll('#rptop .scsong').length, bottom: !!b && !!b.querySelector('.tbig'),
          sw: !!sw, res: !!r && !r.hidden }; });
      await p.evaluate(() => hlHide(true));
      ok('T8 Lab: no songs or steps in the panel, the Check block in it; no Results view or switch, the waveform only (Andy 23:44 Dec 18)', tp.tsongs === 0 && tp.steps === 0 && tp.bottom && !tp.sw && !tp.res, tp);
      const top = await p.evaluate((rels) => rels.find((r) => !(((S.train && S.train.songs[r]) || {}).done || [])[7]) || rels[0], T.rels);  // warp first (Andy 16:33 Dec 18): a song whose Bar 1 he checked waits
      await p.click('#rpgo'); await wait(2500); s = await st();
      ok('T4 the lightbulb on Tests opens the TOP song of the Tests list still to check in Learn', s.tab === 'learn' && s.song === top, { ...s, top });
      { // Andy 20:44: moving the Groove rebuilds the grid in the background: saved, no reload, nothing left unsaved
        const g = await p.evaluate(() => { window.__full = S.full; const t = +(dropTime() + 2 * barLen() * 60 / tempoNow()).toFixed(3); move111(t); return { t, busyAfterMove: !!S.autoT }; });
        await wait(600); const mid = await p.evaluate(() => { const o = document.querySelector('#saveov'); return { busy: S.autoBusy, cover: !!o && /Rebuilding the grid/.test(o.textContent), bg: o && getComputedStyle(o).backgroundColor }; });
        for (let i = 0; i < 30 && await p.evaluate(() => S.autoBusy || !!S.autoT); i++) await wait(300);
        const v = await p.evaluate(() => ({ dirty: S.dirty, drop: (S.info.mark || {}).drop, sameAudio: S.full === window.__full, undo: S.gridUndo === S.song, moved: S.grooveMoved, cover: !!document.querySelector('#saveov') }));
        ok('V1 moving the Groove rebuilds the grid in the background (saved, no reload, ⌘Z ready)', g.busyAfterMove && !v.dirty && Math.abs(v.drop - g.t) < 0.06 && v.sameAudio && v.undo && (!mid.busy || mid.cover) && !v.cover, { g, mid, v }); }
      { // Andy 20:52: dragging the Groove shows the song as it would be from the held spot (audio stays under the pointer)
        const st0 = await p.evaluate(() => { const cv = document.querySelector('#cv'), r = cv.getBoundingClientRect(), k = S.warp.findIndex((m) => m[0] === 0);
          S.p0 = -4; S.span = 24; draw(); const x = r.left + beatToX(0, r.width), bl = barLen(), x2 = r.left + beatToX(3 * bl, r.width);
          return { x, x2, y: r.top + 9, p0: S.p0, t2: secAt(3 * bl) }; });
        await p.mouse.move(st0.x, st0.y); await p.mouse.down(); for (let i = 1; i <= 8; i++) { await p.mouse.move(st0.x + (st0.x2 - st0.x) * i / 8, st0.y); await wait(40); }
        await wait(200); await shot('v2-drag-held');
        const held = await p.evaluate((x2) => { const r = document.querySelector('#cv').getBoundingClientRect(); return { t: S.drag111 && S.drag111.t, beatAtHeld: S.drag111 ? beatAt(S.drag111.t) : null, underPointer: secAt(xToBeat(x2)), dirty: S.dirty }; }, st0.x2);
        await p.mouse.up(); await wait(300); for (let i = 0; i < 30 && await p.evaluate(() => S.autoBusy || !!S.autoT); i++) await wait(300);
        const after = await p.evaluate(() => ({ drop: (S.info.mark || {}).drop, dirty: S.dirty }));
        ok('V2 dragging the Groove previews the song from the held spot, then keeps it on release', held.t != null && Math.abs(held.beatAtHeld) < 0.05 && Math.abs(held.underPointer - held.t) < 0.15 && Math.abs(after.drop - held.t) < 0.06 && !after.dirty, { st0, held, after }); }
      const was = s.song; for (let i = 0; i < 40 && (await st()).song === was; i++) { await p.keyboard.press('Enter'); await wait(900); }
      await wait(6000);
      const T2 = await p.evaluate(() => { const r = testRun(null) || (S.tests.runs || [])[0]; return { done: r.done.length, panel: S.panel, txt: (document.querySelector('#rptop .trh') || {}).textContent || '' }; });
      ok('T5 setting a run song counts it on the Tests panel', T2.done > T.done && T2.panel === 'tests', T2);
      const fg = await p.evaluate(async () => { try { return await api('/api/song/feel-guess', { rel: S.song, drop: secAt(4 * barLen()) }); } catch (x) { return { err: x.message }; } });
      ok('T8 a moved Groove gets its feel heard again from there', !!fg && !fg.err && 'feel' in fg && 'live' in fg, fg);
      s = await st(); ok('T7 after setting a song Learn goes to the next song down the Tests list', s.song === T.rels[1], { song: s.song, want: T.rels[1] });
      await shot('t-learn');
      await p.click('#rphd [data-rp=home]'); await wait(1200);
      const back = await p.evaluate(() => document.querySelectorAll('#tray .lrow[data-rel]').length);
      ok('T6 Home shows the library again', back > 0, back); }
  }
  { await p.evaluate(() => { if (S.tab === 'learn') setTab('home'); }); await p.click('#rphd [data-rp=home]'); await wait(800);
    const fh = await p.evaluate(() => ({ gone: !document.getElementById('rpfold'), libH: document.getElementById('panes').offsetHeight }));
    await p.click('#rppref'); await wait(300);
    const mm = await p.evaluate(() => { const m = document.getElementById('ctx'); return { open: m.style.display === 'block', items: [...m.querySelectorAll('button')].map((b) => b.textContent.trim()) }; });
    await p.click('#rppref'); await wait(200);
    const mc = await p.evaluate(() => document.getElementById('ctx').style.display !== 'block');
    ok('U1 the header\'s ⋯ menu (the gear, Andy 19:38) holds only Settings, Refresh folders and Lab (Andy\'s grill Dec 23); a second click closes it', fh.gone && mm.open && /^Settings/.test(mm.items[0] || '') && mm.items.some((t) => /^Refresh folders/.test(t)) && mm.items.some((t) => /^Lab/.test(t)) && mm.items.some((t) => /^Settings/.test(t)) && mm.items.length === 3 && mc, { fh, mm, mc });
    await p.evaluate(() => setTab('tests'));  /* Lab opens from ⋯ (Andy Dec 23) */ await wait(800);
    const th = await p.evaluate(() => ({ hid: true, libH: document.getElementById('panes').offsetHeight }));
    await p.click('#rpgo'); await wait(2500);
    const lh = await p.evaluate(() => ({ learn: S.tab === 'learn', libH: document.getElementById('panes').offsetHeight }));
    await p.evaluate(() => { if (S.tab === 'learn') setTab('tests'); }); await p.click('#rphd [data-rp=export]'); await wait(800);
    const xh = await p.evaluate(() => document.getElementById('panes').offsetHeight);
    ok('U2 the bottom panel is Home\'s height on Tests, Export and while learning', th.hid && th.libH === fh.libH && lh.libH === fh.libH && xh === fh.libH, { home: fh.libH, tests: th.libH, learn: lh, exp: xh }); }
  { const u3 = await p.evaluate(() => { const l = document.getElementById('lsearch'), c = document.getElementById('crumbs'), r = l && l.getBoundingClientRect();
      return { inLeft: !!(l && l.closest('#tleft')), crumbsShown: !!(c && c.offsetWidth), w: r && Math.round(r.width), h: r && Math.round(r.height), x: r && Math.round(r.left) }; });
    ok('U3 no folder path in the top bar; the search box sits top-left and larger', u3.inLeft && !u3.crumbsShown && u3.w >= 300 && u3.h >= 30 && u3.x < 40, u3);
    await p.screenshot({ path: `${SHOTS}/u-topbar.png`, clip: { x: 0, y: 0, width: 1400, height: 44 } }); }
  ok('G3 no page errors', errs.length === 0, errs.slice(0, 5));
  await b.close();
  const bad = results.filter((r) => !r[1]).length;
  console.log(`\n${results.length - bad}/${results.length} passed`);
  process.exit(bad);
})().catch((e) => { console.error('CRASH', e); process.exit(99); });
