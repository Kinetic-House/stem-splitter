// Naming a highlight in Check changes only the highlight (Andy 20:08 UTC Dec 29: the whole part under it changed).
// Usage: node tools/ui_smoke/highlight.test.js http://localhost:8771/ [shots dir]   (seed_partsagain.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 } })).newPage(), errs = []; p.on('pageerror', (e) => errs.push(e.message));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]'); await p.waitForTimeout(1200); await p.evaluate(() => hlHide(true)); await p.click('#rpgo');
  await p.waitForFunction(() => S.song && railsOn() && rlQ() && rlQ().k === 'pline' && S.full, null, { timeout: 20000 }); await p.waitForTimeout(1200);
  const first = await p.evaluate(() => JSON.stringify(partsNow())), list = () => p.evaluate(() => partsNow().map((x) => x.b + ' ' + x.name).join(', '));
  const at = (beat) => p.evaluate((x) => { const r = $('#cv').getBoundingClientRect(); return [r.left + beatToX(x, r.width), r.top + r.height * 0.5]; }, beat);
  // a fresh start on the Pre (64 to 112), then a real drag over 68 to 72
  const mark = async (from = 68, to = 72) => { await p.evaluate((o) => { setParts(JSON.parse(o)); S.selRange = null; S.sel = 'cursor'; $('#ctx').style.display = 'none'; RL.i = 3; rlGo(); stop(); zoomTo(-1e9, 1e9); }, first); await p.waitForTimeout(250);
    const a = await at(from), z = await at(to); await p.mouse.move(...a); await p.mouse.down(); await p.mouse.move((a[0] + z[0]) / 2, a[1], { steps: 4 }); await p.mouse.move(...z, { steps: 4 }); await p.mouse.up(); await p.waitForTimeout(200); };
  const menu = async (beat) => { const m = await at(beat); await p.mouse.click(m[0], m[1], { button: 'right' }); await p.waitForTimeout(200); return p.evaluate(() => $('#ctx').innerText); };
  const take = async (n) => { await p.evaluate((t) => [...document.querySelectorAll('#ctx button')].find((x) => x.textContent.startsWith(t)).click(), n); await p.waitForTimeout(250); };
  const want = (n) => `-8 Intro, 0 Verse, 32 Verse, 64 Pre, 68 ${n}, 72 Pre, 112 Chorus, 120 Outro`;
  await mark(); await menu(70); if (SHOTS) await p.screenshot({ path: `${SHOTS}/highlight-menu.png` }); await take('Bridge');
  ok('H1 right-click on a highlight names only the highlight', await list() === want('Bridge'), await list());
  await p.keyboard.press('7'); await p.waitForTimeout(250);
  ok('H2 a number straight after corrects that same part', await list() === want('Instrumental'), await list());
  await mark(); await p.keyboard.press('6'); await p.waitForTimeout(200); await p.keyboard.press('4'); await p.waitForTimeout(200);
  ok('H3 number, then another number: still only the highlight', await list() === want('Chorus'), await list());
  await p.evaluate(() => rlGo()); await p.waitForTimeout(300); await p.keyboard.press('2'); await p.waitForTimeout(200);
  ok('H4 once the question plays again a number names its own part', /64 Verse, 68 Chorus/.test(await list()), await list());
  await mark(); await menu(90); await take('Bridge');
  ok('H5 right-click beside the highlight still names the part under the mouse', /64 Bridge, 112 Chorus/.test(await list()), await list());
  await mark(); await p.evaluate(() => handWake()); await p.waitForTimeout(400); const on = await p.evaluate(() => handOn()), sel = await p.evaluate(() => JSON.stringify(S.selRange)), t = await menu(70);
  ok('H6 after a tempo fix the menu has Quantize and the names', on && /Quantize/.test(t) && /Bridge/.test(t), { on, sel, t }); await take('Bridge');
  ok('H7 and naming there works too', await list() === want('Bridge'), await list());
  ok('H8 no page errors', !errs.length, errs);
  console.log(`${pass} ok, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
