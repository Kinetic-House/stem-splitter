'use strict';
// The Tests tab (Andy 2026-12-16 16:30-17:00, thread "Show test folders clearly in Home"; server: testruns.py).
// - The right panel's tabs are Home | Tests | Export. Tests shows the test runs: the open run's songs, how many are
//   done, and the live score (the app's guess from the scan against his answer), then the runs before it.
// - Every song he sets in Learn is a test. A run is a list of songs left in their own folders (no copies).
// - The corner button is the lightbulb on Tests: it opens the run's songs and starts Learn. Learn walks the open run's
//   songs first, in order; they sit on top of the library with a lightbulb mark.
// - Test folders (a folder named "Test …", like Test Mixed 4) show only here, not in Home's folder tree.
S.tests = null;
const TEST_SCORE = [['one', 'Bar 1'], ['intro', 'Intro'], ['parts', 'Parts'], ['drums', 'Drums']];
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
// replaced Andy 02:47 Dec 17 ("make the test songs show in the library"): with Tests open the library lists the run's songs (libShown in tray.js)
function testsOnly() { return S.panel === 'tests' && !!(S.tests && (testRun() || (S.tests.runs || [])[0])); }
function testsShownRun() { return testRun() || ((S.tests && S.tests.runs) || [])[0] || null; }
const testsKeep = (rel) => !rel || !testsOnly() || testsShownRun().rels.includes(rel);
const testFirst = (rows) => rows.filter((d) => inTestRun(d.rel)).concat(rows.filter((d) => !inTestRun(d.rel)));
// where a run's songs live: the deepest folder holding them all (Test Mixed 4 for the first run, the library for a mixed one)
function testFolder(run) { const dirs = run.rels.map((r) => r.split('/').slice(0, -1)); if (!dirs.length) return '';
  const out = []; for (let i = 0; dirs.every((d) => i < d.length && d[i] === dirs[0][i]); i++) out.push(dirs[0][i]); return out.join('/'); }
// Andy 17:37 Dec 16: "make the button start the tests and go down the list": the panel's list keeps one fixed order
// (set songs stay in place with a ✓) and Learn walks it top to bottom; a song skipped "for now" comes after the rest
function testNextRel(cur) { const run = testsShownRun(); if (!run) return null; const T = (S.train && S.train.songs) || {};
  const left = run.rels.filter((r) => r !== cur && inTestRun(r)), sk = (r) => (T[r] || {}).skipped_at || 0;
  return left.find((r) => !sk(r)) || left.sort((a, b) => sk(a) - sk(b))[0] || null; }
function testPct([r, o]) { return o ? Math.round(100 * r / o) : null; }
function testScoreHtml(run, big) {
  const cells = TEST_SCORE.map(([k, l]) => { const v = run.score[k] || [0, 0], p = testPct(v);
    return `<span class="tsc" title="${l}: the app's guess was right on ${v[0]} of ${v[1]} songs you set">${l} <b class="${p == null ? 'mut' : p >= 80 ? 'ok' : 'need'}">${p == null ? '–' : p + '%'}</b>${big && v[1] ? `<small>${v[0]}/${v[1]}</small>` : ''}</span>`; }).join('');
  return `<div class="tscore ${big ? 'big' : ''}">${cells}</div>`; }
function testsHtml() {
  testsLoad();
  const T = S.tests; if (!T) return '<div class="rpbody"><div class="hnote">Loading the tests…</div></div>';
  const cur = testRun(), past = (T.runs || []).filter((r) => r !== cur);
  let top;
  if (cur) { const n = cur.rels.length, d = cur.done.length;
    top = `<div class="trun cur"><div class="trh"><b>${esc(cur.name)}</b><span class="mut">${d} of ${n} done</span></div>
      <div class="tbar" aria-hidden="true"><i style="width:${n ? Math.round(100 * d / n) : 0}%"></i></div>${testScoreHtml(cur, true)}
</div>`; }  // Andy 06:11 Dec 17: the run's songs are listed in the library only, not here
  // Andy 01:49 Dec 17: "wouldnt make the next run and the lightbulb icon do the same thing?": one button, the lightbulb
  else top = `<div class="trun cur"><div class="trh"><b>No test running</b></div><div class="hnote">${(T.runs || []).length ? 'The last run is finished.' : 'No test runs yet.'} The lightbulb makes the next run (${T.size} songs the app is least sure of, a mix of kinds) and starts it.</div></div>`;
  const rows = past.map((r) => `<div class="trow" title="Made ${esc(r.made || '')}"><span class="nm">${esc(r.name)}</span><span class="mut">${r.done.length}/${r.rels.length}</span>${testScoreHtml(r, false)}</div>`).join('');
  // the learner's overall score on all his answers, with Scores ▸ (was the song bar's right end; Andy 01:28 Dec 17)
  const all = `<div class="tall" title="All the songs you've set, not just this run"><span class="tph">All songs</span>${statHtml()}</div>`;
  return `<div class="rpbody tbot">${top}${rows ? `<div class="tpast"><div class="tph">Earlier runs</div>${rows}</div>` : ''}${all}</div>`;
}
// the lightbulb on Tests: open the run's songs, then Learn (on the run's first song still to do)
async function testsLearn() {
  let run = testRun();
  if (!run && S.tests) { if (S.testsMaking) return; S.testsMaking = true;  // no run open: make the next one, then start it
    try { S.tests = await api('/api/tests/next', {}); S.testsAt = Date.now(); run = testRun(); if (run) toast(`${run.name}: ${run.rels.length} songs`, 3000); listChanged(); renderTray(); }
    catch (x) { toast(x.message, 5000); } finally { S.testsMaking = false; } shellRender(true); }
  if (!run) return setTab('learn');
  const f = testFolder(run); if (S.folder !== f) await openFolder(f);
  const first = testNextRel(null);
  if (first) { S.autoOpenFor = S.folder; return openInLearn(first); }
  return setTab('learn');
}
async function testsClick(e) {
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
  onAfter('buildTrack', 'tests', 50, () => wvRender(true));  // a new song: its results, and the switch's lit icon
  // his part edits show at once on Results: the Parts row and the pads (checked on draw, only when the parts changed)
  onAfter('draw', 'tests', 50, () => { if (!document.body.classList.contains('wvres')) return; const k = JSON.stringify(partsNow());
    if (k !== S.wvPartsKey) { S.wvPartsKey = k; rkRender(); wvRender(); } });
  onAfter('saveSong', 'tests', 45, () => { if (wvShown()) setTimeout(scoreTop, 300); });  // the other rows follow a save
  onAfter('saveSong', 'tests', 40, () => setTimeout(() => testsLoad(true), 400));
}

// ---------- the picked song's scan results, where the waveform is (Andy 16:52-16:59 Dec 17, thread "Show song scan results in the waveform area") ----------
// - Only on the Tests tab, with a song picked and not while checking (Check always shows the waveform).
// - A two-icon switch at the right end of the pads' header (Andy 17:19 Dec 17; was the waveform header's left end): Waveform | Results.
//   The pick is remembered; Tests opens on Results the first time.
// - Results fill the whole bottom right under the header (Andy 17:15 Dec 17, replaces "parts bar stays on top"): one row per Check step, what Scan guessed and
//   whether he kept it (green), fixed it (orange) or hasn't checked it yet (grey). Data: /api/song/score (lanes.song_score).
S.wview = localStorage.getItem('stemapp.wview') === 'wave' ? 'wave' : 'res';
const wvShown = () => S.panel === 'tests' && S.tab !== 'learn' && !S.scores && !!S.song;
function wvSwitchHtml() {
  return `<span id="wvsw" role="tablist" aria-label="Waveform or scan results">${[['wave', 'wave', 'Waveform'], ['res', 'list', "Results: Scan's guesses against your answers"]].map(([k, i, t]) =>
    `<button class="tb ${k === S.wview ? 'on' : ''}" data-wv="${k}" role="tab" aria-selected="${k === S.wview}" title="${t}" aria-label="${t.split(':')[0]}">${ic(i, 16)}</button>`).join('')}</span>`; }
const WV_STEP = { Start: 'Bar 1' };
function wvHtml(r) {
  const rel = S.song; if (!r) return `<div class="wvh"><b>Scan's guesses vs your answers</b></div><div class="wvnote">Loading…</div>`;
  let h = `<div class="wvh"><b>Scan's guesses vs your answers</b><span>${r.set ? 'Set' : 'Not set yet'}</span></div>`;
  const order = typeof TORDER !== 'undefined' ? TORDER : [0, 2, 1, 4, 5];
  order.forEach((i) => { let st = r.steps.find((x) => x.step === i); if (!st) return; if (i === 2) st = wvPartsStep(st);
    const ok = st.boxes.filter((b) => b.s === 'ok').length, fx = st.boxes.filter((b) => b.s === 'fix').length;
    const sum = st.none ? '<span class="td">no stem</span>' : ok + fx ? `<span class="${fx ? 'fx' : 'ok'}">${ok} of ${ok + fx} right</span>` : '<span class="td">to check</span>';
    const chips = st.none ? '' : st.boxes.map((b) => `<i class="${b.s}">${esc(b.tip.replace(/ \(to check\)$/, '').replace(/: Scan right$/, ''))}</i>`).join('');
    h += `<div class="wvr"><span class="n">${esc(WV_STEP[st.name] || st.name)}</span><span class="v">${sum}</span><span class="c">${chips}</span></div>`; });
  return h + '<div class="wvk"><span><i class="ok"></i>Scan was right</span><span><i class="fix"></i>you fixed it</span><span><i class="todo"></i>to check</span></div>';
}
// Andy 17:28 Dec 17: "whatever I update myself that would go on a pad updates the scan": the Parts row and the pads
// follow his part edits as he makes them (before Set), compared with Scan's guess the way lanes.song_score does.
const wvMine = () => { const m = (S.info && S.info.mark) || {}; return !!m.parts_by_andy || partsNow().some((p) => p.by === 'andy'); };
function wvPartsStep(st) {
  const m = (S.info && S.info.mark) || {}, g = ((m.app_guess || {}).parts || []).filter((p) => p.b != null);
  if (!S.info || !g.length || !wvMine()) return st;
  const all = !!m.parts_by_andy, bar = (b) => Math.floor(b / 4) + 1, boxes = [];
  for (const p of partsNow().filter((q) => q.name)) {
    if (!all && p.by !== 'andy') { boxes.push({ s: 'todo', tip: `${p.name} · bar ${bar(p.b)}` }); continue; }
    const near = g.reduce((a, q) => (!a || Math.abs(q.b - p.b) < Math.abs(a.b - p.b) ? q : a), null), d = near ? Math.abs(near.b - p.b) : 1e9;
    if (d <= 0.25 && near.name === p.name) boxes.push({ s: 'ok', tip: `${p.name} · bar ${bar(p.b)}` });
    else if (d <= 0.25) boxes.push({ s: 'fix', tip: `Bar ${bar(p.b)}: ${near.name || 'part'} → ${p.name}` });
    else if (d <= 8) boxes.push({ s: 'fix', tip: `${p.name}: moved bar ${bar(near.b)} → ${bar(p.b)}` });
    else boxes.push({ s: 'fix', tip: `${p.name}: added at bar ${bar(p.b)}` }); }
  return boxes.length ? Object.assign({}, st, { boxes }) : st;
}
function wvRender(force) {
  document.body.classList.toggle('wvsw', S.panel === 'tests' && S.tab !== 'learn' && !S.scores);
  for (const b of document.querySelectorAll('#wvsw [data-wv]')) { const on = b.dataset.wv === S.wview; b.classList.toggle('on', on); b.setAttribute('aria-selected', String(on)); }
  const on = wvShown() && S.wview === 'res', tb = $('#tbody'); if (document.body.classList.contains('wvres') !== on) { document.body.classList.toggle('wvres', on); if (typeof rkRender === 'function') rkRender(); }  // pads mark Scan's guesses on Results
  let el = $('#resview'); if (!on || !tb) { if (el) el.hidden = true; return; }
  if (!el || el.parentElement !== tb) { el = document.createElement('div'); el.id = 'resview'; el.setAttribute('role', 'region'); el.setAttribute('aria-label', 'Scan results'); tb.append(el); }
  el.hidden = false;
  const r = S.songScore && S.songScore.rel === S.song ? S.songScore : null; if (!r && !S.scoreT) scoreTop();
  const h = wvHtml(r); if (force || el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; }
}
document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('#wvsw [data-wv]'); if (!b) return; e.stopPropagation();
  S.wview = b.dataset.wv; localStorage.setItem('stemapp.wview', S.wview); wvRender(true); if (S.wview === 'wave' && typeof draw === 'function') draw(); }, true);
addEventListener('resize', () => wvRender());
