// Fewest warp markers (Andy's grill 01:40-01:52 UTC Dec 26): the thinning rule Q and Regrid use, in node with no browser.
// A marker stays only where the hits between its neighbours would land more than 5 ms off their beats; a lone stray hit
// gets none; markers can sit on any beat; his own markers, Bar 1 and pickup 16ths always stay.
// Usage: node tools/ui_smoke/thin.unit.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const src = fs.readFileSync(path.join(__dirname, '../../app/ui/hand.js'), 'utf8');
const a = src.indexOf('const THIN_MS'), z = src.indexOf('function quantize(kind'), e = src.match(/const handEdgeAt = .*\n/)[0];
const ctx = { S: {}, handDur: () => 400, console }; vm.createContext(ctx);
vm.runInContext(e + src.slice(a, z).replace('const PHRASE_BEATS = 16;', 'var PHRASE_BEATS = 1e9;') + '\nthis.thinMarks = thinMarks; this.THIN_MS = THIN_MS;', ctx);
const { thinMarks } = ctx;  // T1-T8 test the thinning alone (no 16-beat pins); T9+ turn the pins on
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
{ const d = song((k) => (k === 50 ? 0.03 : 0)), r = thinMarks(d, Q); ok('T2b one hit 30 ms off is the drummer\'s feel: no marker, it plays as played', beats(r).join() === '0,200', beats(r)); }
{ const d = song((k) => (k >= 50 && k < 58 ? 0.012 : 0)), r = thinMarks(d, Q); ok('T3 the band 12 ms late for 2 bars gets markers there', r.length > 2 && beats(r).every((b) => [0, 200].includes(b) || (b >= 40 && b <= 68)), beats(r)); }
{ const d = song((k) => (k > 103 ? -(k - 103) * 0.003 : 0)), r = thinMarks(d, Q), late = offs(d, r).filter((e, i) => d[i][0] > 115 || d[i][0] < 92);
  ok('T4 the band speeds up mid-bar: a few markers around where it starts, none elsewhere', r.length <= 5 && beats(r).every((b) => [0, 200].includes(b) || Math.abs(b - 103) <= 9), beats(r));
  ok('T4b away from the change every hit lands within 5 ms of the line (plus its own 2 ms wobble)', Math.max(...late) <= 0.0075, Math.max(...late)); }
{ const d = song((k) => 0.03 * Math.sin(k / 9)), r = thinMarks(d, Q), o = offs(d, r), mean = o.reduce((x, y) => x + y, 0) / o.length;
  ok('T5 a drifting live band: far fewer markers, hits on average within 5 ms', r.length < d.length / 4 && mean <= 0.005, { n: r.length, mean }); }
{ const d = song((k) => 0.02 * rnd() * 2), r = thinMarks(d, Q); ok('T5b a steady band whose hits wobble ±20 ms (How Soon Is Now) needs only a few markers', r.length <= 12, { n: r.length, at: beats(r) }); }
{ const d = song((k) => 0.02 * rnd() * 2), r = thinMarks(d, Q, null, 0); ok('T5c pinning every hit instead (no averaging) needs many more', r.length > 40, r.length); }
{ const d = song(); d[80][2] = 1; const r = thinMarks(d, Q); ok('T6 his own marker always stays', beats(r).join() === '0,80,200', beats(r)); }
{ const d = [[-1.75, 8.95, 0], [-1, 9.4, 0], ...song()]; const r = thinMarks(d, Q); ok('T7 a pickup\'s 16th stays; the music before Bar 1 keeps its first marker', beats(r).join() === '-1.75,0,200', beats(r)); }
{ const d = song(); d.push([210, 400, 0]); const r = thinMarks(d, Q); ok('T8 the hidden end marker is never a candidate', beats(r).includes(210), beats(r)); }
ctx.PHRASE_BEATS = 16;  // Andy 20:38 Dec 26: the 1 of every 16 beats (bars 5, 9, 13 …) is pinned to its own hit
{ const r = thinMarks(song(), Q); ok('T9 a steady song keeps Bar 1, the 1 of every 4 bars and the last beat', beats(r).join() === [0, 16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192, 200].join(), beats(r)); }
{ const d = song((k) => 0.02 * rnd() * 2), r = thinMarks(d, Q), m = r.find((x) => x[0] === 32);
  ok('T10 bar 9 (beat 32) sits right on its own hit, not the band\'s average, even when the hits wobble ±20 ms', m && m[1] === d[32][1], { kept: m && m[1], hit: d[32][1] });
  ok('T11 between those pins it still follows the band (few extra markers)', r.length <= 26, { n: r.length, at: beats(r) }); }
{ const d = song(); d[32] = [32, d[32][1], 1]; const r = thinMarks(d, Q); ok('T12 his own marker at bar 9 stays as his', r.filter((m) => m[0] === 32).length === 1 && r.find((m) => m[0] === 32)[2] === 1, beats(r)); }
console.log(`${pass}/${pass + fail} fewest-markers checks passed`); process.exit(fail ? 1 : 0);
