// Q, Warp and Regrid on a Set song opened outside Check use Q's own rules and are saved as they look (Andy Dec 30, Little
// More Baby: Regrid went to the server's older 30 ms rule, and his 359 markers became 19 loose ones).
// Usage: node tools/ui_smoke/setregrid.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
(async () => { const b = await chromium.launch(); let fail = 0, n = 0; const ok = (t, c, x) => { n++; if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + t + (c ? '' : '  ' + JSON.stringify(x))); };
  const p = await b.newPage({ viewport: { width: 1440, height: 780 } }), saves = [], errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.route('**/api/song/save', (r) => { saves.push(JSON.parse(r.request().postData()).edit); r.fulfill({ json: { ok: true } }); });
  await p.route(/\/api\/song\?/, async (r) => { const res = await r.fetch(), j = await res.json(); j.mark = { ...(j.mark || {}), locked: true }; r.fulfill({ response: res, json: j }); });
  await p.goto(URL); await p.waitForTimeout(2500);
  for (const how of ['q', 'warp', 'regrid', 'clean', 'try>q', 'try>regrid', 'half']) { saves.length = 0;
    const o = await p.evaluate(async (how) => { const w = (ms) => new Promise((r) => setTimeout(r, ms)), rel = S.song; S.handSongs.delete(rel); delete S.handBpm[rel]; delete S.handQ[rel]; S.tf = null; await openSong(rel, false, true); await w(1200); draw();
      const o = { set: isSet(), hand0: handOn(), dirty0: S.dirty, one: secAt(0), had: S.warp.length, t0: tempoNow() }, H = S.info.beats, t1 = H[24];  // his own marker on a heard beat
      S.warp = [S.warp.find((m) => m[0] === 0), [24 - H.findIndex((t) => Math.abs(t - secAt(0)) < 0.2), t1]].filter((m, i) => !i || m[0] > 0); S.edit.markers = true; S.dirty = true;
      const base = tfBpm(tfCur()), menu = (i) => { const r = $('#ruler'), x = r.getBoundingClientRect(); r.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: x.left + beatToX(0, x.width), clientY: x.top + x.height / 2 })); const it = [...document.querySelectorAll('#ctx button, #ctx [data-i], #ctx > div')].filter((e) => /BPM/.test(e.textContent))[i]; o.menu = it && it.textContent; if (it) it.click(); };
      o.want = 0; if (how.startsWith('try')) { o.want = hR2(base * 1.02); tfPick({ ...tfCur(), mult: o.want * tfPend() / tfRaw() }); await w(100); }
      if (how === 'half') { tfPick({ ...tfCur(), mult: tfCur().mult / 2 }); quantizeWhole('beat'); o.hand = handOn(); await w(100); return o; }
      if (how.endsWith('q')) quantizeWhole(wholeKind()); else if (how === 'warp') warpNow(); else { zoomTo(-4, 24); draw(); await w(100); menu(how === 'clean' ? 1 : 0); }
      await w(200); o.hand = handOn(); o.bpm = S.hand && S.hand.bpm; o.mine = S.warp.some((m) => Math.abs(m[1] - t1) < 1e-6); o.tf = !!S.tf; o.toast = ($('#toast') || {}).textContent || '';
      o.off = Math.max(...S.info.beats.filter((t) => t > secAt(0) && t < handDur() - 2).map((t) => { const x = beatAt(t); return Math.abs(x - Math.round(x)); })); o.w = S.warp.map((m) => [m[0], m[1]]); await saveSong(true); return o; }, how);
    const e = saves[saves.length - 1] || {};
    if (how === 'half') { ok('half time tried on: still the old way (parts and loops recounted by the server)', !o.hand, o); continue; }
    ok(`${how}: opening turns nothing on; the press puts every beat on the grid by Q's rules`, o.set && !o.hand0 && !o.dirty0 && o.hand && !o.tf && o.off < 0.1 && /Lined up with/.test(o.toast), { ...o, w: o.w.length });
    ok(`${how}: Set saves exactly those markers, nothing for the server to rebuild`, e.markers && JSON.stringify(e.markers) === JSON.stringify(o.w) && !e.regrid && !e.rebuild && !e.tempo && !e.drop_mine && e.hand_bpm === o.bpm && (!o.want || Math.abs(o.bpm - o.want) < 0.02), { bpm: o.bpm, want: o.want, keys: Object.keys(e) });
    if (how !== 'clean') ok(`${how}: his own marker stays`, o.mine, { w: o.w }); }
  ok('no page errors', !errs.length, errs); await b.close(); console.log(`${n - fail}/${n} passed`); process.exit(fail ? 1 : 0); })();
