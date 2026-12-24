// The header's song name reads like a Library row, "Title · Artist", and never shows the file's [Key BPM] tag (Andy's card 2026-12-24).
// Usage: node tools/ui_smoke/title.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '/tmp';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const d = await p.evaluate(() => { const x = S.lib[0]; return { rel: x.rel, artist: x.artist, title: x.title }; });
  await p.evaluate((r) => openSong(r), d.rel); await p.waitForTimeout(2500);
  const nm = () => p.evaluate(() => { const e = document.querySelector('#rksong .nm, #songbar .nm'); return e && { t: e.textContent, b: e.querySelector('b') && e.querySelector('b').textContent, w: e.querySelector('b') && getComputedStyle(e.querySelector('b')).fontWeight }; });
  const a = await nm();
  ok('T1 header name = "Title · Artist" like the Library row', a && a.t === `${d.title} · ${d.artist}`, { a, d });
  ok('T2 the title is the strong part, like the Library', a && a.b === d.title && a.w === '500', a);
  const f = await p.evaluate(() => sbNameHtml({ rel: 'x/none', name: 'Usher - Confessions [Am 97] (ful).flac' }));
  ok('T3 the [Key BPM] tag never shows', !/\[/.test(f) && /Confessions/.test(f) && /Usher/.test(f), f);
  ok('T4 songTitle drops the tag', await p.evaluate(() => songTitle('Usher - Confessions [F#m 104].flac')) === 'Usher - Confessions');
  await p.click('#padsfold'); await p.waitForTimeout(500); const g = await nm();
  ok('T5 pads folded: the same name on the song bar', g && g.t === a.t, g);
  ok('T6 no page errors', !errs.length, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
