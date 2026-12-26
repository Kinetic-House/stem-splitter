// Fewest warp markers (Andy's grill 01:40-01:52 UTC Dec 26): the thinning rule Q and Regrid use, in node with no browser.
// A marker stays only where the hits between its neighbours would land more than 5 ms off their beats; a lone stray hit
// gets none; markers can sit on any beat; his own markers, Bar 1 and pickup 16ths always stay.
// Usage: node tools/ui_smoke/thin.unit.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const src = fs.readFileSync(path.join(__dirname, '../../app/ui/hand.js'), 'utf8');
const a = src.indexOf('const THIN_MS'), z = src.indexOf('function quantize(kind'), e = src.match(/const handEdgeAt = .*\n/)[0];
const ctx = { S: {}, handDur: () => 400, console }; vm.createContext(ctx);
vm.runInContext(e + src.slice(a, z) + '\nthis.thinMarks = thinMarks; this.THIN_MS = THIN_MS;', ctx);
const { thinMarks } = ctx;
let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 - 0.5; };
// a song at 100 BPM from Bar 1 at 10 s, 200 beats, each hit up to 2 ms off; flag 1 = his / fixed, 0 = Q's new marker
const song = (f) => Array.from({ length: 201 }, (_, k) => [k, 10 + 0.6 * k + 0.004 * rnd() + (f ? f(k) : 0), k ? 0 : 1]);
const Q = (m) => !m[2], beats = (l) => l.map((m) => m[0]);
const offs = (dense, kept) => dense.map(([b, t]) => { const i = kept.findIndex((m) => m[0] >= b); if (i <= 0) return 0; const p = kept[i - 1], q = kept[i]; return Math.abs(t - (p[1] + (b - p[0]) * (q[1] - p[1]) / (q[0] - p[0]))); });
const maxOff = (dense, kept) => Math.max(...offs(dense, kept));
const twoOff = (dense, kept) => offs(dense, kept).filter((e, i, l) => e > 0.005 && (l[i - 1] > 0.005 || l[i + 1] > 0.005)).length;  // 2+ beats in a row more than 5 ms off
ok('T0 the tightness is 5 ms', ctx.THIN_MS === 5);
{ const r = thinMarks(song(), Q); ok('T1 a steady song keeps Bar 1 and its last beat only', beats(r).join() === '0,200', beats(r)); }
{ const r = thinMarks(song((k) => (k === 50 ? 0.012 : 0)), Q); ok('T2 one stray hit 12 ms early gets no marker', beats(r).join() === '0,200', beats(r)); }
{ const r = thinMarks(song((k) => (k === 50 ? 0.03 : 0)), Q); ok('T2b one hit 30 ms off is no flam: it gets a marker', beats(r).includes(50), beats(r)); }
{ const r = thinMarks(song((k) => (k === 50 || k === 51 ? 0.012 : 0)), Q); ok('T3 two beats in a row off get a marker', r.length > 2 && beats(r).some((b) => b === 50 || b === 51), beats(r)); }
{ const d = song((k) => (k > 103 ? -(k - 103) * 0.003 : 0)), r = thinMarks(d, Q);
  ok('T4 the band speeds up on beat 3 of a bar: one marker where it starts (not only on a 1)', r.length === 3 && Math.abs(r[1][0] - 103) <= 1, beats(r));
  ok('T4b every beat\'s hit still lands within 5 ms', maxOff(d, r) <= 0.005 + 1e-9, maxOff(d, r)); }
{ const d = song((k) => 0.03 * Math.sin(k / 9)), r = thinMarks(d, Q);
  ok('T5 a drifting live band: far fewer markers, no 2 beats in a row more than 5 ms off', r.length < d.length / 4 && twoOff(d, r) === 0 && maxOff(d, r) <= 0.015 + 1e-9, { n: r.length, two: twoOff(d, r), off: maxOff(d, r) }); }
{ const d = song(); d[80][2] = 1; const r = thinMarks(d, Q); ok('T6 his own marker always stays', beats(r).join() === '0,80,200', beats(r)); }
{ const d = [[-1.75, 8.95, 0], [-1, 9.4, 0], ...song()]; const r = thinMarks(d, Q); ok('T7 a pickup\'s 16th stays; the music before Bar 1 keeps its first marker', beats(r).join() === '-1.75,0,200', beats(r)); }
{ const d = song(); d.push([210, 400, 0]); const r = thinMarks(d, Q); ok('T8 the hidden end marker is never a candidate', beats(r).includes(210), beats(r)); }
console.log(`${pass}/${pass + fail} fewest-markers checks passed`); process.exit(fail ? 1 : 0);
