// The straight grid of a song Scan only listened to (song.js startWarp) keeps up with Scan's beats to the end of the song,
// though the beats sit on 20 ms steps (Dec 28: The Beginning opened at 157.9 for 156). In node, no browser.
// Usage: node tools/ui_smoke/startgrid.unit.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const ui = (f) => fs.readFileSync(path.join(__dirname, '../../app/ui', f), 'utf8');
const nop = () => {}, ctx = { console, localStorage: { getItem: () => null, setItem: nop, removeItem: nop }, S: { edit: {} } };
vm.createContext(ctx); vm.runInContext(ui('hand.js'), ctx);
const song = ui('song.js'), a = song.indexOf('function beatLen('), z = song.indexOf('// beat <-> seconds: the full song');
if (a < 0 || z < a) throw new Error('song.js startWarp moved: update this test');
vm.runInContext(song.slice(a, z), ctx);
let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
const step = (t) => +(Math.round(t / 0.02) * 0.02).toFixed(4), make = (n, at) => Array.from({ length: n }, (_, k) => step(at(k)));
const run = (beats, t) => { ctx.I = { beats, suggested: { t: t ?? beats[0] } }; const w = vm.runInContext('startWarp(I)', ctx); if (!w) return null;
  const spb = (w[1][1] - w[0][1]) / w[1][0]; return { w, bpm: 60 / spb, end: (beats[beats.length - 1] - w[0][1]) / spb }; };
const s156 = run(make(480, (k) => 1.54 + k * 60 / 156));
ok('G1 156 BPM on 20 ms steps opens at 156, on the last beat', Math.abs(s156.bpm - 156) < 0.05 && Math.abs(s156.end - 479) < 0.1, s156);
const s145 = run(make(400, (k) => 0.5 + k * 60 / 145)); ok('G2 so does 145 (the middle gap says 142.9 or 150)', Math.abs(s145.bpm - 145) < 0.05, s145);
const gone = make(480, (k) => 1.54 + k * 60 / 156).filter((_, i) => i % 40 !== 7), g = run(gone); ok('G3 beats Scan missed do not slow the tempo', Math.abs(g.bpm - 156) < 0.1, g);
const loose = run(make(400, (k) => 2 + 0.55 * k + 0.25 * Math.sin(k / 30))); ok('G4 a loose song opens at its average tempo', Math.abs(loose.bpm - 60 / 0.55) < 0.6, loose);
ok('G5 Bar 1 stays on Scan\'s guess', run(make(480, (k) => 1.54 + k * 60 / 156), 9.23).w[0][1] === 9.23);
ok('G6 too few beats: no grid', run([1, 2, 3]) === null && run([1, 1, 1, 1, 1]) === null);
// the library run's warp (mark scan_warp): shown for the beats it was made from, never over a saved warp
const bs = make(480, (k) => 1.54 + k * 60 / 156), mk = [[-4, 0], [0, 1.54], [64, 26.2], [479, 185.7]], sw = { bar1: 1.54, markers: mk, beats: [480, bs[0], bs[479]] };
const open = (info) => { ctx.I = info; return JSON.stringify(vm.runInContext('startWarp(I)', ctx)); };
ok('G7 a song the library run did opens with its markers', open({ beats: bs, mark: { scan_warp: sw } }) === JSON.stringify(mk));
ok('G8 other beats since then: the plain grid', JSON.parse(open({ beats: bs.slice(1), mark: { scan_warp: sw } })).length === 2);
ctx.I = { beats: bs, mark: { scan_warp: sw }, warp: { markers: [[0, 1], [4, 3]] } }; ok('G9 a saved warp wins', vm.runInContext('scanWarp(I)', ctx) === null);
ok('G10 sure, but no markers: a straight grid', JSON.parse(open({ beats: bs, mark: { scan_warp: { ...sw, markers: [] } }, suggested: { t: 1.54 } })).length === 2);
console.log(`${pass}/${pass + fail} opening grid checks passed`); process.exit(fail ? 1 : 0);
