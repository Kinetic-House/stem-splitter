// Lookups behind search, filters and sorts (Andy Dec 25 "add indexes ... every column we filter, search or sort by").
// Run: node tools/ui_smoke/indexes.unit.js   Loads the real songlist.js and status.js, checks the sort index gives the
// same order as the old compare-every-time sort, and that the by-song Sets follow a new list.
const assert = require('assert'), fs = require('fs'), vm = require('vm'), path = require('path');
const ui = (f) => fs.readFileSync(path.join(__dirname, '../../app/ui', f), 'utf8');
const ctx = { S: { stTop: {} }, localStorage: { getItem: () => null, setItem() {} }, document: { body: {}, querySelectorAll: () => [], addEventListener() {} }, addEventListener() {}, setInterval() {}, setTimeout() {}, MutationObserver: class { observe() {} }, console, Intl };
vm.createContext(ctx); vm.runInContext(ui('status.js') + '\n' + ui('songlist.js'), ctx);
const ok = (name) => console.log('ok  ', name);

// a made-up 4,000-song Library with repeats, gaps and numbers, like the real one
const words = ['Marvin', 'Gaye', 'Ain’t', 'No', 'Mountain', 'Élan', 'zebra', 'Apple', 'apple', '', 'Al Green', '10cc', '2Pac'];
const lib = Array.from({ length: 4000 }, (_, i) => ({ rel: `Motown/S${i}.flac`, title: words[(i * 7) % words.length] + ' ' + (i % 13), artist: words[(i * 3) % words.length], bpm: i % 5 ? 60 + (i * 37) % 120 : null, mtime: (i * 7919) % 100000 }));
const vals = { title: (d) => d.title.toLowerCase(), artist: (d) => d.artist.toLowerCase() || '~', bpm: (d) => d.bpm ? +d.bpm : 1e9, date: (d) => -(d.mtime || 0) };
const oldSort = vm.runInContext(`(rows, sv, dir) => rows.slice().sort((a, b) => { const va = sv(a), vb = sv(b); return (typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb))) * dir; })`, ctx);  // the app's old sort, run in the same place as the new one
for (const [k, sv] of Object.entries(vals)) for (const dir of [1, -1]) {
  assert.deepStrictEqual(ctx.slKeyed(lib, sv, dir).map((d) => d.rel), oldSort(lib, sv, dir).map((d) => d.rel), `${k} ${dir}`);
}
ok('sort index gives the same order as before, every column both ways');
assert.deepStrictEqual(ctx.slSort('library', lib.slice(0, 50), ['bpm', 1], (r, k) => vals[k](r)).map((d) => d.rel), oldSort(lib.slice(0, 50), vals.bpm, 1).map((d) => d.rel));
ok('slSort uses it');

// timing: one Title sort of 4,000 songs with the app's real title value (accents folded), warmed up, best of 5
const fold = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
let n = 0; const sv = (d) => { n++; return fold(d.title); };
const best = (f) => { let b = 1e9; for (let i = 0; i < 6; i++) { const t = process.hrtime.bigint(); f(); b = Math.min(b, Number(process.hrtime.bigint() - t) / 1e6); } return b; };
const oldMs = best(() => oldSort(lib, sv, 1)); n = 0; oldSort(lib, sv, 1); const oldN = n;
const newMs = best(() => ctx.slKeyed(lib, sv, 1)); n = 0; ctx.slKeyed(lib, sv, 1); const newN = n;
assert.strictEqual(newN, lib.length);
console.log(`ok   Title sort of 4,000 songs: ${oldN} title values in ${oldMs.toFixed(1)} ms before, ${newN} in ${newMs.toFixed(1)} ms now`);

// by-song Sets: open Check songs and the send-to-Live queue (first ask before any list came in, too)
assert.ok(!ctx.checkTodo('a')); assert.ok(!ctx.inSendQueue('a'));
ctx.S.checks = [{ rel: 'a', status: 'todo' }, { rel: 'b', status: 'done' }];
assert.ok(ctx.checkTodo('a')); assert.ok(!ctx.checkTodo('b')); assert.ok(!ctx.checkTodo('c'));
ctx.S.checks = [{ rel: 'c', status: 'todo' }];  // the app fetched a new list
assert.ok(!ctx.checkTodo('a')); assert.ok(ctx.checkTodo('c'));
ctx.S.checks = undefined; assert.ok(!ctx.checkTodo('c'));
ok('open Check songs follow each new list');
ctx.S.sentV = { queue: ['x'] }; assert.ok(ctx.inSendQueue('x')); assert.ok(!ctx.inSendQueue('y'));
ctx.S.sentV = { queue: ['y'] }; assert.ok(ctx.inSendQueue('y')); assert.ok(!ctx.inSendQueue('x'));
ctx.S.sentV = null; assert.ok(!ctx.inSendQueue('y'));
ok('send-to-Live queue follows each new list');

// song by name
ctx.S.lib = lib; assert.strictEqual(ctx.libItem('Motown/S42.flac'), lib[42]);
ctx.S.lib = lib.slice(0, 10); assert.strictEqual(ctx.libItem('Motown/S42.flac'), null);
ok('song lookup follows each new list');
console.log('all index checks pass');
