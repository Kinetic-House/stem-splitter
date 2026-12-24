// The Library never sits empty after a failed read (Andy 14:21 Dec 24, thread "Fix the empty Library list": "why isnt my
// library showing"). One failed /api/library read (app busy or restarting) used to leave the list empty for good, saying
// "No songs waiting on this step". Now: Loading… until the first read, a plain "Couldn't read the song list" while it
// fails, and it tries again by itself until the songs come.
// Usage: node tools/ui_smoke/libload.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  let fails = 2, asked = 0;
  await p.route('**/api/library?**', (r) => { asked++; if (fails > 0) { fails--; return r.fulfill({ status: 503, contentType: 'application/json', body: '{"error":"busy"}' }); } return r.continue(); });
  const seen = new Set(); p.on('console', () => {});
  await p.addInitScript(() => { window.__empties = []; new MutationObserver(() => { const e = document.querySelector('#tray .empty'); if (e && !window.__empties.includes(e.textContent)) window.__empties.push(e.textContent); }).observe(document, { childList: true, subtree: true, characterData: true }); });
  await p.goto(URL);
  const sawErr = await p.waitForFunction(() => window.__empties.some((t) => /Couldn't read the song list/.test(t)), null, { timeout: 8000 }).then(() => true).catch(() => false);
  ok('A1 a failed read says "Couldn\'t read the song list" (not "No songs waiting")', sawErr, await p.evaluate(() => window.__empties));
  const came = await p.waitForFunction(() => document.querySelectorAll('#tray .lrow[data-rel]').length > 0, null, { timeout: 15000 }).then(() => true).catch(() => false);
  ok('A2 the songs come by themselves after the read fails twice', came && asked >= 3, { came, asked });
  const em = await p.evaluate(() => window.__empties);
  ok('A3 the list never said "No songs waiting" while loading', !em.some((t) => /No songs waiting/.test(t)), em);
  ok('A4 the error note is gone once the songs are in', await p.evaluate(() => !S.libErr && !document.querySelector('#tray .empty')), await p.evaluate(() => S.libErr));
  ok('A5 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} Library load checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
