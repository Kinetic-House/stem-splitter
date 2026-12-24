// Downloads | Library | Exports (Andy's grills Dec 23): downloads file themselves; each tab is one wide list with a Status
// column; a song with no genre waits for his right-click pick; Lab opens from ⋯; a set song dropped on Exports goes to Live.
// Usage: node tools/ui_smoke/downloads.test.js http://localhost:8771/ [shots dir]   (run.sh seeds seed_downloads.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const tabs = await p.$$eval('#rphd [data-rp]', (bs) => bs.map((x) => x.getAttribute('aria-label')).join('|'));
  ok('W1 three icon tabs (word on hover): Downloads | Library | Exports', tabs === 'Downloads|Library|Exports', tabs);
  await p.click('#rphd [data-rp=downloads]'); await p.waitForTimeout(2500);
  // Andy's grill Dec 24 00:56-02:16 (thread "Design a look for Ableton tag values"): the same columns on every tab:
  // Status | ▶ | Song · Artist | BPM Key Chords Genre Drums Time | Date Modified
  const t = await p.evaluate(() => ({ rows: [...document.querySelectorAll('#dlview .lrow:not(.lhead)')].map((r) => Object.assign(Object.fromEntries([...r.children].map((c) => [c.className.split(' ')[0], c.textContent.trim()])),
      { st: (r.querySelector('.c-status') || {}).className || '', tip: (r.querySelector('.c-status') || {}).title || '', play: !!r.querySelector('.pvplay') })),
    head: [...document.querySelectorAll('#dlview .lhead>span')].filter((x) => getComputedStyle(x).display !== 'none').map((x) => x.textContent.trim()).filter(Boolean).join('|'),
    tray: getComputedStyle(document.querySelector('#tray')).display, side: getComputedStyle(document.querySelector('#rptop .rpbody')).display, wide: document.querySelector('#dlview').getBoundingClientRect().left,
    songX: document.querySelector('#dlview .lhead .c-song').getBoundingClientRect().left, chips: document.querySelectorAll('#dlview [data-dlstep]').length,
    foot: (document.querySelector('#dlview .dlfoot') || {}).textContent || '', pads: document.body.classList.contains('padsfold') }));
  const row = (title) => t.rows.find((r) => (r['c-song'] || '').split(' · ')[0] === title) || {};
  ok('W2 one wide list: Status | Song · Artist | BPM Key Chords Genre Drums Time | Date Modified; no status buttons; folder note in the footer', t.head === 'Status|Song · Artist|BPM|Key|Chords|Genre|Drums|Time|Date Modified' && t.tray === 'none' && t.side === 'none' && t.wide < 40 && !t.chips && /Soulseek folder/.test(t.foot), t);
  ok('W3 status words say the step (Downloading, Filed in R&B, orange Needs a genre; a split song isn\'t here); quality + Soulseek folder on hover; genre a tag box',
    row('Use Me')['c-status'] === 'Downloading' && !row('Use Me').play && row('Inner City Blues')['c-status'] === 'Filed in R&B' && /Quality: FLAC 16 · /.test(row('Inner City Blues').tip) && /From Soulseek › complete › digger/.test(row('Lost Tape').tip) && row('Inner City Blues').play
    && row('Inner City Blues')['c-song'] === 'Inner City Blues · Marvin Gaye' && row('Inner City Blues')['c-genre'] === 'R&B' && !row('When I Think Of You')['c-status']  /* filed and split: in the Library, not here (Andy's card 05:25 Dec 24) */
    && row('Lost Tape')['c-status'] === 'Needs a genre' && /st-wait/.test(row('Lost Tape').st), t.rows);
  ok('W4 process order: Downloading on top, Problem last', /st-downloading/.test(t.rows[0].st) && /st-problem/.test(t.rows[t.rows.length - 1].st), t.rows.map((r) => r.st));
  ok('W15 pads start closed on Downloads', t.pads, t.pads);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/downloads.png` });
  await p.click('#dlview .lhead [data-sthd]'); await p.waitForTimeout(300);
  const top = await p.evaluate(() => ({ head: document.querySelector('#dlview .lhead .c-status').textContent.trim(), first: document.querySelector('#dlview .lrow:not(.lhead) .c-status').className }));
  await p.click('#dlview .lhead [data-sthd]'); await p.waitForTimeout(300);
  const top2 = await p.evaluate(() => document.querySelector('#dlview .lrow:not(.lhead) .c-status').className);
  await p.click('#dlview .lhead [data-sthd]'); await p.waitForTimeout(300);
  const back = await p.evaluate(() => document.querySelector('#dlview .lhead .c-status').textContent.trim());
  ok('W5 the Status heading brings the next status to the top (Processing, Problem, then back)', /Processing/.test(top.head) && /st-processing/.test(top.first) && /st-problem/.test(top2) && back === 'Status', { top, top2, back });
  await p.click('#dlview .lhead [data-sort=title]'); await p.waitForTimeout(300);
  const az = await p.$$eval('#dlview .lrow:not(.lhead) .c-song b', (xs) => xs.map((x) => x.textContent));
  ok('W16 a heading click sorts (Song A-Z)', az.join() === az.slice().sort((x, y) => x.localeCompare(y)).join(), az);
  await p.click('#dlview .lhead [data-sort=title]'); await p.click('#dlview .lhead [data-sort=title]'); await p.waitForTimeout(300);
  await p.click('#dlview .lrow[data-dlrel] .c-song'); await p.waitForTimeout(2500);
  const open = await p.evaluate(() => ({ song: S.song, plain: S.plain, ruler: rulerTime(), lock: getComputedStyle(document.querySelector('#lockbtn')).display, play: !!document.querySelector('#trslot') && getComputedStyle(document.querySelector('#trslot')).display !== 'none', warp: S.warp }));
  ok('W6 clicking a Processing song opens it below for plain playback (minutes:seconds, play, no Set, no grid)', /^70's\//.test(open.song || '') && open.plain && open.ruler && open.lock === 'none' && open.play && !open.warp, open);
  const nodl = await p.$$eval('#dlview .lrow:not(.lhead)', (rs) => rs.filter((r) => /st-downloading|st-problem/.test(r.querySelector('.c-status').className) && r.dataset.dlrel).length);
  ok('W17 Downloading and Problem rows do not open', nodl === 0, nodl);
  await p.click('#dlview .lrow.needs', { button: 'right' }); await p.waitForTimeout(300);
  const menu = await p.$$eval('#ctx button', (bs) => bs.map((x) => x.textContent.trim()));
  const gs = await p.evaluate(() => S.dl.genres);
  ok('W7 right-click on a song with no genre offers the catalog\'s genres', !gs.includes('Soul') && gs.includes('R&B') && gs.every((g) => menu.includes(g)), { menu, gs });
  await p.click('#ctx button:has-text("Rock")'); let after = {};
  for (let i = 0; i < 12 && !after.rock; i++) { await p.waitForTimeout(1000); await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(300);  // the list is worked out behind the tab (Dec 23: 25-50 s on his Mac)
    after = await p.evaluate(() => ({ needs: S.dl.rows.filter((r) => r.needs).length, rock: S.dl.rows.some((s) => (s.rel || '').startsWith("70's/Rock/Zzyzx")) })); }
  ok('W8 his pick files it at once (70\'s › Rock)', after.needs === 0 && after.rock, after);
  await p.click('#rphd [data-rp=home]'); await p.waitForTimeout(2000);
  const lib = await p.evaluate(() => (S.lib || []).map((d) => d.rel)), lh = await p.$$eval('#tray .lhead [data-sort], #tray .lhead [data-sthd]', (xs) => xs.filter((x) => x.offsetParent).map((x) => x.textContent.trim()));
  ok('W9 the Library is the whole library but new downloads not split yet (Andy\'s card 05:25 Dec 24), with Genre and Status columns', lib.length === 6 && lib.some((r) => r.includes('When I Think Of You')) && !lib.some((r) => r.startsWith("70's")) && lh.includes('Genre') && lh.includes('Status') && await p.evaluate(() => S.folder === ''), { lib, lh });
  const lx = await p.evaluate(() => ({ x: document.querySelector('#tray .lhead .c-song').getBoundingClientRect().left, first: [...document.querySelectorAll('#tray .lhead>span')].map((x) => x.textContent.trim()).filter(Boolean)[0], plain: S.plain, pads: document.body.classList.contains('padsfold') }));
  ok('W18 the song name sits at the same place as on Downloads; Status is the first column; pads back to his pick', Math.abs(lx.x - t.songX) < 2 && lx.first === 'Status' && !lx.pads, { lx, dl: t.songX });
  const st = await p.$$eval('#tray .lrow[data-rel] .c-status', (xs) => xs.map((x) => x.textContent));
  const ns = await p.$$eval('#tray .lrow[data-rel]', (rs) => rs.filter((r) => /When I Think Of You/.test(r.dataset.rel)).map((r) => r.querySelector('.c-status').textContent));
  ok('W13 Library status words are Ready / Not scanned / Old scan / Set / Exporting / Exported / Problem; a song only the old Beat This heard says Old scan (Andy\'s card Dec 24 17:15)', st.length && st.every((x) => ['Ready', 'Not scanned', 'Old scan', 'Set', 'Exporting', 'Exported', 'Problem'].includes(x)) && ns[0] === 'Old scan', { st, ns });
  // Andy's card Dec 24 17:15: dropping a song on the Exports tab sends nothing (the orange Export button is the one way)
  const drop = await p.evaluate(async () => { const rel = S.lib[0].rel, dt = new DataTransfer(); dt.setData('text/plain', JSON.stringify({ batch: [rel] }));
    let sent = null; const was = window.fetch; window.fetch = async (u, o) => { if (String(u).includes('/api/rack/send')) { sent = JSON.parse(o.body); return new Response(JSON.stringify({ queued: sent.rels.length })); } return was(u, o); };
    const tab = document.querySelector('#rphd [data-rp="export"]'); S.lib[0].locked = false; tab.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); await new Promise((r) => setTimeout(r, 100));
    const unset = { sent, msg: (document.querySelector('#footbar') || document.body).textContent };
    S.lib[0].locked = true; dt.setData('text/plain', JSON.stringify({ batch: [rel] })); tab.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); await new Promise((r) => setTimeout(r, 100));
    S.lib[0].locked = false; window.fetch = was; return { unset, sent, rel }; });
  ok('W14 dropping a set song on the Exports tab sends nothing to Live', !drop.unset.sent && !drop.sent, drop);
  await p.hover('#hlbtn'); await p.waitForTimeout(400); await p.click('#hlpanel [data-hllab]').catch(() => {}); await p.evaluate(() => hlHide(true)); await p.waitForTimeout(1500);  // Lab opens from the health pop-up (Andy Dec 24)
  const lab = await p.evaluate(() => ({ panel: S.panel, tabs: [...document.querySelectorAll('#rphd [data-rp]')].map((x) => x.getAttribute('aria-label')).join('|') }));
  ok('W10 Lab opens from the health pop-up\'s Lab button and shows as a fourth tab while open', lab.panel === 'tests' && lab.tabs.split('|').length === 4 && lab.tabs.split('|')[3] === 'Lab', lab);
  // Andy 04:24 Dec 23: with filing off, a file Soulseek finished stays put and shows as Processing ("filing is off")
  await p.evaluate(() => setTab('downloads')); await p.waitForTimeout(800);
  // the switch lives in Settings › General since Andy's grill Dec 23 (one Settings window)
  await p.keyboard.press('Meta+,'); await p.waitForTimeout(1200); await p.click('#settings .pnb[data-psec=download]'); await p.waitForTimeout(300);
  await p.click('#settings [data-autofile=off]'); await p.waitForTimeout(800); await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  const fs = require('fs'), path = require('path'), done = await p.evaluate(() => S.dl.complete);
  const f = path.join(done, 'newuser', 'Al Green - Call Me (1973)', '01 - Call Me.flac'); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, Buffer.alloc(2000));
  const old = new Date(Date.now() - 120000); fs.utimesSync(f, old, old);
  let off = {};
  for (let i = 0; i < 25 && !off.row; i++) { await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(1000);
    off = await p.evaluate(() => ({ auto: S.dl.auto, row: S.dl.rows.find((r) => r.title === 'Call Me'), bar: $('#dlview .dlfoot').textContent })); }
  ok('W12 filing off: a finished Soulseek file shows as Processing (filing is off), by Al Green, and stays put', off.auto === false && off.row && off.row.status === 'Processing' && off.row.artist === 'Al Green' && /filing is off/.test(off.bar) && fs.existsSync(f), off);
  ok('W11 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} downloads checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
