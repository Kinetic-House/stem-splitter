'use strict';
// The Tests tab (Andy 2026-12-16 16:30-17:00, thread "Show test folders clearly in Home"; server: testruns.py).
// - The right panel's tabs are Home | Tests | Export. Tests shows the test runs: the open run's songs, how many are
//   done, and the live score (the app's guess from the scan against his answer), then the runs before it.
// - Every song he sets in Learn is a test. A run is a list of songs left in their own folders (no copies).
// - The corner button is the lightbulb on Tests: it opens the run's songs and starts Learn. Learn walks the open run's
//   songs first, in order; they sit on top of the library with a lightbulb mark.
// - Test folders (a folder named "Test …", like Test Mixed 4) show only here, not in Home's folder tree.
S.tests = null;
const isTestFolder = (name) => /^Test\b/i.test(String(name || ''));
function testsLoad(force, quiet) {
  if (S.testsBusy) { if (force) S.testsAgain = true; return; }  // a load asked before a save answers with the song still undone: that answer is dropped and asked again
  if (!force && S.testsAt && Date.now() - S.testsAt < 4000) return;
  S.testsBusy = true;
  api('/api/tests', undefined, quiet).then((r) => { if (S.testsAgain) return; const was = JSON.stringify(S.tests); S.tests = r; S.testsAt = Date.now();
    if (JSON.stringify(r) !== was) { if (was !== undefined && S.tuning && typeof loadTuning === 'function') loadTuning().then(() => shellRender(true));  // a new check: Teach Scan's count (Andy 02:14 Dec 20)
      listChanged(); if (typeof renderTray === 'function') renderTray(); shellRender(true); } })
    .catch(() => { setTimeout(() => testsLoad(true), 3000); })  // a load lost to a restart tried again (Andy 00:27 Dec 20: stuck on Loading test)
    .finally(() => { S.testsBusy = false; if (S.testsAgain) { S.testsAgain = false; testsLoad(true, quiet); } });
}
function testRun(id) { const T = S.tests; if (!T) return null; const k = id == null ? T.current : id; return (T.runs || []).find((r) => r.id === k) || null; }
// the open run's songs that still need him: Learn puts these first, the library marks them with a lightbulb
function testTodo() { const r = testRun(); if (!r) return new Set(); const d = new Set(r.done); return new Set(r.rels.filter((x) => !d.has(x) && (['review', 'chords'].includes(r.kind) || !isFinished(x)))); }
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
// Andy 2026-12-22: a Parts test (kind "parts") asks only Parts; a song is done once its parts were walked
function testPartsRun() { const r = testsShownRun(); return r && r.kind === 'parts' ? r : null; }
// Andy 04:20 UTC Dec 29: a Chords test (kind "chords") asks only the chords, part by part, on songs he already checked
function testChordsRun(rel) { const r = S.checkMine ? null : testsShownRun(); return r && r.kind === 'chords' && r.rels.includes(rel) ? r : null; }
// Andy 00:17 UTC Dec 28: a review round (kind "review") walks songs he already set or checked, showing HIS answers. Nothing
// is done over by Scan, Enter with no change writes nothing on the song; done = he pressed Enter on it in this round
function reviewRun(rel) { const r = S.checkMine ? null : testsShownRun(); return r && r.kind === 'review' && r.rels.includes(rel) ? r : null; }
const RV_BUSY = new Set();
const reviewing = () => (S.song && S.panel === 'tests' && S.tab === 'learn' ? reviewRun(S.song) : null);
function testDone(r) { const T = (S.train && S.train.songs) || {};
  { const rv = reviewRun(r); if (rv) return rv.done.includes(r) || RV_BUSY.has(r); }  // RV_BUSY: Enter pressed, still saving
  { const pr = testPartsRun(); if (pr && pr.rels.includes(r)) return !!((T[r] || {}).done || [])[2] || pr.done.includes(r); }
  { const cr = testChordsRun(r); if (cr) return cr.done.includes(r) || !!(libItem(r) || {}).locked; }
  if (!(typeof WARP_FIRST !== 'undefined' && WARP_FIRST)) return false;
  return !!((T[r] || {}).done || [])[testAsksParts(r) ? 2 : DONE_BAR1] || !!(libItem(r) || {}).locked; }  // libItem: one lookup (the list search ran once per song, 0.3 s per list redraw on 4,700 songs, Dec 27)
// Andy 22:46 UTC Dec 28 (parts of songs nobody sings on): some rounds of the Check test ask Parts too, after Bar 1
function testAsksParts(rel) { const r = S.checkMine ? null : testsShownRun(); return !!(r && (r.parts || []).includes(rel)); }
function testNextRel(cur) { const run = testsShownRun(); if (!run) return null; const T = (S.train && S.train.songs) || {};
  const left = run.rels.filter((r) => r !== cur && inTestRun(r) && !testDone(r)), sk = (r) => (T[r] || {}).skipped_at || 0;
  return left.find((r) => !sk(r)) || left.sort((a, b) => sk(a) - sk(b))[0] || null; }
function testPct([r, o]) { return o ? Math.round(100 * r / o) : null; }
// Andy 02:29-03:05 Dec 18 (redesign, "concise and large"): the test's name (click: the past tests), a big "2 of 36 songs
// done", one score (Bar 1 · Intro · Parts · Drums as bars), Check under it. Dec 20: the Scan page is gone; past tests
// were the test name's menu (gone Dec 26: one Check test), Fix songs the folder right-click.
const SCAN_ROWS = [['beats', 'Beats'], ['one', 'Bar 1'], ['intro', 'Intro'], ['parts', 'Parts'], ['drums', 'Drums']];  /* Beats: Andy 23:49 Dec 19 */
const pctCls = (p) => (p == null ? 'mu' : p >= 80 ? 'ok' : 'no');
// Andy 23:32 Dec 18 (thread "Simplify how Scan, Check and Teach work"): ONE Check on the Lab tab. One count of every song
// to check (the test's songs first, then his own), one orange button, then "Scan right so far" with Teach Scan (Andy
// 23:33: the button sits by the scores) and Scores. Andy 23:37: every song asks Beats + Bar 1 (warp first).
// Andy 17:57 UTC Dec 27 ("how am i suppose to know which songs are for that check?"): Check merges every round into one
// list, so its top line names the round the open song comes from and where it sits in it: "Loose acoustic songs · 3 of 20".
function testRoundLine(run) {
  const r = S.song && (run.rounds || []).find((x) => x.rels.includes(S.song));
  if (!r) return '';
  return `${esc(r.name)} · ${r.rels.indexOf(S.song) + 1} of ${r.rels.length}`;
}
function testsHtml() {
  testsLoad();
  const T = S.tests; if (!T) return '<div class="rpbody"><div class="hnote">Loading the tests…</div></div>';
  const run = testsShownRun(), cur = testRun(), learn = S.tab === 'learn';
  const tLeft = cur ? cur.rels.filter((r) => !testDone(r)).length : 0, mine = mineCount(), total = tLeft + (mine || 0);
  const bar = run ? `<div class="tbar" aria-hidden="true"><i style="width:${run.rels.length ? Math.round(100 * run.done.length / run.rels.length) : 0}%"></i></div>` : '';
  if (learn) { const line = S.checkMine ? `Your songs · ${plN(mine || 0, 'song')} left` : run ? (testRoundLine(run) || `${esc(run.name)} · ${run.done.length} of ${run.rels.length} checked`) : '';
    return `<div class="rpbody tnew tsmall"><div class="tlab" style="margin-top:0">Check</div><div class="tline"><span>${line}</span></div>${S.song && lookOf(S.song) ? `<div class="tlook">${esc(lookOf(S.song))}</div>` : ''}${S.checkMine ? '' : bar}</div>`; }  // while checking the song's steps take the room
  if (S.stepOpen && STEP_INFO[S.stepOpen]) return stepHtml(S.stepOpen, run);  // Andy 20:00 Dec 18: a bar opens its details in this same panel, back arrow on top
  // Andy Dec 26 ("can we make this more simple?", card): the Lab shows the test, not his whole library. The test's name
  // (its menu: switch, rename, make the next), a big "26 of 26 checked", then only the steps Check has scored; his own
  // songs Check walks after the test are one quiet line. No black tip on the name: the menu says what it does.
  if (!run) return `<div class="rpbody tnew"><div class="tlab" style="margin-top:0">Lab</div><div class="tsub">No test yet. Check makes one first: ${T.size} songs with stems, spread across your folders.</div></div>`;
  // Andy's card 22:58 UTC Dec 26 ("lets simplify this"): one big Check test (the server merges every beat test), so the
  // name is a plain label, no menu; "Make the next test" became "+ Add 50 more songs" at the bottom.
  const name = `<span class="tnm">${esc(run.name)}</span>`;
  const rows = SCAN_ROWS.filter(([k]) => run.score[k] && run.score[k][1]).map(([k, l]) => { const v = run.score[k], p = testPct(v), c = pctCls(p);
    return `<button class="tsrow" data-step="${k}" aria-label="${l}: Scan right on ${v[0]} of ${v[1]} songs you checked. See how Scan finds it"><span>${l}</span><span class="tsb"><i class="${c}" style="width:${p}%"></i></span><b class="${c}">${p}%</b></button>`; }).join('');
  const then = mine ? `<div class="tthen">${tLeft ? 'Then ' : ''}${hlNumL(mine)} of your songs to check</div>` : '';
  // Andy 00:51 UTC Dec 27: a second add, only songs where Scan hears an Intro (more than 4 beats before its Bar 1)
  const add = ['review', 'chords'].includes(run.kind) ? '' : S.testsMaking ? `<div class="tadd mut">Adding ${T.size} ${S.testsMaking === 'intro' ? 'intro ' : ''}songs…</div>`
    : `<button class="tadd" data-tnext>+ Add ${T.size} more songs</button><button class="tadd" data-tnext="intro" title="Songs where Scan hears more than 4 beats of music before its Bar 1">+ Add ${T.size} intro songs</button>`;
  return `<div class="rpbody tnew"><div class="tlab" style="margin-top:0">Lab</div><div class="tsub">${name}</div>
    <div class="tbig"><b>${run.done.length} of ${run.rels.length}</b><span class="of">checked</span></div>
    ${run.kind === 'review' && !rows ? '' : `<div class="tlab tlabrow"><span>Scan right so far</span></div>${rows || '<div class="tsub">Nothing checked yet</div>'}`}${then}${add}</div>`;
}
const hlNumL = (n) => Number(n || 0).toLocaleString('en-US');
const plN = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
// Teach Scan is gone (Andy's card 02:10 Dec 21): his checks only score md_beat_this's tempo and Bar 1.
// Andy 20:00 Dec 18: click a score bar = what Scan has learned for that step and how its logic works (the order it decides
// in, what it needs first). Plain words, from the Scan code; the learned lines are the real lessons.
const STEP_INFO = {
  beats: { name: 'Beats', after: 'the scan', needs: 'the Full song', marks: ['grid', 'nobeat'],
    steps: [['Track the beats', 'md_beat_this listens to the whole song and marks every beat and every 1.'],
      ['Keep its tempo', 'The tempo md_beat_this hears, as it hears it (no half or double pick). A stretch it hears at half speed is filled in when the Tonal hits agree. Right only if you didn\u2019t change the tempo (half or double counts as wrong).'],
      ['Pick the feel', 'Straight, Shuffle or Triplet from what the drums do, or No beat for songs with no steady beat.', 1]] },
  one: { name: 'Bar 1', after: 'the beat grid', needs: 'the beat grid and the Drums and Tonal stems', marks: ['one'],
    steps: [['First 1 with music', 'Bar 1 is md_beat_this\u2019s first 1 where the Drums or Tonal stem plays. Any drum sound counts, hats too. A voice alone does not.'],
      ['Snap to a hit', 'It moves onto a band hit within 70 ms: kick or snare, hats where there\u2019s no kick or snare, or the repeating Tonal instrument where there are no drums.'],
      ['Parked, not warped', 'Scan writes no warp. The 1 waits there when you open the song; you set tempo, Bar 1 and warp yourself.']] },
  intro: { name: 'Intro', after: 'Bar 1', needs: 'Bar 1 and the beat grid', marks: ['intro'],
    steps: [['Everything before Bar 1', 'The Intro is the part before Bar 1, so it follows whatever Bar 1 says.'],
      ['At least 2 bars', 'One bar before Bar 1 is a fill or a pickup, not an Intro.'], ['How loud counts as music', 'The loudness an instrument needs to count as having come in is learned from the songs you set.', 1]] },
  parts: { name: 'Parts', after: 'Bar 1', needs: 'Bar 1 and the beat grid', marks: ['next', 'names'],
    steps: [['Cut into bars', 'Bars are counted from Bar 1.'], ['Where each part starts', 'Twelve clues per bar (changes in the drums, bass, chords, voice and loudness, and the 4 or 8 bar phrase) score every bar for starting a part, one part after another from Bar 1.', 1],
      ['Name each part', 'Verse, Pre, Chorus, Post, Bridge, Instrumental or Outro, from how much the voice sings, the energy, the drum pattern and which parts sound alike. Outro is only a new ending.', 1]] },
  drums: { name: 'Drums', after: 'Parts', needs: 'the parts and the Drums stem', marks: ['fills'],
    steps: [['Read each part’s drums', 'Its kick, snare and hat pattern is compared with example grooves: written patterns, the Groove MIDI Dataset, and drum parts you set yourself.'],
      ['Name the closest groove', 'Rock, Motown, Funk, Four on the floor and so on. The closest name is Scan’s guess.'],
      ['Find fills', 'A fill is where the drums get busier for a bar or two before a part. How much busier, and how short or long, is learned.', 1]] }
};

// Andy's card 16:46 Dec 20 (thread "Find what in the app could be unified"): Teach Scan is the one way Scan learns. The
// last lesson shows under it (what it learned, what it changed, Undo); each bar's page lists every lesson for that step,
// each with Undo. Undo = the lesson's numbers go back and the songs it moved go back (unless he changed them since).
const VERDICT = { helping: ['Helps', 'var(--done)'], neutral: ['Kept old', 'var(--grey-400)'], worse: ['Making it worse', 'var(--bad-hi)'] };
function lessonWhen(at) { return at ? fmtDate(String(at).replace(' ', 'T')) : ''; }
const lessonUndoable = (ls) => !!ls.applied && !ls.undone && (ls.changed > 0 || (ls.use || []).length > 0);
const lessonUndoBtn = (ls) => (lessonUndoable(ls) ? `<button class="tundo" data-lnundo="${ls.id}" title="Undo this lesson\nScan and the songs it moved go back (unless you changed them since)">Undo</button>` : '');
function stepLearned(info) { const L = S.tuning && S.tuning.learner; if (!L) return '<div class="trsub">Loading…</div>';
  const res = []; for (const ls of L.lessons || []) for (const r of ls.results || []) if (info.marks.includes(r.marker)) res.push([ls, r]);
  if (!res.length) return `<div class="trsub">Nothing learned for ${info.name} yet. Scan uses its starting numbers.</div>`;
  const shown = new Set();
  return res.slice(0, 6).map(([ls, r]) => { const v = VERDICT[r.verdict] || VERDICT.neutral, moved = (ls.changes || []).filter((c) => info.marks.includes(c.marker)).length;
    const btn = shown.has(ls.id) ? '' : (shown.add(ls.id), lessonUndoBtn(ls));
    return `<div class="tlesson"><span><b style="color:${v[1]}">${v[0]}</b> · ${esc(r.label)}${r.said ? ': ' + esc(r.said) : ''}${moved && r.verdict === 'helping' ? `. Moved ${info.name} on ${plN(moved, 'song')}` : ''} <span class="mut">${esc(lessonWhen(ls.at))}${ls.undone ? ' · undone' : ''}</span></span>${btn}</div>`; }).join(''); }
async function lessonUndo(id) { const L = S.tuning && S.tuning.learner, ls = L && (L.lessons || []).find((x) => String(x.id) === String(id)); if (!ls) return;
  const n = ls.changed || 0;
  if (!(await askBox(`Undo what Scan learned ${esc(lessonWhen(ls.at))}?`, 'Undo the lesson', 'Enter', `Scan goes back to its old numbers.${n ? ` The ${plN(n, 'song')} it moved go back too, unless you changed them since.` : ''}`))) return;
  try { const r = await api('/api/learner/undo', { id: ls.id }); status(`Lesson undone${r.back ? `: ${plN(r.back, 'song')} put back` : ''}${r.left ? `, ${r.left} left as you changed ${r.left === 1 ? 'it' : 'them'}` : ''}`, 5000); }
  catch (x) { return status(x.message, 5000); }
  await loadTuning(); shellRender(true); if (typeof listChanged === 'function') listChanged(); }
function stepHtml(k, run) {
  const info = STEP_INFO[k]; if (!S.tuning && typeof loadTuning === 'function' && !S.teachLoad) { S.teachLoad = 1; loadTuning().then(() => { shellRender(true); }); }
  const v = (run && run.score[k]) || [0, 0], p = testPct(v), c = pctCls(p);
  const steps = info.steps.map(([t, d, l], i) => `<div class="stp"><span class="stn">${i + 1}</span><div><div class="stt">${t}${l ? '<span class="stl" title="Learns from the songs you set">learns</span>' : ''}</div><div class="std">${d}</div></div></div>`).join('');
  return `<div class="rpbody tnew tstep"><button class="tback" data-step="" title="Back to the scores">${ic('left', 12)}<span>Back</span></button>
    <div class="tstitle"><b>${info.name}</b><span class="tsv ${c}">${p == null ? '–' : p + '%'}</span><span class="mut">${v[1] ? `${v[0]} of ${v[1]} right in ${esc(run.name)}` : 'nothing set yet'}</span></div>
    <div class="stdep">Needs ${info.needs}.</div>
    <div class="tlab">What Scan has learned</div>${stepLearned(info)}
    <div class="tlab">How Scan decides, in order</div>${steps}</div>`; }
// Picking a test shows that test (its songs in the library, its numbers in the panel); + makes the next one
// Andy 04:28 Dec 18: a new test spread across his folders showed an empty library, because the library only lists the
// open folder's songs. After making or picking a test, open the folder that holds all its songs (the whole library
// when they sit in different genre folders), the same way switching to Tests does (shell.js).
function testsOpenRun() { const run = testsShownRun(); if (!run || !run.rels.length) return;
  const f = testFolder(run); if (!run.rels.every((r) => (S.lib || []).some((d) => d.rel === r)) && (S.folder !== f || S.libOnly)) openFolder(f); }
document.addEventListener('click', async (e) => {
  const un = e.target.closest('[data-lnundo]'); if (un) return lessonUndo(un.dataset.lnundo);
  const st = e.target.closest('[data-step]'); if (st) { S.stepOpen = st.dataset.step || null; shellRender(true); if (typeof rpFit === 'function') rpFit(); return; }
  const tn = e.target.closest('[data-tnext]'); if (tn) { e.stopPropagation(); return testsMakeNext(tn.dataset.tnext || null); }
});
async function testsMakeNext(kind) { if (S.testsMaking) return; S.testsMaking = kind || true; shellRender(true);
  try { const n0 = ((testRun() || {}).rels || []).length; S.tests = await api('/api/tests/next', kind ? { kind } : {}); S.testsAt = Date.now(); S.testPick = null;
    const got = ((testRun() || {}).rels || []).length - n0; status(`${got > 0 ? got : S.tests.size} ${kind === 'intro' ? 'intro ' : ''}songs added to the Check test`, 3500); listChanged(); renderTray(); testsOpenRun(); }
  catch (x) { status(x.message, 5000); } finally { S.testsMaking = false; } shellRender(true); procRender(true); }
// Andy 23:32 Dec 18: his own songs come after the test, in the same Check. Count = the songs Check would walk now (Bar 1
// not checked yet, not set), outside the test; null while the folder is still loading or only the test's songs are read.
function mineRels() { if (S.libLoading || S.libOnly || !(S.lib || []).length) return null; const t = new Set((testRun() || { rels: [] }).rels);
  const rows = typeof trainRows === 'function' && S.train ? trainRows(S.lib, 'open').concat(trainRows(S.lib, 'todo')).map((d) => d.rel) : (S.lib || []).filter((d) => songStatus(d.rel).step === 'answer').map((d) => d.rel);
  return rows.filter((r) => !t.has(r) && !testDone(r)); }
function mineCount() { if (S.checkMine && S.tab === 'learn') return trainRows(S.lib || [], 'open').concat(trainRows(S.lib || [], 'todo')).filter((d) => !testDone(d.rel)).length; const m = mineRels(); return m && m.length; }
// Andy 01:47 Dec 18: the Check button sat in the test box; Andy's card 06:33 Dec 24 moved it to the main button (maingo.js). Kept for the smoke tests' names
// Andy 01:52 Dec 18: "make what scan actually got right a column in the library": on Tests, each set test song shows
// 4 lines (Bar 1 · Intro · Parts · Drums): green Scan right, orange Scan missed, grey not scored. Server: testruns._marks.
const SCAN_KEYS = [['beats', 'Beats'], ['one', 'Bar 1'], ['intro', 'Intro'], ['parts', 'Parts'], ['drums', 'Drums']];
function scanMarks(rel) { if (!testsOnly()) return null; const r = testsShownRun(); return (r && r.marks && r.marks[rel]) || null; }
// Andy 19:46 UTC Dec 27: on the Lab, a Test column names the round each song belongs to ("Loose acoustic songs"); the server's run.rounds
function testRoundOf(rel) { if (!testsOnly()) return ''; const r = testsShownRun(); const x = r && (r.rounds || []).find((q) => q.rels.includes(rel)); return x ? x.name : ''; }
function testCellHtml(rel) { const n = testRoundOf(rel); return n ? `<span class="tstname" title="Test: ${esc(n)}">${esc(n)}</span>` : ''; }
// Andy 01:56 UTC Dec 30 ("can you make these into a checklist in the lab with what to look for in a column?"): a review
// round made with a text per song (run.look) is a checklist. The Lab's list then shows a tick, the song and what to look
// for, nothing else. Check ticks a song on its last Enter; a click on the tick puts it on or takes it off.
const lookRun = () => { const r = testsOnly() ? testsShownRun() : null; return r && r.look && Object.keys(r.look).length ? r : null; };
const lookOf = (rel) => { const r = lookRun(); return (r && r.look[rel]) || ''; };
const lookDone = (rel) => { const r = lookRun(); return !!r && r.done.includes(rel); };
function tickCellHtml(rel) { if (!lookRun()) return ''; const on = lookDone(rel);
  return `<button class="lktick${on ? ' on' : ''}" data-lktick="${esc(rel)}" role="checkbox" aria-checked="${on}" aria-label="Checked" title="${on ? 'Checked\nClick: take the tick off' : 'Not checked yet\nClick: tick it'}">${on ? ic('check', 12) : ''}</button>`; }
async function lookToggle(rel) { const run = lookRun(); if (!run) return; const on = !run.done.includes(rel);
  const put = (v) => { run.done = run.done.filter((r) => r !== rel).concat(v ? [rel] : []); S.testTodoKey = null; listChanged(); renderTray(); shellRender(true); if (typeof hlRender === 'function') hlRender(); };
  put(on);
  try { await api('/api/tests/seen', { run: run.id, rel, seen: on }); testsLoad(true); } catch (x) { put(!on); status(`The tick wasn’t saved: ${x.message}`, 5000); } }
document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[data-lktick]'); if (!b) return; e.preventDefault(); e.stopPropagation(); lookToggle(b.dataset.lktick); }, true);
document.addEventListener('dblclick', (e) => { if (e.target.closest && e.target.closest('[data-lktick]')) e.stopPropagation(); }, true);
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
  status('Test done · now your songs', 3000); return openInLearn(first);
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
  setInterval(() => { if (S.panel === 'tests' || S.tab === 'learn') testsLoad(false, true); }, 5000);  // the 5-second refresh stays quiet (no busy sign)
  onAfter('saveSong', 'tests', 40, () => setTimeout(() => testsLoad(true), 400));
}
