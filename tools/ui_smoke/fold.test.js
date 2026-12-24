// Fold the pads (Andy 2026-12-21): a button hides the pads and the waveform runs the whole width of the window; the pick is remembered.
// Usage: node tools/ui_smoke/fold.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright'); const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8771/', DIR = process.argv[3] || '/tmp';
(async () => { const b = await chromium.launch(); let fail = 0; const ok = (n, c, x) => { if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  for (const [w, h, tag] of [[1440, 780, 'm1'], [2560, 1440, 'monitor']]) {
    const p = await (await b.newContext({ viewport: { width: w, height: h } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
    await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
    const rel = await p.evaluate(() => (S.lib || [])[0].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500);
    const m = () => p.evaluate(() => { const z = UIZ.z, r = (s) => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return b.width ? { l: b.left * z, r: b.right * z, w: b.width * z } : null; };
      return { cv: r('#cv'), pads: r('#rpbot'), btnIn: !!document.querySelector('#rksong #padsfold'), btnBar: !!document.querySelector('#songbar #padsfold'), name: !!document.querySelector('#songbar .nm'), lib: r('#lib'), iw: innerWidth * z }; });
    const a = await m(); ok(`F1 ${tag}: pads show, fold button in the pads header`, a.pads && a.btnIn && a.cv.l > 200, a);
    { const c = await p.evaluate(() => { const want = (n) => { const d = document.createElement('i'); d.style.background = padColour(n); document.body.append(d); const v = getComputedStyle(d).backgroundColor; d.remove(); return v; };
        const pads = [...document.querySelectorAll('#rpbot .rkpad')].filter((x) => /^(Intro|Verse|Chorus)/.test(x.textContent.trim()));
        return pads.map((x) => [x.textContent.trim().split(/\s/)[0], getComputedStyle(x).backgroundColor, want(x.textContent.trim().split(/\s/)[0])]); });
      ok(`F1b ${tag}: pads wear the parts bar's colours (Intro gold, not grey; walkthrough Dec 24)`, c.length > 0 && c.every(([, g, w]) => g === w), c); }
    await p.click('#padsfold'); await p.waitForTimeout(500); const f = await m();
    ok(`F2 ${tag}: folded, pads gone, waveform runs left edge to right edge`, !f.pads && f.cv.l < 4 && f.cv.r > f.iw - 12, f);
    ok(`F3 ${tag}: fold button and song name sit on the song bar`, f.btnBar && f.name, f);
    { const g = await p.evaluate(() => { const t = document.querySelector('#tagsbtn'), m = document.querySelector('#sbmid'); return t && m ? Math.round(t.getBoundingClientRect().left - m.getBoundingClientRect().right) : null; });
      ok(`F3b ${tag}: folded, the Tags button keeps its gap after the tempo box (walkthrough Dec 24)`, g === null || g >= 4, g); }
    ok(`F4 ${tag}: the folders and song list stay where they were`, Math.abs(f.lib.l - a.lib.l) < 1, { a: a.lib, f: f.lib });
    if (tag === 'm1' || tag === 'monitor') { fs.mkdirSync(DIR, { recursive: true }); await p.screenshot({ path: `${DIR}/fold-${tag}.png` }); }
    await p.reload(); await p.waitForTimeout(3500); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2000); const r2 = await m();
    ok(`F5 ${tag}: still folded after a reload`, !r2.pads && r2.cv.l < 4, r2);
    await p.keyboard.down('Meta'); await p.keyboard.down('Alt'); await p.keyboard.press('KeyB'); await p.keyboard.up('Alt'); await p.keyboard.up('Meta'); await p.waitForTimeout(500); const k = await m();
    ok(`F6 ${tag}: ⌘⌥B brings the pads back`, k.pads && k.btnIn && Math.abs(k.cv.l - a.cv.l) < 2, k);
    ok(`F7 ${tag}: no page errors`, errs.length === 0, errs); await p.context().close(); }
  await b.close(); process.exit(fail ? 1 : 0); })();
