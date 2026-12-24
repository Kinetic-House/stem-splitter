// The search box sits dead centre of the window (Andy 2026-12-24), on every tab and both screens, clear of the tabs.
// Usage: node tools/ui_smoke/search.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '/tmp';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  for (const [w, h, tag] of [[1440, 780, 'm1'], [1512, 820, 'mbp'], [2560, 1440, 'monitor']]) {
    const p = await (await b.newContext({ viewport: { width: w, height: h } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
    await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
    const m = () => p.evaluate(() => { const bx = document.querySelector('#lsearch').getBoundingClientRect(), W = document.documentElement.getBoundingClientRect().width;
      const tabs = [...document.querySelectorAll('button,a,span')].filter((e) => /^(Downloads|Library|Exports)$/.test(e.textContent.trim()) && e.offsetParent).map((e) => e.getBoundingClientRect().right);
      return { mid: (bx.left + bx.right) / 2, W, w: bx.width, tabsR: Math.max(0, ...tabs), boxL: bx.left }; });
    const check = async (label) => { const a = await m(); ok(`S ${tag} ${label}: search box centred on the window`, Math.abs(a.mid - a.W / 2) <= 2 && a.w > 300, a);
      ok(`S ${tag} ${label}: clear of the tabs`, a.boxL > a.tabsR + 8, a); };
    await check('Library'); if (tag === 'mbp') { fs.mkdirSync(DIR, { recursive: true }); await p.screenshot({ path: `${DIR}/search-${tag}.png` }); }
    for (const t of ['Downloads', 'Exports']) { await p.evaluate((t) => { const e = [...document.querySelectorAll('button,a,span')].find((x) => x.textContent.trim() === t && x.offsetParent); if (e) e.click(); }, t); await p.waitForTimeout(800); await check(t); }
    await p.setViewportSize({ width: w - 200, height: h }); await p.waitForTimeout(400); await check('window made narrower');
    ok(`S ${tag}: no page errors`, errs.length === 0, errs); await p.context().close(); }
  await b.close(); process.exit(fail ? 1 : 0); })();
