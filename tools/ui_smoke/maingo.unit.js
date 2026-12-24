// The main button's rules and Check's next-song order, in node with no browser (Dec 24 architecture review ideas 4-5).
// Usage: node tools/ui_smoke/maingo.unit.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const ctx = { S: {}, ST: { ready: 'Ready', notScanned: 'Not scanned', oldScan: 'Old scan' }, document: { addEventListener() {} }, console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, '../../app/ui/maingo.js'), 'utf8'), ctx);
let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
const snap = (o) => Object.assign({ panel: 'home', tab: 'home', busy: false, job: {}, ticked: null, rowRels: [], checkList: null, song: null, checkMine: false,
  testRun: null, notScanned: [], ready: [], dlSplit: [], unsent: [], exporting: 0 }, o);
const st = (o) => ctx.mgState(snap(o));
ok('U1 Library: Scan while songs wait for it', st({ notScanned: ['a', 'b'], ready: ['c'] }).label === 'Scan 2 songs');
ok('U1b new + old scans: Scan 3 songs · 1 old (Andy\'s card Dec 24 17:15)', st({ notScanned: ['a', 'b'], oldScan: ['o'], ready: ['c'] }).label === 'Scan 3 songs · 1 old');
ok('U1c only old scans: Rescan 2 songs', st({ oldScan: ['o', 'p'], ready: ['c'] }).label === 'Rescan 2 songs');
ok('U1d picked Ready songs still Check while old scans wait', st({ oldScan: ['o'], ready: ['c'], ticked: new Set(['c']) }).label === 'Check 1 picked song');
ok('U2 then Check', st({ ready: ['c'] }).label === 'Check 1 song');
ok('U3 busy Scan is grey with progress', (() => { const s = st({ notScanned: ['a'], busy: true, job: { total: 3, done: 1 } }); return s.label === 'Scanning 2 of 3…' && !s.go; })());
ok('U4 picked songs only', st({ ready: ['a', 'b', 'c'], ticked: new Set(['b']) }).label === 'Check 1 picked song');
ok('U5 nothing to check is grey', !st({}).go && st({}).label === 'Nothing to check');
ok('U6 Downloads counts the rows marked split', st({ panel: 'downloads', dlSplit: ['x', 'y'] }).label === 'Split and scan 2 songs');
ok('U7 Downloads nothing to split', st({ panel: 'downloads' }).label === 'Nothing to split');
ok('U8 Exports: Exporting N… while it goes', st({ panel: 'export', unsent: ['a'], exporting: 2 }).label === 'Exporting 2 songs…');
ok('U9 Exports: Export N songs', st({ panel: 'export', unsent: ['a', 'b'] }).label === 'Export 2 songs');
ok('U10 checking a list: Stop checking · 2 of 3', st({ tab: 'learn', checkList: ['a', 'b', 'c'], song: 'b' }).label === 'Stop checking · 2 of 3');
ok('U11 Lab test run: Stop checking · 3 of 5', st({ panel: 'tests', tab: 'learn', testRun: { done: 2, n: 5 } }).label === 'Stop checking · 3 of 5');
ok('U12 Lab: Check next test song', st({ panel: 'tests' }).label === 'Check next test song');
// idea 4: one next-song order for both Check paths
ctx.libStatus = (d) => d.st; ctx.testsOnly = () => false; ctx.testNextRel = () => 'T';
ctx.S.lib = [{ rel: 'a', st: 'Ready' }, { rel: 'b', st: 'Set' }, { rel: 'c', st: 'Ready' }];
const own = () => 'OWN';
ctx.S.checkList = null; ok('U13 no list: the path\'s own order', ctx.checkNext('a', own) === 'OWN');
ctx.S.checkList = ['a', 'b', 'c']; ok('U14 the list, skipping songs no longer Ready', ctx.checkNext('a', own) === 'c');
ctx.testsOnly = () => true; ok('U15 a Lab test run comes first', ctx.checkNext('a', own) === 'T');
ctx.testsOnly = () => false; ctx.checkListEnd(); ok('U16 ending the list hands back the own order', ctx.S.checkList === null && ctx.checkNext('a', own) === 'OWN');
console.log(`${pass} passed, ${fail} failed`); process.exit(fail ? 1 : 0);
