// Q keeps Scan's count (Dec 28), in node with no browser: hand.js's own quantize on made-up songs.
// Offbeat hits no longer add or drop a beat, his own markers never move or go, and where the listener can't be trusted
// (another tempo, or his marker counts a stretch differently) Q walks from hit to hit as before.
// Usage: node tools/ui_smoke/qcount.unit.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const ui = (f) => fs.readFileSync(path.join(__dirname, '../../app/ui', f), 'utf8');
function page(src) {
  const kept = {}, nop = () => {};
  const ctx = { console, PICKUP: { bars: 1, slack: 0.5, stems: ['drm', 'ton', 'vox'], minHits: 3 }, setTimeout: nop, toast: nop, partUndo: nop, buildTrack: nop, draw: nop, updateHdr: nop,
    localStorage: { getItem: (k) => kept[k] || null, setItem: (k, v) => { kept[k] = v; }, removeItem: nop }, isLocked: () => false, barLen: () => 4, wpMainTempo: () => null,
    hitList: () => ctx.S.info.hits.ful, fillsNow: () => [], S: { edit: {} } };
  vm.createContext(ctx);
  const song = ui('song.js'), a = song.indexOf('function interp(x, pts'), z = song.indexOf('const beatAt =');
  vm.runInContext('const mapPts = () => S.warp;' + song.slice(a, z) + song.slice(z).split('\n')[0], ctx); vm.runInContext(src, ctx);
  const go = (s) => { Object.assign(ctx.S, { song: 's', handQ: {}, info: { beats: s.beats, hits: s.hits, fills_all: (s.fills || []).map((t) => ({ t })), loose: !!s.loose }, full: { dur: s.dur }, edit: {},
    warp: [[0, s.bar1], ...(s.his || [])].sort((x, y) => x[0] - y[0]), hand: { rel: 's', bpm: s.bpm, guess: s.bpm } });
  return JSON.parse(vm.runInContext('handFix(); quantizeWhole(wholeKind()); handFix(); JSON.stringify(S.warp.filter((m) => !handEdge(m)))', ctx)); };
  go.vm = (c) => vm.runInContext(c, ctx); return go;
}
const src = ui('hand.js'), q = page(src), old = page(src.replace('const cnt = GB ? null : handCount(', 'const cnt = null && handCount('));
if (!src.includes('const cnt = GB ? null : handCount(')) throw new Error('hand.js quantize changed: update this test');
let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
let seed = 11; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const make = (o = {}) => { const n = o.n || 240, at = (k) => 2 + 0.6 * k + (o.drift || 0) * Math.sin(k / 9.5), beats = Array.from({ length: n }, (_, k) => at(k));
  const hits = beats.map((t) => +(t + (o.wob || 0) * (rnd() - 0.5)).toFixed(4)); return { beats, hits: { ful: hits, drm: hits }, bar1: 2, dur: at(n - 1) + 3, bpm: 100 }; };
const timeAt = (w, b) => { let i = w.findIndex((m) => m[0] >= b); i = i < 1 ? (i < 0 ? w.length - 1 : 1) : i; const [p, z] = [w[i - 1], w[i]]; return p[1] + (b - p[0]) * (z[1] - p[1]) / (z[0] - p[0]); };
const has = (w, his) => his.every((h) => w.some((m) => m[0] === h[0] && m[1] === h[1]));
{ const s = make(); s.beats[160] -= 0.05; s.hits.ful = s.hits.ful.filter((t, k) => k < 155 || k > 163); s.hits.drm = s.hits.ful; const w = q(s), b = w.map((m) => m[0]);
  ok('C0 a stop: no marker where nobody plays, the beats around it stay put', !b.some((x) => x > 154 && x < 164) && [...Array(20)].every((_, i) => Math.abs(timeAt(w, 150 + i) - (2 + 0.6 * (150 + i))) < 0.012), w); }
// Andy Dec 31 (Neighborhood #1): the song opened with Scan's markers and Bar 1 half a beat off the kick; he moved the 1 and pressed Q
{ const run = page(src), s = make({ drift: 0.03 }); run(s); const kick = s.beats[4], got = run.vm(`(() => { const s = ${JSON.stringify({ beats: s.beats })};
  this.buildTrack = () => {}; this.isSet = () => false; this.infoRel = 0; this.scanWarp = (i) => (i.saved ? null : i.mark.scan_warp); this.beatAt = this.beatAt || ((t) => interp(t, S.warp, 1, 0));
  const old = [[0, 2.3]]; for (let k = 1; k < 200; k++) old.push([k, +(s.beats[k] + 0.3).toFixed(3)]);
  Object.assign(S, { hand: null, handQ: {}, handBpm: {}, handSongs: new Set(), infoRel: 's', tf: null, warp: old.map((m) => m.slice()) }); S.info.mark = { scan_warp: { bpm: 100, markers: old } }; this.tempoNow = () => 100;
  handWake('one'); handMove1(${kick}); const a = JSON.stringify(S.warp); quantizeWhole('beat'); handFix(); return JSON.stringify({ on: handOn(), a: JSON.parse(a), w: S.warp.filter((m) => !handEdge(m)) }); })()`);
  const o = JSON.parse(got); ok('C9 his new 1 on a song with Scan\'s warp: every beat counted from it, none of Scan\'s old markers left', o.on && [o.a.filter((m) => m[1] > 0 && m[1] < s.dur - 0.01), o.w].every((w) => w.every((m) => Number.isInteger(m[0])) && [...Array(180)].every((_, k) => Math.abs(timeAt(w, k) - s.beats[k + 4]) < 0.013)), o); }
// a regrid counts his kept markers on Scan's beats, not on a straight line (Dec 30): a song that speeds up 3% keeps bar numbers
{ const run = page(src), beats = [2]; for (let k = 1; k < 600; k++) beats.push(beats[k - 1] + 0.71 - 0.03 * k / 600); const s = { beats, hits: { ful: beats, drm: beats }, bar1: 2, dur: beats[599] + 3, bpm: 86, his: [[560, beats[560]]] }; run(s);
  const got = run.vm(`JSON.stringify(handRebeat([[0, 2], [7, ${beats[560]}], [9, ${beats[120]}]]).map((m) => m[0]))`);
  ok('C5 Regrid counts his markers on the heard beats', got === '[0,120,560]', got); }
// a breakdown where only the hits a bit under a beat apart are left: the old walk is led off the count
const lure = make(); { const from = lure.beats[80], keep = lure.hits.ful.filter((t) => t < from || t > from + 24), add = []; for (let t = from; t < from + 24; t += 0.51) add.push(+t.toFixed(4)); lure.hits.ful = keep.concat(add).sort((x, y) => x - y); lure.hits.drm = lure.hits.ful; }
ok('C1 off-count hits: the old Q loses the count', Math.abs(timeAt(old(lure), 200) - lure.beats[200]) > 0.3, timeAt(old(lure), 200) - lure.beats[200]);
ok('C2 off-count hits: Q keeps it', Math.abs(timeAt(q(lure), 200) - lure.beats[200]) < 0.01, timeAt(q(lure), 200) - lure.beats[200]);
{ const s = make({ drift: 0.05 }), w = q(s); ok('C3 a drifting band is still followed', s.beats.every((t, k) => Math.abs(timeAt(w, k) - t) < 0.03), 0); }
{ let bad = null, n = 0; for (let i = 0; i < 300; i++) { const s = make({ drift: 0.06 * rnd(), wob: 0.05 * rnd() }), by = new Map();
    for (let j = 0; j < 1 + i % 6; j++) { const k = 4 + Math.floor(rnd() * 230), part = rnd() < 0.25 ? 0.5 : 0; by.set(k + part, +(s.beats[k] + part * 0.6 + 0.2 * (rnd() - 0.5) + (rnd() < 0.2 ? 0.6 : 0)).toFixed(3)); }
    s.his = [...by].sort((x, y) => x[0] - y[0]).filter((m, k, l) => !k || m[1] > l[k - 1][1] + 0.05).filter((m, k, l) => !k || m[1] > l[k - 1][1] + 0.05); if (i % 3 === 0) s.loose = true;
    const w = q(s); n += s.his.length; if (!has(w, s.his) || !has(w, [[0, 2]]) || w.some((m, k) => k && (m[1] <= w[k - 1][1] || m[0] <= w[k - 1][0]))) bad = bad || { i, moved: s.his.filter((h) => !has(w, [h])), back: w.filter((m, k) => k && (m[1] <= w[k - 1][1] || m[0] <= w[k - 1][0])), old: has(old(s), s.his), his: s.his }; }
  ok(`C4 his own markers (${n} on 300 songs, some far off or between beats) and Bar 1 never move or go`, !bad, bad); }
{ const s = make(); s.his = [[100, +(s.beats[101]).toFixed(3)]]; const w = q(s); ok('C5 his marker says a stretch has another number of beats: his number stays and the count goes on from it', has(w, s.his) && Math.abs(timeAt(w, 180) - s.beats[181]) < 0.02, timeAt(w, 180) - s.beats[181]); }
for (const [n, bpm] of [['half', 50], ['double', 200]]) { const s = make({ wob: 0.01 }); s.bpm = bpm; ok(`C6 he picks ${n} of Scan's tempo: the same markers as before`, JSON.stringify(q(s)) === JSON.stringify(old(s)), [q(s).length, old(s).length]); }
{ const s = make({ wob: 0.01 }); s.bpm = 150; const a = q(s), b = old(s); ok('C6b he picks 3:2 of it: every beat lands where it did before', [20, 90, 170, 230].every((k) => Math.abs(timeAt(a, k) - timeAt(b, k)) < 0.01), 0); }
{ const s = make(); s.beats = []; ok('C7 no beats from Scan: as before', JSON.stringify(q(s)) === JSON.stringify(old(s)), 0); }
{ const s = make(); s.fills = [[s.beats[50], s.beats[54]]]; ok('C8 no marker inside a drum fill', !q(s).some((m) => m[1] > s.beats[50] + 0.03 && m[1] < s.beats[54] - 0.03), 0); }
console.log(`${pass}/${pass + fail} Q count checks passed`); process.exit(fail ? 1 : 0);
