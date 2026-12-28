// A song Scan only listened to (no saved warp) shows Scan's parts as a guess, and opening it saves nothing (Dec 28).
// Usage: node tools/ui_smoke/scanparts.test.js http://localhost:8771/ <notebooks folder> [shots dir]   (SANDBOX_NO_ASD=1, seed_segments.py)
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), crypto = require('crypto');
const URL = process.argv[2] || 'http://localhost:8771/', NB = process.argv[3], SHOTS = process.argv[4] || '';
const sums = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? sums(path.join(d, e.name)) : [path.join(d, e.name) + ' ' + crypto.createHash('sha1').update(fs.readFileSync(path.join(d, e.name))).digest('hex')])).sort();
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  const before = sums(NB); ok('W0 there are notebooks to compare', before.length > 0, NB);
  const rels = await p.evaluate(async () => (await api('/api/tray')).items ? (await api('/api/tray')).items.map((x) => x.rel) : S.tray.map((x) => x.rel)).catch(() => []);
  ok('W0b songs to open', rels.length > 1, rels);
  for (const rel of rels.slice(0, 2)) {
    await p.evaluate((r) => { openSong(r); }, rel);
    await p.waitForFunction((r) => S.song === r && S.partsFor === r, rel, { timeout: 15000 }).catch(() => {}); await p.waitForTimeout(400);
    const s = await p.evaluate(() => ({ saved: !!(S.info.warp && S.info.warp.markers), grid: S.warp, parts: partsNow().map((x) => [x.name, x.b, +secAt(x.b).toFixed(1), x.by || null]), drawn: document.querySelectorAll('#partsband .pt').length, dirty: !!S.dirty, edit: Object.keys(S.edit) }));
    ok('W1 no saved warp, yet its parts are drawn', !s.saved && s.parts.length >= 3 && s.drawn >= 1, s);
    ok('W2 Verse and Chorus sit a bar or less from where Scan heard them', ['Verse', 'Chorus'].every((n, i) => s.parts.some((x) => x[0] === n && Math.abs(x[2] - [4.8, 14.4][i]) <= 2.41)), s);
    ok('W3 a guess, nothing marked as changed', s.parts.every((x) => x[3] !== 'andy') && !s.dirty && !s.edit.length, s);
  }
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/scan-parts.png` });
  await p.waitForTimeout(800); const after = sums(NB);
  ok('W4 opening the songs saved nothing in the notebooks', JSON.stringify(after) === JSON.stringify(before), after.filter((x) => !before.includes(x)));
  // Andy 22:37 Dec 28 ("when i regridded weight off the parts guesses went away"): the sandbox can't write a warp, so the
  // save is answered here the way the server answers it: a saved grid, and a mark whose guessed parts were dropped
  const own = [{ b: 0, name: 'Verse', by: 'andy' }, { b: 32, name: 'Chorus', by: 'andy' }];
  let mine = null; const sent = []; await p.route('**/api/song/save', async (r) => { const q = r.request().postDataJSON(); sent.push(q.edit);
    await r.fulfill({ json: { ok: true, rel: q.rel, mark: { drop: 4.8, ...(mine ? { parts: mine, parts_by_andy: true } : {}) }, warp: { markers: [[-8, 0], [0, 4.8], [140, 88.8]] } } }); });
  const regrid = async () => { const n = sent.length; await p.evaluate(() => bar1Regrid()); for (let i = 0; i < 100 && sent.length === n; i++) await p.waitForTimeout(100); await p.waitForTimeout(1200);
    return p.evaluate(() => ({ warp: S.warp.length, parts: partsNow().map((x) => [x.name, x.b, x.by || null]), drawn: document.querySelectorAll('#partsband .pt').length, dirty: !!S.dirty, edit: Object.keys(S.edit) })); };
  const g = await regrid(); ok('W6 a regrid keeps Scan\'s guesses on the new grid', sent.length === 1 && g.warp === 3 && g.parts.length >= 3 && g.drawn >= 1 && ['Verse', 'Chorus'].every((n) => g.parts.some((x) => x[0] === n)), g);
  ok('W7 still guesses, nothing marked as changed', g.parts.every((x) => x[2] !== 'andy') && !g.dirty && !g.edit.length, g);
  mine = own; await p.route('**/api/song/parts', (r) => r.fulfill({ json: { parts: own, by: 'andy' } }));
  const h = await regrid(); ok('W8 his own parts come back as they are', JSON.stringify(h.parts) === JSON.stringify(own.map((x) => [x.name, x.b, 'andy'])), h);
  ok('W5 no page errors', !errs.length, errs);
  console.log(`${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
