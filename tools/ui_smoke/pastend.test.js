// Old parts past the end of the song can't be seen or reached, so they never refuse an Outro (Andy 01:03 UTC Dec 30).
// Usage: node tools/ui_smoke/pastend.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(); let fail = 0, n = 0; const ok = (t, c, x) => { n++; if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + t + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await b.newPage({ viewport: { width: 1440, height: 780 } }), errs = []; p.on('pageerror', (e) => errs.push(e.message)); const saves = [];
  await p.route('**/api/song/save', (r) => { saves.push(JSON.parse(r.request().postData()).edit); r.fulfill({ json: { ok: true } }); });
  await p.goto(URL); await p.waitForTimeout(2500);
  // verse, then `last` at beat 24, then what's left past the end
  const setup = (last, extra) => p.evaluate(async ([last, extra]) => { if (!S.info) { await openSong(S.tray[0].rel, false, true); } await new Promise((r) => setTimeout(r, 900));
    const end = beatAt(S.full.dur), z = Math.ceil(end) + 8; S.locked = false; S.undo = []; S.edit.parts = [{ b: 0, name: 'Verse', by: 'andy' }, { b: 24, name: last, by: 'andy' }].concat(extra ? [{ b: z, name: 'Bridge', by: 'andy' }, { b: z + 40, name: 'Instrumental', by: 'andy' }] : [{ b: 32, name: 'Chorus', by: 'andy' }]); draw(); return { end, z }; }, [last, extra]);
  const press = async (sel) => { await p.evaluate((sel) => { barPickAt(BAR_FUL, 24, sel); document.activeElement && document.activeElement.blur(); }, sel); await p.keyboard.press('8'); await p.waitForTimeout(150);
    return p.evaluate(() => ({ ps: partsNow().map((q) => q.name), toast: $('#toast').style.display !== 'none' ? $('#toast').textContent : '' })); };
  let e = await setup('', true), r = await p.evaluate(() => { barPickAt(BAR_FUL, 24, true); return S.selRange[1]; }); ok('the picked last part ends with the sound, not at the hidden part', r <= e.end + 1 && r > 24, { r, e });
  for (const sel of [true, false]) { await setup('', true); r = await press(sel); ok(`8 on the last part makes it the Outro (${sel ? 'highlighted' : 'play line'}) and says what went`, r.ps.join() === 'Verse,Outro' && /Removed 2 old parts past the end/.test(r.toast), r); }
  await p.keyboard.press('Meta+z'); await p.waitForTimeout(150); r = await p.evaluate(() => partsNow().map((q) => q.name)); if (r.length !== 4) { await p.keyboard.press('Control+z'); await p.waitForTimeout(150); r = await p.evaluate(() => partsNow().map((q) => q.name)); } ok('⌘Z brings them back', r.join() === 'Verse,,Bridge,Instrumental', r);
  await setup('', true); r = await p.evaluate(() => { barRename(BAR_FUL, 24, 'Outro'); return partsNow().map((q) => q.name); }); ok('the name row works too', r.join() === 'Verse,Outro', r);
  await setup('', true); r = await p.evaluate(() => { barRename(BAR_FUL, 24, 'Chorus'); return partsNow().map((q) => q.name); }); ok('any other name leaves them alone', r.join() === 'Verse,Chorus,Bridge,Instrumental', r);
  for (const last of ['', 'Chorus']) { await setup(last, true); r = await p.evaluate(() => { const it = barMenuItems(BAR_FUL, 26).filter(Boolean).find((x) => /past the end/.test(x[0])), none = barMenuItems(BAR_FUL, 4).filter(Boolean).some((x) => /past the end/.test(x[0])); if (it) it[1](); return { label: it && it[0], none, ps: partsNow().map((q) => q.name) }; });
    ok(`right-click on the last ${last || 'blank'} part removes them`, r.label === 'Remove 2 old parts past the end of the song' && !r.none && r.ps.join() === `Verse,${last}`, r); }
  await setup('', false); r = await press(true); ok('a real part after it still refuses the Outro', r.ps.join() === 'Verse,,Chorus' && /always the last part/.test(r.toast), r);
  ok('no page errors', !errs.length, errs);
  await b.close(); console.log(`${n - fail}/${n}`); process.exit(fail ? 1 : 0); })();
