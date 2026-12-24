// The Tags pop-up in the waveform header (Andy's grill Dec 24): add Instruments, Vocals, Mood; they are saved and become Live tags.
// Usage: node tools/ui_smoke/songtags.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await (await b.newContext({ viewport: { width: 1512, height: 820 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(() => S.lib[0].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500);
  ok('G1 a Tags button sits in the waveform header', await p.$('#songbar #tagsbtn') !== null);
  await p.click('#tagsbtn'); await p.waitForTimeout(400);
  ok('G2 it opens the Song tags pop-up with Instruments, Vocals, Mood', await p.evaluate(() => [...document.querySelectorAll('#stpop .st-row[data-kind]')].map((r) => r.dataset.kind).join()) === 'instruments,vocals,mood');
  const inp = '#stpop .st-in[data-kind="instruments"]';
  ok('G2b it opens ready to type, with no list over the other rows (walkthrough Dec 24)', await p.evaluate(() => document.activeElement && document.activeElement.matches('#stpop .st-in[data-kind="instruments"]') && document.querySelector('#stpop .st-sug').hidden));
  await p.keyboard.press('ArrowDown'); await p.waitForTimeout(150);
  ok('G2c ↓ opens the list', await p.evaluate(() => !document.querySelector('#stpop .st-sug').hidden));
  await p.click(inp); await p.keyboard.type('hor'); await p.waitForTimeout(200);
  ok('G3 typing suggests from the starter list', await p.evaluate(() => (document.querySelector('#stpop .st-sug button.hi') || {}).textContent) === 'Horns');
  const playing0 = await p.evaluate(() => !!S.playing);
  await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  await p.click(inp); await p.keyboard.type('Sitar'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  await p.click(inp); await p.keyboard.type(' '); await p.waitForTimeout(100); await p.keyboard.press('Backspace');
  ok('G4 typing a space in the box does not play the song', await p.evaluate(() => !!S.playing) === playing0);
  const vi = '#stpop .st-in[data-kind="vocals"]'; await p.click(vi); await p.keyboard.type('fem'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  const shown = await p.evaluate(() => [...document.querySelectorAll('#stpop .st-row[data-kind="instruments"] .st-tg')].map((t) => t.firstChild.textContent));
  ok('G5 picks show as tags in the pop-up', shown.join() === 'Horns,Sitar', shown);
  if (DIR) { fs.mkdirSync(DIR, { recursive: true }); await p.click(inp); await p.keyboard.type('s'); await p.waitForTimeout(200); await p.screenshot({ path: `${DIR}/song-tags.png` }); await p.keyboard.press('Backspace'); }
  const saved = await p.evaluate(async (r) => (await (await fetch('/api/song?fast=1&rel=' + encodeURIComponent(r))).json()).mark, rel);
  ok('G6 saved on the song', JSON.stringify(saved.instruments) === '["Horns","Sitar"]' && JSON.stringify(saved.vocals) === '["Female"]', saved);
  const words = await p.evaluate(async () => (await (await fetch('/api/song/tagwords')).json()).instruments);
  ok('G7 a new word (Sitar) joins the list', words.includes('Sitar') && words.includes('Horns'));
  await p.click('#stpop .st-row[data-kind="instruments"] .st-x[data-x="Sitar"]'); await p.waitForTimeout(600);
  const m2 = await p.evaluate(async (r) => (await (await fetch('/api/song?fast=1&rel=' + encodeURIComponent(r))).json()).mark, rel);
  ok('G8 × takes a tag off', JSON.stringify(m2.instruments) === '["Horns"]', m2.instruments);
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  ok('G9 Esc closes the pop-up', await p.$('#stpop') === null);
  ok('G10 no page errors', !errs.length, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
