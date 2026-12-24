// A reload shows the Library at once (Andy 17:40 Dec 24, thread "Speed up song loading on reload": "its still taking long",
// the reload sat on "Loading songs…"). The whole-library list is kept in the browser (IndexedDB) and shown while the
// server's fresh list is still on its way; the fresh one then replaces it, and the last song reopens from the kept list.
// Usage: node tools/ui_smoke/reloadkept.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => { localStorage.clear(); localStorage.setItem('folder', ''); }); await p.reload();
  await p.waitForFunction(() => document.querySelectorAll('#tray .lrow[data-rel]').length > 0 && S.song, null, { timeout: 15000 }).catch(() => {});
  await p.waitForTimeout(800);
  const first = await p.evaluate(() => ({ n: (S.lib || []).length, song: S.song, folder: S.folder }));
  const kept = await p.evaluate(() => libDiskRead().then((d) => (d && d.songs ? d.songs.length : 0)));
  ok('K1 the Library list is kept in the browser', first.folder === '' && kept === first.n && kept > 0, { first, kept });
  // the server's list now takes 6 s (a restart): the kept list shows and the song reopens long before that
  let slowAsked = 0;
  await p.route('**/api/library?**', async (r) => { slowAsked++; await new Promise((z) => setTimeout(z, 6000)); r.continue().catch(() => {}); });
  const t0 = Date.now(); await p.reload();
  const rows = await p.waitForFunction(() => document.querySelectorAll('#tray .lrow[data-rel]').length > 0, null, { timeout: 5000 }).then(() => Date.now() - t0).catch(() => null);
  ok('K2 rows show from the kept list while the server is slow', rows !== null && rows < 3000, { rows });
  const song = await p.waitForFunction(() => S.song, null, { timeout: 5000 }).then(() => Date.now() - t0).catch(() => null);
  ok('K3 the last song reopens without waiting for the server\'s list', song !== null && song < 4000 && (await p.evaluate(() => S.song)) === first.song, { song });
  ok('K4 the fresh list was still asked for', slowAsked >= 1, { slowAsked });
  await p.waitForTimeout(6500);
  ok('K5 the fresh list replaces the kept one when it comes', await p.evaluate((n) => (S.lib || []).length === n && !S.libLoading, first.n));
  await p.unroute('**/api/library?**');
  ok('K6 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} reload-kept checks`); await b.close(); process.exit(fail ? 1 : 0); })();
