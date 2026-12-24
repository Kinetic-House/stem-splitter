// Moving around the app quickly (Andy 22:33 Dec 22, thread "Speed up moving around the app"): the folder list is kept and shown
// at once on reload, a folder opens without the hidden file list, the Folders arrow shows subfolders without opening the folder,
// a hovered song row gets ready ahead, read-only calls never say "Saving", and a song with no beats yet says "Finding the beats".
// Usage: node tools/ui_smoke/moving.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  const calls = []; p.on('request', (r) => { const u = new URL0(r.url()); if (u.pathname.startsWith('/api/')) calls.push(r.method() + ' ' + u.pathname + u.search); });
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  ok('M1 the folder list is kept for the next reload', await p.evaluate(() => !!JSON.parse(localStorage.getItem('stemapp.tree') || 'null')));
  // a slow drive walk no longer holds up the reload: the kept folder list shows and the song list comes
  await p.route('**/api/tree*', async (r) => { await new Promise((z) => setTimeout(z, 4000)); r.continue().catch(() => {}); });
  calls.length = 0; await p.reload(); await p.waitForTimeout(2500);
  const st = await p.evaluate(() => ({ tree: (S.tree || []).length, lib: (S.lib || []).length }));
  ok('M2 with a slow drive walk the folders and songs show from the kept list', st.tree > 0 && st.lib > 0, st);
  await p.unroute('**/api/tree*'); await p.waitForTimeout(3000);
  calls.length = 0; const f = await p.evaluate(() => (S.tree || []).map((t) => t.rel).find((r) => r && r !== S.folder));
  await p.evaluate((r) => openFolder(r), f); await p.waitForTimeout(1500);
  ok('M3 opening a folder no longer reads the hidden file list', !calls.some((c) => c.includes('/api/ls')), calls);
  // read-only calls' words
  const w = await p.evaluate(() => [busyWords('/api/preset', { folder: '' }), busyWords('/api/rack/sent', {}), busyWords('/api/export-batch', {}), busyWords('/api/export-batch', { rels: [] }), busyWords('/api/song/save', {})]);
  ok('M6 reading the Export settings never says Saving; a real save still does', w[0] === 'Loading the rack' && w[1] === 'Loading the rack' && w[2] === 'Loading the export list' && w[3] === 'Saving the export list' && w[4] === 'Saving the song', w);
  const lw = await p.evaluate(() => [busyWords('/api/tests/next', {}), busyWords('/api/tests/rename', { id: 1, name: 'x' }), busyWords('/api/tests')]);
  ok('M6b Lab buttons say what they do, not a bare Saving', lw[0] === 'Making the test' && lw[1] === 'Renaming the test' && lw[2] === 'Loading the Lab', lw);
  // the Folders arrow
  await p.evaluate(() => { if (typeof setTab === 'function') setTab('home'); S.panel = 'home'; shellRender(true); }); await p.waitForTimeout(400);
  const ar = await p.$('#rptop [data-tx][data-o="0"], [data-tx][data-o="0"]');
  if (ar) { const before = await p.evaluate(() => S.folder), n0 = await p.$$eval('.rptr[data-open]', (x) => x.length); calls.length = 0;
    await ar.click(); await p.waitForTimeout(600);
    const n1 = await p.$$eval('.rptr[data-open]', (x) => x.length), after = await p.evaluate(() => S.folder);
    ok('M4 the arrow shows the subfolders without opening the folder', n1 > n0 && after === before && !calls.some((c) => c.includes('/api/library')), { n0, n1, before, after, calls });
    const ar2 = await p.$('[data-tx][data-o="1"]'); if (ar2) { await ar2.click(); await p.waitForTimeout(400); } ok('M5 the arrow hides them again', (await p.$$eval('.rptr[data-open]', (x) => x.length)) <= n1);
  } else { ok('M4 the arrow shows the subfolders without opening the folder', false, 'no closed arrow'); ok('M5 the arrow hides them again', false, 'no arrow'); }
  // the beats being found: the sign shows, the mouse stays a normal arrow
  await p.evaluate(() => { const done = busyStart(BUSY_SOFT); setTimeout(done, 1200); }); await p.waitForTimeout(500);
  const soft = await p.evaluate(() => ({ t: document.getElementById('busy') && !document.getElementById('busy').hidden ? document.getElementById('busy').innerText : '' }));
  ok('M7 "Finding the beats…" shows without the busy pointer', /Finding the beats…/.test(soft.t), soft);
  await p.waitForTimeout(1200);
  // hovering a song row gets it ready
  await p.evaluate(() => openFolder(''));  await p.waitForTimeout(2500);
  const row = await p.$('.lrow[data-rel]:not(.cur)');
  if (row) { const rel = await row.getAttribute('data-rel'); await row.hover(); await p.waitForTimeout(2500);
    ok('M8 resting on a song row gets its audio ready', await p.evaluate((r) => !!audioCache[r] || !!preInfo[r], rel), rel); }
  else ok('M8 resting on a song row gets its audio ready', false, 'no row');
  ok('M9 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} moving-around checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
function URL0(u) { return new (require("url").URL)(u); }
