// One black hover box with one wording format (Andy Dec 24, thread "Make every hint and hover box black"):
// every title="" shows in #tipbox (never the browser's light box), name on the first line, actions below.
// Usage: node tools/ui_smoke/tips.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.waitForTimeout(3500);
  await p.evaluate(() => openSong(S.lib[0].rel)); await p.waitForTimeout(2500);
  const el = p.locator('#tfbtn'); await el.hover(); await p.waitForTimeout(800);
  const t = await p.evaluate(() => { const b = $('#tipbox'), cs = getComputedStyle(b); return { shown: cs.display, bg: cs.backgroundColor, head: (b.querySelector('.tt') || {}).textContent, rest: (b.querySelector('.td') || {}).textContent, title: $('#tfbtn').getAttribute('title') }; });
  ok('K1 a button tip shows in the black box', t.shown === 'block' && t.bg === 'rgb(0, 0, 0)', t);
  ok('K2 the browser\'s own box never shows (no title while hovered)', t.title === null, t);
  ok('K3 name on the first line, actions below', t.head === 'Tempo and time signature' && /^Click: /.test(t.rest || ''), t);
  await p.mouse.move(5, 300); await p.waitForTimeout(300);
  const back = await p.evaluate(() => ({ shown: getComputedStyle($('#tipbox')).display, title: $('#tfbtn').getAttribute('title') }));
  ok('K4 leaving hides it and puts the title back', back.shown === 'none' && /^Tempo and time signature/.test(back.title || ''), back);
  await p.evaluate(() => document.body.insertAdjacentHTML('beforeend', '<div id="k6p" title="Lane\nClick: x" style="position:fixed;left:300px;top:300px;width:200px;height:60px;z-index:99999;background:#555"><span id="k6c" data-gtip="Verse 1 · Am7" style="display:block;margin:20px;width:80px;height:20px;background:#888"></span></div>'));
  await p.hover('#k6c'); await p.waitForTimeout(700);
  const k6 = await p.evaluate(() => ({ parent: $('#k6p').getAttribute('title'), box: $('#tipbox').textContent, shown: getComputedStyle($('#tipbox')).display }));
  ok('K6 one hint at a time: a tip inside a lane with its own tip keeps the lane quiet', k6.parent === null && k6.shown === 'block' && /Verse 1/.test(k6.box), k6);
  await p.mouse.move(5, 700); await p.waitForTimeout(300);
  ok('K7 the lane gets its tip back after', await p.evaluate(() => $('#k6p').getAttribute('title') === 'Lane\nClick: x'));
  ok('K5 no page errors', errs.length === 0, errs);
  console.log(`\n${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
