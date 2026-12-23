// Downloads | Library | Exports (Andy's grills Dec 23): downloads file themselves; each tab is one wide list with a Status
// column; a song with no genre waits for his right-click pick; Lab opens from ⋯; a set song dropped on Exports goes to Live.
// Usage: node tools/ui_smoke/downloads.test.js http://localhost:8771/ [shots dir]   (run.sh seeds seed_downloads.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const tabs = await p.$$eval('#rphd [data-rp]', (bs) => bs.map((x) => x.textContent.trim()).join('|'));
  ok('W1 three word tabs: Downloads | Library | Exports', tabs === 'Downloads|Library|Exports', tabs);
  await p.click('#rphd [data-rp=downloads]'); await p.waitForTimeout(2500);
  // Andy's grill 2 (Dec 23 05:06-05:44): one wide list, columns Song · Artist · Where · Status; no left step panel
  const t = await p.evaluate(() => ({ rows: [...document.querySelectorAll('#dlview .dlrow:not(.dlhead)')].map((r) => [...r.children].map((c) => c.textContent.trim())), head: [...document.querySelectorAll('#dlview .dlhead span')].map((x) => x.textContent.trim()).filter(Boolean).join('|'),
    tray: getComputedStyle(document.querySelector('#tray')).display, side: getComputedStyle(document.querySelector('#rptop .rpbody')).display, wide: document.querySelector('#dlview').getBoundingClientRect().left }));
  const row = (title) => t.rows.find((r) => r[0] === title) || [];
  ok('W2 one wide list (Song|Artist|Where|Status), no left panel list', t.head === 'Song|Artist|Where|Status' && t.tray === 'none' && t.side === 'none' && t.wide < 40, { head: t.head, side: t.side, wide: t.wide });
  ok('W3 status words: Downloading, Processing (filed, splitting next), Completed (older song), Problem (needs a genre)',
    row('Use Me')[3] === 'Downloading' && row('Inner City Blues')[3] === 'Processing' && row('Inner City Blues')[1] === 'Marvin Gaye' && row('Inner City Blues')[2] === "70's › R&B" && row('When I Think Of You')[3] === 'Completed' && row('Lost Tape')[3] === 'Problem', t.rows);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/downloads.png` });
  const chips = await p.$$eval('#dlview [data-dlstep]', (bs) => bs.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
  ok('W4 the bar counts each status', chips.includes('Processing 3') && chips.includes('Problem 1') && chips.includes('Downloading 2'), chips);
  await p.click('#dlview [data-dlstep=Processing]'); await p.waitForTimeout(300);
  const only = await p.$$eval('#dlview .dlrow.song', (rs) => rs.length);
  ok('W5 clicking a status shows only those songs', only === 3, only);
  await p.click('#dlview [data-dlstep=""]'); await p.waitForTimeout(300);
  await p.click('#dlview .dlrow.song'); await p.waitForTimeout(2500);
  const open = await p.evaluate(() => S.song);
  ok('W6 clicking a song opens it below', /^70's\//.test(open || ''), open);
  await p.click('#dlview .dlrow.needs', { button: 'right' }); await p.waitForTimeout(300);
  const menu = await p.$$eval('#ctx button', (bs) => bs.map((x) => x.textContent.trim()));
  const gs = await p.evaluate(() => S.dl.genres);
  ok('W7 right-click on a song with no genre offers the catalog\'s genres', !gs.includes('Soul') && gs.includes('R&B') && gs.every((g) => menu.includes(g)), { menu, gs });
  await p.click('#ctx button:has-text("Rock")'); let after = {};
  for (let i = 0; i < 12 && !after.rock; i++) { await p.waitForTimeout(1000); await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(300);  // the list is worked out behind the tab (Dec 23: 25-50 s on his Mac)
    after = await p.evaluate(() => ({ needs: S.dl.rows.filter((r) => r.needs).length, rock: S.dl.rows.some((s) => (s.rel || '').startsWith("70's/Rock/Zzyzx")) })); }
  ok('W8 his pick files it at once (70\'s › Rock)', after.needs === 0 && after.rock, after);
  await p.click('#rphd [data-rp=home]'); await p.waitForTimeout(2000);
  const lib = await p.evaluate(() => (S.lib || []).map((d) => d.rel)), lh = await p.$$eval('#tray .lhead [data-sort]', (xs) => xs.filter((x) => x.offsetParent).map((x) => x.textContent.trim()));
  ok('W9 the Library is the whole library, songs heard by md_beat_this only, with Genre and Status columns', lib.length === 5 && !lib.some((r) => r.includes('When I Think Of You') || r.startsWith("70's")) && lh.includes('Genre') && lh.includes('Status') && await p.evaluate(() => S.folder === ''), { lib, lh });
  const st = await p.$$eval('#tray .lrow[data-rel] .c-status', (xs) => xs.map((x) => x.textContent));
  ok('W13 Library status words are Ready / Set / Exported / Problem', st.length && st.every((x) => ['Ready', 'Set', 'Exported', 'Problem'].includes(x)), st);
  // Q4: drop a song on the Exports tab = send to Live now; an unset song says "Set it first"
  const drop = await p.evaluate(async () => { const rel = S.lib[0].rel, dt = new DataTransfer(); dt.setData('text/plain', JSON.stringify({ batch: [rel] }));
    let sent = null; const was = window.fetch; window.fetch = async (u, o) => { if (String(u).includes('/api/rack/send')) { sent = JSON.parse(o.body); return new Response(JSON.stringify({ queued: sent.rels.length })); } return was(u, o); };
    const tab = document.querySelector('#rphd [data-rp="export"]'); S.lib[0].locked = false; tab.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); await new Promise((r) => setTimeout(r, 100));
    const unset = { sent, msg: (document.querySelector('#footbar') || document.body).textContent };
    S.lib[0].locked = true; dt.setData('text/plain', JSON.stringify({ batch: [rel] })); tab.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); await new Promise((r) => setTimeout(r, 100));
    S.lib[0].locked = false; window.fetch = was; return { unset, sent, rel }; });
  ok('W14 dropping on the Exports tab sends a set song to Live; an unset one says "Set it first"', !drop.unset.sent && /Set it first/.test(drop.unset.msg) && drop.sent && drop.sent.rels[0] === drop.rel, drop);
  await p.click('#rppref'); await p.waitForTimeout(300); await p.click('#ctx button:has-text("Lab")'); await p.waitForTimeout(1500);
  const lab = await p.evaluate(() => ({ panel: S.panel, tabs: [...document.querySelectorAll('#rphd [data-rp]')].map((x) => x.textContent.trim()).join('|') }));
  ok('W10 Lab opens from the ⋯ menu and shows as a fourth tab while open', lab.panel === 'tests' && lab.tabs === 'Downloads|Library|Exports|Lab', lab);
  // Andy 04:24 Dec 23: with filing off, a file Soulseek finished stays put and shows as Processing ("filing is off")
  await p.evaluate(() => setTab('downloads')); await p.waitForTimeout(800);
  // the switch lives in Settings › General since Andy's grill Dec 23 (one Settings window)
  await p.keyboard.press('Meta+,'); await p.waitForTimeout(1200); await p.click('#settings .pnb[data-psec=general]'); await p.waitForTimeout(300);
  await p.click('#settings [data-autofile=off]'); await p.waitForTimeout(800); await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  const fs = require('fs'), path = require('path'), done = await p.evaluate(() => S.dl.complete);
  const f = path.join(done, 'newuser', 'Al Green - Call Me (1973)', '01 - Call Me.flac'); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, Buffer.alloc(2000));
  const old = new Date(Date.now() - 120000); fs.utimesSync(f, old, old);
  let off = {};
  for (let i = 0; i < 25 && !off.row; i++) { await p.evaluate(() => dlLoad(true)); await p.waitForTimeout(1000);
    off = await p.evaluate(() => ({ auto: S.dl.auto, row: S.dl.rows.find((r) => r.title === 'Call Me'), bar: $('#dlview .dlbar').textContent })); }
  ok('W12 filing off: a finished Soulseek file shows as Processing (filing is off), by Al Green, and stays put', off.auto === false && off.row && off.row.status === 'Processing' && off.row.artist === 'Al Green' && /filing is off/.test(off.bar) && fs.existsSync(f), off);
  ok('W11 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} downloads checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
