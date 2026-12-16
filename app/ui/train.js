// Train (Andy 2026-12-14 23:12-23:46, thread "Build the training pages into the app"): the 4 Answer tab becomes
// 4 Train. Every unsure song goes through 4 steps (Start, Drums, Parts, Loops + fills) with a full-height pipeline
// panel on the right, then Confirm (padlock) or Leave open. One answer everywhere: the steps edit the song's real
// markers; the drum groove is saved on the song with its tags. App guesses are dashed in the flag's own colour,
// G hides/shows them on every step. Enter = next step, Shift+Enter = back. Mouse and keys only (no Push).
// Loaded before the other screens so its keys come first; it hooks the others once they have loaded.
const TSTEPS = [['start', 'Start'], ['drums', 'Drums'], ['parts', 'Parts'], ['loops', 'Fills'], ['chords', 'Chords'], ['vocals', 'Vocals']];  /* 4-5: Andy 21:30-21:42 Dec 16 */  // 'Loops + fills' until loop1/loop2 went (Andy 2026-12-15)  /* ids 0-3 stay as saved */
/* Andy 01:35 Dec 15 (card): the order he works in = what the others rely on first: Start, Parts, Loops + fills, Drums */
const TORDER = [0, 2, 1, 4, 5];  /* Andy 21:42 Dec 16 (card): Start, Parts, Drums, Chords, Vocals */
// Andy 21:30-21:33 Dec 16: every Learn step plays its stem up front (full volume and height), the others at half
// volume as one faint outline at half height. Start is on the drums; Parts on the full song (all loud).
const STEP_STEM = { 0: 'drm', 2: 'ful', 1: 'drm', 4: 'ton', 5: 'vox' };
const LANE_STEP = { 1: 'drm', 4: 'ton', 5: 'vox' };  // the steps checked in the Lane, section by section
const tStemOk = (t) => !!(S.info && (S.info.stems || []).some((x) => x.tag === t && !x.silent));
const tSetSong = () => typeof isSet === 'function' && isSet();  /* Andy 09:11 Dec 15 (card): Fills folded into Parts as a line; step 3 is never its own step now */
// no-drum songs skip the Drums step; a confirmed song whose fills/loops still wait (the old Fills / Loops tabs, folded into
// Train by Andy 2026-12-15 03:31) only has Loops + fills left
const tRegionsOnly = () => { const x = S.song && typeof trayOf === 'function' ? trayOf(S.song) : null; return !!(x && x.reviewed && (x.fills_open || x.loops_open)); };
// Andy 04:46 (tapped): the Drums part only when the app asks for it (songs Claude loaded for the drum reader, lab grooves)
const tDrumsAsked = () => { const r = trec(S.song); return !!((r.added || r.lab) && r.done && r.done[1] === false) || !!(S.tg && S.tg.lab && S.tg.lab.groove); };
// Andy 21:37 Dec 16: set songs are reopened for the Lane steps only; their Start / Parts / tap-in answers are kept
const tSkip = (i) => i === 3 || (tSetSong() && (i === 0 || i === 2)) || (i !== 2 && tRegionsOnly())
  || (i === 1 && (!tStemOk('drm') || !!(S.info && S.info.mark && S.info.mark.no_drums) || (tSetSong() && !!trec(S.song).done[6])))
  || (i === 4 && (!tStemOk('ton') || (tSetSong() && !!trec(S.song).done[4])))
  || (i === 5 && (!tStemOk('vox') || (tSetSong() && !!trec(S.song).done[5])));
const tTapIn = () => tDrumsAsked() && !tSetSong() && !trec(S.song).done[1];  // the Drums step's tap-in, after the names (Andy 21:34)
// ---------- Learn (Andy 04:42-04:43): Quick check + Train in one step. A checklist line comes PRE-TICKED when the app is
// sure of it: The One / Intro / Pickup / tempo / key when the song doesn't ask (the scoreboard's 8 of the last 10 songs of
// that kind, spot checks always ask), parts and fills when that finder is quiet for the kind, loops when the song is sure.
const LEARN_LINES = { 0: ['one', 'intro', 'count', 'key'],  /* no Pickup line any more (Andy 2026-12-15 05:22) */ 2: ['starts', 'names', 'loops', 'fills'], 3: ['loops', 'fills'] };  /* Parts holds the fills lines now */
function quietRow(x, mk) { const T = S.tuning; if (!T || !T.rows || typeof kindOf !== 'function') return false; const k = kindOf(x), r = T.rows.find((q) => q.kind === k && q.marker === mk); return !!(r && r.quiet); }
function learnSure(rel, k) { const x = typeof trayOf === 'function' ? trayOf(rel) : null; if (!x || x.st !== 'done') return false;
  const tp = (typeof openTopics === 'function' && openTopics(x)) || [];
  if (k === 'one') return !tp.includes('drop'); if (k === 'intro') return !tp.includes('intro'); if (k === 'pickup') return !tp.includes('pickup');
  if (k === 'count') return !tp.some((t) => ['tempo', 'meter', 'restart'].includes(t)); if (k === 'key') return !tp.includes('key');
  if (k === 'starts' || k === 'names') return !tp.includes('section') && quietRow(x, 'parts');
  if (k === 'fills') return !x.fills_open && quietRow(x, 'fills');
  if (k === 'loops') return true;  // loop1/loop2 are gone (Andy 05:16); part loops are his own, nothing to check
  return false; }
function learnOpen(rel) { const x = typeof trayOf === 'function' ? trayOf(rel) : null, only3 = !!(x && x.reviewed && (x.fills_open || x.loops_open)); let n = 0;
  for (const k of only3 ? LEARN_LINES[3] : LEARN_LINES[0].concat(LEARN_LINES[2])) if (!learnSure(rel, k)) n++; return n; }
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
function trec(rel) { const r = (S.train && S.train.songs && S.train.songs[rel]) || { step: 0, done: [] }; while (r.done.length < 7) r.done.push(false); return r; }
function trecSet(rel, x) { if (!S.train) S.train = { songs: {} }; S.train.songs[rel] = Object.assign(trec(rel), x); }
async function trainLoad() { if (S.folder == null) return; if (!S.tuning && typeof loadTuning === 'function') loadTuning(); try { S.train = await api('/api/train?prefix=' + encodeURIComponent(qPrefix())); } catch (x) { S.train = S.train || { songs: {} }; } if (typeof procRender === 'function') procRender(true); }

// ---------- the song list: unsure songs + the ones he added, taking turns across kinds of song, least sure first ----------
function trainRows(lib, sub = S.tsub) {
  const T = (S.train && S.train.songs) || {}, open = sub === 'open';
  if (sub === 'bulk') { const B = S.bulkSet || new Set(); return lib.filter((d) => B.has(d.rel)); }  // Andy 06:32: Confirm tab = songs passed with Confirm all
  const laneLeft = (d) => !!(d.locked && (d.lanes_left || []).length);  // Andy 21:37: set songs come back for the new Drums / Chords / Vocals steps only
  const pick = lib.filter((d) => { const r = T[d.rel] || {}; if (open) return !!r.left_open; if (r.left_open) return false; if (laneLeft(d)) return true; const x = trayOf(d.rel); if (r.confirmed_at && !(x && (x.fills_open || x.loops_open))) return false; return stepKeyOf(d.rel) === 'answer'; });  // Andy 2026-12-15: Check types, Fills, Loops fold in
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
function learnGroup(rel) { const T = (S.train && S.train.songs) || {}; if ((T[rel] || {}).left_open) return 'open'; if (S.bulkSet && S.bulkSet.has(rel)) return 'bulk'; return 'todo'; }
function trainNextAfter(cur) { if (typeof testsOnly === 'function' && testsOnly()) return testNextRel(cur);  // Tests: down the run's list (Andy 17:37)
  const lib = S.lib || [], rows = trainRows(lib, 'open').concat(typeof testFirst === 'function' ? testFirst(trainRows(lib, 'todo')) : trainRows(lib, 'todo')).map((d) => d.rel).filter((r) => r !== cur && (typeof testsKeep !== 'function' || testsKeep(r))); return rows[0] || null; }
function kindWords(x) { const o = x && x.opening, f = x && x.feel; return [typeof START_TYPES !== 'undefined' && START_TYPES[o] ? START_TYPES[o] : o, typeof FEELS !== 'undefined' && FEELS[f] ? FEELS[f] : f].filter(Boolean).join(' · ') || 'other'; }
// the 4 step dots + kind of song replace the Grid..Export columns while training (Andy 23:43)
function trainCell(x, k) {
  const c = STEPS.indexOf(k), r = trec(x.rel), i = c >= 0 && c < 4 ? TORDER[c] : c;
  if (c >= 0 && c < 4) { const done = r.done[i], cur = S.song === x.rel && S.tstep === i; return `<span class="sc tdot ${done ? 'ok' : ''} ${cur ? 'cur' : ''}" title="${TSTEPS[i][1]}: ${done ? 'done' : 'not yet'}">${done ? '●' : '○'}</span>`; }
  if (i === 4) { const n = TORDER.filter((j) => r.done[j]).length, N = TORDER.length; return `<span class="sc tkind" title="Trained: ${n} of ${N} steps done · ${esc(kindWords(x))}"><span class="ttr"><i style="width:${Math.round(100 * n / N)}%"></i></span><b>${n}/${N}</b> ${learnGroup(x.rel) === 'open' ? '<span class="tgtag open">open</span> ' : learnGroup(x.rel) === 'bulk' ? '<span class="tgtag">confirm all</span> ' : ''}${r.why ? `<span class="twhy">${esc(r.why)}</span> · ` : ''}${esc(kindWords(x))}</span>`; }
  return '<span class="sc"></span>';
}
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
  if (i === 0 && (k === 'one' ? e.drop != null : k === 'pickup' ? e.pickup_time !== undefined : k === 'intro' ? e.intro_time !== undefined : k === 'count' ? !!(e.double || e.half !== undefined || e.meter) : false)) return true;
  if (i === 2 && !!e.parts && (k === 'starts' || k === 'names')) return true;
  if ((i === 2 || i === 3) && (k === 'loops' ? !!e.loops : k === 'fills' ? !!(e.fills || e.fill) : false)) return true;
  return !!(i === 0 || i === 2 || i === 3) && (LEARN_LINES[i] || []).includes(k) && learnSure(S.song, k); }
function tpre(k) { const own = S.tchk && S.tchk[S.song] && S.tchk[S.song][k]; return own == null && (LEARN_LINES[S.tstep || 0] || []).includes(k) && learnSure(S.song, k); }
function ttick(k) { if (!S.song) return; ((S.tchk = S.tchk || {})[S.song] = S.tchk[S.song] || {})[k] = true; trainPanel(); }
function stepItems(i) {
  const m = S.info ? M() : {}, gs = tGuessFlags(), G = (k) => gs.filter((f) => f.k === k).map((f) => ` <span class="tguess">app ${fmtT(f.t)}</span>`).join('');
  if (i === 0) return [['hear', 'Listen through the start'], ['one', `Groove · ${fmtT(m.drop != null ? m.drop : dropTime())}${G('drop')}`], ['intro', `Intro · ${introBeat() == null ? 'none' : fmtT(secAt(introBeat()))}${G('intro')}`], 
    ['count', 'Tempo, feel and count right (bars land on the 1s)'], ['key', `Key · ${esc((S.info && S.info.key) || 'none')}`]];
  if (i === 1) return [['hear', 'R: count-in, practice pass, then 2 bars record']].concat(DROWS()).concat([['tags', 'Kit + feel']]);
  const mk = S.info ? M() : {}, fl = [...((mk.loops || []).length ? [['loops', `Part loops · ${mk.loops.length}`]] : []), ['fills', `Fills · ${(mk.fills || []).filter((f) => !f.removed).length}`]];
  if (i === 2) return (tRegionsOnly() ? [] : [['starts', `Part starts · ${partsNow().length} parts`], ['names', 'Part names']]).concat(fl);
  return [...((mk.loops || []).length ? [['loops', `Part loops · ${mk.loops.length}`]] : []), ['fills', `Fills · ${(mk.fills || []).filter((f) => !f.removed).length}`]];
}
function stepResult(i) { const m = S.info ? M() : {}; if (i === 0) return `Groove ${fmtT(m.drop != null ? m.drop : dropTime())}`; if (i === 1) { const t = (S.info && S.info.mark && S.info.mark.drum_tags) || {}; return (S.info && S.info.mark && S.info.mark.no_drums) ? 'No drums' : t.backbeat ? `2 & 4: ${t.backbeat}` : 'groove saved'; } if (i === 2) return `${partsNow().length} parts`; return ''; }
function drumsPanel() {
  const g = S.tgroove || {}, L = (S.train && S.train.lists) || { other: [], kit: [], feel: [] }, src = (S.train && S.train.sources) || [];
  const opt = (a, v) => a.map((x) => `<option ${x === v ? 'selected' : ''}>${esc(x)}</option>`).join('');
  return `<div class="tctl"><label>Starting guess<select class="sel" data-tg="source">${src.map((s) => `<option value="${s.id}" ${s.id === (S.tsrc || 'adtof') ? 'selected' : ''} ${s.ok ? '' : 'disabled'}>${esc(s.label)}${s.ok ? '' : ' (not here yet)'}</option>`).join('')}</select></label>
    <label>4 is<select class="sel" data-tg="bb" title="What plays on 2 and 4 besides the snare (key 4)">${opt(['Clap'].concat((L.other || []).filter((x) => x !== 'Clap')), bbName())}</select></label>
    <label>Kit<select class="sel" data-tg="kit"><option value="">pick…</option>${opt(L.kit, g.kit)}</select></label>
    <label>Feel<select class="sel" data-tg="feel"><option value="">pick…</option>${opt(L.feel, (g.feel || [])[0])}</select></label>
    <label>Note<input class="sel" data-tg="note" value="${esc(g.note || '')}" placeholder="anything odd about the groove"></label>
    <div class="tbtns"><button class="tb go" data-ta="take" title="Play the groove in: 1 count-in bar, a 2-bar practice pass, then 2 bars recorded (R)">● Record (R)</button><button class="tb" data-ta="loopprev" title="Move the loop a bar earlier">◀ bar</button><button class="tb" data-ta="loopnext" title="Move the loop a bar later">bar ▶</button><button class="tb" data-ta="useguess" title="Copy the app's guess into the rows again (the grid starts with it)">Use guess</button><button class="tb" data-ta="nodrums" title="This song has no drums: skip this step">No drums</button></div>
    <div class="tfoot"><span class="tq" tabindex="0" data-tip="R plays it in: 1 count-in bar, 2 bars to practise, then 2 bars recorded on 1 kick · 2 snare · 3 hats · 4 the sound on 2 and 4. Hits snap to the grid; your real timing is kept. Fix one hit: click a box (or pick a step, then 1-4) · double-click: accent · drag along a row: paint · Shift+drag: select, right-click for triplets">?</span><span class="tkeys">How to play it in</span></div></div>`;
}
/* Andy 09:02-09:15 Dec 15 (Learn panel grill): one step at a time under a row of big rings joined by a line. Each ring holds
   the app's score for that step in % (how often it was right on your last answers), names under; done = green ✓, this
   step = orange, to come = grey. Click a ring to go to that step (the current one opens its score per kind of song).
   Each checklist line keeps its how-to behind a ? (hover). The step's question and its button (Next / Set this song)
   sit in the song bar above the waveform. */
const TQUESTION = { 0: 'Are Groove, Intro, tempo and key right?', 2: 'Are the parts and fills right?', 1: 'Are the drum grooves right?', 4: 'Are the chords right?', 5: 'Are the voices right?' };
const THINT = {
  hear: 'Space plays. [ ] app guesses, \\ takes one, G hides them.',
  one: '1 = Groove at the play line. Right-click = set the Groove / Intro. Drag the flag; ⌥← → nudges.',
  intro: '` = Intro at the highlight or play line. Right-click it > Put the Intro on a 1.',
  count: 'Tempo button = feel grid. ⌘⇧← → shifts the 1 by a beat from the selected flag (none = whole song).',
  key: 'Key button = pick another key.',
  starts: 'Highlight + 2-8 names a part; press again to move its start. Drag the colour line to adjust. S splits, ⇧Delete joins.',
  names: 'Double-click a part, then a number renames it. Delete blanks it.',
  fills: 'F = fill on the highlight (or play line to next 1). Pick a fill: F re-sets, Delete removes.',
  loops: 'Your part loops. Pick to hear; Delete removes.',
  tags: 'Pick the kit and the feel below.',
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
  const tip = st === 'lock' ? `${l}: finish ${TSTEPS[TORDER[Math.max(0, pos - 1)]][1]} first` : `${l}: ${st === 'done' ? 'done · click to go back to it' : st === 'cur' ? `${Math.round(p * 100)}% of the lines ticked · click for how sure the app is on each kind of song` : 'click to go to this step'}`;
  const ring = st === 'lock' ? `<circle cx="23" cy="23" r="${R}" fill="none" stroke="#3a3a3a" stroke-width="3" stroke-dasharray="3 3"/>${TLOCK}`
    : `<circle cx="23" cy="23" r="${R}" fill="none" stroke="#444" stroke-width="3"/>${p > 0 ? `<circle cx="23" cy="23" r="${R}" fill="none" stroke="${col}" stroke-width="3" stroke-linecap="round" stroke-dasharray="${(C * Math.min(p, 1)).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 23 23)"/>` : ''}${(TICON[i] || '').replace(/C/g, col)}`;
  return `<button class="tring ${st}" data-tring="${i}" ${st === 'lock' ? 'aria-disabled="true"' : ''} title="${tip}" aria-label="Step ${pos + 1} ${l}${st === 'done' ? ', done' : st === 'cur' ? ', current' : st === 'lock' ? ', locked' : ''}"><svg width="46" height="46" viewBox="0 0 46 46" aria-hidden="true">${ring}</svg><span class="trn">${l}</span></button>`; }
function tRings(si, r) { if (!r) return '';  /* no song open: no step rings (they'd all show locked) */ const steps = TORDER.filter((i) => !tSkip(i)); let h = '';
  steps.forEach((i, pos) => { const prevDone = pos === 0 || (r && r.done[steps[pos - 1]]);
    const st = r && i === si ? 'cur' : r && r.done[i] ? 'done' : prevDone && r ? 'later' : 'lock';
    if (pos) h += `<span class="trl ${r && r.done[steps[pos - 1]] ? 'ok' : ''}"></span>`; h += tRing(i, pos, st); });
  const open = r && (S.psOpen || {})[si] && typeof tuneRowsHtml === 'function' && typeof PMARKERS !== 'undefined' && PMARKERS[si];
  return `<div class="trings">${h}</div>${open ? (S.tuning ? `<div class="tuning psrows">${tuneRowsHtml(si === 2 ? PMARKERS[2].concat('fills') : PMARKERS[si])}</div>` : (loadTuning(), '<div class="trsub">Loading…</div>')) : ''}`; }
function tLine([k, txt]) { const hint = THINT[k] || (TROWS.some(([q]) => q === k) ? 'R plays it in; click a box to fix a hit.' : '');
  return `<div class="titem ${tchk(k) ? 'ok' : ''} ${tpre(k) ? 'pre' : ''}" data-tk="${k}" role="checkbox" aria-checked="${!!tchk(k)}" title="${tpre(k) ? 'Pre-ticked: the app has been right on songs like this. Untick it to check it yourself.' : 'Click to tick it (already right) or untick it'}"><span class="tbox">${tchk(k) ? '✓' : ''}</span><span class="ttx">${txt}</span>${hint ? `<span class="tq" tabindex="0" data-tip="${esc(hint)}" aria-label="How: ${esc(hint)}">?</span>` : ''}</div>`; }
// the step's question + Next / Set this song in the song bar (Andy 09:03-09:04 Dec 15)
function tBar() { const mid = $('#sbmid'); let el = $('#tqbar'); const on = tSong() && S.song && S.info && S.infoRel === S.song;
  if (!on) { if (el) el.remove(); return; } if (!mid) return;
  if (!el) { el = document.createElement('span'); el.id = 'tqbar'; mid.prepend(el); el.addEventListener('click', (e) => { const b = e.target.closest('[data-ta]'); if (!b) return; if (b.dataset.ta === 'next') trainEnter(true); else trainConfirm(); }); }
  const si = S.tstep || 0, last = tNext(si) == null, q = tRegionsOnly() ? 'Are the fills right?' : (TQUESTION[si] || 'Is this step right?');
  const h = `<span class="tqq">${q}</span><button class="tb go" data-ta="${last ? 'confirm' : 'next'}" title="${last ? 'Set this song: saves everything you set, closes the padlock, teaches the app, opens the next song (Enter)' : 'Next step (Enter)'}">${last ? 'Set this song' : 'Next'} ↵</button>`;
  if (el.innerHTML !== h) el.innerHTML = h; }
// audit Dec 15: the sureness rows opened under the fold of a short Learn panel (behind Next), so the click looked dead
function tShowRows(n = 0) { const e = document.querySelector('#trainpanel .psrows'); if (!e || !e.textContent.trim()) { if (n < 10 && (S.psOpen || {})[S.tstep || 0]) setTimeout(() => tShowRows(n + 1), 150); return; } e.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
function trainPanel() {
  if (!trainOn()) { tBar(); return; } const p = tpanelEl(), rel = S.song, ok = !!(S.info && S.infoRel === rel), r = trec(rel); tBar();
  if (!rel || !ok) { p.dataset.h = ''; p.innerHTML = `${tRings(null, null)}<div class="thint tempty">${rel ? 'Opening ' + esc(rel.split('/').pop().replace(/\.[^.]+$/, '')) + '…' : 'No song open.'}</div>`; return; }
  if (!tScanned(rel)) { p.dataset.h = ''; p.innerHTML = `${tRings(null, null)}<div class="thint tempty">${stepKeyOf(rel) === 'problems' ? 'This song failed its scan, so there is nothing to check yet. It is in Problems.' : 'This song hasn\'t been scanned yet, so the app has nothing to ask about it. Scan it in Listen first.'}</div>`; return; }
  const si = S.tstep || 0;
  const body = `${stepItems(si).map(tLine).join('')}${si === 1 ? drumsPanel() : ''}${si === 2 && !tRegionsOnly() ? '<div class="tbtns"><button class="tb" data-ta="jointiny" title="Join every part shorter than 2 bars into the part before (⌘Z undoes)">Join tiny parts</button></div>' : ''}`;
  const h = `${tRings(si, r)}<div class="tbodyp">${body}</div>
    <div class="tfoot"><button class="tlink" data-ta="leave" title="Keep your answers and come back later (O)">Leave open</button><span class="tq" tabindex="0" data-tip="${esc(TKEYS)}" aria-label="Keys: ${esc(TKEYS)}">?</span><span class="tkeys">Keys</span></div>`;
  /* audit Dec 15: updateHdr runs on every drawn frame, so while a loop played this panel was rebuilt ~60 times a second:
     a click on a step ring or a line pressed on one button and let go on its replacement, so nothing happened */
  if (p.dataset.h !== h) { p.dataset.h = h; p.innerHTML = h; }
}
async function trainPanelClick(e) {
  const ps = e.target.closest('[data-psure]'); if (ps) { const i = ps.dataset.psure; S.psOpen = Object.assign({}, S.psOpen, { [i]: !(S.psOpen || {})[i] }); if (!S.tuning && typeof loadTuning === 'function') loadTuning(); return trainPanel(); }
  if (e.target.closest('.tuning')) { await tuneClick(e); return trainPanel(); }
  const ck = e.target.closest('[data-tk]'); if (ck) { const k = ck.dataset.tk, v = !tchk(k); ((S.tchk = S.tchk || {})[S.song] = S.tchk[S.song] || {})[k] = v; return trainPanel(); }
  const s = e.target.closest('[data-tstep]'); if (s) return trainGo(+s.dataset.tstep);
  const rg = e.target.closest('[data-tring]'); if (rg) { const i = +rg.dataset.tring; if (!S.song || !S.info) return; if (rg.classList.contains('lock')) return toast(rg.title, 1800); if (i === (S.tstep || 0)) { S.psOpen = Object.assign({}, S.psOpen, { [i]: !(S.psOpen || {})[i] }); if (!S.tuning && typeof loadTuning === 'function') loadTuning(); trainPanel(); return tShowRows(); } return trainGo(i); }
  const a = e.target.closest('[data-ta]'); if (!a) return; const k = a.dataset.ta, g = S.tgroove;
  if (k === 'opennext') { const nx = trainNextAfter(null); if (nx) openSong(nx, false, true); else toast('No songs to learn in this folder.', 3000); return; }
  if (k === 'jointiny') return tJoinTiny();
  if (k === 'next') return trainEnter(true); if (k === 'confirm') return trainConfirm(); if (k === 'leave') return trainLeave();
  if (k === 'loopprev' || k === 'loopnext') { g.start_bar = (g.start_bar || 0) + (k === 'loopnext' ? 1 : -1); S.tgDirty = true; tZoom(1); tDrumGuess(); return trainPanel(); }
  if (k === 'useguess') { if (!S.tgGuess) return toast('No guess from this source for this song.'); undoGroove(); for (const [r] of TROWS) g.rows[r] = S.tgGuess[r].slice(); S.tgDirty = true; renderDrums(); TROWS.forEach(([r]) => ttick(r)); return; }
  if (k === 'take') return tRecTake();
  if (k === 'nodrums') { if (!confirm('No drums? Skips the Drums step and tags the song No drums.')) return; try { await api('/api/train/nodrums', { rel: S.song, on: true }); S.info.mark.no_drums = true; S.info.mark.drum_tags = { backbeat: 'No drums' }; } catch (x) { return toast(x.message); } return trainEnter(); }
}
function trainPanelChange(e) { const t = e.target.closest('[data-tg]'); if (!t) return; const k = t.dataset.tg, g = S.tgroove;
  if (k === 'source') { S.tsrc = t.value; localStorage.setItem('stemapp.trainSrc', t.value); return tLoadGuess(S.song, true).then(() => { tDrumGuess(); draw(); if (typeof renderDrums === 'function') renderDrums(); }); }
  if (k === 'bb') { undoGroove(); const from = bbRow(); if (t.value === 'Clap') g.bb = 'Clap'; else { g.bb = null; g.other_name = t.value; } const to = bbRow(); if (from !== to) { g.rows[to] = g.rows[from].slice(); g.rows[from] = ['0'.repeat(16), '0'.repeat(16)]; } S.tgDirty = true; ttick(to); renderDrums(); return trainPanel(); }
  if (k === 'feel') g.feel = t.value ? [t.value] : []; else g[k] = t.value || null; S.tgDirty = true; if (k === 'kit' || k === 'feel') ttick('tags'); if (k === 'other_name') ttick('other'); }

// ---------- steps ----------
async function trainGo(i) {
  if (!S.song || !S.info) return; i = [0, 1, 2, 4, 5].includes(+i) ? +i : i === 3 ? 2 : 0; if (S.tstep === 1 && i !== 1) await saveGroove();
  if (typeof RL !== 'undefined' && typeof railsOn === 'function' && railsOn() && RL.rel === S.song && RL.step !== i) { if (typeof stop === 'function') stop(); RL.step = i; RL.qs = [{ k: 'wait' }]; RL.i = 0; RL.review = null; if (typeof rlBar === 'function') rlBar(); }  // Enter while the next step loads must not act on the last step's questions
  S.tstep = i; trecSet(S.song, { step: i }); if (typeof scoreTop === 'function') scoreTop(); api('/api/train/step', { rel: S.song, step: i }).catch(() => {}); S.selRange = null;
  { const st = STEP_STEM[i]; S.clip = st !== 'ful' && tStemOk(st) ? st : 'ful'; S.mix = 'front'; renderStemCol(); if (i === 1 && !S.click) toggleClick(); }  // each step's stem up front
  if (LANE_STEP[i] && typeof stemBarLoad === 'function') await stemBarLoad(LANE_STEP[i]).catch(() => {});
  if (i !== 0) await tRedo(); tZoom(i); trainPanel(); renderTray(); tNeedDrums(S.song);  // the list's key sees the Step cells: no full rebuild (audit Dec 15)
}
// Andy 02:03 Dec 15: "make the analysation adjust as we go through steps so the ones that depend on the previous step get
// fixed". Moving on from a step works out again every guess a later step leans on, from his answers so far:
// Start (The One, Intro, Pickup) -> the parts guess (the app's own parts are replaced while he hasn't set any), the
// drum loop's start (where the drums come in after his One) and the drum guess; Parts -> loop1/loop2 and the fills.
// Nothing is saved until he moves on or Confirms, as before.
function tSig() { if (!S.info || !S.warp) return null; const m = M(); return JSON.stringify([+secAt(0).toFixed(3), m.intro_time != null && m.intro !== 'none' && m.intro !== 'pickup' ? +(+m.intro_time).toFixed(3) : null, m.pickup_time != null ? +(+m.pickup_time).toFixed(3) : null, partsNow().map((p) => [+(+p.b).toFixed(2), p.name])]); }
async function tRedo() { const rel = S.song, sig = tSig(); if (!rel || sig == null || sig === S.tRedoSig) return; const was = S.tRedoSig; S.tRedoSig = sig; if (was == null) return;  // first look at the song: nothing to redo
  const m = M(), mine = !!((S.info.mark || {}).parts_by_andy || partsNow().some((p) => p.by === 'andy')),  /* moving the Groove shifts the app's own parts in the edit: still the app's */ body = { rel, drop: secAt(0), intro: m.intro_time != null && m.intro !== 'none' && m.intro !== 'pickup' ? +m.intro_time : null, pickup: m.pickup_time != null ? +m.pickup_time : null, parts: mine ? partsNow().map((p) => ({ b: p.b, t: secAt(p.b), name: p.name })) : [] };
  toast('Updating guesses…', 1500); let r; try { r = await api('/api/train/redo', body); } catch (x) { return toast('Guesses not updated: ' + x.message, 2500); } if (S.song !== rel) return;
  const said = [];
  if (r.parts) { S.tg = S.tg || { marks: {}, lab: {} }; S.tg.marks = Object.assign({}, S.tg.marks || {}, { parts: r.parts }); if (!mine && S.info.mark) { S.info.mark.parts = r.parts.map((p) => ({ b: p.b, name: p.name })); if (S.edit) delete S.edit.parts; said.push('parts'); } }
  S.pred = Object.assign({}, S.pred && S.pred.rel === rel ? S.pred : {}, { rel }, r.fills ? { fills: r.fills } : {}); said.push('fills');
  const g = S.tgroove; if (g && g.auto_start && (!S.tgAuto || JSON.stringify(TROWS.map(([q]) => g.rows[q])) === S.tgAuto || TROWS.every(([q]) => (g.rows[q] || []).every((b) => !/[12]/.test(b))))) { g.start_bar = null; said.push('drum loop'); }
  tDrumGuess(); S.tRedoSig = tSig(); draw(); toast('Updated from your answers: ' + said.join(', '), 2200); }
async function trainEnter(btn) { if (!S.song) return; const i = S.tstep || 0;
  /* Andy 08:51 Dec 15: the Next step button never moves to another song: if the steps left changed since the panel was drawn, it just shows Confirm */
  if (LANE_STEP[i]) { const st = LANE_STEP[i], rel0 = S.song; try { const r = await api('/api/song/lane-commit', { rel: rel0, stem: st }); if (typeof sbPut === 'function') sbPut(st, rel0, r); } catch (y) { return toast('Not saved: ' + y.message, 3000); } }  // Andy 21:55: the step's drafts become his answers
  if (tNext(i) == null) { if (btn) { trainPanel(); return toast('Last step. Confirm when happy.', 2500); } return trainConfirm(); }
  if (i === 1 && tTapIn()) { if (!(await saveGroove())) return; }
  /* Andy 07:44 Dec 15: Enter saves this step's edits on the song (not a Confirm: no padlock, no scoring) */ if (S.dirty && !isLocked()) { const rel = S.song; if (!(await saveSong(true, false, false, true))) return; if (S.song !== rel) return; toast('Saved', 700); }
  const r = trec(S.song); r.done[i] = true; if (i === 2) r.done[3] = true; if (i === 1) { r.done[6] = true; api('/api/train/step', { rel: S.song, step: 6, done: true, at: i }).catch(() => {}); } trecSet(S.song, { done: r.done }); const n = tNext(i); api('/api/train/step', { rel: S.song, step: i, done: true, at: n }).catch(() => {});
  trainGo(n);
}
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
function tZoom(i) { if (!S.info || !S.warp) return; const bl = barLen(), dur = S.full && S.full.ab ? S.full.ab.duration : null, b0s = beatAt(0), b1s = dur ? beatAt(dur) : 64;
  if (i === 0) { const ib = introBeat(), first = Math.max(b0s, Math.min(ib ?? 0, tFirstSoundBeat()) - 1); zoomTo(first, Math.max(4 * bl + 2, 4 * bl - first + 1)); S.cursor = Math.min(ib ?? 0, 0); }
  else if (i === 1) { const L0 = tLoop0(); zoomTo(L0 - bl * 0.125, bl * 2.25); S.cursor = L0; S.selRange = [L0, L0 + 2 * bl]; }
  else { const f = Math.max(b0s, tFirstSoundBeat() - 1), l = Math.min(b1s, tLastSoundBeat() + 1); zoomTo(f, Math.max(4 * bl, l - f)); /* Andy 01:11 Dec 15: only where there is sound */ const ps = partsNow(); S.cursor = i === 2 ? (ps[0] ? ps[0].b : 0) : tFirstRegionBeat(); }
  draw(); updateHdr(); }
function tFirstSoundBeat() { const R = rowInfo[S.song]; if (R && R.pk) { const pk = miniPk(R), hop = R.hop || 0.1; let mx = 0; for (const v of pk) mx = Math.max(mx, v); const k = pk.findIndex((v) => v > mx * 0.12); if (k >= 0) return beatAt(k * hop); } return beatAt(0); }
function tLastSoundBeat() { const R = rowInfo[S.song], dur = S.full && S.full.ab ? S.full.ab.duration : null; if (R && R.pk) { const pk = miniPk(R), hop = R.hop || 0.1; let mx = 0; for (const v of pk) mx = Math.max(mx, v); for (let k = pk.length - 1; k >= 0; k--) if (pk[k] > mx * 0.12) return beatAt((k + 1) * hop); } return dur ? beatAt(dur) : 64; }
// Andy 01:11 Dec 15: S splits the part under the play line there (same name; numbers rename it); Shift+Delete joins the
// part under the play line (or the picked one) into the part before in one go; the Parts step has "Join tiny parts".
function tPartAt(b) { const ps = partsNow(); let k = -1; ps.forEach((p, j) => { if (p.b <= b + 0.01) k = j; }); return k; }
function tSplit() { if (isLocked()) return toast(VER_MSG, 3000); const at = S.playing && S.playBeat != null ? Math.round(S.playBeat) : S.cursor; if (at == null) return toast('Click the waveform, then S splits there.');
  const b = S.playing ? at : snapGrid(at), ps = partsNow(); if (ps.some((p) => Math.abs(p.b - b) < 0.01)) return toast('A part already starts here.', 1500);
  const k = tPartAt(b), nm = k >= 0 ? ps[k].name : 'Intro'; partUndo(); if (setParts(ps.concat([{ b, name: nm, by: 'andy' }]).sort((x, y) => x.b - y.b)) === false) return;
  S.sel = 'part'; S.selPart = partsNow().findIndex((p) => Math.abs(p.b - b) < 0.01); ttick('starts'); draw(); updateHdr(); toast(`Split at ${fmtBeat(b)}: press \` or 2-8 to name the new part`, 2000); }
function tJoin(k) { const ps = partsNow(), p = ps[k]; if (!p) return; if (Math.abs(p.b) < 0.01) return toast("Groove's part can't be joined.", 2000); if (isLocked()) return toast(VER_MSG, 3000);
  partUndo(); setParts(ps.filter((_, j) => j !== k)); S.sel = 'cursor'; S.selPart = null; ttick('starts'); draw(); updateHdr(); toast(`Removed ${p.name || 'blank'}: joined to the part before`, 1500); }
function tJoinTiny() { const ps = partsNow(), bl = barLen(), end = tLastSoundBeat(), tiny = [];
  ps.forEach((p, j) => { const nx = j < ps.length - 1 ? ps[j + 1].b : end; if (nx - p.b < 2 * bl - 0.01 && Math.abs(p.b) >= 0.01) tiny.push(j); });
  if (!tiny.length) return toast('No parts shorter than 2 bars.', 1500); if (isLocked()) return toast(VER_MSG, 3000);
  partUndo(); setParts(ps.filter((_, j) => !tiny.includes(j))); ttick('starts'); draw(); updateHdr(); trainPanel(); toast(`Joined ${tiny.length} tiny part${tiny.length > 1 ? 's' : ''} (under 2 bars) · ⌘Z undoes`, 2500); }
function tFirstRegionBeat() { const m = M(), bs = []; for (const l of m.loops || []) if (l && l.b != null) bs.push(+l.b); for (const k of ['secA', 'secB']) if (m[k]) bs.push(+m[k][0]); for (const f of m.fills || []) if (f && f.t && !f.removed) bs.push(beatAt(+f.t[0])); return bs.length ? Math.min(...bs) : 0; }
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
  const cur = { drop: m.drop != null ? +m.drop : dropTime(), intro: introBeat() == null ? null : secAt(introBeat()), pickup: m.pickup_time != null ? +m.pickup_time : null };
  const add = (k, t, by) => { if (t == null || !isFinite(t)) return; if (cur[k] != null && Math.abs(cur[k] - t) < 0.05) return; if (out.some((f) => f.k === k && Math.abs(f.t - t) < 0.05)) return; out.push({ k, t: +t, by }); };
  if (lab && lab.new != null) add('drop', +lab.new, 'new rule'); add('drop', mk.one, 'new rule'); add('intro', mk.intro, 'new rule');
  return out.sort((a, b) => a.t - b.t); }
// every dashed app guess on the song (markers + parts), for [ ] \ and the mouse (Andy 00:41-00:52 Dec 15: same in every step)
function tAllGuesses() { const out = tGuessFlags().slice();
  if (!S.tguessHide && S.tg && S.tg.marks && S.tg.marks.parts && S.warp) for (const p of S.tg.marks.parts) { const b = p.b != null ? +p.b : beatAt(+p.t); if (partsNow().some((q) => Math.abs(q.b - b) < 0.3)) continue; out.push({ k: 'part', t: secAt(b), b, name: p.name || 'Verse', by: 'new rule' }); }
  return out.sort((a, b) => a.t - b.t); }
const tGuessName = (f) => (f.k === 'part' ? 'app ' + f.name : 'app ' + { drop: 'Groove', intro: 'Intro', pickup: 'Pickup' }[f.k]);
function tHear(f) { S.tgCur = f; play(null, Math.max(0, f.t - 2)); if (f.k !== 'part') ttick(f.k === 'drop' ? 'one' : f.k); toast(`${tGuessName(f)} · ${fmtT(f.t)} (\\ takes it)`, 1600); draw(); }
function tStepGuess(d) { const gs = tAllGuesses(); if (!gs.length) return toast(S.tguessHide ? 'Guesses hidden (G shows).' : 'No app guesses on this song.', 1800);
  const c = S.tgCur ? S.tgCur.t : (S.cursor != null ? secAt(S.cursor) : -1); let f = d > 0 ? gs.find((g) => g.t > c + 0.01) : gs.slice().reverse().find((g) => g.t < c - 0.01); if (!f) f = d > 0 ? gs[0] : gs[gs.length - 1]; tHear(f); }
function tTakeCur() { const gs = tAllGuesses(), f = S.tgCur && gs.find((g) => g.k === S.tgCur.k && Math.abs(g.t - S.tgCur.t) < 0.01); if (!f) return toast('Pick a guess first ([ ] or a dashed flag).', 2500); S.tgCur = null; tTake(f); toast(`Took ${tGuessName(f)}`, 1500); }
function tTake(f) { if (!f || isLocked()) return isLocked() && toast(VER_MSG, 3000);
  if (f.k === 'drop') {  /* Andy 01:52 Dec 15: same as the app's Set Groove: a warp marker at that spot becomes the Groove (its black flag shows at once); parts stay put */
    const t = +f.t, b = Math.round(beatAt(t) * 1000) / 1000; let k = S.warp.findIndex((m) => Math.abs(m[1] - t) < 0.002);
    if (k < 0) { S.warp = S.warp.concat([[b, t]]).sort((a, c) => a[0] - c[0]); k = S.warp.findIndex((m) => m[1] === t); }
    if (S.warp[k][0] !== 0) set111(k); else { S.edit.drop = t; S.edit.markers = true; S.dirty = true; }
    S.cursor = 0; S.sel = 'w' + S.warp.findIndex((m) => m[0] === 0); draw(); updateHdr(); trainPanel(); ttick('one'); }
  else if (f.k === 'pickup') { S.edit.pickup_time = +f.t.toFixed(4); S.dirty = true; ttick('pickup'); }
  else if (f.k === 'intro') { const b = f.exact ? Math.round(beatAt(f.t) * 1000) / 1000 : Math.round(beatAt(f.t) * 2) / 2;  // Andy 02:45 Dec 15: beat or &, ⌥ = exact
    const b0 = Math.abs(b) < 0.01 ? 0 : b, ps = partsNow().filter((p) => p.name !== 'Intro' && Math.abs(p.b - b0) >= 0.01); setParts([{ b: b0, name: 'Intro', by: 'andy' }].concat(ps)); ttick('intro'); }
  else if (f.k === 'part') { const ps = partsNow().filter((p) => Math.abs(p.b - f.b) >= 0.3); setParts(ps.concat([{ b: f.b, name: f.name, by: 'andy' }]).sort((a, c) => a.b - c.b)); ttick('starts'); }
  draw(); updateHdr(); trainPanel(); }
function trainDraw() {
  if (!tSong() || !S.info || !S.warp) return; const cv = $('#cv'); if (!cv) return; const g = cv.getContext('2d'), W = cv.clientWidth, H = cv.clientHeight;
  tGuessFlags().forEach((f) => { const on = S.tgCur && S.tgCur.k === f.k && Math.abs(S.tgCur.t - f.t) < 0.01; const x = Math.round(beatToX(beatAt(f.t), W)) + .5; if (x < 0 || x > W) return; const c = LABC[f.k] || '#fff';
    g.save(); g.strokeStyle = c; g.lineWidth = on ? 3 : 2; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x, 24); g.lineTo(x, H); g.stroke(); g.setLineDash([]);
    g.fillStyle = 'rgba(0,0,0,.55)'; g.fillRect(x + 2, 26, 64, 14); g.strokeStyle = c; g.setLineDash([3, 3]); g.strokeRect(x + 2.5, 26.5, 63, 13); g.setLineDash([]); g.fillStyle = '#fff'; g.font = '10px sans-serif'; g.fillText(`app ${{ drop: 'Groove', intro: 'Intro', pickup: 'Pickup' }[f.k]}`, x + 5, 37); g.restore(); });
  if (!S.tguessHide && S.tg && S.tg.marks && S.tg.marks.parts) for (const p of S.tg.marks.parts) { const b = p.b != null ? +p.b : beatAt(+p.t); if (partsNow().some((q) => Math.abs(q.b - b) < 0.3)) continue; const x = Math.round(beatToX(b, W)) + .5;
    g.save(); g.strokeStyle = '#e6e6e6'; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); g.setLineDash([]); g.fillStyle = '#e6e6e6'; g.font = '10px sans-serif'; g.fillText('app: ' + (p.name || 'part'), x + 3, 12); g.restore(); }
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
  if (isLocked()) return toast(VER_MSG, 3000);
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
function tRecTake() { if (!S.tgroove || !S.warp || !S.full) return; if (isLocked()) return toast(VER_MSG, 3000);
  const b0 = tLoop0(), L = [secAt(b0), secAt(b0 + 2 * barLen())]; if (!(L[1] > L[0])) return;
  if (!S.click) toggleClick(); S.ttake = { b0, L, pass: -1, taps: [] }; S.tdSel = null; S.tdColQ = null;
  const c = secAt(b0 - barLen()); play('ful', Math.max(0, c), L, c < 0 ? -c : 0); renderDrums(); cancelAnimationFrame(S.ttakeRaf); tTakeLoop(); }
function tTakeLoop() { const tk = S.ttake; if (!tk) return; if (!S.playing || S.tstep !== 1) { S.ttake = null; if (typeof showLock === 'function') showLock(); return renderDrums(); }
  const now = tTakeNow(), p = Math.min(now.pass, 2);
  if (p !== tk.pass) { tk.pass = p;
    if (p === 1) { undoGroove(); for (const [r] of DROWS()) S.tgroove.rows[r] = ['0'.repeat(16), '0'.repeat(16)]; for (const t of tk.early || []) tPut(t[0], t[1]); }
    if (p === 2 && !tk.taps.length) { if (S.tgUndo && S.tgUndo.length) S.tgroove = JSON.parse(S.tgUndo.pop()); toast('Nothing played; rows unchanged. R to retry.', 2400); }  /* installer 07:25: an empty take saves nothing */
    else if (p === 2) { S.tgroove.taps = tk.taps.map(([r, b]) => [r, +b.toFixed(3)]); S.tgDirty = true; S.tgAuto = null; DROWS().forEach(([r]) => ttick(r)); ttick('hear'); toast(tk.taps.length ? `Take kept: ${tk.taps.length} hits. R retakes.` : 'Nothing played. R to retry.', 2200); }
    renderDrums(); }
  if (p === 2 && !tk.done) { S.ttake = Object.assign(tk, { done: true }); if (typeof showLock === 'function') showLock(); }  /* installer 07:32: the padlock must show the song's real state after a take */
  S.ttakeRaf = requestAnimationFrame(tTakeLoop); }
function tPut(r, b) { const c = tSnap(b), a = S.tgroove.rows[r], s = a[c.bar]; a[c.bar] = s.slice(0, c.i) + '1' + s.slice(c.i + 1); }
function tTap(n) { tapTick(n); const tk = S.ttake; if (!tk || tk.done || !S.playing) return; const r = { 1: 'kick', 2: 'snare', 3: 'hat', 4: bbRow() }[n], now = tTakeNow();
  const early = now.pass === 0 && now.left != null && (now.left / (((S.playLU || tk.L)[1] - (S.playLU || tk.L)[0]) / 8)) < 0.125;  // a hit just before the take's first 1 counts as that 1
  if (now.pass === 1 || early) { const b = early ? now.b - 8 : now.b; tk.taps.push([r, b]); if (early) (tk.early = tk.early || []).push([r, b]); else { tPut(r, b); renderDrums(); } } }

// ---------- keys (only while training, with the song framed) ----------
addEventListener('keydown', (e) => {
  if (typeof S === 'undefined' || !tSong() || !S.song || !S.info || S.libActive || S.leave || S.pv || e.target.matches('input,select,textarea') || ($('#overlay') && $('#overlay').style.display === 'flex')) return;
  const k = e.key, stop = () => { e.preventDefault(); e.stopImmediatePropagation(); };
  if (k === 'Enter' && !e.metaKey && !e.ctrlKey && !e.altKey) { stop(); if (e.shiftKey) trainGo(tPrev(S.tstep || 0)); else trainEnter(); return; }
  if ((k === 'g' || k === 'G') && !e.metaKey && !e.ctrlKey && !e.altKey) { stop(); S.tguessHide = !S.tguessHide; toast(S.tguessHide ? "App guesses hidden (G shows them)" : "Guesses shown (G hides)", 1800); draw(); trainPanel(); return; }
  if (S.tstep === 1 && (e.metaKey || e.ctrlKey) && !e.shiftKey && (k === 'z' || k === 'Z') && S.tgUndo && S.tgUndo.length) { stop(); (S.tgRedo = S.tgRedo || []).push(JSON.stringify(S.tgroove)); S.tgroove = JSON.parse(S.tgUndo.pop()); S.tgDirty = true; renderDrums(); return; }
  if (S.tstep === 1 && (e.metaKey || e.ctrlKey) && e.shiftKey && (k === 'z' || k === 'Z') && S.tgRedo && S.tgRedo.length) { stop(); S.tgUndo.push(JSON.stringify(S.tgroove)); S.tgroove = JSON.parse(S.tgRedo.pop()); S.tgDirty = true; renderDrums(); return; }  // Andy 01:02: Cmd+Shift+Z redo
  if (S.tstep === 1 && S.tgroove && !e.metaKey && !e.ctrlKey && !e.altKey && !e.shiftKey && (k === 'r' || k === 'R')) { stop(); return tRecTake(); }
  if (S.tstep === 1 && S.tgroove && S.ttake && !S.ttake.done && !e.metaKey && !e.ctrlKey && !e.altKey && /^Digit[1-4]$/.test(e.code)) { stop(); if (!e.repeat) tTap(+e.code.slice(5)); return; }
  if (S.tstep === 1 && S.tgroove && !e.metaKey && !e.ctrlKey) {  // Andy 00:18: pick a step, then 1 kick, 2 snare, 3 clap, 4 other (5 hat); again = off; ← → move the step
    const ROWK = { 1: 'kick', 2: 'snare', 3: 'hat', 4: bbRow() }, cells = tCells(), dk = /^Digit[1-4]$/.test(e.code) ? e.code.slice(5) : null;  /* Andy 07:05: 1 kick 2 snare 3 hats 4 the 2-and-4 sound */
    if (e.altKey && dk) { stop(); if (isLocked()) return toast(VER_MSG, 3000);  // Andy 01:02: Option+1-5 = accent on that row
      const tgt = S.tdSel ? cells.filter((c) => c.q >= S.tdSel[0] && c.q <= S.tdSel[1]) : cells.filter((c) => S.tdColQ && c.q === S.tdColQ[0] && c.p === S.tdColQ[1]);
      if (!tgt.length) return toast('Click a step first, then ⌥1-4 accents it.', 2500);
      undoGroove(); const r = ROWK[dk], acc = tgt.every((c) => cellV(r, c) === '2'); for (const c of tgt) cellSet(r, c, acc ? '1' : '2'); ttick(r); renderDrums(); return; }
    if (e.altKey) { /* other Option keys: fall through to the app */ } else
    if (ROWK[k]) { stop(); if (isLocked()) return toast(VER_MSG, 3000); const tgt = S.tdSel ? cells.filter((c) => c.q >= S.tdSel[0] && c.q <= S.tdSel[1] && (!S.tdColQ || c.p === S.tdColQ[1] || S.tdSel[0] !== S.tdSel[1])) : cells.filter((c) => S.tdColQ && c.q === S.tdColQ[0] && c.p === S.tdColQ[1]);
      if (!tgt.length) { tapTick(+k); if (!S.playing) toast('R plays it in. To fix one hit: click a step, then 1 kick · 2 snare · 3 hats · 4 ' + bbName() + '.', 3000); return; }
      undoGroove(); const r = ROWK[k], on = tgt.some((c) => cellV(r, c) === '0'); for (const c of tgt) cellSet(r, c, on ? '1' : '0'); ttick(r); renderDrums(); return; }
    if ((k === 'ArrowLeft' || k === 'ArrowRight') && !e.shiftKey && !e.altKey && S.tdColQ) { stop(); const i = cells.findIndex((c) => c.q === S.tdColQ[0] && c.p === S.tdColQ[1]), n = cells[(i + (k === 'ArrowRight' ? 1 : -1) + cells.length) % cells.length]; S.tdColQ = [n.q, n.p]; S.tdSel = null; renderDrums(); return; } }
  // Andy 00:41 Dec 15: number keys name parts as everywhere in the app; the Drums step is the only exception (its rows)
  if (S.tstep === 1 && /^[1-9]$/.test(k) && !e.metaKey && !e.ctrlKey && !e.altKey) { stop(); return; }
  const plain = !e.metaKey && !e.ctrlKey && !e.altKey;
  if (plain && !e.shiftKey && (k === ']' || k === '[')) { stop(); return tStepGuess(k === ']' ? 1 : -1); }  // Andy 00:42: [ ] hear the app's guesses
  if (plain && !e.shiftKey && k === '\\') { stop(); return tTakeCur(); }
  if (plain && !e.shiftKey && (k === 'o' || k === 'O')) { stop(); return trainLeave(); }
  if (plain && !e.shiftKey && (k === 's' || k === 'S')) { stop(); return tSplit(); }
  if (plain && e.shiftKey && (k === 'Delete' || k === 'Backspace')) { stop(); const j = S.sel === 'part' && S.selPart != null ? S.selPart : tPartAt(S.playing && S.playBeat != null ? S.playBeat : S.cursor ?? -1); if (j < 0) return toast('Pick a part first.', 2000); return tJoin(j); }  // Andy 00:44: O = Leave open, Cmd+Enter = Confirm now
  if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && k === 'Enter') { stop(); return trainConfirm(); }
  if ((e.metaKey || e.ctrlKey) && e.shiftKey && (k === 'ArrowLeft' || k === 'ArrowRight')) { stop(); return lineUpOne(k === 'ArrowRight' ? 1 : -1, false); }  // Andy 00:54
  if (e.altKey && !e.metaKey && !e.ctrlKey && (k === 'ArrowLeft' || k === 'ArrowRight') && (S.sel === 'drop' || S.sel === 'pickup' || S.sel === 'intro')) { stop(); return lineUpOne(k === 'ArrowRight' ? 1 : -1, true); }
}, true);
// Line up the 1 (Andy 23:18-23:19, keys 00:54 Dec 15): Cmd+Shift+arrows move the bar lines a beat FROM THE SELECTED FLAG onward
// (none = whole song), kept as his "1 moved" answer (the Restart). Option+arrows nudge a selected The One / Pickup a little (10 ms).
async function lineUpOne(d, fine) {
  if (isLocked()) return toast(VER_MSG, 3000);
  const m = M(), sel = S.sel === 'pickup' ? 'pickup' : S.sel === 'intro' || S.sel === 'part' && (partsNow()[S.selPart] || {}).name === 'Intro' ? 'intro' : S.sel === 'drop' ? 'drop' : null;
  if (fine) { if (sel === 'pickup' && m.pickup_time != null) { S.edit.pickup_time = +(+m.pickup_time + d * 0.01).toFixed(4); S.dirty = true; }
    else if (sel === 'intro' && m.intro_time != null) { S.edit.intro_time = +(+m.intro_time + d * 0.01).toFixed(4); S.edit.intro = 'downbeat'; S.dirty = true; }  // Andy 02:45 Dec 15: fine adjust
    else { S.edit.drop = +((m.drop != null ? +m.drop : dropTime()) + d * 0.01).toFixed(4); S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); S.cursor = 0; S.sel = 'drop'; }
    ttick('count'); draw(); updateHdr(); return; }
  const F = sel === 'intro' ? introBeat() : sel === 'drop' ? 0 : null, R = rstBeat();
  const base = R != null ? R : F != null ? F : Math.floor(beatAt(0)), nb = base + d, t = +secAt(nb).toFixed(4);
  try { await api('/api/song/restart', { rel: S.song, t }); S.info.mark.restarts = [t]; toast(`The 1 moved ${Math.abs(d) === 1 ? 'a beat' : Math.abs(d) + ' beats'} ${d > 0 ? 'later' : 'earlier'} from ${F != null ? 'the selected flag' : 'the start'} (saved as "1 moved")`, 2500); } catch (x) { return toast(x.message, 4000); }
  ttick('count'); draw(); updateHdr();
}

// ---------- hooks into the other screens (set once they have loaded) ----------
function trainInit() {
  S.tsrc = localStorage.getItem('stemapp.trainSrc') || 'adtof';
  // hooks into the other screens (hooks.js; train.js runs first, order 10)
  onAfter('renderTray', 'train', 10, () => trainAfterTray());
  onBefore('stepCell2', 'train', 10, (x, k) => (trainOn() && x ? { skip: true, value: trainCell(x, k) } : null));
  if (typeof stepCell === 'function') onBefore('stepCell', 'train', 10, (x, k, raw) => (trainOn() && x && !raw ? { skip: true, value: trainCell(x, k) } : null));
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
  S.tstep = trec(rel).step || 0; if (S.tstep === 3) S.tstep = 2; if (tSkip(S.tstep)) S.tstep = TORDER.find((j) => !tSkip(j)) ?? 0; S.tRedoSig = null; await tLoadGuess(rel); if (S.song !== rel) return; tPrepGroove(rel); tDrumGuess(); tNeedDrums(rel); S.tRedoSig = tSig();
  const lab = (S.tg && S.tg.lab && S.tg.lab.one) || null; // (Dec 15: only on a song he hasn't answered: Drift's old pick kept replacing his One) an imported lab pick (Andy 23:25) is already placed: one Enter keeps it
  if (lab && !isSet() && !trec(rel).done[0] && !(S.info.mark || {}).confirmed && !(S.info.mark || {}).reviewed_at && Math.abs(lab.t - ((S.info.mark || {}).drop ?? dropTime())) > 0.05 && !(S.edit && S.edit.drop != null)) { S.edit.drop = +lab.t; S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); S.sel = 'drop'; toast(`Your lab pick for the Groove is placed (${lab.t.toFixed(2)} s). Enter keeps it.`, 4000); }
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
  const flag = near(0) ? 'drop' : m.pickup_time != null && near(beatAt(+m.pickup_time)) ? 'pickup' : near(introBeat()) ? 'intro' : null;
  const k = flag ? -1 : S.warp.findIndex((q) => near(q[0])); if (!flag && k < 0) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (isLocked()) return toast(VER_MSG, 3000);
  cv.setPointerCapture(e.pointerId); const x0 = e.clientX; let moved = false;
  if (flag) { const fb = flag === 'drop' ? 0 : flag === 'pickup' ? beatAt(+m.pickup_time) : introBeat();
    const mv = (ev) => { if (Math.abs(ev.clientX - x0) < 3 && !moved) return; moved = true; S.tLine = { from: fb, to: fb + Math.round(xToBeat(ev.clientX) - xToBeat(x0)) }; draw(); };
    const up = () => { cv.removeEventListener('pointermove', mv); cv.removeEventListener('pointerup', up); const L = S.tLine; S.tLine = null; draw();
      if (!moved) return flag === 'drop' ? toast('Groove stays (⌘-drag to line up the 1)', 1500) : null; const d = L ? L.to - L.from : 0; if (!d) return;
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
document.addEventListener('contextmenu', (e) => { const r = e.target.closest && e.target.closest('#tray .lrow[data-rel]'); if (!r || e.target.closest('canvas.mini,input,button')) return; e.preventDefault(); const rel = r.dataset.rel, x = trec(rel);
  showCtx([[x.added || x.left_open ? 'Back into training' : 'Add to training', async () => { try { await api('/api/train/add', { rels: [rel], on: true }); trecSet(rel, { added: true, left_open: false, confirmed_at: null }); toast('Added to training (4 Train).'); listChanged(); renderTray(); } catch (y) { toast(y.message); } }],
    x.added ? ['Take out of training', async () => { try { await api('/api/train/add', { rels: [rel], on: false }); trecSet(rel, { added: false }); listChanged(); renderTray(); } catch (y) { toast(y.message); } }] : null,
    // Remove (was in the ⋯ menu; Andy 23:40 Dec 15): a picked song removes every picked song, any other just this one
    // Andy 08:09 Dec 16: Rescan from scratch, for this song or every picked song (set songs too; backed up, undo from the folder's right-click)
    null, [(n => `Rescan ${n > 1 ? n + ' songs' : 'this song'} from scratch…`)(S.ticked && S.ticked.has(rel) ? S.ticked.size : 1), () => rescanSongs(S.ticked && S.ticked.has(rel) ? [...S.ticked] : [rel])],
    [(n => `<span style="color:var(--bad)">Remove ${n > 1 ? n + ' songs' : 'this song'}…</span>`)(S.ticked && S.ticked.has(rel) ? S.ticked.size : 1), () => (typeof railsOn === 'function' && railsOn() && rel === S.song && !(S.ticked && S.ticked.has(rel)) ? rlSkip('remove') : removeSongs(S.ticked && S.ticked.has(rel) ? null : rel))]], e); }, true);  // the song being learned: Learn moves on after
// Andy 00:48 Dec 15: in the Start step a right-click anywhere on the waveform sets The One, the Intro or the Pickup there
// (only those 3 in the menu). Near the play-from line (10 px) it sets it ON that line, else on a transient / warp marker within 8 px,
// else at the click, snapped like a click (Cmd = free).
document.addEventListener('contextmenu', (e) => {
  if (typeof S === 'undefined' || !tSong() || !S.info || !S.full || !e.target.closest || !e.target.closest('#cv')) return;  // every step (Andy 00:52)
  e.preventDefault(); e.stopImmediatePropagation();
  if (isLocked()) return toast(VER_MSG, 3000);
  const cv = $('#cv'), r = cv.getBoundingClientRect(), x = e.clientX - r.left;
  // Andy 01:58 Dec 15: while playing, the line is the moving playhead (frozen where it is at the right-click); stopped = the play-from line.
  // The line wins over any hit within 16 px.
  const lineB = S.playing && S.playBeat != null ? S.playBeat : S.cursor;
  const onLine = lineB != null && Math.abs(beatToX(lineB, r.width) - x) <= 16;
  // Andy 00:49: on a transient (the little tick marks / a warp marker) it sets right on that hit
  let hit = null, best = 8; for (const m of S.warp || []) { const d = Math.abs(beatToX(m[0], r.width) - x); if (d < best) { best = d; hit = m[1]; } }
  if (hit == null) { best = 8; for (const h of S.info.beats || []) { const d = Math.abs(beatToX(beatAt(h), r.width) - x); if (d < best) { best = d; hit = h; } } }
  const t = Math.max(0, onLine ? secAt(lineB) : hit != null ? hit : secAt(e.metaKey || e.ctrlKey ? xToBeat(e.clientX) : snapGrid(xToBeat(e.clientX))));
  const sw = (c) => `<span style="display:inline-block;width:9px;height:9px;margin:0 6px 0 2px;background:${c};border:1px solid #000;vertical-align:-1px"></span>`;
  const where = onLine ? (S.playing ? ' (on the playhead)' : ' (on the play-from line)') : hit != null ? ' (on the hit)' : '';
  // Andy 02:01 Dec 15: The One ALWAYS goes on the play-to line (playhead while playing), wherever the click and at any zoom
  // Andy 02:45 Dec 15: the Intro locks to the nearest beat or & (half beat) of the grid; Option = exactly where clicked (fine)
  const rawB = onLine ? lineB : xToBeat(e.clientX), tIntro = Math.max(0, +secAt(e.altKey ? rawB : Math.round(rawB * 2) / 2).toFixed(4));
  const tOne = lineB != null ? Math.max(0, secAt(lineB)) : t, whereOne = lineB != null ? (S.playing ? ' on the playhead' : ' on the play-to line') : ' here' + where;
  showCtx([[sw(LABC.drop) + 'Set Groove' + whereOne, () => tTake({ k: 'drop', t: tOne })], [sw(LABC.intro) + 'Set the Intro here' + (e.altKey ? ' (exactly, no snap)' : ' (on the nearest beat or &)'), () => tTake({ k: 'intro', t: tIntro, exact: e.altKey })]].concat(S.warp && partsNow().length ? [null, ...partMenuItems(xToBeat(e.clientX))].filter((x, j, a) => x || (j && a[j - 1])) : []), e);  // the parts band went: its menu lives on the waveform (Andy 05:33 Dec 15)
}, true);
