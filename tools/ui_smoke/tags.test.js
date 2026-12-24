// One song list with Live-tag boxes (Andy's grill Dec 24 00:56-02:16 UTC, thread "Design a look for Ableton tag values"):
// Status | ▶ | Song · Artist | BPM Key Chords Genre Drums Time | Date Modified on every tab, the tag block in the middle of the
// list, real ♯ ♭ signs, Key / part / Genre edges, ▶ always there (pause while playing), Bbm finds A#m, right-click Send to
// Export, no line left of the search box.
// Usage: node tools/ui_smoke/tags.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3000);
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  // give two songs chords per part and a groove, as Scan writes them (chord_sum.parts, marks drums)
  await p.evaluate(() => { const L = S.lib; L[0].cparts = [{ n: 'Chorus', c: 'A#m F# G#', num: '1-b6-b7' }, { n: 'Verse 2', c: 'A#m G#', num: '1-b7' }]; L[0].drums = 'Hip-hop';
    L[1].cparts = [{ n: 'Pre-Chorus', c: 'Bb Eb', num: '1-4' }]; S.trayKey = null; renderTray(); });
  await p.waitForTimeout(500);
  const t = await p.evaluate(() => { const body = document.querySelector('#tray .lbody'), head = [...body.querySelectorAll('.lhead>span')].filter((x) => getComputedStyle(x).display !== 'none').map((x) => x.textContent.trim()).filter(Boolean);
    const r0 = body.querySelector('.lrow[data-rel]'), box = (c) => r0.querySelector(`.${c} .tg`), sh = (el) => el ? getComputedStyle(el).boxShadow : '';
    const tags = ['c-bpm', 'c-key', 'c-chords', 'c-genre', 'c-drums', 'c-feel'].map((c) => r0.querySelector('.' + c).getBoundingClientRect()).filter((r) => r.width);
    const lb = body.getBoundingClientRect(), mid = (tags[0].left + tags[tags.length - 1].right) / 2;
    const ch = [...r0.querySelectorAll('.c-chords .tg')];
    return { head, mid, centre: lb.left + body.clientWidth / 2, key: box('c-key').innerHTML, keyEdge: sh(box('c-key')), sgFont: getComputedStyle(r0.querySelector('.c-key .sg')).fontFamily,
      chords: ch.map((x) => x.textContent), chordEdge: ch.map(sh), chordTip: ch.map((x) => x.title), genreEdge: sh(box('c-genre')), bpmEdge: sh(box('c-bpm')), drums: box('c-drums').textContent,
      time: r0.querySelector('.c-feel').textContent, timeBox: !!r0.querySelector('.c-feel .tg'), date: r0.querySelector('.c-date').getBoundingClientRect().right, right: lb.right,
      pre: [...body.querySelectorAll('.lrow[data-rel]')][1].querySelector('.c-chords .tg').innerHTML,
      partV: getComputedStyle(document.documentElement).getPropertyValue('--part-verse').trim(), minor: getComputedStyle(document.documentElement).getPropertyValue('--key-minor').trim() }; });
  ok('T1 columns: Status | Song · Artist | BPM Key Chords Genre Drums Time | Date Modified (no Era, Vocals)', t.head.join('|') === 'Status|Song · Artist|BPM|Key|Chords|Genre|Drums|Time|Date Modified', t.head);
  ok('T2 the tag block sits in the middle of the list, Date Modified at the right edge', Math.abs(t.mid - t.centre) < 12 && t.right - t.date < 20, t);
  ok('T3 keys and chords use real music signs (Bravura Text), stored text keeps #/b', /\u266F/.test(t.key) && /Bravura/.test(t.sgFont) && /\u266D/.test(t.pre), t);
  ok('T4 minor key = red edge; chords one box per part in its colour (Verse 2 = verse), numbers with ♭ on hover', /inset/.test(t.keyEdge) && t.chords.join('|') === 'A\u266Fm F\u266F G\u266F|A\u266Fm G\u266F' && t.chordTip[0] === 'Chorus · 1-\u266D6-\u266D7\nA\u266F minor: A\u266F C\u266F E\u266F\nF\u266F major: F\u266F A\u266F C\u266F\nG\u266F major: G\u266F B\u266F D\u266F' && t.chordEdge[1] !== t.chordEdge[0] && /inset/.test(t.chordEdge[1]), t);
  ok('T5 Genre has its edge, BPM and Drums plain boxes, Time plain words', /inset/.test(t.genreEdge) && (t.bpmEdge === 'none' || !/inset/.test(t.bpmEdge)) && t.drums === 'Hip-hop' && t.time && !t.timeBox, t);
  // ▶ always there, lit on hover, pause while playing
  const pl = await p.evaluate(() => { const rows = [...document.querySelectorAll('#tray .lrow[data-rel]')], b = rows[3].querySelector('.pvplay');
    return { vis: getComputedStyle(b).visibility, bg: getComputedStyle(b).backgroundColor }; });
  await p.hover('#tray .lrow[data-rel]:nth-of-type(4)'); await p.waitForTimeout(200);
  const hov = await p.evaluate(() => { const r = document.querySelector('#tray .lrow[data-rel]:hover .pvplay'); return r ? getComputedStyle(r).backgroundColor : ''; });
  await p.evaluate(() => document.querySelectorAll('#tray .lrow[data-rel]')[2].querySelector('.pvplay').click()); await p.waitForTimeout(1500);
  const on = await p.evaluate(() => { const r = document.querySelector('#tray .lrow.pvrow'); if (!r) return null; const s = r.querySelectorAll('.pvplay svg'); return { rel: r.dataset.rel, play: getComputedStyle(s[0]).display, pause: getComputedStyle(s[1]).display, bg: getComputedStyle(r.querySelector('.pvplay')).backgroundColor }; });
  ok('T6 ▶ always visible, lit on the row under the mouse, a white pause button while its song plays', pl.vis === 'visible' && hov && hov !== pl.bg && on && on.play === 'none' && on.pause !== 'none' && on.bg === 'rgb(255, 255, 255)', { pl, hov, on });
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/tags-library.png`, clip: { x: 0, y: 0, width: 1440, height: 260 } });
  await p.evaluate(() => pvStop());
  // search: Bbm finds A#m
  await p.fill('#lsq', 'bbm'); await p.waitForTimeout(400);
  const bb = await p.$$eval('#tray .lrow[data-rel] .c-key', (xs) => xs.map((x) => x.textContent));
  await p.fill('#lsq', ''); await p.waitForTimeout(300);
  ok('T7 typing Bbm finds the A#m songs (b and # both work)', bb.length >= 1 && bb.every((k) => k === 'A\u266Fm'), bb);
  // right-click: Send to Export (greyed for a song that isn't set)
  await p.click('#tray .lrow[data-rel] .c-song', { button: 'right' }); await p.waitForTimeout(300);
  const menu = await p.$$eval('#ctx button', (bs) => bs.map((x) => x.textContent.trim()));
  await p.keyboard.press('Escape');
  ok('T8 right-click a song: Send to Export first', menu[0] === 'Send to Export', menu);
  // no line between the tabs' header and the top bar
  const gap = await p.evaluate(() => { const a = document.querySelector('#rphd').getBoundingClientRect(), t2 = document.querySelector('#topbar').getBoundingClientRect(), s = getComputedStyle(document.querySelector('#topbar')).boxShadow;
    return { gap: t2.left - a.right, shadow: s }; });
  ok('T9 no line left of the search box (the top bar covers the gap after the tabs)', gap.gap <= 0 || /-\d+px 0px 0px/.test(gap.shadow.replace(/rgb\([^)]*\)\s*/, '')), gap);
  // Downloads and Exports: same columns
  for (const [tab, v] of [['downloads', '#dlview'], ['export', '#xview']]) {
    await p.click(`#rphd [data-rp=${tab}]`); await p.waitForTimeout(2000);
    const h = await p.$$eval(`${v} .lhead>span`, (xs) => xs.filter((x) => getComputedStyle(x).display !== 'none').map((x) => x.textContent.trim()).filter(Boolean).join('|'));
    ok(`T10 ${tab}: the same columns`, h === t.head.join('|'), h);
  }
  ok('T11 no page errors', !errs.length, errs);
  console.log(`${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0);
})();
