// The Export tab's settings are the app-wide settings (Andy's grill Dec 24: one set for every song). A change there
// must reach /api/settings, the place Export reads, not an old folder preset that nothing reads any more.
// Usage: node tools/ui_smoke/xpsettings.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1512, height: 820 } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.evaluate(() => { S.folder = 'Motown';  /* a real folder: the old code gave it its own preset copy and saved there */ setTab('export'); procRender(true); }); await p.waitForTimeout(1200);
  const sel = await p.$('#proc select[data-xp="settings.quant"]');
  ok('X1 the Export tab shows its settings', !!sel);
  const pickIn = (v) => p.evaluate((v) => { const e = document.querySelector('#proc select[data-xp="settings.quant"]'); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); }, v);  // the Clips group may be folded
  if (sel) {
    const cur = await sel.evaluate((e) => e.value), opts = await sel.evaluate((e) => [...e.options].map((o) => o.value));
    const pick = opts.find((v) => v !== cur); await pickIn(pick); await p.waitForTimeout(1200);
    const st = await p.evaluate(() => fetch('/api/settings').then((r) => r.json()));
    ok('X2 a change is saved to the app-wide settings', st.quant === pick, { want: pick, got: st.quant });
    const v = await p.evaluate(() => { const c = document.querySelector('#proc [data-xp="settings.export.cut"]:not(.on)'); if (!c) return null; c.click(); return c.dataset.v; });
    if (v != null) { await pickIn(cur); await p.waitForTimeout(1200);
      const s2 = await p.evaluate(() => fetch('/api/settings').then((r) => r.json()));
      ok('X3 two quick changes both save', s2.quant === cur && (s2.export || {}).cut === v, { quant: s2.quant, cut: (s2.export || {}).cut, v }); }
  }
  ok('X4 no page errors', !errs.length, errs);
  await b.close(); process.exit(fail ? 1 : 0); })();
