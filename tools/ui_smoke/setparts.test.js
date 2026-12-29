// A Set song's parts stay on their audio when he changes the tempo, a marker or Bar 1, also with a part edited in the same
// go (Dec 29: they were saved at their old counts). Opening a Set song still moves nothing.
// Usage: node tools/ui_smoke/setparts.test.js http://localhost:8771/
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8771/';
const PS = [[0, 'Intro'], [16, 'Verse'], [32, 'Chorus'], [64, 'Verse']].map(([b, name]) => ({ b, name, by: 'andy' }));
(async () => { const b = await chromium.launch(); let fail = 0, n = 0; const ok = (t, c, x) => { n++; if (!c) fail++; console.log((c ? 'ok   ' : 'FAIL ') + t + (c ? '' : '  ' + JSON.stringify(x))); };
  for (const noWarp of [false, true]) { const p = await b.newPage({ viewport: { width: 1440, height: 780 } }), saves = [];
    await p.route('**/api/song/save', (r) => { saves.push(JSON.parse(r.request().postData()).edit); r.fulfill({ json: { ok: true } }); });
    await p.route(/\/api\/song\?/, async (r) => { const res = await r.fetch(), j = await res.json(); j.mark = { ...(j.mark || {}), locked: true, parts: PS, parts_by_andy: true }; if (noWarp) j.warp = null; r.fulfill({ response: res, json: j }); });
    await p.route('**/api/song/parts', (r) => r.fulfill({ json: { parts: PS, by: 'andy' } }));
    await p.goto(URL); await p.waitForTimeout(2500);
    for (const sc of ['tempo', 'part>tempo', 'tempo>part', 'marker', 'part>marker', 'bar1', 'part>bar1']) { saves.length = 0;
      const o = await p.evaluate(async (sc) => { const w = (ms) => new Promise((r) => setTimeout(r, ms)), rel = S.song; S.handSongs.add(rel); await openSong(rel, false, true); await w(1500); draw();
        const at = () => partsNow().map((q) => secAt(q.b)), o = { set: isSet(), quiet: !S.edit.parts, before: at() }, one = () => S.warp.find((m) => m[0] === 0)[1];
        const act = { part: () => { const ps = partsNow().map((q) => ({ ...q })); ps[3].name = 'Bridge'; S.edit.parts = ps; S.dirty = true; }, tempo: () => { S.warp = [[0, one()]]; handSetTempo(50); },  // only Bar 1 kept, so the whole grid goes to 50
          marker: () => { S.warp = [[0, one()], [32, one() + 32 * 0.7]]; S.edit.markers = true; S.dirty = true; handFix(); }, bar1: () => handMove1(one() + 2.4) };
        for (const s of sc.split('>')) { act[s](); draw(); await w(60); }
        o.after = at(); o.name = partsNow()[3].name; await saveSong(true); return o; }, sc);
      const e = saves[saves.length - 1] || {}, d = Math.max(...o.before.map((t, i) => Math.abs(t - o.after[i]))), d2 = e.parts ? Math.max(...o.before.map((t, i) => Math.abs(t - e.parts[i].t))) : 99;
      ok(`${noWarp ? 'no saved warp' : 'saved warp'}, ${sc}: parts stay on their audio, on screen and in the save`, o.set && o.quiet && d < 0.7 && d2 < 0.7 && (!sc.includes('part') || o.name === 'Bridge'), { ...o, d, d2 }); }
    await p.close(); }
  await b.close(); console.log(`${n - fail}/${n}`); process.exit(fail ? 1 : 0); })();
