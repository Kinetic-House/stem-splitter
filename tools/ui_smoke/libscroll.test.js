// The Library scrolls smoothly to the bottom (Andy 07:12 Dec 24, thread "Make the Library scroll smoothly to the bottom").
// A 5,000-song list (like his library): scrolling never jumps by itself (scroll anchoring off), only a few rows are built
// per swap, every frame stays quick, no blank rows, and the last song sits at the bottom.
// Usage: node tools/ui_smoke/libscroll.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.waitForTimeout(3500);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.evaluate(() => { if (S.song) closeSong(); const base = S.lib[0], out = []; for (let i = 0; i < 5000; i++) out.push(Object.assign({}, base, { rel: `Big/Artist ${i}/Song ${i}/Artist ${i} - Song ${i} (ful).flac`, title: 'Song ' + i, artist: 'Artist ' + i, name: 'Song ' + i, mtime: 1.7e9 + i * 977, unscanned: i % 3 === 0 }));
    S.lib = out; S.lsort = null; S.trayKey = null; renderTray(); });
  await p.waitForTimeout(400);
  const r = await p.evaluate(async () => { const body = document.querySelector('#tray .lbody'), raf = () => new Promise((f) => requestAnimationFrame(f));
    const res = { anchor: getComputedStyle(body).overflowAnchor, virt: !!S.vWin, jumps: [], blanks: 0, built: 0, worst: 0 };
    const box = body.querySelector('.lvrows'); const mo = new MutationObserver((ms) => { for (const m of ms) res.built += [...m.addedNodes].filter((n) => n.classList && n.classList.contains('lrow')).length; }); mo.observe(box, { childList: true });
    body.scrollTop = 0; await raf(); let shifts = 0; const o = libShift; window.libShift = function (f) { const t = performance.now(), w = S.vWin; o(f); if (S.vWin !== w) shifts++; res.worst = Math.max(res.worst, performance.now() - t); };
    for (let i = 0; i < 900; i++) { const want = Math.min(body.scrollHeight - body.clientHeight, body.scrollTop + 40); body.scrollTop = want; await raf();
      if (Math.abs(body.scrollTop - want) > 1) res.jumps.push([i, want, body.scrollTop]);
      const br = body.getBoundingClientRect(), el = document.elementFromPoint(br.left + 300, br.top + br.height / 2 + 10); if (!el || !el.closest('.lrow[data-rel]')) res.blanks++; }
    window.libShift = o; mo.disconnect(); res.shifts = shifts;
    body.scrollTop = 1e9; await raf(); await raf(); const rows = [...body.querySelectorAll('.lvrows .lrow[data-rel]')], last = rows[rows.length - 1];
    res.lastRel = last && last.dataset.rel; res.wantLast = S.rowRels[S.rowRels.length - 1]; res.gap = last ? Math.round(body.getBoundingClientRect().bottom - last.getBoundingClientRect().bottom) : null;
    res.rowsAt30 = rows.every((x) => Math.round(x.getBoundingClientRect().height) === 30);
    // every drawn row sits exactly where its number says
    const br = body.getBoundingClientRect(), head = body.querySelector('.lhead').getBoundingClientRect().height;
    res.misplaced = rows.filter((x) => { const i = S.rowData.findIndex((d) => d.rel === x.dataset.rel); return Math.abs(x.getBoundingClientRect().top - br.top + body.scrollTop - head - i * 30) > 1; }).length;
    return res; });
  ok('L1 scroll anchoring is off on the song list', r.anchor === 'none', r.anchor);
  ok('L2 the 5,000-song list draws only the rows near the screen', r.virt, r);
  ok('L3 scrolling never jumps by itself', !r.jumps.length, r.jumps.slice(0, 5));
  ok('L4 no blank rows while scrolling', !r.blanks, r.blanks);
  ok('L5 each swap builds only the rows scrolling in (not the whole ~90-row window)', r.shifts && r.built / r.shifts < 45, { built: r.built, shifts: r.shifts });
  ok('L6 the last song sits at the bottom of the list', r.lastRel === r.wantLast && Math.abs(r.gap) <= 1, r);
  ok('L7 drawn rows are 30 px and each in its place', r.rowsAt30 && !r.misplaced, r);
  ok('L8 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} Library scroll checks passed (worst swap ${r.worst.toFixed(1)} ms)`); await b.close(); process.exit(fail ? 1 : 0); })();
