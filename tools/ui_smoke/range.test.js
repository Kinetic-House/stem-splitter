// Shift-click picks a range, Cmd-click adds/removes one, count in the footer: Downloads, Exports and the Lab (Andy Dec 26).
// Usage: node tools/ui_smoke/range.test.js http://localhost:8771/   (run.sh seeds seed_downloads.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage();
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  for (const [tab, view] of [['downloads', '#dlview'], ['export', '#xview']]) {
    await p.click(`#rphd [data-rp=${tab}]`); await p.waitForTimeout(2500);
    const rows = `${view} .lrow[data-pvrow]`, n = await p.locator(rows).count();
    if (n < 3) { ok(`${tab}: enough songs to test (${n})`, tab === 'export', n); continue; }
    await p.locator(rows).nth(0).click({ modifiers: ['Meta'] }); await p.waitForTimeout(200);
    await p.locator(rows).nth(2).click({ modifiers: ['Shift'] }); await p.waitForTimeout(300);
    let c = await p.locator(`${view} .lrow.picked`).count(), f = await p.locator(`${view} .slpick`).textContent();
    ok(`${tab}: shift-click picks the range`, c === 3 && /3 songs picked/.test(f), [c, f]);
    await p.locator(rows).nth(1).click({ modifiers: ['Meta'] }); await p.waitForTimeout(300);
    c = await p.locator(`${view} .lrow.picked`).count(); ok(`${tab}: Cmd-click removes one`, c === 2, c);
    await p.keyboard.press('Escape'); await p.waitForTimeout(300);
    c = await p.locator(`${view} .lrow.picked`).count(); ok(`${tab}: Esc clears`, c === 0 && !(await p.locator(`${view} .slpick`).count()), c);
  }
  // the Lab tab (Andy's card Dec 26) lists the test's songs in the Library list: the same picking works there
  await p.click('#rphd [data-rp=tests]'); await p.waitForTimeout(1500);
  if (!(await p.evaluate(() => !!testRun()))) { await p.evaluate(() => testsMakeNext()); await p.waitForTimeout(3000); }
  await p.evaluate(() => hlHide(true)); await p.waitForTimeout(300);
  { const rows = '#tray .lrow[data-rel]', n = await p.locator(rows).count();
    if (n < 3) ok(`lab: enough test songs to test (${n})`, false, n);
    else { await p.locator(rows).nth(0).click({ modifiers: ['Meta'] }); await p.waitForTimeout(200);
      await p.locator(rows).nth(2).click({ modifiers: ['Shift'] }); await p.waitForTimeout(300);
      let c = await p.locator('#tray .lrow.picked').count(); const f = await p.evaluate(() => (document.body.innerText.match(/\d+ (songs? )?picked/) || [''])[0]);
      ok('lab: shift-click picks the range', c === 3 && /^3 /.test(f), [c, f]);
      await p.locator(rows).nth(1).click({ modifiers: ['Meta'] }); await p.waitForTimeout(300);
      c = await p.locator('#tray .lrow.picked').count(); ok('lab: Cmd-click removes one', c === 2, c);
      await p.keyboard.press('Escape'); await p.waitForTimeout(300);
      c = await p.locator('#tray .lrow.picked').count(); ok('lab: Esc clears', c === 0, c); } }
  console.log(`${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
