// One look for every question (Andy's card 17:45 Dec 20, thread "Find what in the app could be unified", "All of them"):
// no grey browser box (confirm/prompt/alert) anywhere; questions use the dark box (askBox), typing uses typeBox.
// Usage: node tools/ui_smoke/popups.test.js http://localhost:8771/
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = [], dialogs = [];
  p.on('pageerror', (e) => errs.push(e.message)); p.on('dialog', (d) => { dialogs.push(d.message()); d.dismiss(); });
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const ui = path.join(__dirname, '../../app/ui'), src = fs.readdirSync(ui).filter((f) => f.endsWith('.js')).map((f) => [f, fs.readFileSync(path.join(ui, f), 'utf8')]);
  const grey = src.flatMap(([f, s]) => s.split('\n').map((l, i) => [f, i + 1, l]).filter(([, , l]) => /(^|[^\w.])(confirm|prompt|alert)\(/.test(l.replace(/\/\/.*$/, ''))).map(([f, n]) => `${f}:${n}`));
  ok('P1 no grey browser box left in the page code', grey.length === 0, grey);
  const old = src.flatMap(([f, s]) => (s.match(/['"`>][^'"`<\n]*\b(lightbulb|Groove intro|Find the groove)\b[^'"`<\n]*['"`<]/g) || []).filter((m) => !/^\/\//.test(m)).map((m) => `${f}: ${m.slice(0, 60)}`));
  ok('P2 no old words (lightbulb, Groove intro, Find the groove) on screen', old.length === 0, old);
  await p.route('**/api/songs/remove', (r) => r.fulfill({ json: { ok: true, stamp: 'x', songs: 1, files: 4 } }));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(() => (S.lib || [])[0] && S.lib[0].rel);
  const del = p.evaluate((r) => removeSongs(r), rel); await p.waitForTimeout(600);
  const q = await p.$eval('#askbox', (e) => e.innerText).catch(() => '');
  ok('P3 delete asks in the dark box', /Delete this song from everywhere\?/.test(q) && /History/.test(q), q);
  await p.keyboard.press('Escape'); ok('P4 Esc cancels and nothing is deleted', (await del) === false && !(await p.$('#askbox')));
  const t = p.evaluate(() => typeBox('Type the chord', 'Am', 'Use it', 'e.g. Am7')); await p.waitForTimeout(300);
  ok('P5 typing opens the dark box with the old value picked', await p.$eval('#ab-in', (e) => e.value === 'Am' && document.activeElement === e).catch(() => false));
  await p.keyboard.type('F#m7'); await p.keyboard.press('Enter');
  ok('P6 Enter gives back what was typed', (await t) === 'F#m7');
  const t2 = p.evaluate(() => typeBox('Name this preset', '', 'Save')); await p.waitForTimeout(300); await p.keyboard.type('Motown'); await p.keyboard.press('Escape');
  ok('P7 Esc gives back nothing', (await t2) === null);
  const t3 = p.evaluate(() => typeBox('Name this preset', '', 'Save')); await p.waitForTimeout(300); await p.keyboard.type(' '); await p.keyboard.press('Enter');
  ok('P8 Enter on blank gives back nothing', (await t3) === null);
  const playing0 = await p.evaluate(() => !!S.playing); const t4 = p.evaluate(() => typeBox('Type the chord', '', 'Use it')); await p.waitForTimeout(300); await p.keyboard.type(' C'); await p.keyboard.press('Enter'); await t4;
  ok('P9 typing a space never starts playback underneath', (await p.evaluate(() => !!S.playing)) === playing0);
  ok('P10 no browser dialog ever opened', dialogs.length === 0, dialogs);
  ok('P11 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} one question box checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
