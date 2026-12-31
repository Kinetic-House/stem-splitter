// The page's own straight grid (hand.js steadyTempo, song.js beatLen as they are) for tests/test_drift_run.py: beat lists on stdin.
const fs = require('fs'), path = require('path'), vm = require('vm'), nop = () => {};
const src = (f) => fs.readFileSync(path.join(__dirname, '../app/ui', f), 'utf8');
const ctx = { console, localStorage: { getItem: () => null, setItem: nop, removeItem: nop }, S: { edit: {} } };
vm.createContext(ctx); vm.runInContext(src('hand.js'), ctx);
vm.runInContext(src('song.js').match(/^function beatLen[\s\S]*?^}/m)[0], ctx);
fs.writeSync(1, JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map((b) => { ctx.B = b; return vm.runInContext('beatLen(B)', ctx); })));
