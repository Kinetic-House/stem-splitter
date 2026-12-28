// Scan's quiet "not sure" mark (Andy's card Dec 27 23:22 UTC, docs/DESIGN.md §37): a small grey ? after Ready on a song
// where Scan's two listens disagreed; the hover says why; it asks nothing (grey, no orange, no tab dot); a song he
// checked never shows it; "unsure" in the search box finds them; within Ready they sort after the sure ones.
// Needs the sandbox seeded by seed_unsure.py before the server starts. Usage: node tools/ui_smoke/unsure.test.js http://localhost:8771/ [shots dir]
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage();
  const errs = []; p.on('pageerror', (e) => errs.push(String(e)));
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const cells = () => p.$$eval('#tray .lrow[data-rel] .c-status', (es) => es.filter((e) => e.offsetParent).map((e) => ({ t: e.textContent.trim(), cls: e.className, tip: e.title || e.dataset.ttl || '',
    color: getComputedStyle(e).color, q: !!e.querySelector('.st-q'), qColor: e.querySelector('.st-q') ? getComputedStyle(e.querySelector('.st-q')).color : '',
    w: e.scrollWidth - e.clientWidth, rel: e.closest('.lrow').dataset.rel })));
  const grey = await p.evaluate(() => { const d = document.createElement('i'); d.style.color = 'var(--text-quiet)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; });
  const lib = await p.evaluate(() => S.lib.filter((d) => d.rel).map((d) => ({ rel: d.rel, unsure: d.unsure || '', set: !!d.set })));
  const un = lib.filter((d) => d.unsure);
  ok('U1 the list carries the reason for exactly the one song Scan set itself (not the one he checked)', un.length === 1 && /two tempos/.test(un[0].unsure), un);
  let c = await cells(); const cell = c.find((x) => x.rel === (un[0] || {}).rel) || {};
  ok('U2 its Status reads Ready with a small ? in the same grey (never orange)', cell.q && /^Ready\?/.test(cell.t.replace(/\s/g, '')) && cell.color === grey && cell.qColor === grey && !/st-wait/.test(cell.cls), cell);
  ok('U3 the hover says Scan wasn’t sure, why, and that there is nothing to do', /^Scanned · Check it/.test(cell.tip) && /Scan wasn’t sure of the tempo or Bar 1: two listens heard two tempos \(95 and 127\)/.test(cell.tip) && /Nothing to do unless it sounds off/.test(cell.tip), cell.tip);
  ok('U4 the mark fits the Status column (nothing cut off)', cell.w <= 0, cell.w);
  ok('U5 no other row shows the mark', c.filter((x) => x.q).length === 1, c.filter((x) => x.q));
  const ready = c.filter((x) => /^Ready/.test(x.t));
  ok('U6 within Ready the unsure song comes after the sure ones', ready.length > 1 && ready[ready.length - 1].rel === cell.rel, ready.map((x) => x.t));
  ok('U7 it puts no orange dot on the Library tab by itself', await p.evaluate((rel) => !S.lib.some((d) => d.rel === rel && (d.unscanned || d.oldscan)), cell.rel));
  if (SHOTS) await p.screenshot({ path: SHOTS + '/unsure-library.png', clip: { x: 0, y: 0, width: 1440, height: 340 } });
  await p.fill('#lsq', 'unsure').catch(() => {}); await p.waitForTimeout(800);
  const found = await p.$$eval('#tray .lrow[data-rel]', (rs) => rs.filter((r) => r.offsetParent).map((r) => r.dataset.rel));
  ok('U8 typing "unsure" in the search box finds it', found.length === 1 && found[0] === cell.rel, found);
  ok('no page errors', !errs.length, errs);
  console.log(`\n${pass} passed, ${fail} failed`); await b.close(); process.exit(fail ? 1 : 0); })();
