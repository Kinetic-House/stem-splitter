// Train (Andy 2026-12-14 23:12-23:46, thread "Build the training pages into the app"): the 4 Answer tab becomes
// 4 Train. Every unsure song goes through 4 steps (Start, Drums, Parts, Loops + fills) with a full-height pipeline
// panel on the right, then Confirm (padlock) or Leave open. One answer everywhere: the steps edit the song's real
// markers; the drum groove is saved on the song with its tags. App guesses are dashed in the flag's own colour,
// G hides/shows them on every step. Enter = next step, Shift+Enter = back. Mouse and keys only (no Push).
// Loaded before the other screens so its keys come first; it hooks the others once they have loaded.
const TSTEPS = [['start', 'Beats'], ['drums', 'Drums'], ['parts', 'Parts'], ['loops', 'Fills'], ['chords', 'Chords + key'], ['vocals', 'Vocals'], ['drumnames', 'Drum names'], ['one', 'Bar 1']];  /* Andy 05:04 Dec 18: the pipeline's order, one step at a time: 0 Beats, 7 Bar 1 (was one Start step), Parts, Drums, Chords + key */  /* 4-5: Andy 21:30-21:42 Dec 16 */  // 'Loops + fills' until loop1/loop2 went (Andy 2026-12-15)  /* ids 0-3 stay as saved */
/* Andy 01:35 Dec 15 (card): the order he works in = what the others rely on first: Start, Parts, Loops + fills, Drums */
const TORDER = [0, 7, 2, 1, 4, 5];  /* Andy 05:04 Dec 18: Beats, Bar 1, Parts, Drums, Chords + key (Vocals last; skipped on test songs). Was Start, Parts, Drums, Chords, Vocals (21:42 Dec 16) */
// Andy 21:30-21:33 Dec 16: every Learn step plays its stem up front (full volume and height), the others at half
// volume as one faint outline at half height. Start is on the drums; Parts on the full song (all loud).
const STEP_STEM = { 0: 'drm', 7: 'drm', 2: 'ful', 1: 'drm', 4: 'ton', 5: 'vox' };
const LANE_STEP = { 1: 'drm', 4: 'ton', 5: 'vox' };  // the steps checked in the Lane, section by section
const tStemOk = (t) => !!(S.info && (S.info.stems || []).some((x) => x.tag === t && !x.silent));
const tSetSong = () => typeof isSet === 'function' && isSet() && !reviewing();  // a review round asks Tempo + Bar 1 on set songs too  /* Andy 09:11 Dec 15 (card): Fills folded into Parts as a line; step 3 is never its own step now */
// no-drum songs skip the Drums step; a confirmed song whose fills/loops still wait (the old Fills / Loops tabs, folded into
// Train by Andy 2026-12-15 03:31) only has Loops + fills left
const tRegionsOnly = () => { const x = S.song && typeof trayOf === 'function' ? trayOf(S.song) : null; return !!(x && x.reviewed && x.fills_open); };
// Andy 04:46 (tapped): the Drums part only when the app asks for it (songs Claude loaded for the drum reader, lab grooves)
const tDrumsAsked = () => { const r = trec(S.song); return !!((r.added || r.lab) && r.done && r.done[1] === false) || !!(S.tg && S.tg.lab && S.tg.lab.groove); };
// Andy 21:37 Dec 16: set songs are reopened for the Lane steps only; their Start / Parts / tap-in answers are kept
// Andy 05:04 Dec 18: a test song (in the open test) is a fair exam: every question is asked, Vocals isn't part of it
const tTestSong = () => !!(S.song && typeof testRun === 'function' && testRun() && testRun().rels.includes(S.song));
// Andy 16:33 Dec 18: warp first. On the open test's songs Check asks only Beats and Bar 1 for now (Parts, Drums and
// Chords + key wait until Scan's warp is reliable); the last Enter keeps his answers and opens the next test song (no Set)
const WARP_FIRST = true;
// Andy 23:37 Dec 18 ("make sure Beat This and auto warping work first"): every song he hasn't set asks only Beats + Bar 1, his own too
// Andy 2026-12-22 (parts grill): a Parts test asks only Parts, on songs whose Beats and Bar 1 he already checked
const tPartsOnly = () => !!(S.song && typeof testPartsRun === 'function' && testPartsRun() && testPartsRun().rels.includes(S.song)) || tPartsAgain();
// Andy 07:25 UTC Dec 29: a review round that asks only the parts he already set
const tPartsAgain = () => { const r = reviewing(); return !!r && r.asks === 'parts'; };
// Beats, Bar 1, then Parts on one song (tests.js testAsksParts): the last Enter saves all three
const tPartsToo = () => !!(S.song && typeof testAsksParts === 'function' && testAsksParts(S.song) && !tSetSong());
const tChordsOnly = () => !!(S.song && S.panel === 'tests' && typeof testChordsRun === 'function' && testChordsRun(S.song) && !tSetSong());  // a Chords test asks only step 4 (Andy 04:20 UTC Dec 29)
const tWarpOnly = () => WARP_FIRST && !tSetSong() && !tPartsOnly() && !tChordsOnly();
const tSkip = (i) => (tPartsOnly() ? i !== 2 : false) || (tChordsOnly() ? i !== 4 : false) || (!tPartsOnly() && !tChordsOnly() && (i === 3 || i === 6 || (tWarpOnly() && (i === 1 || (i === 2 && !tPartsToo()) || i === 4 || i === 5)) || (tSetSong() && (i === 0 || i === 2 || i === 7)) || (i !== 2 && tRegionsOnly()) || (i === 5 && tTestSong())
  || (i === 1 && (!tStemOk('drm') || !!(S.info && S.info.mark && S.info.mark.no_drums) || (tSetSong() && !!trec(S.song).done[6])))
  || (i === 4 && (!tStemOk('ton') || (tSetSong() && !!trec(S.song).done[4])))
  || (i === 5 && (!tStemOk('vox') || (tSetSong() && !!trec(S.song).done[5])))));
const tTapIn = () => tDrumsAsked() && !tSetSong() && !trec(S.song).done[1];  // the Drums step's tap-in, after the names (Andy 21:34)
// ---------- Learn (Andy 04:42-04:43): Quick check + Train in one step. A checklist line comes PRE-TICKED when the app is
// sure of it: The One / Intro / Pickup / tempo / key when the song doesn't ask (the scoreboard's 8 of the last 10 songs of
// that kind, spot checks always ask), parts and fills when that finder is quiet for the kind, loops when the song is sure.
const LEARN_LINES = { 0: ['count'], 7: ['one', 'intro', 'end'],  /* end after Bar 1: Andy's card 23:43 Dec 19 */ 4: ['key'],  /* no Pickup line any more (Andy 2026-12-15 05:22) */ 2: ['starts', 'names', 'loops', 'fills'], 3: ['loops', 'fills'] };  /* Parts holds the fills lines now */
function quietRow(x, mk) { const T = S.tuning; if (!T || !T.rows || typeof kindOf !== 'function') return false; const k = kindOf(x), r = T.rows.find((q) => q.kind === k && q.marker === mk); return !!(r && r.quiet); }
function learnSure(rel, k) { const x = typeof trayOf === 'function' ? trayOf(rel) : null; if (!x || x.st !== 'done') return false;
  const tp = (typeof openTopics === 'function' && openTopics(x)) || [];
  if (k === 'one') return !tp.includes('drop'); if (k === 'intro') return !tp.includes('intro');
  if (k === 'count') return !tp.some((t) => ['tempo', 'meter'].includes(t)); if (k === 'key') return !tp.includes('key');
  if (k === 'starts' || k === 'names') return !tp.includes('section') && quietRow(x, 'parts');
  if (k === 'fills') return !x.fills_open && quietRow(x, 'fills');
  if (k === 'loops') return true;
  if (k === 'end') return !tp.some((t) => ['tempo', 'meter'].includes(t));  // the beats still on the drums at the song's end (Andy 05:04 Dec 18)  // loop1/loop2 are gone (Andy 05:16); part loops are his own, nothing to check
  return false; }
function learnOpen(rel) { const x = typeof trayOf === 'function' ? trayOf(rel) : null, only3 = !!(x && x.reviewed && x.fills_open); let n = 0;
  for (const k of only3 ? LEARN_LINES[3] : LEARN_LINES[0].concat(LEARN_LINES[7], LEARN_LINES[2], LEARN_LINES[4])) if (!learnSure(rel, k)) n++; return n; }
function learnSureRels(lib) { return trainRows(lib || S.lib || [], 'todo').filter((d) => { const x = trayOf(d.rel); return x && x.st === 'done' && !x.reviewed && learnOpen(d.rel) === 0; }).map((d) => d.rel); }
function tNext(i) { for (let p = TORDER.indexOf(i) + 1; p < TORDER.length; p++) if (!tSkip(TORDER[p])) return TORDER[p]; return null; }
function tPrev(i) { for (let p = TORDER.indexOf(i) - 1; p >= 0; p--) if (!tSkip(TORDER[p])) return TORDER[p]; return i; }
const TROWS = [['kick', '1 Kick'], ['snare', '2 Snare'], ['clap', '3 Clap'], ['other', '4 Other'], ['hat', '5 Hat']];  /* saved rows (all kept) */
/* Andy 07:05-07:13 Dec 15: play the groove in on 1 kick, 2 snare, 3 hats, 4 = the sound on 2 and 4 (named: Clap, or one of the
   Other names). Row 4 is the clap row when it's Clap, else the other row with its name. Only these 4 rows show. */
const bbName = () => { const g = S.tgroove || {}; return g.other_name && g.bb !== 'Clap' ? g.other_name : 'Clap'; };
const bbRow = () => (bbName() === 'Clap' ? 'clap' : 'other');
const DROWS = () => [['kick', '1 Kick'], ['snare', '2 Snare'], ['hat', '3 Hats'], [bbRow(), '4 ' + bbName()]];
function trainOn() { return learnActive(); }  /* rules: view.js */  // UX audit Dec 15: Learn is on only while its panel is open (Folders/Export used to keep its question and keys)
// UX audit Dec 15: Learn asks only about songs the scan has been through. An unscanned song has no guesses, so Enter
// would save The One on bar 1 and teach the app a made-up answer.
function tScanned(rel) { if (!rel || typeof stepKeyOf !== 'function') return true; const k = stepKeyOf(rel); return k !== 'listen' && k !== 'problems'; }
const tSong = () => trainOn() && tScanned(S.song);
function trec(rel) { const r = (S.train && S.train.songs && S.train.songs[rel]) || { step: 0, done: [] }; while (r.done.length < 8) r.done.push(false); return r; }
function trecSet(rel, x) { if (!S.train) S.train = { songs: {} }; S.train.songs[rel] = Object.assign(trec(rel), x); }
async function trainLoad() { if (S.folder == null) return; if (!S.tuning && typeof loadTuning === 'function') loadTuning(); try { S.train = await api('/api/train?prefix=' + encodeURIComponent(qPrefix())); } catch (x) { S.train = S.train || { songs: {} }; } if (typeof procRender === 'function') procRender(true); }

// ---------- the song list: unsure songs + the ones he added, taking turns across kinds of song, least sure first ----------
function trainRows(lib, sub = S.tsub) {
  const T = (S.train && S.train.songs) || {}, open = sub === 'open';
  if (sub === 'bulk') { const B = S.bulkSet || new Set(); return lib.filter((d) => B.has(d.rel)); }  // Andy 06:32: Confirm tab = songs passed with Confirm all
  const laneLeft = (d) => !!(d.locked && (d.lanes_left || []).length);  // Andy 21:37: set songs come back for the new Drums / Chords / Vocals steps only
  const pick = lib.filter((d) => { const r = T[d.rel] || {}; if (open) return !!r.left_open; if (r.left_open) return false; if (WARP_FIRST && typeof testDone === 'function' && testDone(d.rel)) return false; if (laneLeft(d)) return true; const x = trayOf(d.rel); if (!(x && String(x.beats_by || '').startsWith('md'))) return false;  /* Andy 02:06 Dec 21: Check uses only songs md_beat_this heard */ if (r.confirmed_at && !(x && x.fills_open)) return false; return stepKeyOf(d.rel) === 'answer'; });  // Andy 2026-12-15: Check types, Fills, Loops fold in
  const ix = Object.fromEntries(((S.qs && S.qs.order) || []).map((r, i) => [r, i])), by = {};
  for (const d of pick) { const k = kindOf(trayOf(d.rel)); (by[k] = by[k] || []).push(d); }
  const qs = Object.values(by).map((a) => a.sort((p, q) => (ix[p.rel] ?? 1e9) - (ix[q.rel] ?? 1e9)));
  qs.sort((a, b) => (ix[a[0].rel] ?? 1e9) - (ix[b[0].rel] ?? 1e9));
  const out = []; for (let i = 0; out.length < pick.length; i++) for (const a of qs) if (a[i]) out.push(a[i]);
  // Andy 00:22: the songs that need the most work on top = fewest of the 4 steps done; ties: lab answers first, then kinds in turn
  const left = (d) => 4 - ((T[d.rel] || {}).done || []).filter(Boolean).length, lab = (d) => ((T[d.rel] || {}).lab || (T[d.rel] || {}).added ? 0 : 1);
  const first = (d) => (typeof isCheckSong === 'function' && isCheckSong(d.rel) ? 0 : 1);  // Andy 03:32: the first song of each kind (old Check types) on top
  // Andy 04:43: then the songs with the most lines to check; songs the app is sure of all the way through sit at the bottom
  const op = {}; for (const d of out) op[d.rel] = learnOpen(d.rel); const sure = (d) => (op[d.rel] ? 0 : 1);
  return out.map((d, i) => [d, i]).sort((a, b) => first(a[0]) - first(b[0]) || sure(a[0]) - sure(b[0]) || op[b[0].rel] - op[a[0].rel] || left(b[0]) - left(a[0]) || lab(a[0]) - lab(b[0]) || a[1] - b[1]).map((x) => x[0]);
}
/* Andy 09:15-09:17 Dec 15: Confirm | Learn | Open become ONE list: left-open songs first, then the songs to learn, then the
   songs passed with Confirm all (dimmer, Bring back). The panel shows the three counts side by side; a count jumps there. */
function learnAll(lib) { const seen = new Set(), out = []; for (const sub of ['open', 'todo', 'bulk']) for (const d of trainRows(lib, sub)) if (!seen.has(d.rel)) { seen.add(d.rel); out.push(d); } return out; }
function trainNextAfter(cur) { return checkNext(cur, trainNextOwn); }  // test run, then the main button's list (maingo.js checkNext)
function trainNextOwn(cur) {
  const lib = S.lib || [], rows = trainRows(lib, 'open').concat(typeof testFirst === 'function' ? testFirst(trainRows(lib, 'todo')) : trainRows(lib, 'todo')).map((d) => d.rel).filter((r) => r !== cur && (typeof testsKeep !== 'function' || testsKeep(r))); return rows[0] || null; }
function kindWords(x) { const o = x && x.opening, f = x && x.feel; return [typeof START_TYPES !== 'undefined' && START_TYPES[o] ? START_TYPES[o] : o, typeof FEELS !== 'undefined' && FEELS[f] ? FEELS[f] : f].filter(Boolean).join(' · ') || 'other'; }
function trainAfterTray() {
  const on = trainOn(); document.body.classList.toggle('training', on); if (!on) { $('#trainpanel') && ($('#trainpanel').innerHTML = '', $('#trainpanel').dataset.h = ''); tBar(); return; }
  if (!S.train) { trainLoad().then(() => { listChanged(); renderTray(); }); }
  const T = (S.train && S.train.songs) || {}, nOpen = (S.lib || []).filter((d) => (T[d.rel] || {}).left_open).length, nTodo = trainRows(S.lib || [], 'todo').length;
  // (Andy 2026-12-15 03:34) one Step column now says "Train n/4"; the per-step dot columns are gone
  if (S.bulkFor !== S.folder && S.folder != null) { S.bulkFor = S.folder; api('/api/easy-redo', { prefix: qPrefix(), dry: true }).then((d) => { S.bulkSet = new Set(d.rels || []); listChanged(); renderTray(); }).catch(() => { S.bulkFor = null; }); }
  S.tcounts = [nTodo, nOpen, S.bulkSet ? S.bulkSet.size : 0];  // Andy 00:14: one bar; the To train / Left open switch lives at the top of the panel
  trainPanel();
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-tsub]'); if (b) { S.tsub = b.dataset.tsub; S.lorder = 'answer'; S.lsort = null; listChanged(); renderTray(); return; } /* the picked list sorts to the top of the library */ });

// ---------- the pipeline panel (full height on the right, Andy 23:34-23:35) ----------
function tpanelEl() { let p = S.tpEl || $('#trainpanel'); if (!p) { S.tpEl = null; p = document.createElement('aside'); p.id = 'trainpanel'; p.setAttribute('aria-label', 'Training'); parkEl(p) /* the old left panel is gone: the checklist waits off screen (ADR 0095) */; S.tpEl = p; p.addEventListener('click', trainPanelClick); p.addEventListener('change', trainPanelChange); } return p; }
const fmtT = (t) => (t == null ? 'none' : (+t).toFixed(2) + ' s');
function tchk(k) { const own = S.tchk && S.tchk[S.song] && S.tchk[S.song][k]; if (own != null) return own;  /* true/false = he clicked the line (Andy 00:35 Dec 15: tick what's already right) */ const e = S.edit || {}, i = S.tstep || 0;  // a line also ticks once its marker was moved
  if (i === 7 && (k === 'one' ? e.drop != null : k === 'intro' ? e.intro_time !== undefined : false)) return true;
  if (i === 0 && k === 'count' && !!(e.double || e.half !== undefined || e.meter || e.tempo)) return true;
  if (i === 7 && k === 'end' && !!e.warp) return true;
  if (i === 2 && !!e.parts && (k === 'starts' || k === 'names')) return true;
  if ((i === 2 || i === 3) && (k === 'loops' ? !!e.loops : k === 'fills' ? !!(e.fills || e.fill) : false)) return true;
  return !!(i === 0 || i === 7 || i === 2 || i === 3 || i === 4) && (LEARN_LINES[i] || []).includes(k) && learnSure(S.song, k); }
function tpre(k) { const own = S.tchk && S.tchk[S.song] && S.tchk[S.song][k]; return own == null && (LEARN_LINES[S.tstep || 0] || []).includes(k) && learnSure(S.song, k); }
function ttick(k) { if (!S.song) return; ((S.tchk = S.tchk || {})[S.song] = S.tchk[S.song] || {})[k] = true; trainPanel(); }
function stepItems(i) {
  const m = S.info ? M() : {}, gs = tGuessFlags(), G = (k) => gs.filter((f) => f.k === k).map((f) => ` <span class="tguess">app ${fmtT(f.t)}</span>`).join('');
  if (i === 0) return [['hear', 'Listen through the start'], ['count', 'Tempo, feel and count right (bars land on the 1s)']];
  if (i === 7) return [['one', `Bar 1 · ${fmtT(m.drop != null ? m.drop : dropTime())}${G('drop')}`], ['intro', `Intro · ${introBeat() == null ? 'none' : fmtT(secAt(introBeat()))}${G('intro')}`], ['end', 'Still on the beat at the end (warp markers where it drifts)']];
  if (i === 4) return [['key', `Key · ${esc((S.info && S.info.key) || 'none')}`]];
  if (i === 1) return [['hear', 'R: count-in, practice pass, then 2 bars record']].concat(DROWS()).concat([['tags', 'Feel']]);
  const mk = S.info ? M() : {}, fl = [...((mk.loops || []).length ? [['loops', `Part loops · ${mk.loops.length}`]] : []), ['fills', `Fills · ${(mk.fills || []).filter((f) => !f.removed).length}`]];
  if (i === 2) return (tRegionsOnly() ? [] : [['starts', `Part starts · ${partsNow().length} parts`], ['names', 'Part names']]).concat(fl);
  return [...((mk.loops || []).length ? [['loops', `Part loops · ${mk.loops.length}`]] : []), ['fills', `Fills · ${(mk.fills || []).filter((f) => !f.removed).length}`]];
}
function drumsPanel() {
  const g = S.tgroove || {}, L = (S.train && S.train.lists) || { other: [], kit: [], feel: [] }, src = (S.train && S.train.sources) || [];
  const opt = (a, v) => a.map((x) => `<option ${x === v ? 'selected' : ''}>${esc(x)}</option>`).join('');
  return `<div class="tctl"><label>Starting guess<select class="sel" data-tg="source">${src.map((s) => `<option value="${s.id}" ${s.id === (S.tsrc || 'adtof') ? 'selected' : ''} ${s.ok ? '' : 'disabled'}>${esc(s.label)}${s.ok ? '' : ' (not here yet)'}</option>`).join('')}</select></label>
    <label>4 is<select class="sel" data-tg="bb" title="What plays on 2 and 4 besides the snare (key 4)">${opt(['Clap'].concat((L.other || []).filter((x) => x !== 'Clap')), bbName())}</select></label>
    <label>Feel<select class="sel" data-tg="feel"><option value="">pick…</option>${opt(L.feel, (g.feel || [])[0])}</select></label>
    <label>Note<input class="sel" data-tg="note" value="${esc(g.note || '')}" placeholder="anything odd about the groove"></label>
    <div class="tbtns"><button class="tb go" data-ta="take" title="Play it in (R)\n1 count-in bar, 2 bars to practise, then 2 bars recorded">${ic('record', 12)} Record (R)</button><button class="tb" data-ta="loopprev" title="Move the loop a bar earlier">◀ bar</button><button class="tb" data-ta="loopnext" title="Move the loop a bar later">bar ▶</button><button class="tb" data-ta="useguess" title="Copy the app's guess into the rows again (the grid starts with it)">Use guess</button><button class="tb" data-ta="nodrums" title="No drums\nClick: skip this step">No drums</button></div>
    <div class="tfoot"><span class="tq" tabindex="0" data-tip="R plays it in: 1 count-in bar, 2 bars to practise, then 2 bars recorded on 1 kick · 2 snare · 3 hats · 4 the sound on 2 and 4. Hits snap to the grid; your real timing is kept. Fix one hit: click a box (or pick a step, then 1-4) · double-click: accent · drag along a row: paint · Shift+drag: select, right-click for triplets">?</span><span class="tkeys">How to play it in</span></div></div>`;
}
/* Andy 09:02-09:15 Dec 15 (Learn panel grill): one step at a time under a row of big rings joined by a line. Each ring holds
   the app's score for that step in % (how often it was right on your last answers), names under; done = green ✓, this
   step = orange, to come = grey. Click a ring to go to that step (the current one opens its score per kind of song).
   Each checklist line keeps its how-to behind a ? (hover). The step's question and its button (Next / Set this song)
   sit in the song bar above the waveform. */
const TQUESTION = { 0: 'Are the beats right, start to end?', 7: 'Is Bar 1 right?', 2: 'Are the parts and fills right?', 1: 'Are the drum grooves right?', 4: 'Are the key and chords right?', 5: 'Are the voices right?' };
const THINT = {
  hear: 'Space plays. [ ] app guesses, \\ takes one, G hides them.',
  one: 'Right-click = set Bar 1 / Intro. Drag the 1 on the bar numbers; ⌥← → nudges.',
  intro: '1 = Intro at the highlight or play line. Right-click it > Put the Intro on a 1.',
  count: 'Tempo button = feel grid. ⌘⇧← → shifts the 1 by a beat from the selected flag (none = whole song).',
  key: 'Key button = pick another key.',
  starts: 'Highlight + 1-8 names a part; press again to move its start. Drag the colour line to adjust. S splits, ⇧Delete joins.',
  names: 'Double-click a part, then a number renames it. Delete blanks it.',
  fills: 'F = fill on the highlight (or play line to next 1). Pick a fill: F re-sets, Delete removes.',
  loops: 'Your part loops. Pick to hear; Delete removes.',
  tags: 'Pick the feel below.',  // Andy 08:03 Dec 18: no Kit
};
const TKEYS = 'Enter next · ⇧Enter back · O leave open · ⌘Enter set now · [ ] guesses · \\ take · G hide';
/* Andy 09:40-09:44 Dec 15: each step has its own icon (flag = Start, part blocks = Parts, drum = Drums); the ring fills as
   you tick that step's lines (no %), full green when done; a step stays locked (dashed, grey, lock) until the one before is
   done. Done steps stay clickable to go back. Clicking the step you're on still opens its score per kind of song. */
const TICON = { 0: '<path d="M17 13v20M17 14h12l-3 4 3 4H17" fill="C" fill-opacity=".9" stroke="C" stroke-width="1.8" stroke-linejoin="round"/>',
  2: '<rect x="12" y="16" width="6" height="14" rx="1" fill="C"/><rect x="20" y="16" width="6" height="14" rx="1" fill="C" fill-opacity=".7"/><rect x="28" y="16" width="6" height="14" rx="1" fill="C" fill-opacity=".45"/>',
  1: '<g fill="none" stroke="C" stroke-width="1.8"><ellipse cx="23" cy="19" rx="10" ry="3.5"/><path d="M13 19v9c0 2 4.5 3.5 10 3.5s10-1.5 10-3.5v-9"/><path d="M16 11l5 6M30 11l-5 6"/></g>',
  4: '<g fill="none" stroke="C" stroke-width="1.8"><circle cx="17" cy="28" r="3"/><circle cx="29" cy="25" r="3"/><path d="M20 28V14l12-3v14"/></g>',
  5: '<g fill="none" stroke="C" stroke-width="1.8"><rect x="19" y="11" width="8" height="14" rx="4"/><path d="M15 22a8 8 0 0 0 16 0M23 30v4"/></g>' };
const TLOCK = '<g fill="none" stroke="#777" stroke-width="1.8"><rect x="16" y="22" width="14" height="11" rx="2" fill="#777" fill-opacity=".25"/><path d="M19 22v-4a4 4 0 0 1 8 0v4"/></g>';
function tProg(i, st) { if (st === 'done') return 1; if (st !== 'cur') return 0; const it = stepItems(i); return it.length ? it.filter(([k]) => tchk(k)).length / it.length : 0; }
function tRing(i, pos, st) {
  const col = st === 'done' ? '#5fbf6a' : st === 'cur' ? '#ffa529' : '#8a8a8a', R = 19, C = 2 * Math.PI * R, l = TSTEPS[i][1], p = st === 'lock' ? 0 : tProg(i, st);
  const tip = st === 'lock' ? `${l}: finish ${TSTEPS[TORDER[Math.max(0, pos - 1)]][1]} first` : `${l}: ${st === 'done' ? 'done\nClick: go back to it' : st === 'cur' ? `${Math.round(p * 100)}% of the lines ticked\nClick: how sure the app is on each kind of song` : 'Click: go to this step'}`;
  const ring = st === 'lock' ? `<circle cx="23" cy="23" r="${R}" fill="none" stroke="#3a3a3a" stroke-width="3" stroke-dasharray="3 3"/>${TLOCK}`
    : `<circle cx="23" cy="23" r="${R}" fill="none" stroke="#444" stroke-width="3"/>${p > 0 ? `<circle cx="23" cy="23" r="${R}" fill="none" stroke="${col}" stroke-width="3" stroke-linecap="round" stroke-dasharray="${(C * Math.min(p, 1)).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 23 23)"/>` : ''}${(TICON[i] || '').replace(/C/g, col)}`;
  return `<button class="tring ${st}" data-tring="${i}" ${st === 'lock' ? 'aria-disabled="true"' : ''} title="${tip}" aria-label="Step ${pos + 1} ${l}${st === 'done' ? ', done' : st === 'cur' ? ', current' : st === 'lock' ? ', locked' : ''}"><svg width="46" height="46" viewBox="0 0 46 46" aria-hidden="true">${ring}</svg><span class="trn">${l}</span></button>`; }
function tRings(si, r) { if (!r) return '';  /* no song open: no step rings (they'd all show locked) */ const steps = TORDER.filter((i) => !tSkip(i)); let h = '';
  steps.forEach((i, pos) => { const prevDone = pos === 0 || (r && r.done[steps[pos - 1]]);
    const st = r && i === si ? 'cur' : r && r.done[i] ? 'done' : prevDone && r ? 'later' : 'lock';
    if (pos) h += `<span class="trl ${r && r.done[steps[pos - 1]] ? 'ok' : ''}"></span>`; h += tRing(i, pos, st); });
  return `<div class="trings">${h}</div>`; }
function tLine([k, txt]) { const hint = THINT[k] || (TROWS.some(([q]) => q === k) ? 'R plays it in; click a box to fix a hit.' : '');
  return `<div class="titem ${tchk(k) ? 'ok' : ''} ${tpre(k) ? 'pre' : ''}" data-tk="${k}" role="checkbox" aria-checked="${!!tchk(k)}" title="${tpre(k) ? 'Pre-ticked: the app has been right on songs like this\nClick: untick it to check it yourself' : 'Click: tick it (already right) or untick it'}"><span class="tbox">${tchk(k) ? '✓' : ''}</span><span class="ttx">${txt}</span>${hint ? `<span class="tq" tabindex="0" data-tip="${esc(hint)}" aria-label="How: ${esc(hint)}">?</span>` : ''}</div>`; }
// the step's question + Next / Set this song in the song bar (Andy 09:03-09:04 Dec 15)
function tBar() { const mid = $('#sbmid'); let el = $('#tqbar'); const on = tSong() && S.song && S.info && S.infoRel === S.song;
  if (!on) { if (el) el.remove(); return; } if (!mid) return;
  if (!el) { el = document.createElement('span'); el.id = 'tqbar'; mid.prepend(el); el.addEventListener('click', (e) => { const b = e.target.closest('[data-ta]'); if (!b) return; if (b.dataset.ta === 'next') trainEnter(true); else trainConfirm(); }); }
  const si = S.tstep || 0, last = tNext(si) == null, q = tRegionsOnly() ? 'Are the fills right?' : (TQUESTION[si] || 'Is this step right?');
  const h = `<span class="tqq">${q}</span><button class="tb go" data-ta="${last ? 'confirm' : 'next'}" title="${last ? 'Set this song (Enter)\nSaves everything, opens the next song' : 'Next step (Enter)'}">${last ? 'Set this song' : 'Next'} ↵</button>`;
  if (el.innerHTML !== h) el.innerHTML = h; }
function trainPanel() {
  if (!trainOn()) { tBar(); return; } const p = tpanelEl(), rel = S.song, ok = !!(S.info && S.infoRel === rel), r = trec(rel); tBar();
  if (!rel || !ok) { p.dataset.h = ''; p.innerHTML = `${tRings(null, null)}<div class="thint tempty">${rel ? 'Opening ' + esc(rel.split('/').pop().replace(/\.[^.]+$/, '')) + '…' : 'No song open.'}</div>`; return; }
  if (!tScanned(rel)) { p.dataset.h = ''; p.innerHTML = `${tRings(null, null)}<div class="thint tempty">${stepKeyOf(rel) === 'problems' ? 'This song failed its scan, so there is nothing to check yet. It is in Problems.' : 'This song hasn\'t been scanned yet, so there is nothing to check yet. Scan it first (right-click its folder > Scan new).'}</div>`; return; }
  const si = S.tstep || 0;
  const body = `${stepItems(si).map(tLine).join('')}${si === 1 ? drumsPanel() : ''}${si === 2 && !tRegionsOnly() ? '<div class="tbtns"><button class="tb" data-ta="jointiny" title="Join short parts\nParts under 2 bars join the part before (⌘Z undoes)">Join tiny parts</button></div>' : ''}`;
  const h = `${tRings(si, r)}<div class="tbodyp">${body}</div>
    <div class="tfoot"><button class="tlink" data-ta="leave" title="Leave open (O)\nKeeps your answers for later">Leave open</button><span class="tq" tabindex="0" data-tip="${esc(TKEYS)}" aria-label="Keys: ${esc(TKEYS)}">?</span><span class="tkeys">Keys</span></div>`;
  /* audit Dec 15: updateHdr runs on every drawn frame, so while a loop played this panel was rebuilt ~60 times a second:
     a click on a step ring or a line pressed on one button and let go on its replacement, so nothing happened */
  if (p.dataset.h !== h) { p.dataset.h = h; p.innerHTML = h; }
}
async function trainPanelClick(e) {
  const ck = e.target.closest('[data-tk]'); if (ck) { const k = ck.dataset.tk, v = !tchk(k); ((S.tchk = S.tchk || {})[S.song] = S.tchk[S.song] || {})[k] = v; return trainPanel(); }
  const s = e.target.closest('[data-tstep]'); if (s) return trainGo(+s.dataset.tstep);
  const rg = e.target.closest('[data-tring]'); if (rg) { const i = +rg.dataset.tring; if (!S.song || !S.info) return; if (rg.classList.contains('lock')) return toast(rg.title || rg.dataset.ttl || '', 1800); if (i === (S.tstep || 0)) { S.psOpen = Object.assign({}, S.psOpen, { [i]: !(S.psOpen || {})[i] }); if (!S.tuning && typeof loadTuning === 'function') loadTuning(); trainPanel(); return } return trainGo(i); }
  const a = e.target.closest('[data-ta]'); if (!a) return; const k = a.dataset.ta, g = S.tgroove;
  if (k === 'opennext') { const nx = trainNextAfter(null); if (nx) openSong(nx, false, true); else status('No songs to check here', 3000); return; }
  if (k === 'jointiny') return tJoinTiny();
  if (k === 'next') return trainEnter(true); if (k === 'confirm') return trainConfirm(); if (k === 'leave') return trainLeave();
  if (k === 'loopprev' || k === 'loopnext') { g.start_bar = (g.start_bar || 0) + (k === 'loopnext' ? 1 : -1); S.tgDirty = true; tZoom(1); tDrumGuess(); return trainPanel(); }
  if (k === 'useguess') { if (!S.tgGuess) return toast('No guess from this source for this song.'); undoGroove(); for (const [r] of TROWS) g.rows[r] = S.tgGuess[r].slice(); S.tgDirty = true; renderDrums(); TROWS.forEach(([r]) => ttick(r)); return; }
  if (k === 'take') return tRecTake();
  if (k === 'nodrums') { if (!(await askBox('No drums in this song?', 'No drums', 'Enter', 'Skips the Drums step and tags the song No drums.'))) return; try { await api('/api/train/nodrums', { rel: S.song, on: true }); S.info.mark.no_drums = true; S.info.mark.drum_tags = { backbeat: 'No drums' }; } catch (x) { return toast(x.message); } return trainEnter(); }
}
function trainPanelChange(e) { const t = e.target.closest('[data-tg]'); if (!t) return; const k = t.dataset.tg, g = S.tgroove;
  if (k === 'source') { S.tsrc = t.value; localStorage.setItem('stemapp.trainSrc', t.value); return tLoadGuess(S.song, true).then(() => { tDrumGuess(); draw(); if (typeof renderDrums === 'function') renderDrums(); }); }
  if (k === 'bb') { undoGroove(); const from = bbRow(); if (t.value === 'Clap') g.bb = 'Clap'; else { g.bb = null; g.other_name = t.value; } const to = bbRow(); if (from !== to) { g.rows[to] = g.rows[from].slice(); g.rows[from] = ['0'.repeat(16), '0'.repeat(16)]; } S.tgDirty = true; ttick(to); renderDrums(); return trainPanel(); }
  if (k === 'feel') g.feel = t.value ? [t.value] : []; else g[k] = t.value || null; S.tgDirty = true; if (k === 'feel') ttick('tags'); if (k === 'other_name') ttick('other'); }

// ---------- steps ----------
async function trainGo(i) {
  if (!S.song || !S.info) return; i = [0, 1, 2, 4, 5, 7].includes(+i) ? +i : i === 3 ? 2 : 0;  /* 7 = Bar 1 (PR 245 left it out, so Enter after Beats looped back to Beats) */ if (S.tstep === 1 && i !== 1) await saveGroove();
  if (typeof RL !== 'undefined' && typeof railsOn === 'function' && railsOn() && RL.rel === S.song && RL.step !== i) { if (typeof stop === 'function') stop(); RL.step = i; RL.qs = [{ k: 'wait' }]; RL.i = 0; RL.review = null; if (typeof rlBar === 'function') rlBar(); }  // Enter while the next step loads must not act on the last step's questions
  S.tstep = i; trecSet(S.song, { step: i }); RES.load(); if (!reviewing()) api('/api/train/step', { rel: S.song, step: i }).catch(() => {}); S.selRange = null;
  { const st = STEP_STEM[i]; S.clip = st !== 'ful' && tStemOk(st) ? st : 'ful'; S.mix = 'front'; renderStemCol(); if (i === 1 && !S.click) toggleClick(); }  // each step's stem up front
  if (LANE_STEP[i] && typeof stemBarLoad === 'function') await stemBarLoad(LANE_STEP[i]).catch(() => {});
  if (i !== 0 && !reviewing()) await tRedo(); tZoom(i); trainPanel(); renderTray(); tNeedDrums(S.song);  // the list's key sees the Step cells: no full rebuild (audit Dec 15)
}
// Andy 02:03 Dec 15: "make the analysation adjust as we go through steps so the ones that depend on the previous step get
// fixed". Moving on from a step works out again every guess a later step leans on, from his answers so far:
// Start (The One, Intro, Pickup) -> the parts guess (the app's own parts are replaced while he hasn't set any), the
// drum loop's start (where the drums come in after his One) and the drum guess; Parts -> loop1/loop2 and the fills.
// Nothing is saved until he moves on or Confirms, as before.
function tSig() { if (!S.info || !S.warp) return null; const m = M(); return JSON.stringify([+secAt(0).toFixed(3), m.intro_time != null && m.intro !== 'none' && m.intro !== 'pickup' ? +(+m.intro_time).toFixed(3) : null, partsNow().map((p) => [+(+p.b).toFixed(2), p.name])]); }
function tRedoBody(rel) { const m = M(), mine = !!((S.info.mark || {}).parts_by_andy || partsNow().some((p) => p.by === 'andy'));  /* moving the Groove shifts the app's own parts in the edit: still the app's */
  return { mine, body: { rel, markers: S.warp, drop: secAt(0), intro: m.intro_time != null && m.intro !== 'none' && m.intro !== 'pickup' ? +m.intro_time : null, parts: mine ? partsNow().map((p) => ({ b: p.b, t: secAt(p.b), name: p.name })) : [] } }; }
// Andy 18:14 Dec 21 ("advance from step to step ... more zippy"): the first "Updating guesses" on a song took 1-3 s (the
// server reading the song's listening for the first time; 0.03 s after). Asked once quietly as the song opens, so the
// real one after his Tempo or Bar 1 answer is quick. Nothing is saved and the answer is thrown away.
function tRedoWarm(rel) { if (S.song !== rel || !S.info || !S.warp) return; api('/api/train/redo', tRedoBody(rel).body, true).catch(() => {}); }
async function tRedo() { const rel = S.song, sig = tSig(); if (!rel || sig == null || sig === S.tRedoSig) return; const was = S.tRedoSig; S.tRedoSig = sig; if (was == null) return;  // first look at the song: nothing to redo
  const { mine, body } = tRedoBody(rel);
  toast('Updating guesses…', 1500); let r; try { r = await api('/api/train/redo', body); } catch (x) { return toast('Guesses not updated: ' + x.message, 2500); } if (S.song !== rel) return;
  const said = [];
  if (r.parts) { S.tg = S.tg || { marks: {}, lab: {} }; S.tg.marks = Object.assign({}, S.tg.marks || {}, { parts: r.parts }); if (!mine && S.info.mark) { S.info.mark.parts = r.parts.map((p) => ({ ...p })); if (S.edit) delete S.edit.parts; said.push('parts'); } }
  S.pred = Object.assign({}, S.pred && S.pred.rel === rel ? S.pred : {}, { rel }, r.fills ? { fills: r.fills } : {}); said.push('fills');
  const g = S.tgroove; if (g && g.auto_start && (!S.tgAuto || JSON.stringify(TROWS.map(([q]) => g.rows[q])) === S.tgAuto || TROWS.every(([q]) => (g.rows[q] || []).every((b) => !/[12]/.test(b))))) { g.start_bar = null; said.push('drum loop'); }
  tDrumGuess(); S.tRedoSig = tSig(); draw(); toast('Updated from your answers: ' + said.join(', '), 2200); }
async function trainEnter(btn) { if (!S.song) return; const i = S.tstep || 0;
  if (reviewing()) return tNext(i) == null ? reviewDone() : trainGo(tNext(i));  // his changes wait for the last Enter
  /* Andy 08:51 Dec 15: the Next step button never moves to another song: if the steps left changed since the panel was drawn, it just shows Confirm */
  if (LANE_STEP[i]) { const st = LANE_STEP[i], rel0 = S.song; try { const r = await api('/api/song/lane-commit', { rel: rel0, stem: st }); if (typeof sbPut === 'function') sbPut(st, rel0, r); } catch (y) { return toast('Not saved: ' + y.message, 3000); } }  // Andy 21:55: the step's drafts become his answers
  if (tNext(i) == null && tWarpOnly() && !btn) return trainWarpDone(i);
  if (tNext(i) == null && tPartsOnly() && !btn) return trainPartsDone();
  if (tNext(i) == null && tChordsOnly()) return trainChordsDone();
  if (tNext(i) == null) { if (btn) { trainPanel(); return toast('Last step. Set it when happy.', 2500); } return trainConfirm(); }
  if (i === 1 && tTapIn()) { if (!(await saveGroove())) return; }
  /* Andy 07:44 Dec 15: Enter saves this step's edits on the song (not a Confirm: no padlock, no scoring). A round that asks Parts too saves once, at its last Enter: each save takes 4-6 s and opens the song again */ if (S.dirty && !isLocked() && !tPartsToo()) { const rel = S.song; if (!(await saveSong(true, false, false, true))) return; if (S.song !== rel) return; toast('Saved', 700); }
  const r = trec(S.song); r.done[i] = true; if (i === 2) r.done[3] = true; if (i === 1) { r.done[6] = true; api('/api/train/step', { rel: S.song, step: 6, done: true, at: i }).catch(() => {}); } trecSet(S.song, { done: r.done }); const n = tNext(i); api('/api/train/step', { rel: S.song, step: i, done: true, at: n }).catch(() => {});
  trainGo(n);
}
// A review round's last Enter: a change is saved as his new answer (a set song is set again), no change writes nothing on the song
async function reviewDone() { const rel = S.song, run = reviewing(); if (!rel || !run) return;
  const moved = S.dirty && !isLocked(), set = isSet(), only = moved && tPartsAgain() && Object.keys(S.edit || {}).every((k) => ['parts', 'parts_mine', 'section'].includes(k)),  // only parts changed: nothing but the parts is written
    key = (ps) => JSON.stringify(ps.map((p) => [+(+p.b).toFixed(3), p.name || ''])), same = only && key(partsNow()) === key(((S.info.mark || {}).parts || []).slice().sort((a, b) => a.b - b.b));  // renamed and back = no change
  const save = !moved || same ? Promise.resolve(true) : only ? api('/api/song/parts-save', { rel, parts: partsNow().map(({ unsure, at, src, ...p }) => (p.name ? { ...p, by: 'andy' } : p)) }).then(() => true) : saveSong(true, false, true, !set); S.dirty = false; S.draft = null;
  RV_BUSY.add(rel);
  const p = rlPos(); delete p[rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p));
  const kept = save.then(async (ok) => { if (!ok) throw new Error('the save failed');
    if (moved && !set && !only) for (const step of [0, DONE_BAR1]) await api('/api/train/step', { rel, step, done: true, at: 2 });
    await api('/api/tests/seen', { run: run.id, rel }); run.done.push(rel); testsLoad(true); })
    .catch((y) => { toast(`${rlName(rel)} was NOT saved (${y.message}). Open it and press Enter again.`, 10000); }).finally(() => { RV_BUSY.delete(rel); listChanged(); renderTray(); });
  const nx = testNextRel(rel); listChanged(); renderTray(); const said = moved && !same ? 'Your change is saved' : 'Kept as it was';
  if (nx) { toast(`${said} · next: ${rlName(nx)}`, 2200); rlOpen(nx); } else toast(`${said}. That was the last song of ${run.name}.`, 4000);
  return kept; }
async function trainWarpDone(i) { const rel = S.song; if (!rel) return;  // warp first: keep Beats + Bar 1, open the next test song
  // Andy 16:32 + 16:54 Dec 27 ("why it works so slow"; "build 1-4"): Enter waited 4-6 s for the save before the next song
  // opened. Now the save starts (it reads the edits at once), the next song opens straight away, and a failed save says so.
  const save = S.dirty && !isLocked() ? saveSong(true, false, true, true) : Promise.resolve(true); S.dirty = false; S.draft = null;
  const steps = i === 2 ? [0, DONE_BAR1, 2] : [i], what = i === 2 ? 'Beats, Bar 1 and Parts' : 'Beats and Bar 1';  // i 2: a round that asks Parts too
  const r = trec(rel); r.done[0] = true; for (const s of steps) r.done[s] = true; trecSet(rel, { done: r.done });
  const p = rlPos(); delete p[rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p));
  const nx = typeof rlNext === 'function' ? rlNext(rel) : null; listChanged(); renderTray();
  const fail = (why) => { const t = trec(rel); t.done[0] = false; for (const s of steps) t.done[s] = false; trecSet(rel, { done: t.done }); listChanged(); renderTray();
    toast(`${rlName(rel)} was NOT saved (${why}). Open it and press Enter again.`, 10000); };
  const kept = save.then((ok) => { if (!ok) return fail('the save failed');
    return (async () => { if (i === 2) await api('/api/song/parts-keep', { rel });  // Scan's own parts on his bars, for the score
      for (const s of steps) await api('/api/train/step', { rel, step: s, done: true, at: 2 }); })().catch((y) => fail(y.message)); });
  if (nx && nx !== rel) { toast(`${what} kept · next: ${rlName(nx)}`, 2200); rlOpen(nx); return kept; }
  await kept;
  if (!S.checkMine && typeof checkMine === 'function' && typeof testsOnly === 'function' && testsOnly()) { toast(what + ' kept · the test is done, now your own songs', 3000); checkMine(); }  // one Check: the test, then his songs (Andy 23:32 Dec 18)
  else toast(what + ' kept. Nothing left to check here.', 4000); }
// Andy 2026-12-22: a Parts test's last Enter keeps his parts and Scan's guess (for the score), the song stays unset
async function trainPartsDone() { const rel = S.song; if (!rel) return;
  try { await api('/api/song/parts-keep', { rel }); } catch (y) { return toast('Not saved: ' + y.message, 3000); }
  if (S.dirty && !isLocked()) { if (!(await saveSong(true, false, false, true))) return; if (S.song !== rel) return; }
  const r = trec(rel); r.done[2] = true; r.done[3] = true; trecSet(rel, { done: r.done });
  try { await api('/api/train/step', { rel, step: 2, done: true, at: 2 }); } catch (y) { return toast('Not saved: ' + y.message, 3000); }
  const p = rlPos(); delete p[rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p));
  const nx = testNextRel(rel); listChanged(); renderTray();
  if (nx && nx !== rel) { toast(`Parts kept · next: ${rlName(nx)}`, 2200); rlOpen(nx); }
  else toast('Parts kept. That was the last song of the Parts test.', 4000); }
// Andy 04:20 UTC Dec 29: a Chords test's last Enter saves his chords (the draft becomes his answer), the song stays unset
async function trainChordsDone() { const rel = S.song, run = testChordsRun(rel); if (!rel || !run) return;
  if (RL.rel !== rel || !RL.qs.length || RL.qs.some((q) => q.k === 'wait')) return;  // the questions aren't up yet: an Enter too early never finishes a song unseen
  { const j = RL.qs.findIndex((q) => q.k === 'lane' && !sbOk(q.st, q.b)); if (j >= 0) { RL.i = j; return rlGo(); } }
  if (S.dirty && !isLocked()) { if (!(await saveSong(true, false, false, true))) return; if (S.song !== rel) return; }
  try { const r = await api('/api/song/lane-commit', { rel, stem: 'ton' }); if (S.song === rel) sbPut('ton', rel, r);
    await api('/api/train/step', { rel, step: 4, done: true, at: 4 }); await api('/api/tests/seen', { run: run.id, rel }); run.done.push(rel); } catch (y) { return toast('Not saved: ' + y.message, 3000); }
  const r = trec(rel); r.done[4] = true; trecSet(rel, { done: r.done });
  const p = rlPos(); delete p[rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p));
  const nx = testNextRel(rel); listChanged(); renderTray();
  if (nx && nx !== rel) { toast(`Chords kept · next: ${rlName(nx)}`, 2200); rlOpen(nx); }
  else { S.enterQuiet = Date.now() + 4000; mgStop(); toast('Chords kept. That was the last song of the Chords test.', 4000); }  // enterQuiet: one Enter too many must not Set the song (tray.js)
  testsLoad(true); }
async function trainConfirm() { const rel = S.song; if (!rel) return; if (S.tstep === 1) await saveGroove();
  S.tLoopsDone = trec(rel).done[3] || trec(rel).done[2] || S.tstep === 2 || S.tstep === 3 ? rel : null;  // Loops + fills was looked at: Confirm checks them too
  try { const x = await api('/api/train/finish', { rel, how: 'confirm' }); trecSet(rel, x); } catch (y) { return toast(y.message); }
  S.trainConfirming = rel; const b = $('#nextbtn'); if (b) b.click(); setTimeout(() => trainLoad().then(() => { listChanged(); renderTray(); }), 1500);
}
async function trainLeave() { const rel = S.song; if (!rel) return; if (S.tstep === 1) await saveGroove();
  if (S.dirty && !isLocked()) { const ok = await saveSong(true, false, true, true); if (!ok) return toast('Not saved: try again.'); }  // his answers are kept, as a draft: Leave open is not a Confirm (audit Dec 15: it locked and scored the song)
  try { const x = await api('/api/train/finish', { rel, how: 'open' }); trecSet(rel, x); } catch (y) { return toast(y.message); }
  const nx = trainNextAfter(rel); listChanged(); renderTray();
  if (nx) { toast(`Left open · next: ${nx.split('/').pop().replace(/\.[^.]+$/, '')}`, 4000); openSong(nx, false, true); } else toast('Left open. No more songs here.', 4000);
}
function tZoom(i) { if (!S.info || !S.warp) return; const bl = barLen(), dur = S.full ? S.full.dur : null, b0s = beatAt(0), b1s = dur ? beatAt(dur) : 64;
  if (i === 7) { const ib = introBeat(), first = Math.max(b0s, Math.min(ib ?? 0, tFirstSoundBeat()) - 1); zoomTo(first, Math.max(4 * bl + 2, 4 * bl - first + 1)); S.cursor = Math.min(ib ?? 0, 0); }
  else if (i === 1) { const L0 = tLoop0(); zoomTo(L0 - bl * 0.125, bl * 2.25); S.cursor = L0; S.selRange = [L0, L0 + 2 * bl]; }
  else { const f = Math.max(b0s, tFirstSoundBeat() - 1), l = Math.min(b1s, tLastSoundBeat() + 1); zoomTo(f, Math.max(4 * bl, l - f)); /* Andy 01:11 Dec 15: only where there is sound */ const ps = partsNow(); S.cursor = i === 2 ? (ps[0] ? ps[0].b : 0) : tFirstRegionBeat(); }
  draw(); updateHdr(); }
function tFirstSoundBeat() { const R = rowInfo[S.song]; if (R && R.pk) { const pk = miniPk(R), hop = R.hop || 0.1; let mx = 0; for (const v of pk) mx = Math.max(mx, v); const k = pk.findIndex((v) => v > mx * 0.12); if (k >= 0) return beatAt(k * hop); } return beatAt(0); }
function tLastSoundBeat() { const R = rowInfo[S.song], dur = S.full ? S.full.dur : null; if (R && R.pk) { const pk = miniPk(R), hop = R.hop || 0.1; let mx = 0; for (const v of pk) mx = Math.max(mx, v); for (let k = pk.length - 1; k >= 0; k--) if (pk[k] > mx * 0.12) return beatAt((k + 1) * hop); } return dur ? beatAt(dur) : 64; }
// Andy 01:11 Dec 15: S splits the part under the play line there (same name; numbers rename it); Shift+Delete joins the
// part under the play line (or the picked one) into the part before in one go; the Parts step has "Join tiny parts".
function tPartAt(b) { const ps = partsNow(); let k = -1; ps.forEach((p, j) => { if (p.b <= b + 0.01) k = j; }); return k; }
function tSplit() { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const at = S.playing && S.playBeat != null ? Math.round(S.playBeat) : S.cursor; if (at == null) return toast('Set the play line first', 3000, 'Click the waveform, then S splits there.');
  const b = S.playing ? at : snapGrid(at), ps = partsNow(); if (ps.some((p) => Math.abs(p.b - b) < 0.01)) return toast('A part already starts here.', 1500);
  const k = tPartAt(b), nm = k >= 0 ? ps[k].name : 'Intro'; partUndo(); if (setParts(ps.concat([{ b, name: nm, by: 'andy' }]).sort((x, y) => x.b - y.b)) === false) return;
  S.sel = 'part'; S.selPart = partsNow().findIndex((p) => Math.abs(p.b - b) < 0.01); ttick('starts'); draw(); updateHdr(); toast(`Split at ${fmtBeat(b)}`, 2000, 'Press 1-8 to name the new part'); }
function tJoin(k) { const ps = partsNow(), p = ps[k]; if (!p) return; if (Math.abs(p.b) < 0.01) return toast("Bar 1's part can't be joined.", 2000); if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  partUndo(); setParts(ps.filter((_, j) => j !== k)); S.sel = 'cursor'; S.selPart = null; ttick('starts'); draw(); updateHdr(); toast(`Removed ${p.name || 'blank'}: joined to the part before`, 1500); }
function tJoinTiny() { const ps = partsNow(), bl = barLen(), end = tLastSoundBeat(), tiny = [];
  ps.forEach((p, j) => { const nx = j < ps.length - 1 ? ps[j + 1].b : end; if (nx - p.b < 2 * bl - 0.01 && Math.abs(p.b) >= 0.01) tiny.push(j); });
  if (!tiny.length) return toast('No parts shorter than 2 bars.', 1500); if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  partUndo(); setParts(ps.filter((_, j) => !tiny.includes(j))); ttick('starts'); draw(); updateHdr(); trainPanel(); toast(`Joined ${tiny.length} tiny part${tiny.length > 1 ? 's' : ''} (under 2 bars)`, 2500, '⌘Z undoes it'); }
function tFirstRegionBeat() { const m = M(), bs = []; for (const l of m.loops || []) if (l && l.b != null) bs.push(+l.b); for (const f of m.fills || []) if (f && f.t && !f.removed) bs.push(beatAt(+f.t[0])); return bs.length ? Math.min(...bs) : 0; }
/* Andy 01:37 Dec 15: a song whose drums come in after the Groove: the 2-bar loop starts on the first bar (counted from
   Groove) where the drum stem plays, unless he moved the loop himself. Bars with a hit at a quarter of the drums' peak count. */
function tDrumsBar() { const A = S.stemAudio && S.stemAudio.drm; if (!A || !A.mx || !S.warp) return null; const bl = barLen(), n = A.mx.length, pk = (i) => Math.max(Math.abs(A.mx[i]), Math.abs(A.mn[i]));
  let mx = 0; for (let i = 0; i < n; i++) mx = Math.max(mx, pk(i)); if (!mx) return null; const end = beatAt(A.ab ? A.ab.duration : n * A.B / A.sr);
  for (let bar = 0; bar * bl < end; bar++) { const i0 = Math.max(0, Math.floor(secAt(bar * bl) * A.sr / A.B)), i1 = Math.min(n, Math.ceil(secAt((bar + 1) * bl) * A.sr / A.B)); for (let i = i0; i < i1; i++) if (pk(i) >= mx * 0.25) return bar; }
  return 0; }
const tLoop0 = () => { const g = S.tgroove; if (g && g.start_bar == null) { const b = tDrumsBar(); if (b == null) return 0; g.start_bar = b; g.auto_start = true; if (b) { S.tgDirty = true; setTimeout(() => { if (S.tstep === 1) tZoom(1); tDrumGuess(); trainPanel(); }, 0); } } return ((g && g.start_bar) || 0) * barLen(); };

// ---------- app guesses (dashed, in the flag's own colour; G hides them) ----------
// The drum guess (ADTOF etc.) runs only when the Drums step needs it, not on every song opened (finder thread 00:31).
async function tLoadGuess(rel, drums) { if (!drums) S.tg = null; try { const g = await api('/api/train/guess?rel=' + encodeURIComponent(rel) + '&source=' + encodeURIComponent(S.tsrc || 'adtof') + (drums ? '&drums=1' : '')); if (S.song !== rel) return; if (drums && S.tg) { S.tg.drums = g.drums; S.tg.drumsTried = true; } else { S.tg = g; if (drums) S.tg.drumsTried = true; } } catch (x) {} }
async function tNeedDrums(rel) { if (S.tstep !== 1 || (S.tg && S.tg.drumsTried) || S.tgDrumsAsk === rel) return; S.tgDrumsAsk = rel; toast('Reading the drums…', 1500); await tLoadGuess(rel, true); S.tgDrumsAsk = null; if (S.song !== rel) return; tDrumGuess(); trainPanel(); draw(); if (typeof renderDrums === 'function') renderDrums(); }
function tGuessFlags() { if (S.tguessHide || !S.tg || !S.info || !S.warp) return []; const m = M(), out = [], mk = S.tg.marks || {}, lab = (S.tg.lab || {}).one;
  const cur = { drop: m.drop != null ? +m.drop : dropTime(), intro: introBeat() == null ? null : secAt(introBeat()) };
  const add = (k, t, by) => { if (t == null || !isFinite(t)) return; if (cur[k] != null && Math.abs(cur[k] - t) < 0.05) return; if (out.some((f) => f.k === k && Math.abs(f.t - t) < 0.05)) return; out.push({ k, t: +t, by }); };
  if (lab && lab.new != null) add('drop', +lab.new, 'new rule'); add('drop', mk.one, 'new rule'); add('intro', mk.intro, 'new rule');
  return out.sort((a, b) => a.t - b.t); }
// every dashed app guess on the song (markers + parts), for [ ] \ and the mouse (Andy 00:41-00:52 Dec 15: same in every step)
function tAllGuesses() { const out = tGuessFlags().filter((f) => f.k !== 'drop');  // Andy 21:59 Dec 17: no dashed Bar 1 guess on the waveform; the ruler's 1 is Bar 1's only mark
  if (!S.tguessHide && S.tg && S.tg.marks && S.tg.marks.parts && S.warp) for (const p of S.tg.marks.parts) { const b = p.b != null ? +p.b : beatAt(+p.t); if (partsNow().some((q) => Math.abs(q.b - b) < 0.3)) continue; out.push({ k: 'part', t: secAt(b), b, name: p.name || 'Verse', by: 'new rule' }); }
  return out.sort((a, b) => a.t - b.t); }
const tGuessName = (f) => (f.k === 'part' ? 'app ' + f.name : 'app ' + { drop: 'Bar 1', intro: 'Intro' }[f.k]);
function tHear(f) { S.tgCur = f; play(null, Math.max(0, f.t - 2)); if (f.k !== 'part') ttick(f.k === 'drop' ? 'one' : f.k); toast(`${tGuessName(f)} · ${fmtT(f.t)}`, 1600, '\\ takes it'); draw(); }
function tStepGuess(d) { const gs = tAllGuesses(); if (!gs.length) return toast(S.tguessHide ? 'Guesses hidden' : 'No app guesses on this song', 1800, S.tguessHide ? 'G shows them' : '');
  const c = S.tgCur ? S.tgCur.t : (S.cursor != null ? secAt(S.cursor) : -1); let f = d > 0 ? gs.find((g) => g.t > c + 0.01) : gs.slice().reverse().find((g) => g.t < c - 0.01); if (!f) f = d > 0 ? gs[0] : gs[gs.length - 1]; tHear(f); }
function tTakeCur() { const gs = tAllGuesses(), f = S.tgCur && gs.find((g) => g.k === S.tgCur.k && Math.abs(g.t - S.tgCur.t) < 0.01); if (!f) return toast('Pick a guess first', 2500, '[ ] or click a dashed flag'); S.tgCur = null; tTake(f); toast(`Took ${tGuessName(f)}`, 1500); }
function tTake(f) { if (!f || isLocked()) return isLocked() && toast(VER_MSG, 3000, VER_TIP);
  if (f.k === 'drop') {  /* Andy 01:52 Dec 15: same as the app's Set Groove: a warp marker at that spot becomes the Groove (its black flag shows at once); parts stay put */
    const t = +f.t, b = Math.round(beatAt(t) * 1000) / 1000; let k = S.warp.findIndex((m) => Math.abs(m[1] - t) < 0.002);
    if (k < 0) { S.warp = S.warp.concat([[b, t]]).sort((a, c) => a[0] - c[0]); k = S.warp.findIndex((m) => m[1] === t); }
    if (S.warp[k][0] !== 0) set111(k); else { S.edit.drop = t; S.edit.markers = true; S.dirty = true; }
    bar1Regrid();  // Andy's card 17:01 Dec 20: a new 1 redraws the grid, in Check or not
    S.cursor = 0; S.sel = 'w' + S.warp.findIndex((m) => m[0] === 0); draw(); updateHdr(); trainPanel(); ttick('one'); }
  else if (f.k === 'intro') { const b = f.exact ? Math.round(beatAt(f.t) * 1000) / 1000 : Math.round(beatAt(f.t) * 2) / 2;  // Andy 02:45 Dec 15: beat or &, ⌥ = exact
    const b0 = Math.abs(b) < 0.01 ? 0 : b, ps = partsNow().filter((p) => p.name !== 'Intro' && Math.abs(p.b - b0) >= 0.01); setParts([{ b: b0, name: 'Intro', by: 'andy' }].concat(ps)); ttick('intro'); }
  else if (f.k === 'part') { const ps = partsNow().filter((p) => Math.abs(p.b - f.b) >= 0.3); setParts(ps.concat([{ b: f.b, name: f.name, by: 'andy' }]).sort((a, c) => a.b - c.b)); ttick('starts'); }
  draw(); updateHdr(); trainPanel(); }
function trainDraw() {
  if (!tSong() || !S.info || !S.warp) return; const cv = $('#cv'); if (!cv) return; const g = cv.getContext('2d'), W = cv.clientWidth, H = cv.clientHeight;
  tGuessFlags().filter((f) => f.k !== 'drop').forEach((f) => { const on = S.tgCur && S.tgCur.k === f.k && Math.abs(S.tgCur.t - f.t) < 0.01; const x = Math.round(beatToX(beatAt(f.t), W)) + .5; if (x < 0 || x > W) return;
    guessLine(g, x, H, 'Intro', on, 24); });  // one guess look (Andy 2026-12-17)
  if (!S.tguessHide && S.tg && S.tg.marks && S.tg.marks.parts) for (const p of S.tg.marks.parts) { const b = p.b != null ? +p.b : beatAt(+p.t); if (partsNow().some((q) => Math.abs(q.b - b) < 0.3)) continue; const x = Math.round(beatToX(b, W)) + .5;
    guessLine(g, x, H, p.name || 'Part'); }
  if (S.tLine) { const x = Math.round(beatToX(S.tLine.to, W)) + .5; g.save(); g.strokeStyle = '#111'; g.lineWidth = 2; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); g.setLineDash([]); g.fillStyle = 'rgba(0,0,0,.7)'; g.fillRect(x + 3, 26, 120, 14); g.fillStyle = '#fff'; g.font = '10px sans-serif'; const d = S.tLine.to - S.tLine.from; g.fillText(`line up the 1: ${d > 0 ? '+' : ''}${d} beat${Math.abs(d) === 1 ? '' : 's'}`, x + 6, 37); g.restore(); }
  renderDrums();
}

// ---------- the Drums step: rows under the waveform, 2 bars from The One (Andy 23:20-23:46) ----------
function blankGroove() { const z = () => ['0'.repeat(16), '0'.repeat(16)]; return { rows: Object.fromEntries(TROWS.map(([r]) => [r, z()])), triplets: [], start_bar: 0, other_name: null, kit: null, feel: [], note: '' }; }
function tPrepGroove(rel) { const mk = (S.info && S.info.mark) || {}, lab = ((S.tg || {}).lab || {}).groove; let g = mk.groove ? JSON.parse(JSON.stringify(mk.groove)) : null;
  if (!g && lab && lab.rows) { g = blankGroove(); for (const r of ['kick', 'snare', 'hat']) if (lab.rows[r]) g.rows[r] = lab.rows[r].map((b) => String(b).padEnd(16, '0').slice(0, 16));
    g.triplets = (lab.triplet_beats || []).map((s) => { const [b, q] = String(s).split('.').map(Number); return (b - 1) * 4 + (q - 1); }).filter((q) => q >= 0 && q < 8);
    g.kit = lab.kit || null; g.feel = lab.feel || []; g.note = lab.note || ''; if (lab.backbeat && /clap/i.test(lab.backbeat)) { g.rows.clap = g.rows.snare.slice(); if (!/snare/i.test(lab.backbeat)) g.rows.snare = ['0'.repeat(16), '0'.repeat(16)]; } g.from_lab = true; }
  const fresh = !g; g = Object.assign(blankGroove(), g || {}); if (fresh) g.start_bar = null;
  /* Andy 02:13 Dec 15: a Triplet song (slow 12/8 or waltz) opens with every beat in triplets */ if (fresh) { const x = typeof trayOf === 'function' ? trayOf(rel) : null; if (mk.meter === '12/8' || mk.meter === '3' || (x && (x.feel === 'slow128' || x.feel === 'in3'))) g.triplets = [0, 1, 2, 3, 4, 5, 6, 7]; }  /* no answer yet: tLoop0 finds where the drums come in */ for (const [r] of TROWS) g.rows[r] = g.rows[r] || ['0'.repeat(16), '0'.repeat(16)]; S.tgroove = g; S.tgDirty = !!g.from_lab; S.tgUndo = []; S.tgAuto = null; }
function tDrumGuess() { S.tgGuess = null; const h = S.tg && S.tg.drums; if (!h || !S.warp) return; const L0 = tLoop0(), g = blankGroove(), trip = new Set((S.tgroove && S.tgroove.triplets) || []);
  const put = (row, t) => { const b = beatAt(t) - L0; if (b < -0.13 || b >= 8 - 0.13) return; let q = Math.floor(b + 0.125), fr = b - q, pos; if (trip.has(q)) { pos = Math.round(fr * 3); if (pos > 2) { q++; pos = 0; } } else { pos = Math.round(fr * 4); if (pos > 3) { q++; pos = 0; } } if (q < 0 || q > 7) return;
    const bar = q >> 2, i = (q & 3) * 4 + pos, s = g.rows[row][bar]; g.rows[row][bar] = s.slice(0, i) + '1' + s.slice(i + 1); };
  for (const [row, keys] of [['kick', ['kick']], ['snare', ['snare']], ['clap', ['clap']], ['hat', ['hat']], ['other', ['other', 'tom']]]) for (const k of keys) for (const t of h[k] || []) put(row, t);
  S.tgGuess = g.rows; tAutoFill(); }
/* Andy 01:38 Dec 15: the grid starts filled with the best reading (the guess from the Starting guess source, ADTOF by
   default) while it's still empty or still exactly what was filled in; once he changes a step it's his and stays. */
function tAutoFill() { const g = S.tgroove, G = S.tgGuess; if (!g || !G) return; const cur = JSON.stringify(TROWS.map(([r]) => g.rows[r]));
  const empty = TROWS.every(([r]) => (g.rows[r] || []).every((b) => !/[12]/.test(b))); if (!empty && cur !== S.tgAuto) return;
  for (const [r] of TROWS) g.rows[r] = (G[r] || ['0'.repeat(16), '0'.repeat(16)]).slice(); S.tgAuto = JSON.stringify(TROWS.map(([r]) => g.rows[r])); S.tgDirty = true;
  if (typeof renderDrums === 'function' && S.tstep === 1) renderDrums(); }
function tCells() { const g = S.tgroove, out = [], trip = new Set(g.triplets || []); for (let q = 0; q < 8; q++) { const n = trip.has(q) ? 3 : 4; for (let p = 0; p < n; p++) out.push({ q, p, n, bar: q >> 2, i: (q & 3) * 4 + p, b: q + p / n }); } return out; }
const cellV = (row, c) => S.tgroove.rows[row][c.bar][c.i];
function cellSet(row, c, v) { const a = S.tgroove.rows[row], s = a[c.bar]; a[c.bar] = s.slice(0, c.i) + v + s.slice(c.i + 1); S.tgDirty = true; }
function undoGroove() { if (S.tgroove) { (S.tgUndo = S.tgUndo || []).push(JSON.stringify(S.tgroove)); if (S.tgUndo.length > 100) S.tgUndo.shift(); S.tgRedo = []; } }
function renderDrums() {
  const ww = $('#wavewrap'); if (!ww) return; let el = $('#drumrows'); const show = tSong() && S.tstep === 1 && S.tgroove && S.info && S.warp;
  if (!show) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement('div'); el.id = 'drumrows'; ww.appendChild(el); new ResizeObserver(() => tDrumPos()).observe(ww); el.addEventListener('pointerdown', drumDown); el.addEventListener('dblclick', drumDbl); el.addEventListener('contextmenu', drumMenu); }
  const W = el.clientWidth || ww.clientWidth, L0 = tLoop0(), cells = tCells(), sel = S.tdSel || null, gs = S.tguessHide ? null : S.tgGuess;
  const tk = S.ttake, st = tk ? (tk.pass < 0 ? ['cnt', 'Count-in…'] : tk.pass === 0 ? ['prac', 'Practice pass (not kept)'] : tk.pass === 1 ? ['rec', '● Recording: 2 bars'] : ['', 'Your take · R retakes · click a box to fix a hit']) : null;
  el.innerHTML = (st ? `<div class="dstat ${st[0]}">${st[1]}</div>` : '') + DROWS().map(([r, l]) => `<div class="drow" data-row="${r}"><span class="dlab">${l}</span>${cells.map((c, j) => { const x0 = beatToX(L0 + c.b, W), x1 = beatToX(L0 + c.b + 1 / c.n, W), v = cellV(r, c), gv = gs && gs[r] && gs[r][c.bar][c.i] !== '0';
    const inSel = (sel && c.q >= sel[0] && c.q <= sel[1]) || (!sel && S.tdColQ && S.tdColQ[0] === c.q && S.tdColQ[1] === c.p); return `<i class="dc ${v === '1' ? 'hit' : v === '2' ? 'acc' : ''} ${gv ? 'gs' : ''} ${inSel ? 'ds' : ''} ${c.p === 0 ? 'beat' : ''} ${c.p === 0 && (c.q & 3) === 0 ? 'bar' : ''}" data-j="${j}" style="left:${x0.toFixed(1)}px;width:${Math.max(2, x1 - x0 - 2).toFixed(1)}px"></i>`; }).join('')}</div>`).join('');
  tDrumPos();
}
function drumAt(e) { const c = e.target.closest('.dc'), row = e.target.closest('.drow'); if (!c || !row) return null; return { row: row.dataset.row, c: tCells()[+c.dataset.j], j: +c.dataset.j }; }
function drumDown(e) {
  if (e.button !== 0) return; const h = drumAt(e); if (!h) return; e.preventDefault();
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  if (e.shiftKey) { const q0 = h.c.q; S.tdSel = [q0, q0]; renderDrums(); const mv = (m) => { const t = document.elementFromPoint(m.clientX, m.clientY), c = t && t.closest && t.closest('.dc'); if (!c) return; const q = tCells()[+c.dataset.j].q; S.tdSel = [Math.min(q0, q), Math.max(q0, q)]; renderDrums(); };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); }; addEventListener('pointermove', mv); addEventListener('pointerup', up); return; }
  S.tdSel = null; S.tdCol = h.c.q * 4 + h.c.p; S.tdColQ = [h.c.q, h.c.p]; const now = Date.now(), last = S.tdLast;
  if (last && last.row === h.row && last.j === h.j && now - last.t < 350) return;  // second click of a double-click: the dblclick sets the accent
  undoGroove(); const before = cellV(h.row, h.c), val = before === '0' ? '1' : '0'; S.tdLast = { row: h.row, j: h.j, t: now, before };
  cellSet(h.row, h.c, val); ttick(h.row); renderDrums(); const done = new Set([h.j]);
  const mv = (m) => { const t = document.elementFromPoint(m.clientX, m.clientY), c = t && t.closest && t.closest('.dc'), rw = c && c.closest('.drow'); if (!c || !rw || rw.dataset.row !== h.row) return; const j = +c.dataset.j; if (done.has(j)) return; done.add(j); S.tdLast = null; cellSet(h.row, tCells()[j], val); renderDrums(); };  // Andy 23:46: drag paints the first step's state along the row
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); }; addEventListener('pointermove', mv); addEventListener('pointerup', up);
}
function drumDbl(e) { const h = drumAt(e); if (!h || isLocked()) return; const last = S.tdLast, before = last && last.row === h.row && last.j === h.j ? last.before : cellV(h.row, h.c); cellSet(h.row, h.c, before === '2' ? '1' : '2'); S.tdLast = null; ttick(h.row); renderDrums(); }  // Andy 23:45: accents by double-click
function drumMenu(e) { e.preventDefault(); const h = drumAt(e); if (!h) return; const sel = S.tdSel && h.c.q >= S.tdSel[0] && h.c.q <= S.tdSel[1] ? S.tdSel : [h.c.q, h.c.q];
  const qs = []; for (let q = sel[0]; q <= sel[1]; q++) qs.push(q); const g = S.tgroove, set = (fn) => () => { undoGroove(); fn(); S.tgDirty = true; tDrumGuess(); renderDrums(); };
  const each = (v) => { for (const c of tCells()) if (qs.includes(c.q)) for (const [r] of (h.row && !S.tdSel ? [[h.row]] : DROWS())) { if (v === 'acc' ? cellV(r, c) !== '0' : true) cellSet(r, c, v === 'acc' ? '2' : v); } };
  const trip = (on) => { const s = new Set(g.triplets || []); for (const q of qs) { if (on) s.add(q); else s.delete(q); for (const [r] of TROWS) { const bar = q >> 2, i0 = (q & 3) * 4, a = g.rows[r][bar]; g.rows[r][bar] = a.slice(0, i0) + a.slice(i0, i0 + 4).replace(/./g, (ch, k) => (on && k === 3 ? '0' : ch)) + a.slice(i0 + 4); } } g.triplets = [...s].sort(); };
  showCtx([[`Triplets (${qs.length} beat${qs.length === 1 ? '' : 's'})`, set(() => trip(true))], ['Back to 16ths', set(() => trip(false))], null, ['Hit', set(() => each('1'))], ['Accent', set(() => each('acc'))], ['Clear', set(() => each('0'))]], e); }
async function saveGroove() { const rel = S.song; if (!rel || !S.tgroove) return true; if (!S.tgDirty && S.info.mark && S.info.mark.groove) return true;
  const g = Object.assign({}, S.tgroove, { start: +secAt(tLoop0()).toFixed(3), source: S.tsrc || 'adtof', guess_rows: S.tgGuess || null });
  try { const x = await api('/api/train/groove', { rel, groove: g }); if (S.song === rel && S.info) { S.info.mark.groove = x.groove; S.info.mark.drum_tags = x.tags; } S.tgDirty = false; return true; } catch (y) { toast(y.message, 4000); return false; } }

// ---------- play it in (Andy 07:05-07:13 Dec 15): R = 1 count-in bar, a 2-bar practice pass, then 2 bars recorded ----------
// Hits snap to the grid (16ths, triplets where the beat is in triplets); the real beat of each tap is kept in groove.taps.
// Every key plays a sharp tick, its own pitch per key, loud enough over the full song. The take then loops back.
function tDrumPos() { const el = $('#drumrows'), cv = $('#cv'); if (!el || !cv) return; el.style.top = Math.max(0, cv.offsetTop + cv.offsetHeight - el.offsetHeight) + 'px'; }  // Andy 07:10: rows grow up over the waveform, nothing resizes
function tapTick(n) { if (typeof actx === 'undefined') return; actx.resume(); const f = [0, 520, 1150, 2900, 1750][n] || 1000, w = actx.currentTime + 0.002, o = actx.createOscillator(), g = actx.createGain();
  o.type = 'square'; o.frequency.value = f; o.connect(g); g.connect(actx.destination); g.gain.setValueAtTime(0, w); g.gain.linearRampToValueAtTime(0.5, w + 0.001); g.gain.exponentialRampToValueAtTime(0.0001, w + 0.035); o.start(w); o.stop(w + 0.05); }
function tSnap(b) { const trip = new Set((S.tgroove && S.tgroove.triplets) || []); b = ((b % 8) + 8) % 8; let q = Math.floor(b + 0.125), fr = b - q, pos;
  if (trip.has(q)) { pos = Math.round(fr * 3); if (pos > 2) { q++; pos = 0; } } else { pos = Math.round(fr * 4); if (pos > 3) { q++; pos = 0; } } if (q < 0) q += 8; if (q > 7) q -= 8; return { bar: q >> 2, i: (q & 3) * 4 + pos }; }
function tTakeNow() { const lat = (actx.outputLatency || 0) + (actx.baseLatency || 0), e = actx.currentTime - lat - S.playC0, tk = S.ttake, LU = S.playLU || tk.L, u0 = S.playU0 ?? S.playT0, bt = S.pm ? S.pm.beat : beatAt, first = LU[0] - u0, len = LU[1] - LU[0];  /* in playback seconds: warped playback runs on its own clock */
  if (e < first) return { pass: -1, b: bt(u0 + e) - tk.b0 }; const k = Math.floor((e - first) / len); return { pass: k, b: bt(LU[0] + (e - first - k * len)) - tk.b0, left: (k + 1) * len - (e - first) }; }
function tRecTake() { if (!S.tgroove || !S.warp || !S.full) return; if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  const b0 = tLoop0(), L = [secAt(b0), secAt(b0 + 2 * barLen())]; if (!(L[1] > L[0])) return;
  if (!S.click) toggleClick(); S.ttake = { b0, L, pass: -1, taps: [] }; S.tdSel = null; S.tdColQ = null;
  const c = secAt(b0 - barLen()); play('ful', Math.max(0, c), L, c < 0 ? -c : 0); renderDrums(); cancelAnimationFrame(S.ttakeRaf); tTakeLoop(); }
function tTakeLoop() { const tk = S.ttake; if (!tk) return; if (!S.playing || S.tstep !== 1) { S.ttake = null; if (typeof showLock === 'function') showLock(); return renderDrums(); }
  const now = tTakeNow(), p = Math.min(now.pass, 2);
  if (p !== tk.pass) { tk.pass = p;
    if (p === 1) { undoGroove(); for (const [r] of DROWS()) S.tgroove.rows[r] = ['0'.repeat(16), '0'.repeat(16)]; for (const t of tk.early || []) tPut(t[0], t[1]); }
    if (p === 2 && !tk.taps.length) { if (S.tgUndo && S.tgUndo.length) S.tgroove = JSON.parse(S.tgUndo.pop()); toast('Nothing played; rows unchanged', 2400, 'R to retry'); }  /* installer 07:25: an empty take saves nothing */
    else if (p === 2) { S.tgroove.taps = tk.taps.map(([r, b]) => [r, +b.toFixed(3)]); S.tgDirty = true; S.tgAuto = null; DROWS().forEach(([r]) => ttick(r)); ttick('hear'); toast(tk.taps.length ? `Take kept: ${tk.taps.length} hits` : 'Nothing played', 2200, tk.taps.length ? 'R retakes' : 'R to retry'); }
    renderDrums(); }
  if (p === 2 && !tk.done) { S.ttake = Object.assign(tk, { done: true }); if (typeof showLock === 'function') showLock(); }  /* installer 07:32: the padlock must show the song's real state after a take */
  S.ttakeRaf = requestAnimationFrame(tTakeLoop); }
function tPut(r, b) { const c = tSnap(b), a = S.tgroove.rows[r], s = a[c.bar]; a[c.bar] = s.slice(0, c.i) + '1' + s.slice(c.i + 1); }
function tTap(n) { tapTick(n); const tk = S.ttake; if (!tk || tk.done || !S.playing) return; const r = { 1: 'kick', 2: 'snare', 3: 'hat', 4: bbRow() }[n], now = tTakeNow();
  const early = now.pass === 0 && now.left != null && (now.left / (((S.playLU || tk.L)[1] - (S.playLU || tk.L)[0]) / 8)) < 0.125;  // a hit just before the take's first 1 counts as that 1
  if (now.pass === 1 || early) { const b = early ? now.b - 8 : now.b; tk.taps.push([r, b]); if (early) (tk.early = tk.early || []).push([r, b]); else { tPut(r, b); renderDrums(); } } }

// ---------- keys (only while training, with the song framed) ----------
addEventListener('keydown', (e) => {
  if (typeof S === 'undefined' || !tSong() || !S.song || !S.info || S.libActive || S.leave || S.pv || e.target.matches('input,select,textarea') || ($('#overlay') && $('#overlay').style.display === 'flex') || $('#track > .waveask')) return;  // a question over the waveform answers its own keys
  const k = e.key, stop = () => { e.preventDefault(); e.stopImmediatePropagation(); };
  if (k === 'Enter' && !e.metaKey && !e.ctrlKey && !e.altKey) { stop(); if (e.shiftKey) trainGo(tPrev(S.tstep || 0)); else trainEnter(); return; }
  if ((k === 'g' || k === 'G') && !e.metaKey && !e.ctrlKey && !e.altKey) { stop(); S.tguessHide = !S.tguessHide; toast(S.tguessHide ? 'Guesses hidden' : 'Guesses shown', 1800, S.tguessHide ? 'G shows them' : 'G hides them'); draw(); trainPanel(); return; }
  if (S.tstep === 1 && (e.metaKey || e.ctrlKey) && !e.shiftKey && (k === 'z' || k === 'Z') && S.tgUndo && S.tgUndo.length) { stop(); (S.tgRedo = S.tgRedo || []).push(JSON.stringify(S.tgroove)); S.tgroove = JSON.parse(S.tgUndo.pop()); S.tgDirty = true; renderDrums(); return; }
  if (S.tstep === 1 && (e.metaKey || e.ctrlKey) && e.shiftKey && (k === 'z' || k === 'Z') && S.tgRedo && S.tgRedo.length) { stop(); S.tgUndo.push(JSON.stringify(S.tgroove)); S.tgroove = JSON.parse(S.tgRedo.pop()); S.tgDirty = true; renderDrums(); return; }  // Andy 01:02: Cmd+Shift+Z redo
  if (S.tstep === 1 && S.tgroove && !e.metaKey && !e.ctrlKey && !e.altKey && !e.shiftKey && (k === 'r' || k === 'R')) { stop(); return tRecTake(); }
  if (S.tstep === 1 && S.tgroove && S.ttake && !S.ttake.done && !e.metaKey && !e.ctrlKey && !e.altKey && /^Digit[1-4]$/.test(e.code)) { stop(); if (!e.repeat) tTap(+e.code.slice(5)); return; }
  if (S.tstep === 1 && S.tgroove && !e.metaKey && !e.ctrlKey) {  // Andy 00:18: pick a step, then 1 kick, 2 snare, 3 clap, 4 other (5 hat); again = off; ← → move the step
    const ROWK = { 1: 'kick', 2: 'snare', 3: 'hat', 4: bbRow() }, cells = tCells(), dk = /^Digit[1-4]$/.test(e.code) ? e.code.slice(5) : null;  /* Andy 07:05: 1 kick 2 snare 3 hats 4 the 2-and-4 sound */
    if (e.altKey && dk) { stop(); if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);  // Andy 01:02: Option+1-5 = accent on that row
      const tgt = S.tdSel ? cells.filter((c) => c.q >= S.tdSel[0] && c.q <= S.tdSel[1]) : cells.filter((c) => S.tdColQ && c.q === S.tdColQ[0] && c.p === S.tdColQ[1]);
      if (!tgt.length) return toast('Click a step first', 2500, 'Then ⌥1-4 accents it.');
      undoGroove(); const r = ROWK[dk], acc = tgt.every((c) => cellV(r, c) === '2'); for (const c of tgt) cellSet(r, c, acc ? '1' : '2'); ttick(r); renderDrums(); return; }
    if (e.altKey) { /* other Option keys: fall through to the app */ } else
    if (ROWK[k]) { stop(); if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const tgt = S.tdSel ? cells.filter((c) => c.q >= S.tdSel[0] && c.q <= S.tdSel[1] && (!S.tdColQ || c.p === S.tdColQ[1] || S.tdSel[0] !== S.tdSel[1])) : cells.filter((c) => S.tdColQ && c.q === S.tdColQ[0] && c.p === S.tdColQ[1]);
      if (!tgt.length) { tapTick(+k); if (!S.playing) toast('R plays it in', 3000, 'To fix one hit: click a step, then 1 kick · 2 snare · 3 hats · 4 ' + bbName() + '.'); return; }
      undoGroove(); const r = ROWK[k], on = tgt.some((c) => cellV(r, c) === '0'); for (const c of tgt) cellSet(r, c, on ? '1' : '0'); ttick(r); renderDrums(); return; }
    if ((k === 'ArrowLeft' || k === 'ArrowRight') && !e.shiftKey && !e.altKey && S.tdColQ) { stop(); const i = cells.findIndex((c) => c.q === S.tdColQ[0] && c.p === S.tdColQ[1]), n = cells[(i + (k === 'ArrowRight' ? 1 : -1) + cells.length) % cells.length]; S.tdColQ = [n.q, n.p]; S.tdSel = null; renderDrums(); return; } }
  // Andy 00:41 Dec 15: number keys name parts as everywhere in the app; the Drums step is the only exception (its rows)
  if (S.tstep === 1 && /^[1-9]$/.test(k) && !e.metaKey && !e.ctrlKey && !e.altKey) { stop(); return; }
  const plain = !e.metaKey && !e.ctrlKey && !e.altKey;
  if (plain && !e.shiftKey && (k === ']' || k === '[')) { stop(); return tStepGuess(k === ']' ? 1 : -1); }  // Andy 00:42: [ ] hear the app's guesses
  if (plain && !e.shiftKey && k === '\\') { if (!S.locked && typeof handFlagKey === 'function' && handFlagKey()) { e.preventDefault(); return; }  /* on Scan's orange 1 flag: Scan's right (Dec 22, was key 1) */ stop(); return tTakeCur(); }
  if (plain && !e.shiftKey && (k === 'o' || k === 'O')) { stop(); return trainLeave(); }
  if (plain && !e.shiftKey && (k === 's' || k === 'S')) { stop(); return tSplit(); }
  if (plain && e.shiftKey && (k === 'Delete' || k === 'Backspace')) { stop(); const j = S.sel === 'part' && S.selPart != null ? S.selPart : tPartAt(S.playing && S.playBeat != null ? S.playBeat : S.cursor ?? -1); if (j < 0) return toast('Pick a part first.', 2000); return tJoin(j); }  // Andy 00:44: O = Leave open, Cmd+Enter = Confirm now
  if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && k === 'Enter') { stop(); return trainConfirm(); }
  if ((e.metaKey || e.ctrlKey) && e.shiftKey && (k === 'ArrowLeft' || k === 'ArrowRight')) { stop(); return lineUpOne(k === 'ArrowRight' ? 1 : -1, false); }  // Andy 00:54
  if (e.altKey && !e.metaKey && !e.ctrlKey && (k === 'ArrowLeft' || k === 'ArrowRight') && (S.sel === 'drop' || S.sel === 'intro')) { stop(); return lineUpOne(k === 'ArrowRight' ? 1 : -1, true); }
}, true);
// Line up the 1 (Andy 23:18-23:19, keys 00:54 Dec 15): Cmd+Shift+arrows move Bar 1 a beat, and the whole grid with it
// (Restart removed Dec 17: the count runs straight on from Bar 1). Option+arrows nudge a selected Bar 1 / Intro a little (10 ms).
async function lineUpOne(d, fine) {
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  const m = M(), sel = S.sel === 'intro' || S.sel === 'part' && (partsNow()[S.selPart] || {}).name === 'Intro' ? 'intro' : S.sel === 'drop' ? 'drop' : null;
  if (sel !== 'intro') if (typeof handWake === 'function') handWake('one'); 
  if (sel !== 'intro' && typeof handOn === 'function' && handOn() && S.hand.woke) { const one = S.warp.find((x) => x[0] === 0); handMove1(fine ? one[1] + d * 0.01 : secAt(d)); return toast(`Bar 1 moved ${fine ? '10 ms' : 'a beat'} ${d > 0 ? 'later' : 'earlier'}`, 2500); }  // a parts round (Dec 29)
  if (fine) { if (sel === 'intro' && m.intro_time != null) { S.edit.intro_time = +(+m.intro_time + d * 0.01).toFixed(4); S.edit.intro = 'downbeat'; S.dirty = true; }  // Andy 02:45 Dec 15: fine adjust
    else { S.edit.drop = +((m.drop != null ? +m.drop : dropTime()) + d * 0.01).toFixed(4); S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); S.cursor = 0; S.sel = 'drop'; }
    ttick('count'); draw(); updateHdr(); return; }
  S.edit.drop = +secAt(d).toFixed(4); S.edit.regrid = true; S.edit.rebuild = true; S.dirty = true; S.cursor = null; await autoGrid();  // ⌘⇧←/→ redraws the grid (card 17:01 Dec 20); ⌥←/→ above nudges only the 1 S.cursor = 0; S.sel = 'drop';
  toast(`Bar 1 moved ${Math.abs(d) === 1 ? 'a beat' : Math.abs(d) + ' beats'} ${d > 0 ? 'later' : 'earlier'}`, 2500);
  ttick('count'); draw(); updateHdr();
}

// ---------- hooks into the other screens (set once they have loaded) ----------
function trainInit() {
  S.tsrc = localStorage.getItem('stemapp.trainSrc') || 'adtof';
  // hooks into the other screens (hooks.js; train.js runs first, order 10)
  onAfter('renderTray', 'train', 10, () => trainAfterTray());
  onAfter('updateHdr', 'train', 10, () => { if (trainOn() && !S.tpBusy) { S.tpBusy = true; try { trainPanel(); } finally { S.tpBusy = false; } } });
  onAfter('play', 'train', 10, () => { if (tSong() && S.song) { const k = S.tstep === 0 || S.tstep === 1 ? 'hear' : null; if (k && !tchk(k)) ttick(k); } });
  onAfter('draw', 'train', 10, () => trainDraw());
  onBefore('qFlags', 'train', 10, () => (S.tguessHide && tSong() ? { skip: true, value: [] } : null));
  onAfter('openSong', 'train', 10, (r, rel) => { if (trainOn() && tScanned(rel)) trainOpened(rel); });
  if (typeof openFolder === 'function') onBefore('openFolder', 'train', 10, () => { S.train = null; });
}
async function trainOpened(rel) {
  for (let i = 0; i < 100 && !(S.song === rel && S.info && S.infoRel === rel && S.full); i++) await new Promise((r) => setTimeout(r, 100));
  if (S.song !== rel || !S.info) return; if (!S.train) await trainLoad();
  S.tstep = reviewing() ? 0 : trec(rel).step || 0; if (S.tstep === 3) S.tstep = 2; if (tSkip(S.tstep)) S.tstep = TORDER.find((j) => !tSkip(j)) ?? 0; S.tRedoSig = null; await tLoadGuess(rel); if (S.song !== rel) return; tPrepGroove(rel); tDrumGuess(); tNeedDrums(rel); S.tRedoSig = tSig(); tRedoWarm(rel);
  const lab = (S.tg && S.tg.lab && S.tg.lab.one) || null; // (Dec 15: only on a song he hasn't answered: Drift's old pick kept replacing his One) an imported lab pick (Andy 23:25) is already placed: one Enter keeps it
  if (lab && !isSet() && !trec(rel).done[typeof DONE_BAR1 !== 'undefined' ? DONE_BAR1 : 7] && !(S.info.mark || {}).confirmed && !(S.info.mark || {}).reviewed_at && Math.abs(lab.t - ((S.info.mark || {}).drop ?? dropTime())) > 0.05 && !(S.edit && S.edit.drop != null)) { S.edit.drop = +lab.t; S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); S.sel = 'drop'; toast(`Your lab pick for Bar 1 is placed (${lab.t.toFixed(2)} s)`, 4000, 'Enter keeps it.'); }
  trainGo(S.tstep);
}
addEventListener('DOMContentLoaded', trainInit);
// Drums step: a click on the waveform picks the step under it (then 1-5 set the hit); the play-from line still moves
// Andy 01:02 Dec 15: in the warp strip, Cmd+drag The One / Intro / Pickup flag = line up the 1 (bar lines move by the whole
// beats dragged, from that flag on); Cmd+drag a plain warp marker = fine adjust (1/8 speed, no snap). Cmd+click alone still removes.
document.addEventListener('pointerdown', (e) => {
  if (typeof S === 'undefined' || !tSong() || e.button !== 0 || !(e.metaKey || e.ctrlKey) || e.shiftKey || e.altKey || !S.info || !S.warp || !e.target.closest || !e.target.closest('#cv')) return;
  const cv = $('#cv'), r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, W = r.width; if (y >= 24) return;
  const near = (b) => b != null && Math.abs(beatToX(b, W) - x) < 7, m = M();
  const flag = near(0) ? 'drop' : near(introBeat()) ? 'intro' : null;
  const k = flag ? -1 : S.warp.findIndex((q) => near(q[0])); if (!flag && k < 0) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  cv.setPointerCapture(e.pointerId); const x0 = e.clientX; let moved = false;
  if (flag) { const fb = flag === 'drop' ? 0 : introBeat();
    const mv = (ev) => { if (Math.abs(ev.clientX - x0) < 3 && !moved) return; moved = true; S.tLine = { from: fb, to: fb + Math.round(xToBeat(ev.clientX) - xToBeat(x0)) }; draw(); };
    const up = () => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up); const L = S.tLine; S.tLine = null; draw();
      if (!moved) return flag === 'drop' ? toast('Bar 1 stays', 1500, '⌘-drag to line up the 1') : null; const d = L ? L.to - L.from : 0; if (!d) return;
      S.sel = flag === 'drop' ? 'drop' : flag; lineUpOne(d, false); };
    cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up); return; }
  const base = S.warp.map((q) => [q[0], q[1]]), lo = k > 0 ? base[k - 1][0] + 0.05 : -1e9, hi = k < base.length - 1 ? base[k + 1][0] - 0.05 : 1e9, bpp = S.span / W;
  if (base[k][0] === 0) return; S.sel = 'w' + k;
  const mv = (ev) => { if (Math.abs(ev.clientX - x0) < 3 && !moved) return; moved = true; const b = Math.max(lo, Math.min(hi, base[k][0] + (ev.clientX - x0) * bpp / 8)); const nw = base.map((q) => [q[0], q[1]]); nw[k][0] = Math.round(b * 1000) / 1000; S.warp = nw; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); };
  const up = () => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up); if (!moved) return removeMarker('w' + k); autoGrid(); };
  cv.addEventListener('pointermove', mv); cv.addEventListener('pointerup', up);
}, true);
// Andy 00:43 Dec 15: click a dashed app-guess flag = hear it, double-click = take it (below the warp strip, every step)
function tGuessAt(e) { if (!tSong() || !S.info || !S.warp || !e.target.closest || !e.target.closest('#cv')) return null; const r = $('#cv').getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; if (y < 24) return null;
  let f = null, best = 6; for (const g of tAllGuesses()) { const d = Math.abs(beatToX(beatAt(g.t), r.width) - x); if (d < best) { best = d; f = g; } } return f; }
document.addEventListener('pointerdown', (e) => { if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; const f = tGuessAt(e); if (!f) return; e.preventDefault(); e.stopImmediatePropagation(); tHear(f); }, true);
document.addEventListener('dblclick', (e) => { const f = tGuessAt(e); if (!f) return; e.preventDefault(); e.stopImmediatePropagation(); S.tgCur = f; tTakeCur(); }, true);
document.addEventListener('pointerdown', (e) => { if (!tSong() || S.tstep !== 1 || !S.tgroove || e.button !== 0 || !e.target.closest || !e.target.closest('#cv')) return;
  const b = xToBeat(e.clientX) - tLoop0(); if (b < -0.13 || b >= 8 - 0.13) return; const cells = tCells(); let best = null, bd = 9; for (const c of cells) { const d = Math.abs(c.b - b); if (d < bd) { bd = d; best = c; } }
  if (best) { S.tdColQ = [best.q, best.p]; S.tdSel = null; setTimeout(renderDrums, 0); } }, true);
// right-click a song in the list > Add to training (Andy 23:16)
document.addEventListener('contextmenu', (e) => { const r = e.target.closest && e.target.closest('#tray .lrow[data-rel]'); if (!r || e.target.closest('input')) return; e.preventDefault(); const rel = r.dataset.rel, x = trec(rel);
  ctxMark(r);  // audit pick 4 (Dec 25): the row the menu is for stays outlined while the menu is open
  // Andy's card 17:15 Dec 24: no "Send to Export" here any more; set songs show on Exports and the orange Export button sends them
  showCtx([
    // Andy's card 17:15 Dec 24 (unify idea 4): "Scan learns from it" / "Scan stops learning from it" are gone; Scan
    // stopped learning from set songs on Dec 21 (Teach Scan gone)
    // Delete (was Remove; Andy 05:42 Dec 18 "delete it from everywhere"): a picked song deletes every picked song, any other just this one
    // Andy 08:09 Dec 16: Rescan from scratch, for this song or every picked song (set songs too; backed up, undo from the folder's right-click)
    ...cutMenu(rel),
    ['History', () => setTimeout(() => undoListOpen(rel), 0)],  // Andy 06:05 Dec 24: the song's whole life (idea 5)
    [(n => `Rescan ${n > 1 ? n + ' songs' : 'this song'} from scratch…`)(S.ticked && S.ticked.has(rel) ? S.ticked.size : 1), () => rescanSongs(S.ticked && S.ticked.has(rel) ? [...S.ticked] : [rel])],
    null,  // a line above Delete, so one slip from Rescan can't delete (UI/UX Pro Max audit Dec 26, item 8)
    [(n => `<span style="color:var(--bad)">Delete ${n > 1 ? n + ' songs' : 'this song'} from everywhere…</span>`)(S.ticked && S.ticked.has(rel) ? S.ticked.size : 1), () => (typeof railsOn === 'function' && railsOn() && rel === S.song && !(S.ticked && S.ticked.has(rel)) ? rlSkip('remove') : removeSongs(S.ticked && S.ticked.has(rel) ? null : rel))]], e); }, true);  // the song being learned: Learn moves on after
// Andy 00:48 Dec 15: in the Start step a right-click anywhere on the waveform sets The One, the Intro or the Pickup there
// (only those 3 in the menu). Near the play-from line (10 px) it sets it ON that line, else on a transient / warp marker within 8 px,
// else at the click, snapped like a click (Cmd = free).
document.addEventListener('contextmenu', (e) => {
  if (typeof S === 'undefined' || !tSong() || !S.info || !S.full || !e.target.closest || !e.target.closest('#cv')) return;  // every step (Andy 00:52)
  e.preventDefault(); e.stopImmediatePropagation();
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  const nowBar = S.warp ? barNow() : null, selOn = nowBar && barSelOver(nowBar, xToBeat(e.clientX)), selBar = selOn ? nowBar : null;  // a highlight under the mouse: the names below go on it, not on the part under it (Andy 20:08 UTC Dec 29)
  { const sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange.slice() : null, at = xToBeat(e.clientX);  // by hand: right-click a highlight = Quantize (Andy 22:33 Dec 20)
    if (typeof handOn === 'function' && handOn() && sr && at >= sr[0] && at <= sr[1]) return showCtx([...quantMenuItems(sr), null, ['Fill (F)', () => makeFill()], ...(S.tstep === 2 && selBar ? [null, ...barSelItems(selBar, selOn, e)] : [])], e); }
  const cv = $('#cv'), r = cv.getBoundingClientRect(), x = e.clientX - r.left;
  // Andy 01:58 Dec 15: while playing, the line is the moving playhead (frozen where it is at the right-click); stopped = the play-from line.
  // The line wins over any hit within 16 px.
  const lineB = S.playing && S.playBeat != null ? S.playBeat : S.cursor;
  const onLine = lineB != null && Math.abs(beatToX(lineB, r.width) - x) <= 16;
  // Andy 00:49: on a transient (the little tick marks / a warp marker) it sets right on that hit
  let hit = null, best = 8; for (const m of S.warp || []) { const d = Math.abs(beatToX(m[0], r.width) - x); if (d < best) { best = d; hit = m[1]; } }
  if (hit == null) { best = 8; for (const h of (typeof hitList === 'function' ? hitList() : S.info.beats || [])) { const d = Math.abs(beatToX(beatAt(h), r.width) - x); if (d < best) { best = d; hit = h; } } }
  const t = Math.max(0, onLine ? secAt(lineB) : hit != null ? hit : secAt(e.metaKey || e.ctrlKey ? xToBeat(e.clientX) : snapGrid(xToBeat(e.clientX))));
  const sw = (c) => `<span style="display:inline-block;width:9px;height:9px;margin:0 6px 0 2px;background:${c};border:1px solid #000;vertical-align:-1px"></span>`;
  const where = onLine ? (S.playing ? ' (on the playhead)' : ' (on the play-from line)') : hit != null ? ' (on the hit)' : '';
  // Andy 02:01 Dec 15: The One ALWAYS goes on the play-to line (playhead while playing), wherever the click and at any zoom
  // Andy 02:45 Dec 15: the Intro locks to the nearest beat or & (half beat) of the grid; Option = exactly where clicked (fine)
  const rawB = onLine ? lineB : xToBeat(e.clientX), tIntro = Math.max(0, +secAt(e.altKey ? rawB : Math.round(rawB * 2) / 2).toFixed(4));
  const tOne = lineB != null ? Math.max(0, secAt(lineB)) : t, whereOne = lineB != null ? (S.playing ? ' on the playhead' : ' on the play-to line') : ' here' + where;
  // Andy 06:41 Dec 21 ("im not seeing a this is a 1 in the right click of a warp marker"): in Check this menu took over the
  // waveform's right-click, so the warp marker's own menu never showed. By hand, a warp marker under the mouse offers it here.
  const wk = typeof handOn === 'function' && handOn() && S.warp ? S.warp.findIndex((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1;
  const one = wk >= 0 ? [[`This is a 1 (the grid fixes from here at ${Math.round(handGridBpm())} BPM)`, () => handThisIsOne(wk)], null] : [];
  const wkAny = S.warp ? S.warp.findIndex((m) => m[0] !== 0 && !handHidden(m) && Math.abs(beatToX(m[0], r.width) - x) < 7) : -1, dAll = wkAny >= 0 ? delAllWarpItem() : null;  // Andy Dec 24: right-click any warp marker > delete them all
  { const th = wkAny >= 0 && typeof thinWarpItem === 'function' ? thinWarpItem() : null; if (th) one.push(th); }  // Andy's card 01:51 Dec 26
  if (dAll) one.push(dAll);
  if (one.length && one[one.length - 1]) one.push(null);
  showCtx([...one, [sw(LABC.drop) + 'Set Bar 1' + whereOne, () => tTake({ k: 'drop', t: tOne })], [sw(LABC.intro) + 'Set the Intro here' + (e.altKey ? ' (exactly, no snap)' : ' (on the nearest beat or &)'), () => tTake({ k: 'intro', t: tIntro, exact: e.altKey })]].concat(S.warp && partsNow().length ? [null, ...(selBar ? barSelItems(selBar, selOn, e) : partMenuItems(xToBeat(e.clientX)))].filter((x, j, a) => x || (j && a[j - 1])) : []), e);  // the parts band went: its menu lives on the waveform (Andy 05:33 Dec 15)
}, true);
