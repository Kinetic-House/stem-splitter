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
    if (JSON.stringify(r) !== was) { if (was !== undefined && S.tuning && typeof loadTuning === 'function') loadTuning().then(() => shellRender(true));  // a new check: Teach Scan's count (Andy 02:14 Dec 20)
      listChanged(); if (typeof renderTray === 'function') renderTray(); shellRender(true); } })
    .catch(() => { setTimeout(() => testsLoad(true), 3000); })  // a load lost to a restart tried again (Andy 00:27 Dec 20: stuck on Loading test)
    .finally(() => { S.testsBusy = false; });
}
function testRun(id) { const T = S.tests; if (!T) return null; const k = id == null ? T.current : id; return (T.runs || []).find((r) => r.id === k) || null; }
// the open run's songs that still need him: Learn puts these first, the library marks them with a lightbulb
function testTodo() { const r = testRun(); if (!r) return new Set(); const d = new Set(r.done); return new Set(r.rels.filter((x) => !d.has(x) && !isFinished(x))); }
function inTestRun(rel) { if (!S.testTodoKey || S.testTodoKey !== S.testsAt) { S.testTodoKey = S.testsAt; S.testTodoSet = testTodo(); } return S.testTodoSet.has(rel); }
// Andy 17:19 Dec 16: "just show the songs that are in test in test panel, when in test dont show songs in the library":
// replaced Andy 02:47 Dec 17 ("make the test songs show in the library"): with Tests open the library lists the run's songs (libShown in tray.js)
function testsOnly() { return S.panel === 'tests' && !S.checkMine && !!(S.tests && (testRun() || (S.tests.runs || [])[0])); }
function testsShownRun() { const R = (S.tests && S.tests.runs) || []; return (S.testPick != null && R.find((r) => r.id === S.testPick)) || testRun() || R[0] || null; }  // a test picked on the Scan page wins (Andy 02:38 Dec 18)
const testsKeep = (rel) => !rel || !testsOnly() || testsShownRun().rels.includes(rel);
const testFirst = (rows) => rows.filter((d) => inTestRun(d.rel)).concat(rows.filter((d) => !inTestRun(d.rel)));
// where a run's songs live: the deepest folder holding them all (Test Mixed 4 for the first run, the library for a mixed one)
function testFolder(run) { const dirs = run.rels.map((r) => r.split('/').slice(0, -1)); if (!dirs.length) return '';
  const out = []; for (let i = 0; dirs.every((d) => i < d.length && d[i] === dirs[0][i]); i++) out.push(dirs[0][i]); return out.join('/'); }
// Andy 17:37 Dec 16: "make the button start the tests and go down the list": the panel's list keeps one fixed order
// (set songs stay in place with a ✓) and Learn walks it top to bottom; a song skipped "for now" comes after the rest
// THE CHECK QUEUE (Dec 18 architecture idea 2): one rule for "is this test song done for now" (testDone) and one for
// "which test song is next" (testNextRel). Next, a reload (shell.js checkResume) and the song loaded ahead (song.js
// preloadNext) all ask these, so they can't disagree (a reload used to reopen a set test song that Next skipped).
const DONE_BAR1 = 7;  // the Bar 1 step's tick in a song's Check record (S.train.songs[rel].done)
// warp first (Andy 16:33 Dec 18): a song whose Bar 1 he checked is done for now, and a set song (padlock) has his
// Beats and Bar 1 already, so Check doesn't reopen it for Drums (Jimmy Lewis, 16:44 Dec 18)
function testDone(r) { if (!(typeof WARP_FIRST !== 'undefined' && WARP_FIRST)) return false;
  const T = (S.train && S.train.songs) || {};
  return !!((T[r] || {}).done || [])[DONE_BAR1] || !!((S.lib || []).find((d) => d.rel === r) || {}).locked; }
function testNextRel(cur) { const run = testsShownRun(); if (!run) return null; const T = (S.train && S.train.songs) || {};
  const left = run.rels.filter((r) => r !== cur && inTestRun(r) && !testDone(r)), sk = (r) => (T[r] || {}).skipped_at || 0;
  return left.find((r) => !sk(r)) || left.sort((a, b) => sk(a) - sk(b))[0] || null; }
function testPct([r, o]) { return o ? Math.round(100 * r / o) : null; }
function testScoreHtml(run, big) {
  const cells = TEST_SCORE.map(([k, l]) => { const v = run.score[k] || [0, 0], p = testPct(v);
    return `<span class="tsc" title="${l}: the app's guess was right on ${v[0]} of ${v[1]} songs you set">${l} <b class="${p == null ? 'mut' : p >= 80 ? 'ok' : 'need'}">${p == null ? '–' : p + '%'}</b>${big && v[1] ? `<small>${v[0]}/${v[1]}</small>` : ''}</span>`; }).join('');
  return `<div class="tscore ${big ? 'big' : ''}">${cells}</div>`; }
// Andy 02:29-03:05 Dec 18 (redesign, "concise and large"): the test's name (click: the Scan page), a big "2 of 36 songs
// done", one score (Bar 1 · Intro · Parts · Drums as bars), Check under it. The All songs row, earlier runs and the
// Scores button moved into the one Scan page (scanPageHtml, bottom right).
const SCAN_ROWS = [['beats', 'Beats'], ['one', 'Bar 1'], ['intro', 'Intro'], ['parts', 'Parts'], ['drums', 'Drums']];  /* Beats: Andy 23:49 Dec 19 */
function runPct(run) { let r = 0, o = 0; for (const [k] of SCAN_ROWS) { const v = run.score[k] || [0, 0]; r += v[0]; o += v[1]; } return o ? Math.round(100 * r / o) : null; }
const pctCls = (p) => (p == null ? 'mu' : p >= 80 ? 'ok' : 'no');
// Andy 23:32 Dec 18 (thread "Simplify how Scan, Check and Teach work"): ONE Check on the Lab tab. One count of every song
// to check (the test's songs first, then his own), one orange button, then "Scan right so far" with Teach Scan (Andy
// 23:33: the button sits by the scores) and Scores. Andy 23:37: every song asks Beats + Bar 1 (warp first).
function testsHtml() {
  testsLoad();
  const T = S.tests; if (!T) return '<div class="rpbody"><div class="hnote">Loading the tests…</div></div>';
  const run = testsShownRun(), cur = testRun(), learn = S.tab === 'learn';
  const tLeft = cur ? cur.rels.filter((r) => !testDone(r)).length : 0, mine = mineCount(), total = tLeft + (mine || 0);
  const bar = run ? `<div class="tbar" aria-hidden="true"><i style="width:${run.rels.length ? Math.round(100 * run.done.length / run.rels.length) : 0}%"></i></div>` : '';
  if (learn) { const line = S.checkMine ? `Your songs · ${plN(mine || 0, 'song')} left` : run ? `${esc(run.name)} · ${run.done.length} of ${run.rels.length} checked` : '';
    return `<div class="rpbody tnew tsmall"><div class="tlab" style="margin-top:0">Check</div><div class="tline"><span>${line}</span></div>${S.checkMine ? '' : bar}${checkBtnHtml(total)}</div>`; }  // while checking the song's steps take the room
  if (S.stepOpen && STEP_INFO[S.stepOpen]) return stepHtml(S.stepOpen, run);  // Andy 20:00 Dec 18: a bar opens its details in this same panel, back arrow on top
  const wait = mine == null, sub = !cur ? `No test yet. Check makes one first: ${T.size} songs with stems, spread across your folders.`
    : tLeft && mine ? `${plN(tLeft, 'test song')} first, then ${mine} of yours` : tLeft ? `${plN(tLeft, 'test song')}${wait ? '' : ', none of yours'}` : mine ? `${plN(mine, 'song')} of yours (the test is done)` : 'All checked. Check makes the next test.';
  const rows = SCAN_ROWS.map(([k, l]) => { const v = (run && run.score[k]) || [0, 0], p = testPct(v), c = pctCls(p);
    return `<button class="tsrow" data-step="${k}" title="${v[1] ? `Scan was right on ${v[0]} of ${v[1]} songs you set. ` : 'Nothing set yet. '}Click to see how Scan finds ${l}"><span>${l}</span><span class="tsb"><i class="${c}" style="width:${p || 0}%"></i></span><b class="${c}">${p == null ? '–' : p + '%'}</b></button>`; }).join('');
  return `<div class="rpbody tnew"><div class="tlab" style="margin-top:0">Check</div><div class="tbig"><b>${wait ? '…' : total}</b><span class="of">${total === 1 ? 'song' : 'songs'} to check</span></div><div class="tsub">${sub}</div>${bar}${checkBtnHtml(total)}
    <div class="tlab tlabrow"><span>Scan right so far</span>${teachLinkHtml()}<button class="tscores" data-sh="scores" title="How often Scan was right, your past tests, and fixes for old songs">Scores and past tests ${ic('right', 12)}</button></div>${rows}</div>`;
}
const plN = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
// Teach Scan, by the scores (Andy 23:33 Dec 18): how many checked songs came in since Scan last learned (learner.due)
function teachLinkHtml() {
  const L = S.tuning && S.tuning.learner; if (!L) { if (!S.tuning && typeof loadTuning === 'function' && !S.teachLoad) { S.teachLoad = 1; loadTuning().then(() => shellRender(true)); } return ''; }
  const run = L.run || {}, n = L.due || 0;
  if (run.running && !S.teachPoll) S.teachPoll = setTimeout(() => { S.teachPoll = null; loadTuning().then(() => shellRender(true)); }, 5000);
  if (run.running) return `<span class="tteach on" title="${esc(run.step || '')}">Scan is learning…</span>`;
  return `<button class="tteach" data-teach ${n ? '' : 'disabled'} title="${n ? `Scan learns from the Check steps you walked on ${plN(n, 'new song')}: it tries new numbers, keeps only what gets more of your answers right, then redoes the songs you haven't set` : 'Nothing new to learn from: check a song first'}${run.error ? `. Last time it stopped: ${esc(run.error)}` : ''}">Teach Scan${n ? ` · ${n} new` : ''}</button>`; }
// ---------- the Scan page (Andy 02:41-03:05 Dec 18: "unify what Scan learned and all tests"): opens over the waveform
// like Scores did. Left: each score, this test next to all songs (with its trend). Right: the tests (click one to show
// it, or make the next) and what Scan learned. No Learn now (thread "Merge the app's steps into fewer": every set song teaches).
// Andy 20:00 Dec 18: click a score bar = what Scan has learned for that step and how its logic works (the order it decides
// in, what it needs first). Plain words, from engine.place_one / intro / parts / drum code; the learned lines are the real lessons.
const STEP_INFO = {
  beats: { name: 'Beats', after: 'the scan', needs: 'the Full song and the Drums stem', marks: ['grid', 'nobeat'],
    steps: [['Track the beats', 'Beat This listens to the whole song and marks every beat.'],
      ['Pick the tempo', 'The most-used tempo, rounded to a whole number. Right only if you didn\u2019t change it (half or double counts as wrong).'],
      ['Pick the feel', 'Straight, Shuffle or Triplet from what the drums do, or No beat for songs with no steady beat.', 1],
      ['Warp markers where it drifts', 'Where the drums drift more than 30 ms off the grid, a warp marker goes on the hit. A marker you add yourself means Scan missed one: the hit under it belongs on a beat.', 1]] },
  one: { name: 'Bar 1', after: 'the beat grid', needs: 'the beat grid and the Drums and Tonal stems', marks: ['one'],
    steps: [['Find the groove', 'Three finders vote (drums getting busy, a steady groove, the singer); two within half a beat win. A quiet verse 1 with a steady groove moves it there.', 1],
      ['Count back to the first music', 'Bar 1 goes on the first bar line where the Drums or Tonal stem plays, counting back from the groove in whole bars. A voice alone or crowd noise does not count.'],
      ['Check the bar has music', 'If neither plays in that bar, it moves to where the Drums or Tonal start.'],
      ['Snap to a hit', 'The marker moves onto the nearest drum hit, else a musical Tonal hit, else it stays. A 1 you move yourself stays where you drop it.'],
      ['Nudge to the zero line', 'Last, Bar 1 moves by less than a thousandth of a second to where the Full song, Drums, Tonal and Vocals are all closest to silent between waves, so no clip starts with a click. You get the same nudge however you move the 1, and the rack pad starts get it too.']] },
  intro: { name: 'Intro', after: 'Bar 1', needs: 'Bar 1 and the beat grid', marks: ['intro'],
    steps: [['Everything before Bar 1', 'The Intro is the part before Bar 1, so it follows whatever Bar 1 says.'],
      ['At least 2 bars', 'One bar before Bar 1 is a fill or a pickup, not an Intro.'], ['How loud counts as music', 'The loudness an instrument needs to count as having come in is learned from the songs you set.', 1]] },
  parts: { name: 'Parts', after: 'Bar 1', needs: 'Bar 1 and the beat grid', marks: ['next', 'names'],
    steps: [['Cut into bars', 'Bars are counted from Bar 1.'], ['Where each part starts', 'Twelve clues per bar (changes in the drums, bass, chords, voice and loudness, and the 4 or 8 bar phrase) score every bar for starting a part, one part after another from Bar 1.', 1],
      ['Name each part', 'Verse, Pre, Chorus, Post, Bridge, Instrumental, Break or Outro, from how much the voice sings, the energy, the drum pattern and which parts sound alike. Outro is only a new ending.', 1]] },
  drums: { name: 'Drums', after: 'Parts', needs: 'the parts and the Drums stem', marks: ['fills'],
    steps: [['Read each part’s drums', 'Its kick, snare and hat pattern is compared with example grooves: written patterns, the Groove MIDI Dataset, and drum parts you set yourself.'],
      ['Name the closest groove', 'Rock, Motown, Funk, Four on the floor and so on. The closest name is Scan’s guess.'],
      ['Find fills', 'A fill is where the drums get busier for a bar or two before a part. How much busier, and how short or long, is learned.', 1]] }
};

function stepLearned(info) { const L = S.tuning && S.tuning.learner; if (!L) return '<div class="trsub">Loading…</div>';
  const res = [], seen = new Set(); for (const ls of L.lessons || []) for (const r of ls.results || []) if (info.marks.includes(r.marker) && !seen.has(r.id)) { seen.add(r.id); res.push([ls, r]); }
  if (!res.length) return `<div class="trsub">Nothing learned for ${info.name} yet. Scan uses its starting numbers.</div>`;
  return res.slice(0, 4).map(([ls, r]) => { const v = VERDICT[r.verdict] || VERDICT.neutral;
    return `<div class="trsub"><b style="color:${v[1]}">${v[0]}</b> · ${esc(r.label)}${r.said ? ': ' + esc(r.said) : ''} <span class="mut">${esc((ls.at || '').slice(5, 10))}${ls.undone ? ' · undone' : ''}</span></div>`; }).join(''); }
function stepHtml(k, run) {
  const info = STEP_INFO[k]; if (!S.tuning && typeof loadTuning === 'function' && !S.teachLoad) { S.teachLoad = 1; loadTuning().then(() => { shellRender(true); }); }
  const v = (run && run.score[k]) || [0, 0], p = testPct(v), c = pctCls(p);
  const steps = info.steps.map(([t, d, l], i) => `<div class="stp"><span class="stn">${i + 1}</span><div><div class="stt">${t}${l ? '<span class="stl" title="Learns from the songs you set">learns</span>' : ''}</div><div class="std">${d}</div></div></div>`).join('');
  return `<div class="rpbody tnew tstep"><button class="tback" data-step="" title="Back to the scores">${ic('left', 12)}<span>Back</span></button>
    <div class="tstitle"><b>${info.name}</b><span class="tsv ${c}">${p == null ? '–' : p + '%'}</span><span class="mut">${v[1] ? `${v[0]} of ${v[1]} right in ${esc(run.name)}` : 'nothing set yet'}</span></div>
    <div class="stdep">Needs ${info.needs}.</div>
    <div class="tlab">What Scan has learned</div>${stepLearned(info)}
    <div class="tlab">How Scan decides, in order</div>${steps}</div>`; }
const BOARD_NAME = { one: 'Bar 1', next: 'Next part', intro: 'Intro', tempo: 'Tempo', parts: 'Parts', fills: 'Fills' };
// Teach Scan moved by the Lab tab's scores (teachLinkHtml; Andy 23:33 Dec 18). It learns only from the Check steps he walked.
function scanPageHtml() {
  const run = testsShownRun(), T = S.tests || { runs: [] };
  const pc = (v) => (v && v[1] ? Math.round(100 * v[0] / v[1]) : null);
  const cell = (v, big) => { const p = pc(v); return `<span class="${pctCls(p)} ${big ? 'big' : ''}">${p == null ? '–' : p + '%'}</span>${v && v[1] ? `<small>${v[0]}/${v[1]}</small>` : '<small></small>'}`; };
  // Andy 04:29 Dec 18 "hide the data in the test results we don't use any more": the Dec 18 plan scores the AI tools on
  // the test's own set songs, so the All songs column (older answers, some set under old rules), its trend, Next part,
  // Tempo, Fills, Check now, the lanes and what Scan learned in the app are hidden. Fix songs stays.
  let left = `<div class="sph"><b>Scores</b><span class="mut">how often Scan matched the songs you set${run ? ' · ' + esc(run.name) : ''}</span><button class="tlink" data-lhist="0" title="Back to the waveform (Esc)">Close</button></div>`
    + (run && run.for ? `<div class="spfor">${esc(run.for)}</div>` : '') + `<div class="spg">`;
  for (const k of ['one', 'intro', 'parts', 'drums']) { const tv = run && run.score[k];
    left += `<span class="spn">${BOARD_NAME[k] || 'Drums'}</span><span class="spv">${tv && tv[1] ? cell(tv, true) : '<span class="mu">–</span><small>nothing set yet</small>'}</span>`; }
  left += `</div>`;
  const runs = (T.runs || []).map((r) => { const p = runPct(r), on = run && r.id === run.id;
    if (S.tRenaming === r.id) return `<div class="sptest on"><span></span><input class="tren" data-tren="${r.id}" value="${esc(r.name)}" maxlength="60" aria-label="Test name" spellcheck="false"><span class="mut">Enter saves</span><span></span></div>`;
    return `<div class="sptest ${on ? 'on' : ''}" data-tpick="${r.id}" title="Show this test (made ${esc(r.made || '')}). Click again to rename"><span>${on ? ic('check', 12) : ''}</span><span class="nm">${esc(r.name)}</span><span class="mut">${r.done.length} of ${r.rels.length}</span><span class="${pctCls(p)}">${p == null ? '–' : p + '%'}</span></div>`; }).join('');
  const busy = S.testsMaking ? 'disabled' : '', unfinished = !!testRun();
  let right = rcap('Tests') + (runs || '<div class="trsub">No tests yet.</div>') + `<button class="tlink spnext" data-tnext ${busy} title="${T.size || 50} new songs with stems, spread across your folders (a mix of tempos, feels and openings)${unfinished ? '. The open test stays in the list' : ''}">+ Make the next test</button>`;
  const tc = toolCounts(), pl = (k) => `${k} song${k === 1 ? '' : 's'}`;
  right += rcap('Fix songs') + `<div class="fixtools">`
    + `<button class="tlink" data-fix="update" ${tc.run || !tc.old ? 'disabled' : ''} title="Songs scanned by an older Scan get today's Bar 1, parts and warp (old warps are kept; set songs never change)">Update ${pl(tc.old)} to today's Bar 1</button>`
    + `<button class="tlink" data-fix="keys" ${tc.run || !tc.fin ? 'disabled' : ''} title="Read the keys again (names change only at Export)">Check keys (${pl(tc.fin)})</button>`
    + `<button class="tlink" data-fix="piles" ${tc.run || !tc.unsorted ? 'disabled' : ''} title="Songs finished before the piles go into Easy / Check / Hard">Sort ${pl(tc.unsorted)} into piles</button></div>`;
  return `<div class="scanpage"><div class="spl tuning">${left}</div><div class="spr">${right}</div></div>`;
}
// Scan page clicks: a test shows that test (its songs in the library, its numbers in the panel); + makes the next one
// Andy 04:28 Dec 18: a new test spread across his folders showed an empty library, because the library only lists the
// open folder's songs. After making or picking a test, open the folder that holds all its songs (the whole library
// when they sit in different genre folders), the same way switching to Tests does (shell.js).
function testsOpenRun() { const run = testsShownRun(); if (!run || !run.rels.length) return;
  const f = testFolder(run); if (!run.rels.every((r) => (S.lib || []).some((d) => d.rel === r)) && (S.folder !== f || S.libOnly)) openFolder(f); }
function testRenameStart(id) { S.tRenaming = id; procRender(true); const i = document.querySelector('.tren'); if (i) { i.focus(); i.select(); } }
async function testRenameSave(i) { const id = +i.dataset.tren, name = i.value.trim(); S.tRenaming = null;
  if (name) { try { S.tests = await api('/api/tests/rename', { id, name }); S.testsAt = Date.now(); } catch (x) { status(x.message, 4000); } }
  procRender(true); shellRender(true); }
document.addEventListener('keydown', (e) => { const i = e.target.closest && e.target.closest('.tren'); if (!i) return; e.stopPropagation();
  if (e.key === 'Enter') { e.preventDefault(); testRenameSave(i); } else if (e.key === 'Escape') { e.preventDefault(); S.tRenaming = null; procRender(true); } }, true);
document.addEventListener('focusout', (e) => { const i = e.target.closest && e.target.closest('.tren'); if (i && S.tRenaming === +i.dataset.tren) testRenameSave(i); });
document.addEventListener('click', async (e) => {
  if (e.target.closest('[data-teach]')) { try { const x = await api('/api/learner/start', {}); status(x.started ? 'Scan is learning from your checked songs…' : `Not started: ${x.why}`, 5000); } catch (y) { status(y.message, 4000); } setTimeout(() => loadTuning().then(() => { procRender(true); shellRender(true); }), 1200); return; }
  const st = e.target.closest('[data-step]'); if (st) { S.stepOpen = st.dataset.step || null; shellRender(true); if (typeof rpFit === 'function') rpFit(); return; }
  const tp = e.target.closest('[data-tpick]'); if (tp && tp.classList.contains('on')) return testRenameStart(+tp.dataset.tpick);  // click the shown test again to rename it (Andy 04:28 Dec 18)
  if (tp) { S.testPick = +tp.dataset.tpick; S.testTodoKey = null; listChanged(); renderTray(); shellRender(true); testsOpenRun(); return procRender(true); }
  const nx = e.target.closest('[data-tnext]'); if (!nx || nx.disabled) return; S.testsMaking = true; procRender(true);
  try { S.tests = await api('/api/tests/next', {}); S.testsAt = Date.now(); S.testPick = null; const r = testRun(); status(r ? `${r.name}: ${r.rels.length} songs ready` : 'Made', 3500); listChanged(); renderTray(); testsOpenRun(); }
  catch (x) { status(x.message, 5000); } finally { S.testsMaking = false; } shellRender(true); procRender(true); });
// Andy 23:32 Dec 18: his own songs come after the test, in the same Check. Count = the songs Check would walk now (Bar 1
// not checked yet, not set), outside the test; null while the folder is still loading or only the test's songs are read.
function mineRels() { if (S.libLoading || S.libOnly || !(S.lib || []).length) return null; const t = new Set((testRun() || { rels: [] }).rels);
  const rows = typeof trainRows === 'function' && S.train ? trainRows(S.lib, 'open').concat(trainRows(S.lib, 'todo')).map((d) => d.rel) : (S.lib || []).filter((d) => songStatus(d.rel).step === 'answer').map((d) => d.rel);
  return rows.filter((r) => !t.has(r) && !testDone(r)); }
function mineCount() { if (S.checkMine && S.tab === 'learn') return trainRows(S.lib || [], 'open').concat(trainRows(S.lib || [], 'todo')).filter((d) => !testDone(d.rel)).length; const m = mineRels(); return m && m.length; }
// Andy 01:47 Dec 18: the Check button sits in the test box (was the corner lightbulb), naming the next song
function checkBtnHtml(left) {
  const on = S.tab === 'learn', tn = !on && testRun() ? testNextRel(null) : null, nx = on ? null : tn || ((mineRels() || [])[0] || null), ld = nx && (S.lib || []).find((y) => y.rel === nx), nm = nx ? (ld && ld.title) || shortName(nx).split(' – ').pop() : '';
  const make = !on && (!testRun() || (!nx && !(left > 0))), lab = on ? 'Checking' : make ? 'Check: make the next test run' : `Check next song${nm ? ' · ' : ''}<span class="nm">${esc(nm)}</span>`;
  return `<button class="tcheck ${on ? 'lit' : ''}" data-sh="${on ? 'learnoff' : 'learn'}" aria-pressed="${on}" title="${on ? 'Click to stop checking (Esc)' : make ? 'Make the next test run and start it' : 'Open the next song to check: tempo, Bar 1, then the end of the song'}">${ICON.bulb}<span class="nm">${lab}</span>${on ? '<span class="n">Esc to stop</span>' : !make && left ? `<span class="n">${left} left</span>` : ''}</button>`; }
// Andy 01:52 Dec 18: "make what scan actually got right a column in the library": on Tests, each set test song shows
// 4 lines (Bar 1 · Intro · Parts · Drums): green Scan right, orange Scan missed, grey not scored. Server: testruns._marks.
const SCAN_KEYS = [['beats', 'Beats'], ['one', 'Bar 1'], ['intro', 'Intro'], ['parts', 'Parts'], ['drums', 'Drums']];
function scanMarks(rel) { if (!testsOnly()) return null; const r = testsShownRun(); return (r && r.marks && r.marks[rel]) || null; }
function scanRank(rel) { const m = scanMarks(rel); return m ? -SCAN_KEYS.filter(([k]) => m[k] === 'ok').length : 1; }  // most right on top, unset songs last
function scanCellHtml(rel) { const m = scanMarks(rel); if (!m) return '';
  const tip = SCAN_KEYS.map(([k, l]) => `${l}: ${m[k] === 'ok' ? 'Scan right' : m[k] === 'fix' ? 'Scan missed' : 'not scored'}`).join(' · ');
  return `<span class="scanm" title="${tip}">${SCAN_KEYS.map(([k]) => `<i class="${m[k] || ''}"></i>`).join('')}</span>`; }
// the Check button on Tests: open the run's songs, then Learn (on the run's first song still to do)
async function testsLearn() {
  let run = testRun();
  if (!run && S.tests) { if (S.testsMaking) return; S.testsMaking = true;  // no run open: make the next one, then start it
    try { S.tests = await api('/api/tests/next', {}); S.testsAt = Date.now(); run = testRun(); if (run) status(`${run.name}: ${run.rels.length} songs`, 3000); listChanged(); renderTray(); }
    catch (x) { status(x.message, 5000); } finally { S.testsMaking = false; } shellRender(true); }
  if (!run) return setTab('learn');
  S.checkMine = false; localStorage.removeItem('stemapp.checkMine');
  const first = testNextRel(null);
  if (!first && (mineRels() || []).length) return checkMine();  // the test is done: his own songs next, same Check
  const f = testFolder(run); if (S.folder !== f) await openFolder(f);
  if (first) { S.autoOpenFor = S.folder; return openInLearn(first); }
  return setTab('learn');
}
// Andy 23:32 Dec 18: one Check. After the test's songs it walks his own songs (Beats + Bar 1), staying on the Lab tab.
async function checkMine() {
  S.checkMine = true; localStorage.setItem('stemapp.checkMine', '1');
  if (S.libOnly) await reloadLib();  // Check read only the test's songs; his own need the whole folder
  if (typeof trainLoad === 'function' && !S.train) await trainLoad();
  const first = trainNextAfter(null);
  if (!first) { S.checkMine = false; localStorage.removeItem('stemapp.checkMine'); status('Nothing left to check in this folder.', 4000); return shellRender(true); }
  S.autoOpenFor = S.folder; if (typeof RL !== 'undefined') RL.batchOk = first;  // the note says it; no Continue box between the test and his songs
  status('Test songs done · now your own songs', 3000); return openInLearn(first);
}
async function testsClick(e) {
  const b = e.target.closest('[data-ts]'); if (!b) return false;
  if (b.dataset.ts === 'next') { b.disabled = true;
    try { S.tests = await api('/api/tests/next', {}); S.testsAt = Date.now(); const r = testRun(); status(r ? `${r.name}: ${r.rels.length} songs ready` : 'Made', 3500); listChanged(); renderTray(); testsOpenRun(); }
    catch (x) { status(x.message, 5000); }
    shellRender(true); }
  return true;
}
function testsInit() {
  S.checkMine = localStorage.getItem('stemapp.checkMine') === '1';  // a reload in Check stays on his own songs
  testsLoad(true);
  // live: the done count and score follow every song he sets
  setInterval(() => { if (S.panel === 'tests' || S.tab === 'learn') testsLoad(); }, 5000);
  onAfter('saveSong', 'tests', 40, () => setTimeout(() => testsLoad(true), 400));
}
