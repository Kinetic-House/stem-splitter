// A Chords test (Andy 04:20 UTC Dec 29, "what songs should i check for chords? can you make me a test?"): Check asks only the
// chords, part by part, on songs he already checked; his tempo, Bar 1 and parts stay as they are; the last Enter keeps his chords.
// Usage: node tools/ui_smoke/chords.test.js http://localhost:8771/ [shots dir]   (seed_chords.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = [], saves = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  p.on('request', (r) => { if (/\/api\/song\/save$/.test(r.url())) saves.push(JSON.parse(r.postData() || '{}')); });
  p.on('response', async (r) => { if (/\/api\/(song|train|tests)/.test(r.url()) && r.status() >= 400) console.log('  !', r.status(), r.url(), (await r.text().catch(() => '')).slice(0, 200)); });
  const mark = (rel) => p.evaluate(async (r) => { const i = await api('/api/song?fast=1&rel=' + encodeURIComponent(r)), m = i.mark || {}; return { drop: m.drop, parts: (m.parts || []).map((x) => [x.b, x.name]), locked: !!m.locked, warp: JSON.stringify((i.warp || {}).markers || null), cuts: (m.lane_cuts || {}).ton || null, ok: (m.lane_ok || {}).ton || null, draft: m.lane_draft || null }; }, rel);
  const lane = () => p.waitForFunction(() => S.song && railsOn() && RL.rel === S.song && rlQ() && rlQ().k === 'lane', null, { timeout: 25000 }).catch(() => {});
  const part2 = () => p.waitForFunction(() => rlQ() && rlQ().k === 'lane' && RL.i === 1 && !RL.busy, null, { timeout: 40000 }).catch(() => {});
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]').catch(() => {}); await p.waitForTimeout(1200); await p.evaluate(() => hlHide(true));
  const rels = await p.evaluate(() => testRun().rels), was = await mark(rels[0]);
  await p.click('#rpgo'); await lane(); await p.waitForTimeout(800);
  const a = await p.evaluate(() => ({ song: S.song, step: S.tstep, kinds: RL.qs.map((q) => q.k + ':' + q.name), clip: S.clip, bar: stemBarKind(), dirty: !!S.dirty, hand: !!S.hand, bar1: +secAt(0).toFixed(2), q: (document.body.innerText.match(/.*Chords right.*/) || [''])[0], line: ($('.tline') || {}).innerText }));
  ok('C1 the test opens its first song on the chords of its first part, nothing else asked', a.song === rels[0] && a.step === 4 && a.kinds.length === 2 && a.kinds.every((k) => /^lane/.test(k)) && /Chords right/.test(a.q), a);
  ok('C2 the Tonal stem and its chords are up, his Bar 1 untouched', a.clip === 'ton' && a.bar === 'ton' && !a.dirty && !a.hand && Math.abs(a.bar1 - 4.8) < 0.02, a);
  ok('C3 the top line names the test', /Chords · 1 of 2/.test(a.line), a.line);
  if (SHOTS) await p.screenshot({ path: SHOTS + '/chords-check.png' });
  const fix = await p.evaluate(() => { const v = sbBlocks('ton'); if (!v.length) return null; sbRename('ton', v[0].b0, v[0].chord === 'F#m' ? 'C#m' : 'F#m'); return { b: sbBlocks('ton')[0].b0, chord: sbBlocks('ton')[0].chord, n: v.length }; });
  await p.keyboard.press('Enter'); await part2();
  const c = await p.evaluate(() => ({ q: rlQ().name, i: RL.i, song: S.song, first: (sbBlocks('ton')[0] || {}).chord, btn: ($('#rlhint [data-rl=yes]') || {}).textContent }));
  ok('C4 Enter goes to the next part, his chord still showing', fix && c.i === 1 && c.song === rels[0] && c.first === fix.chord && /Next song/.test(c.btn), { fix, c });
  await p.keyboard.press('Enter'); await p.waitForFunction((r) => S.song === r && S.info, rels[1], { timeout: 25000, polling: 20 }).catch(() => {});
  await p.evaluate(() => { if (RL.rel !== S.song) document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); });  // an Enter too early, while the song still opens
  await lane();
  const m = await mark(rels[0]), z = await p.evaluate(async () => ({ song: S.song, step: S.tstep, q: (rlQ() || {}).k, runs: (await api('/api/tests')).runs.map((r) => [r.name, r.done.length]) }));
  const mine = (m.cuts || []).filter((x) => x.by === 'andy' && x.n);
  ok('C5 the last Enter keeps his chord and opens the next song', z.song === rels[1] && z.step === 4 && z.q === 'lane' && fix && mine.length === 1 && mine[0].n === fix.chord && !m.draft && saves.length === 1, { z, cuts: m.cuts, draft: m.draft, saves: saves.length });
  ok('C6 his tempo, Bar 1 and parts are the same and the song is not set', !m.locked && m.drop === was.drop && JSON.stringify(m.parts) === JSON.stringify(was.parts), { was, m });
  await p.waitForFunction(() => !RL.busy, null, { timeout: 40000 }).catch(() => {}); const d2 = await p.evaluate(() => [!!S.dirty, S.edit]);
  await p.keyboard.press('Enter'); await part2(); await p.keyboard.press('Enter');
  await p.waitForFunction((r) => S.tests.runs.some((x) => x.kind === 'chords' && x.done.includes(r)), rels[1], { timeout: 40000 }).catch(() => {}); await p.waitForTimeout(300);
  await p.evaluate(() => document.activeElement && document.activeElement.blur()); await p.keyboard.press('Enter'); await p.waitForTimeout(1500);
  const e = await p.evaluate(async () => { const T = await api('/api/tests'); return { runs: T.runs.map((r) => [r.name, r.done.length, r.rels.length]), cur: (T.runs.find((r) => r.id === T.current) || {}).name || null }; });
  ok('C7 a song with every chord right saves no change; the test ends', saves.length === 1 && e.cur !== 'Chords' && e.runs.some(([n, d]) => n === 'Chords' && d === 2), { e, d2, saves: saves.map((x) => [x.rel, Object.keys(x.edit)]) });
  const last = await mark(rels[1]);
  ok('C9 one more Enter after the last song does not Set it', !last.locked && !last.cuts && saves.length === 1, { last, n: saves.length });
  ok('C8 no page errors', errs.length === 0, errs);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
