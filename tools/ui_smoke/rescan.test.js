// One smart Rescan (Andy's card 07:25 Dec 20, thread "Find what in the app could be unified"): a folder's right-click
// "Rescan this folder (N out of date)…" opens one dark question box with what happens to each kind of song; the box
// adds the up-to-date ones; Esc closes; Enter runs (backed up, undo on the menu). Update to today's Bar 1, Re-run and
// Keep finished songs are gone.  Usage: node tools/ui_smoke/rescan.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const ev = (f, a) => p.evaluate(f, a);
  await p.click('#rphd [data-rp=home]'); await p.waitForTimeout(1000);
  const rows = await p.$$('#rptop .rptr[data-open]'); const row = rows[rows.length - 1], bx = await row.boundingBox();
  const menu = async () => { await p.mouse.click(bx.x + 60, bx.y + bx.height / 2, { button: 'right' }); await p.waitForTimeout(800); return ev(() => [...document.querySelectorAll('#ctx button')].map((x) => x.textContent)); };
  const plan = await ev(() => api('/api/rescan/plan', { prefix: 'R&B' }));
  const fm = await menu();
  ok('R1 the menu says how many songs are out of date', fm.some((t) => /^Rescan this folder \(\d+ out of date\)/.test(t)), fm);
  ok('R2 no "Update N songs to today\'s Bar 1" item', !fm.some((t) => /today's Bar 1/.test(t)), fm);
  await p.getByText(/^Rescan this folder/).click(); await p.waitForTimeout(400);
  const pop = await ev(() => { const el = document.querySelector('#rescanask'); return el && { txt: el.innerText, go: el.querySelector('#rs-go').innerText, shown: getComputedStyle(el).display, focus: document.activeElement && document.activeElement.id }; });
  const nOut = plan.new.length + plan.older.length + plan.settings.length;
  ok('R3 one dark question box, not a browser confirm', !!pop && pop.shown === 'flex', pop);
  ok('R4 it counts the out-of-date songs and the kept ones', !!pop && (!plan.older.length || /scanned by an older Scan/.test(pop.txt)) && (!plan.kept || /never change/.test(pop.txt)) && pop.go.includes(`Rescan ${nOut} song`), [pop, plan]);
  ok('R5 the orange button has the focus (Enter runs it)', !!pop && pop.focus === 'rs-go', pop);
  if (plan.fresh.length) { await p.check('#rs-all'); await p.waitForTimeout(150);
    const go2 = await ev(() => document.querySelector('#rs-go').innerText); ok('R6 the box adds the up-to-date songs', go2.includes(`Rescan ${nOut + plan.fresh.length} song`), go2); }
  else ok('R6 no box when every song is out of date or kept', !(await p.$('#rs-all')), plan);
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  ok('R7 Esc closes it (and removes it, so Enter-to-Set still works)', !(await p.$('#rescanask')));
  await ev(() => COG.onclick()); await p.waitForTimeout(900);
  const prefs = await ev(() => ({ keep: document.querySelector('#settings').innerText.includes('Keep finished songs'), rerun: !!document.querySelector('#prerun') }));
  ok('R8 Preferences has no Keep finished songs and no Re-run button', !prefs.keep && !prefs.rerun, prefs);
  await ev(() => COG.onclick()); await p.waitForTimeout(400);
  const setNow = () => ev(() => (S.lib || []).filter((d) => d.locked).map((d) => d.rel).sort().join('|'));
  const set0 = await setNow();
  if (nOut) { await menu(); await p.getByText(/^Rescan this folder/).click(); await p.waitForTimeout(400); await p.keyboard.press('Enter'); await p.waitForTimeout(2500);
    const after = await ev(() => api('/api/undo/list', {})), rs = (after.items || []).find((x) => x.kind === 'rescan' && !x.undone);
    ok('R9 Enter runs it, with an undo in the one Undo list', !(await p.$('#rescanask')) && !!rs && /Rescan .*song/.test(rs.what), after.items);
    await ev(() => listChanged()); await p.waitForTimeout(1200);
    ok('R12 Enter in the box never sets the open song', (await setNow()) === set0, [set0, await setNow()]);
    const fm2 = await menu(); ok('R10 the folder menu has no Undo of its own (it is in Undo…)', !fm2.some((t) => /^Undo/.test(t)), fm2); await p.keyboard.press('Escape'); }
  ok('R11 no page errors', errs.length === 0, errs);
  console.log(`${pass}/${pass + fail} rescan checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
