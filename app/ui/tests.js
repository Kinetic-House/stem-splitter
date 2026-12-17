'use strict';
// The Tests tab (Andy 2026-12-16 16:30-17:00, thread "Show test folders clearly in Home"; server: testruns.py).
// - The right panel's tabs are Home | Tests | Export. Tests shows the test runs: the open run's songs, how many are
//   done, and the live score (the app's guess from the scan against his answer), then the runs before it.
// - Every song he sets in Learn is a test. A run is a list of songs left in their own folders (no copies).
// - The corner button is the lightbulb on Tests: it opens the run's songs and starts Learn. Learn walks the open run's
//   songs first, in order; they sit on top of the library with a lightbulb mark.
// - Test folders (a folder named "Test …", like Test Mixed 4) show only here, not in Home's folder tree.
S.tests = null;
const TEST_SCORE = [['one', 'Groove'], ['intro', 'Intro'], ['parts', 'Parts'], ['drums', 'Drums']];
const isTestFolder = (name) => /^Test\b/i.test(String(name || ''));
function testsLoad(force) {
  if (S.testsBusy || (!force && S.testsAt && Date.now() - S.testsAt < 4000)) return;
  S.testsBusy = true;
  api('/api/tests').then((r) => { const was = JSON.stringify(S.tests); S.tests = r; S.testsAt = Date.now();
    if (JSON.stringify(r) !== was) { listChanged(); if (typeof renderTray === 'function') renderTray(); shellRender(true); } })
    .catch(() => {}).finally(() => { S.testsBusy = false; });
}
function testRun(id) { const T = S.tests; if (!T) return null; const k = id == null ? T.current : id; return (T.runs || []).find((r) => r.id === k) || null; }
// the open run's songs that still need him: Learn puts these first, the library marks them with a lightbulb
function testTodo() { const r = testRun(); if (!r) return new Set(); const d = new Set(r.done); return new Set(r.rels.filter((x) => !d.has(x) && !isFinished(x))); }
function inTestRun(rel) { if (!S.testTodoKey || S.testTodoKey !== S.testsAt) { S.testTodoKey = S.testsAt; S.testTodoSet = testTodo(); } return S.testTodoSet.has(rel); }
// Andy 17:19 Dec 16: "just show the songs that are in test in test panel, when in test dont show songs in the library":
// with Tests open (and while learning from it) the run's songs are listed only in the panel; the library is empty
function testsOnly() { return S.panel === 'tests' && !!(S.tests && (testRun() || (S.tests.runs || [])[0])); }
function testsShownRun() { return testRun() || ((S.tests && S.tests.runs) || [])[0] || null; }
function testsLib() { const r = testsShownRun(), set = new Set(r ? r.rels : []); return (S.lib || []).filter((d) => set.has(d.rel)); }
const testsKeep = (rel) => !rel || !testsOnly() || testsShownRun().rels.includes(rel);
const testFirst = (rows) => rows.filter((d) => inTestRun(d.rel)).concat(rows.filter((d) => !inTestRun(d.rel)));
// where a run's songs live: the deepest folder holding them all (Test Mixed 4 for the first run, the library for a mixed one)
function testFolder(run) { const dirs = run.rels.map((r) => r.split('/').slice(0, -1)); if (!dirs.length) return '';
  const out = []; for (let i = 0; dirs.every((d) => i < d.length && d[i] === dirs[0][i]); i++) out.push(dirs[0][i]); return out.join('/'); }
// Andy 17:37 Dec 16: "make the button start the tests and go down the list": the panel's list keeps one fixed order
// (set songs stay in place with a ✓) and Learn walks it top to bottom; a song skipped "for now" comes after the rest
function testOrder(run) { return run.rels; }
function testNextRel(cur) { const run = testsShownRun(); if (!run) return null; const T = (S.train && S.train.songs) || {};
  const left = run.rels.filter((r) => r !== cur && inTestRun(r)), sk = (r) => (T[r] || {}).skipped_at || 0;
  return left.find((r) => !sk(r)) || left.sort((a, b) => sk(a) - sk(b))[0] || null; }
function testPct([r, o]) { return o ? Math.round(100 * r / o) : null; }
function testScoreHtml(run, big) {
  const cells = TEST_SCORE.map(([k, l]) => { const v = run.score[k] || [0, 0], p = testPct(v);
    return `<span class="tsc" title="${l}: the app's guess was right on ${v[0]} of ${v[1]} songs you set">${l} <b class="${p == null ? 'mut' : p >= 80 ? 'ok' : 'need'}">${p == null ? '–' : p + '%'}</b>${big && v[1] ? `<small>${v[0]}/${v[1]}</small>` : ''}</span>`; }).join('');
  return `<div class="tscore ${big ? 'big' : ''}">${cells}</div>`; }
// the whole library's score (was on the song bar's right end until Dec 17): Groove and Parts over every song he set,
// and Scores ▸, which opens "What the app has learned" in the big panel
function testsAllHtml() {
  const pc = (i) => (typeof pSure === 'function' ? testPct(pSure(i)) : null), col = (p) => (p == null ? 'mut' : p >= 80 ? 'ok' : 'need');
  const g = pc(0), p = pc(2), cell = (l, v) => `<span class="tsc">${l} <b class="${col(v)}">${v == null ? '–' : v + '%'}</b></span>`;
  return `<div class="tall"><div class="tph">All set songs</div><div class="tallrow"><div class="tscore">${cell('Groove', g)}${cell('Parts', p)}</div><button class="tb ${S.scores ? 'on' : ''}" data-sh="scores" title="What the app has learned: its scores over time, lessons and the songs you taught">Scores ▸</button></div></div>`; }
function testsHtml() {
  testsLoad();
  const T = S.tests; if (!T) return '<div class="rpbody"><div class="hnote">Loading the tests…</div></div>';
  const cur = testRun(), past = (T.runs || []).filter((r) => r !== cur);
  let top;
  if (cur) { const n = cur.rels.length, d = cur.done.length, dn = new Set(cur.done);
    top = `<div class="trun cur"><div class="trh"><b>${esc(cur.name)}</b><span class="mut">${d} of ${n} done</span></div>
      <div class="tbar" aria-hidden="true"><i style="width:${n ? Math.round(100 * d / n) : 0}%"></i></div>${testScoreHtml(cur, true)}
      <div class="tsongs">${testOrder(cur).map((r) => `<div class="tsong ${dn.has(r) ? 'done' : ''} ${S.song === r ? 'cur' : ''}" data-tsong="${esc(r)}" title="${dn.has(r) ? 'Set' : 'To do'} · click: open it below · double-click: open in Learn"><i>${dn.has(r) ? '✓' : ICON.bulb}</i><span>${esc(shortName(r))}</span></div>`).join('')}</div></div>`; }
  else top = `<div class="trun cur"><div class="trh"><b>No test running</b></div><div class="hnote">${(T.runs || []).length ? 'The last run is finished.' : 'No test runs yet.'} The next run takes ${T.size} songs the app is least sure of, a mix of kinds.</div><div class="tfoot"><button class="tb go" data-ts="next">Make the next run</button></div></div>`;
  const rows = past.map((r) => `<div class="trow" title="Made ${esc(r.made || '')}"><span class="nm">${esc(r.name)}</span><span class="mut">${r.done.length}/${r.rels.length}</span>${testScoreHtml(r, false)}</div>`).join('');
  return `<div class="rpbody">${top}${testsAllHtml()}${rows ? `<div class="tpast"><div class="tph">Earlier runs</div>${rows}</div>` : ''}</div>`;
}
// the lightbulb on Tests: open the run's songs, then Learn (on the run's first song still to do)
async function testsLearn() {
  const run = testRun(); if (!run) return setTab('learn');
  const f = testFolder(run); if (S.folder !== f) await openFolder(f);
  const first = testNextRel(null);
  if (first) { S.autoOpenFor = S.folder; return openInLearn(first); }
  return setTab('learn');
}
async function testsClick(e) {
  const s = e.target.closest('[data-tsong]'); if (s) { const rel = s.dataset.tsong, run = testRun(), f = run ? testFolder(run) : null;
    if (f != null && S.folder !== f && !(S.folder != null && rel.startsWith(S.folder ? S.folder + '/' : ''))) await openFolder(f);
    setLibSel(rel); openSong(rel); return true; }
  const b = e.target.closest('[data-ts]'); if (!b) return false;
  if (b.dataset.ts === 'next') { b.disabled = true;
    try { S.tests = await api('/api/tests/next', {}); S.testsAt = Date.now(); const r = testRun(); toast(r ? `${r.name}: ${r.rels.length} songs ready. The lightbulb starts it.` : 'Made.', 3500); listChanged(); renderTray(); }
    catch (x) { toast(x.message, 5000); }
    shellRender(true); }
  return true;
}
function testsInit() {
  testsLoad(true);
  // live: the done count and score follow every song he sets
  setInterval(() => { if (S.panel === 'tests' || S.tab === 'learn') testsLoad(); }, 5000);
  onAfter('saveSong', 'tests', 40, () => setTimeout(() => testsLoad(true), 400));
  $('#rpanel').addEventListener('dblclick', (e) => { const s = e.target.closest('[data-tsong]'); if (s) openInLearn(s.dataset.tsong); });
}
