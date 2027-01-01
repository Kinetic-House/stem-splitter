// The page's own marker rules (app/ui/hand.js as it is) on songs given as JSON on stdin, for tests/test_scanwarp.py.
const fs = require('fs'), path = require('path'), vm = require('vm');
const { songs, pickup } = JSON.parse(fs.readFileSync(0, 'utf8')), nop = () => {};
const ctx = { console, PICKUP: pickup, localStorage: { getItem: () => null, setItem: nop, removeItem: nop }, S: { edit: {} } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, '../app/ui/hand.js'), 'utf8'), ctx);
fs.writeSync(1, JSON.stringify(songs.map((s) => {
  Object.assign(ctx.S, { song: 's', info: { beats: s.beats, hits: s.hits }, full: { dur: s.dur }, hand: { rel: 's', bpm: s.bpm, guess: s.bpm }, warp: [[0, s.bar1]] });
  ctx.IN = s.dense; ctx.SOFT = new Set(s.soft); ctx.ALT = s.alt;
  return vm.runInContext('({ thin: thinMarks(IN, (m) => m[0] !== 0, null, undefined, SOFT).map((m) => [m[0], m[1]]), lock: lockMarks(IN, (m) => m[0] !== 0, SOFT, ALT).map((m) => [m[0], m[1]]), before: handPickupMarks([[0, S.warp[0][1]]]) })', ctx);
})));
