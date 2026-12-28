// Settings by pipeline step (Andy's grill Dec 24): App | Downloads | Library | Exports nav, one page per step, every
// row with an ⓘ hint, switches and dropdowns save app-wide (same settings for every song, no folder presets).
// Usage: node tools/ui_smoke/settings.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '/tmp';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.waitForTimeout(3000);
  await p.keyboard.press('Meta+,'); await p.waitForTimeout(1200);
  const nav = await p.evaluate(() => ({ groups: [...document.querySelectorAll('#settings .pscope')].map((x) => x.textContent), pages: [...document.querySelectorAll('#settings .pnb')].map((x) => x.dataset.psec) }));
  ok('S1 nav groups App, Downloads, Library, Exports', nav.groups.join() === 'App,Downloads,Library,Exports', nav);
  ok('S2 20 pages in pipeline order', nav.pages.join() === 'general,download,cuts,lossless,rename,split,beats,bar1,hits,key,chords,marks,parts,groove,vocal,fills,check,export,rack,clips', nav);
  const shape = await p.evaluate(() => [...document.querySelectorAll('#settings .pbody>.card')].map((c) => ({ k: c.dataset.sec, head: !!c.querySelector('.psect .pst'), desc: !!c.querySelector('.pdesc'),
    bare: [...c.querySelectorAll('.plab')].filter((r) => !r.querySelector('.tipi') && !r.querySelector('.plt>b')).map((r) => r.textContent.trim().slice(0, 30)) })));
  ok('S3 every page has a title and a one-line description', shape.every((x) => x.head && x.desc), shape.filter((x) => !x.head || !x.desc));
  ok('S4 every setting row has an ⓘ hint', shape.every((x) => !x.bare.length), shape.filter((x) => x.bare.length));
  ok('S5 no folder preset row anywhere (same for every song)', !(await p.$('#settings [data-presetpick]')));
  ok('S6 no watched folder row', !(await p.evaluate(() => /Watched folder/.test(document.querySelector('#settings').textContent))));
  await p.click('#settings .pnb[data-psec=chords]'); await p.waitForTimeout(200);
  await p.click('#settings .card.on .psect .seg button:nth-child(2)'); await p.waitForTimeout(600);
  const off = await p.evaluate(() => api('/api/settings').then((s) => s.chordsOn));
  ok('S7 a step\'s Off switch saves app-wide and greys the step in the nav', off === false && await p.evaluate(() => document.querySelector('#settings .pnb[data-psec=chords]').classList.contains('off')), off);
  await p.click('#settings .card.on .psect .seg button:nth-child(1)'); await p.waitForTimeout(600);
  await p.click('#settings .pnb[data-psec=beats]'); await p.waitForTimeout(200);
  await p.selectOption('#settings .card.on select[data-k="answers.feel"]', 'half'); await p.waitForTimeout(600);
  const fe = await p.evaluate(() => api('/api/settings').then((s) => s.answers && s.answers.feel));
  ok('S8 a dropdown inside a setting (Felt tempo) saves', fe === 'half', fe);
  await p.selectOption('#settings .card.on select[data-k="answers.feel"]', 'auto'); await p.waitForTimeout(400);
  await p.click('#settings .pnb[data-psec=marks]'); await p.waitForTimeout(200);
  ok('S9 Problem marks has the five kinds + missing-stem rule + quiet stem', (await p.$$('#settings .card.on [data-sw^="mark"]')).length >= 5 && !!(await p.$('#settings .card.on [data-sw="missingOnlyIfSound"]')) && !!(await p.$('#settings .card.on select[data-k=gainWarnDb]')));
  await p.click('#settings .pnb[data-psec=rack]'); await p.waitForTimeout(300);
  const rk = await p.evaluate(() => ({ pads: document.querySelectorAll('#settings .rkpad').length, stems: document.querySelectorAll('#settings .rkstem').length, low: document.querySelector('#settings .rkgrid .rkpad:nth-child(13) small').textContent }));
  ok('S10 Drum rack: 16 pads, C1 bottom-left, 4 stem boxes', rk.pads === 16 && rk.stems === 4 && rk.low === 'C1', rk);
  await p.selectOption('#settings .card.on select[data-rks="drm:vol"]', '-6'); await p.waitForTimeout(600);
  const vol = await p.evaluate(() => api('/api/rack', {}).then((r) => r.default.stems.drm.vol));
  ok('S11 a stem\'s Volume saves to the Default rack', vol === -6, vol);
  await p.selectOption('#settings .card.on select[data-rks="drm:vol"]', '-12'); await p.waitForTimeout(400);
  await p.click('#settings .pnb[data-psec=check]'); await p.waitForTimeout(200);
  await p.selectOption('#settings .card.on select[data-ls="stemapp.ssQuality"]', 'cheaper'); await p.waitForTimeout(200);
  ok('S12 Check quality is kept in this browser for the warp', await p.evaluate(() => localStorage.getItem('stemapp.ssQuality') === 'cheaper' && WP_SS_CHEAP === 1));
  await p.selectOption('#settings .card.on select[data-ls="stemapp.ssQuality"]', 'best');
  fs.mkdirSync(DIR, { recursive: true }); await p.click('#settings .pnb[data-psec=beats]'); await p.waitForTimeout(200); await p.screenshot({ path: `${DIR}/settings-beats.png` });
  ok('S13 no page errors', errs.length === 0, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
