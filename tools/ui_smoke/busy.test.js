// One busy sign (Andy 21:21 Dec 20, thread "Show when the app is busy loading"): whenever the app loads or works on something,
// a turning ring + what it's doing shows at the right end of the footer and the mouse shows the busy arrow. Background checks stay quiet.
// Usage: node tools/ui_smoke/busy.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const shown = () => p.evaluate(() => { const e = document.getElementById('busy'); return e && !e.hidden ? e.innerText : ''; });
  // background checks: 6 s of the 2-second tray poll, slowed down, never light the sign
  let seen = '';
  await p.route('**/api/tray*', async (r) => { await new Promise((z) => setTimeout(z, 600)); r.continue(); });
  for (let i = 0; i < 24; i++) { seen = seen || await shown(); await p.waitForTimeout(250); }
  ok('B1 the 2-second background check stays quiet', !seen, seen);
  await p.unroute('**/api/tray*');
  // a slow song list: the sign shows what's loading, then goes
  await p.route('**/api/library*', async (r) => { await new Promise((z) => setTimeout(z, 1500)); r.continue(); });
  p.evaluate(() => openFolder(S.folder)).catch(() => {});
  await p.waitForTimeout(500);
  const t = await shown();
  ok('B2 a slow song list shows the busy sign with its words', /Loading the song list…/.test(t), t);
  ok('B3 the mouse shows the busy arrow', await p.evaluate(() => document.body.classList.contains('busywait') && getComputedStyle(document.body).cursor === 'progress'));
  ok('B4 the sign sits at the right end of the footer', await p.evaluate(() => { const f = document.getElementById('footbar').getBoundingClientRect(), e = document.getElementById('busy').getBoundingClientRect(); return e.right > f.right - 40 && e.top >= f.top - 1 && e.bottom <= f.bottom + 1; }));
  if (SHOTS) { await p.screenshot({ path: SHOTS + '/busy-full.png' }); const bb = await (await p.$('#footbar')).boundingBox(); await p.screenshot({ path: SHOTS + '/busy-footer.png', clip: { x: bb.x + bb.width - 560, y: bb.y - 30, width: 560, height: bb.height + 30 } }); }
  await p.waitForTimeout(2200);
  ok('B5 the sign goes once it has loaded', !(await shown()) && !(await p.evaluate(() => document.body.classList.contains('busywait'))));
  await p.unroute('**/api/library*');
  // a quick answer never flashes the sign
  const flashed = await p.evaluate(async () => { let s = ''; await api('/api/settings'); const end = Date.now() + 400; while (Date.now() < end) { const e = document.getElementById('busy'); if (e && !e.hidden) s = e.innerText; await new Promise((z) => setTimeout(z, 20)); } return s; });
  ok('B6 a quick answer (under 200 ms) never flashes the sign', !flashed, flashed);
  // a slow song load says so
  await p.route('**/audio?*', async (r) => { await new Promise((z) => setTimeout(z, 1200)); r.continue(); });
  await p.route('**/api/song?*', async (r) => { await new Promise((z) => setTimeout(z, 800)); r.continue(); });
  const rel = await p.evaluate(() => (S.lib || []).map((d) => d.rel).find((r) => r !== S.song));
  if (rel) { p.evaluate((r) => openSong(r), rel).catch(() => {}); await p.waitForTimeout(500); const a = await shown(); ok('B7 a slow song load shows the sign', /Loading the (song|audio)…/.test(a), a); }
  else ok('B7 a slow song load shows the sign', false, 'no song in the list');
  await p.waitForTimeout(3000);
  ok('B8 no page errors', !errs.length, errs);
  console.log(`busy sign: ${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
