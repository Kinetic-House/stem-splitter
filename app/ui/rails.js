'use strict';
// Learn on rails (Andy 2026-12-15 09:54-10:30, thread "Put the Learn steps on rails", ADR 0093).
// Learn walks one song at a time, one question at a time, so nothing distracts and nothing comes out of order:
// - Locked: while learning, only the current song opens (the library can't open another); Skip asks why
//   (Not now = end of the list, Bad file = Problems, No beat). Esc leaves Learn; the lightbulb comes back to the same
//   song and question. Focus mode: the other left icons, the library and the song bar's other tools dim.
// - Every question zooms the waveform to its spot and loops 2 bars before to 2 bars after by itself. Enter = yes, next.
//   A fix (drag, a key) restarts the loop on the new spot so it is heard before Enter. Shift+Enter = the question before.
//   Lines the app is sure of are skipped, but about 1 in 10 of them is asked anyway (a spot check).
// - Start: The One, then tempo + feel (1 Straight, 2 Shuffle, 3 Triplet change the click; T taps), then the Intro (the
//   opening plays, ` where the Intro starts, Enter = none; it can start on The One), then the key only when unsure
//   (1 / 2 play each key's chord over the loop).
// - Parts: one play-through of the whole song from The One with the click on: 1-8 tap parts, F a fill into the 1,
//   D where the click drifts off; → jumps to 2 bars before the next likely change; Enter stops early. Taps lean back:
//   1 beat early to 2 beats late (a close call too) lands on that bar's 1. Then a review loops each tap, fill and drift
//   mark: a number renames, drag moves, Enter next.
// - Drums (only when asked) start recording by themselves. Set this song opens the next song, in runs of 5 of one kind.
//   Every 10 songs set, a short score check (Keep going / Stop).
// Loaded BEFORE train.js so its keys come first; it hooks the other screens once they have all loaded.

const RL = { qs: [], i: 0, step: null, rel: null, review: null, play: null, sig: null, sigT: 0, chord: null, keyPick: null, setN: 0 };
const rlName = (rel) => String(rel || '').split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ \(ful\)$/, '');
function railsOn() { return learnActive() && !S.railsOff && tScanned(S.song); }
function rlSet(k, dflt) { const v = (S.settings || {})[k]; return v == null ? dflt : v === true || v === 'On'; }
const rlSkipOn = () => rlSet('railsSkip', true), rlTicksOn = () => rlSet('railsTicks', false);
// about 1 in 10 sure lines is asked anyway (the same lines on every visit, so going back doesn't change the list)
function rlSpot(rel, k) { let h = 2166136261; for (const c of rel + '|' + k) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return ((h >>> 0) % 10) === 0; }
const rlAsk = (rel, k) => (typeof tTestSong === 'function' && tTestSong()) || (typeof handOn === 'function' && handOn()) ||  /* by hand: every step */ !learnSure(rel, k) || rlSpot(rel, k);  // a test song asks everything (Andy 05:04 Dec 18)
// resume where he left (Esc): per song the step and question, and the last song per folder
function rlPos() { try { return JSON.parse(localStorage.getItem('stemapp.railsPos') || '{}'); } catch (x) { return {}; } }
function rlSavePos() { if (!RL.rel) return; const p = rlPos(); p[RL.rel] = { step: RL.step, i: RL.i, rev: RL.review ? RL.review.i : null, ...(RL.qs.some((x) => x.k === 'pline') ? { seen: RL.qs.map((x, k) => (x.seen ? k : -1)).filter((k) => k >= 0) } : {}) }; p['folder:' + (S.folder || '')] = RL.rel; localStorage.setItem('stemapp.railsPos', JSON.stringify(p)); }
// the bar's 1 a tap belongs to (Andy 10:01-10:04): from 1 beat early to 2 beats late, and a close call, lean back to the 1 before
function rlLean(b) { const p = bpos(b); return Math.round((p < 3 ? b - p : b - p + barLen()) * 1000) / 1000; }

// ---------- the questions of a step ----------
function rlBuild(step) {
  const rel = S.song, qs = [];
  if (step === 0) {  // Beats (Andy 05:04 Dec 18): the tempo first
    if (rlAsk(rel, 'count')) qs.push({ k: 'count' });
  } else if (step === 7) {  // Bar 1, on beats he has just checked; then (Andy's card 23:43 Dec 19) the end of the song, on the grid Bar 1 rebuilt
    if (rlAsk(rel, 'one')) qs.push({ k: 'one' });
    if (rlAsk(rel, 'end')) qs.push({ k: 'end' });
    // the Intro needs room before The One; with less than 2 bars it's asked as the first tap of the Parts play-through
    RL.introInParts = true;  // Andy 07:36 Dec 16: no Intro question; the Intro is a part, tapped in the play-through
    if (!RL.introInParts && rlAsk(rel, 'intro')) qs.push({ k: 'intro' });
  } else if (step === 2) {
    // Andy 2026-12-22 (parts grill): in a Parts test Check stops on every part change Scan (SongFormer) put down:
    // it plays from a bar before the line, Enter keeps it, a number renames it, drag moves it
    if (typeof tPartsOnly === 'function' && (tPartsOnly() || tPartsToo())) { if (S.partsFor !== rel) return [{ k: 'wait' }];
      const ps = rlStopParts(); if (ps.length) return ps.map((p) => ({ k: 'pline', kind: 'part', b: p.b })); }
    if (['starts', 'names', 'fills'].some((k) => rlAsk(rel, k)) || (RL.introInParts && rlAsk(rel, 'intro'))) qs.push({ k: 'play' });
  } else if (LANE_STEP[step]) {  // Drums / Chords / Vocals: one question per section of the Lane (Andy 21:34-21:35)
    const st = LANE_STEP[step], d = SB[st];
    if (step === 4 && !tChordsOnly()) { const kc = (S.info.mark || {}).key_check;  // the key opens Chords + key (Andy 05:04 Dec 18; was in Start)
      if (((kc && (kc.options || []).length > 1) || (typeof tTestSong === 'function' && tTestSong())) && rlAsk(rel, 'key')) qs.push({ k: 'key' }); }
    if (tStemOk(st)) {
      if (!d || d.rel !== rel) { stemBarLoad(st, rel).then(() => { if (railsOn() && S.song === rel && RL.step === step && RL.qs.some((q) => q.k === 'wait')) rlStart(step); }).catch(() => {}); return [{ k: 'wait' }]; }
      const v = d.v || [];
      for (const sec of d.sections || []) { if (!v.some((x) => x.b0 < sec.b1 - 1e-6 && x.b1 > sec.b0 + 1e-6)) continue;  // nothing playing there: no block, nothing to check
        qs.push({ k: 'lane', st, b: sec.b0, b1: sec.b1, name: sec.name, done: sbOk(st, sec.b0) }); }
      const open = qs.findIndex((q) => !q.done); if (open > 0) RL.laneFrom = open;
    }
    if (step === 1 && tTapIn()) qs.push({ k: 'drums' });
  }
  return qs;
}
// the Lane changed (a fix, or a section finished): the open lane question keeps its place, the text follows
// his own part over Scan's (Andy 2026-12-22 06:03): the Parts test's stops are rebuilt from the parts as they are now, and
// the walk goes on from the line it was on (or the next one), so it never stops on a line that has gone
function rlPartsEdited() { const q = rlQ(); if (!railsOn() || RL.step !== 2 || !(typeof tPartsOnly === 'function' && (tPartsOnly() || tPartsToo())) || !q || q.k !== 'pline') return;
  rlStops(q.b); rlBar(); }
// All of a song's parts are open at once (Andy 20:14 UTC Dec 29: "changed or added in any order, all together not serial"). The question
// follows him: a part he clicks is the one the number keys name, a click on the waveform starts a new part there, a highlight becomes
// one. Enter still steps to the next part he hasn't been on; Song done (⌘Enter) finishes the song at any moment.
function rlStops(b) { const was = RL.qs; RL.qs = rlBuild(2); for (const x of RL.qs) if (was.some((w) => w.seen && Math.abs(w.b - x.b) < 0.6)) x.seen = true;
  const j = RL.qs.findIndex((x) => x.b >= b - 0.6); RL.i = j < 0 ? Math.max(0, RL.qs.length - 1) : j; }
const rlBarTxt = (b) => (Math.abs(bpos(b)) < 0.01 ? barNo(b) : fmtBeat(b));
const rlOnParts = () => { const q = !RL.review && railsOn() && RL.rel === S.song && rlQ(); return !!q && q.k === 'pline'; };
// what a number names now: 'range' the highlight, 'part' the part the question is on, 'spot' a new part where he clicked the waveform
function rlTarget() { const l = S.sel === 'part' ? BAR_FUL.list() : null, whole = l && l[S.selPart] && S.selRange && Math.abs(l[S.selPart].b - S.selRange[0]) < 0.01 && Math.abs(barEndBeat(l, S.selPart) - S.selRange[1]) < 0.01;  // a click on a part's name highlights all of it: that is the part
  if (!whole && S.selRange && S.selRange[1] - S.selRange[0] > 0.01) return 'range';
  return S.sel === 'cursor' && RL.spot != null && !partsNow().some((p) => Math.abs(p.b - RL.spot) < 0.6) ? 'spot' : 'part'; }
function rlFollowPick() { if (ptrDown || !rlOnParts()) return; const ps = partsNow(), sig = [S.sel, S.selPart, S.selRange, RL.spot, ps.map((p) => p.b + p.name)].join('|'); if (sig === RL.pickSig) return; RL.pickSig = sig;
  const q = rlQ(), p = S.sel === 'part' ? ps[S.selPart] : S.sel === 'cursor' && RL.spot != null ? ps.find((x) => Math.abs(x.b - RL.spot) < 0.6) : null, b = p ? p.b : (rlPartNear(q.b, 2 * barLen()) || q).b, moved = Math.abs(b - q.b) > 0.01;
  rlStops(b); if (moved) { RL.loopArr = null; rlSavePos(); }  /* what plays carries on: picking a part never moves the playhead */ RL.sig = rlSig(); rlBar(); }
addEventListener('pointerdown', (e) => { if (e.button !== 0 || !e.target.closest || !e.target.closest('#cv') || !rlOnParts()) return; addEventListener('pointerup', () => setTimeout(() => { RL.spot = S.sel === 'cursor' && !S.selRange ? S.cursor : null; draw(); }, 0), { once: true }); }, true);
function rlSpotPart(nm) { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const b = BAR_FUL.snap(RL.spot); RL.spot = null; partUndo();
  if (setParts(partsNow().concat([{ b, name: nm, by: 'andy' }])) === false) return; const i = partsNow().findIndex((p) => Math.abs(p.b - b) < 0.01); S.sel = 'part'; S.selPart = i; draw(); updateHdr(); toast(`${partLabels(partsNow())[i] || nm} starts at ${fmtBeat(b)}`, 1500, '\u2318Z undoes it'); }
// Song done: every part as it stands is his answer, whichever he has been on
function rlPartsDone() { if (!rlOnParts() || RL.busy) return; const ps = partsNow();
  if (!tPartsAgain() && !isLocked() && ps.some((p) => p.by !== 'andy')) { partUndo(); setParts(ps.map(({ unsure, at, src, ...p }) => ({ ...p, by: 'andy' }))); }
  RL.qs.forEach((x) => { x.seen = true; }); RL.i = RL.qs.length - 1; return rlYes(); }
const rlUnseen = () => { const l = RL.qs, c = RL.i; return [...l.keys()].map((k) => (c + 1 + k) % l.length).find((k) => k !== c && !l[k].seen); };  // the next part he hasn't been on, from here on, then from the top
// the parts Check stops on: a round over his own parts also asks one with no name, but never an old part past the end of
// the song (nothing plays there; right-click the last part removes those)
const rlStopParts = () => { const ps = partsNow(), past = tPartsAgain() ? partsPast(ps) : []; return ps.filter((p) => (p.name || tPartsAgain()) && !past.includes(p)); };
// the grid changed under the parts (song.js warpFollow): the same stops, at their parts' new beats
function rlPartsFollowed() { if (!railsOn() || RL.rel !== S.song || RL.step !== 2 || !tPartsAgain()) return; const ps = rlStopParts(), l = RL.qs.filter((q) => q.k === 'pline');
  if (l.length !== ps.length) return rlPartsEdited(); l.forEach((q, i) => { q.b = ps[i].b; }); }
function rlPartsArrived(rel) { if (railsOn() && S.song === rel && RL.rel === rel && RL.step === 2 && RL.qs.some((q) => q.k === 'wait')) rlStart(2); }
function rlLaneChanged(k) { const q = rlQ(); if (!railsOn() || !q || q.k !== 'lane' || q.st !== k) return; for (const x of RL.qs) if (x.k === 'lane') x.done = sbOk(k, x.b); rlBar(); }
const LANE_Q = { drm: 'Drum groove right?', ton: 'Chords right?', vox: 'Voices right?' };
function rlStart(step, at) { if (!railsOn() || !S.song || !S.info) return; rlStopChord(); rlEndPlay(true); clearTimeout(RL.sigT); RL.sig = null; RL.laneFrom = null;
  RL.rel = S.song; RL.step = step; RL.qs = rlBuild(step); RL.review = null;
  const sv = rlPos()[S.song], resume = at != null ? at : sv && sv.step === step ? sv.i : 0;
  RL.i = Math.max(0, Math.min(resume || 0, Math.max(0, RL.qs.length - 1)));
  if (sv && sv.step === step) RL.qs.forEach((x, k) => { if (x.k === 'pline' && (sv.seen ? sv.seen.includes(k) : k < RL.i)) x.seen = true; });
  if (RL.laneFrom != null) { if (!(sv && sv.step === step)) RL.i = RL.laneFrom; RL.laneFrom = null; }  // a song coming back starts on its first unfinished section
  if (!RL.qs.length) { const nm = TSTEPS[step][1];  // the last step never sets the song by itself: Enter does
    if (tNext(step) == null) { RL.qs = [{ k: 'done' }]; RL.i = 0; return rlGo(); }
    return setTimeout(() => { if (railsOn() && RL.rel === S.song && RL.step === step) rlSaving(trainEnter); }, 0); }  // Andy 05:39 Dec 16: on at once (was a 900 ms wait)
  if (RL.qs[RL.i].k === 'play' && sv && sv.step === step && sv.rev != null) return rlReview(sv.rev);  // he left during the review
  rlGo(); }
const rlQ = () => (RL.review ? RL.review.items[RL.review.i] : RL.qs[RL.i]) || null;
function rlGo() { RL.spot = null; const q = rlQ(); if (q && q.k === 'pline') { S.selRange = null; S.sel = 'cursor'; S.selPart = null; } if (!q || !railsOn() || S.railsPause) return rlBar(); rlStopChord(); if (q.k !== 'wait') rlSavePos();  /* while his parts load the place he was on stays saved (a reload went back to the first part) */ rlFocus(q);
  if (typeof tWarpOnly === 'function' && tWarpOnly() && typeof shellRender === 'function') shellRender(true);  // the Tempo / Bar 1 / end rows follow the question (Andy 23:43 Dec 19)
  if ((q.k === 'count' || q.k === 'end' || q.k === 'grid') && !S.click) { RL.clickWas = false; toggleClick(); }  // grid: hear Bar 1 and the tempo against the song
  if (q.k === 'count' && rlIsLive() && (((S.info && S.info.mark) || {}).live === true || ((S.info && S.info.mark) || {}).feel === 'live') && (!RL.follow || RL.follow.rel !== S.song) && S.warp && S.warp.length < 0.5 * ((S.info.beats || []).length / barLen())) rlFollow(true);  // a song he set to Live tempo opens following the drummer (a guessed Live tempo is tested on the server first: Andy 15:50)
  if (q.k === 'drums') { rlBar(); return setTimeout(() => { if (railsOn() && rlQ() === q && S.tstep === 1 && !S.ttake) tRecTake(); }, 400); }
  if (q.k === 'play') return rlPlayThrough();
  if (q.k === 'wait') { stop(); return rlBar(); }
  if (q.k === 'done') { stop(); return rlBar(); }
  rlLoop(); rlBar(); }
// where a question sits (beats) and what it loops
function rlSpotOf(q) { const bl = barLen();
  if (q.k === 'one' || q.k === 'count' || q.k === 'key') return { at: 0, a: -2 * bl, b: 2 * bl };
  if (q.k === 'grid') return { at: 0, a: 0, b: 8 * bl };  // the first 8 bars, to hear which grid sits on the music (grids.js)
  if (q.k === 'end') { const dur = S.full ? S.full.dur : null, last = typeof tLastSoundBeat === 'function' ? tLastSoundBeat() : (dur ? beatAt(dur) : 16 * bl);
    const e = Math.floor(last / bl) * bl, a = Math.max(0, e - 4 * bl); return { at: a, a, b: e }; }  // the last 4 bars with sound
  if (q.k === 'intro') { const f = Math.floor(tFirstSoundBeat() / bl) * bl; return { at: introBeat() ?? f, a: f, b: bl }; }  // the opening, up to a bar after Bar 1
  if (q.k === 'lane') return { at: q.b, a: q.b, b: Math.min(q.b1, q.b + 8 * bl) };
  if (q.k === 'pline') return { at: q.b, a: q.b - bl, b: q.b + 3 * bl };  // from a bar before the line (Andy's card 2026-12-22)  // the section from its start, at most 8 bars
  if (q.b != null) return { at: q.b, a: q.b - 2 * bl, b: q.b + 2 * bl };
  return { at: 0, a: -2 * bl, b: 2 * bl }; }
function rlLoop() { const q = rlQ(); if (!railsOn() || RL.play || !q || !S.full || !S.info) return; if (q.k === 'end' && (typeof handOn === 'function' && handOn())) return;  /* by hand: he plays where he warps */ const s = rlSpotOf(q), dur = S.full.dur || 1e9;
  const a = Math.max(0, secAt(s.a)), b = Math.min(dur, secAt(s.b)); if (!(b > a + 0.2)) return;
  zoomTo(s.a - barLen(), (s.b - s.a + 2 * barLen()) / rlRoom()); S.cursor = s.at; RL.sig = rlSig(); RL.loopArr = [a, b]; play(null, a, RL.loopArr); }
// Andy 23:32 Dec 18: a fix (a warp marker moved, Bar 1 rebuilt) never pulls the playhead or the view back to the question's
// spot. Playing inside the question's loop: the loop moves onto the new spot and carries on from the beat it was on.
// Playing anywhere else (he clicked there): nothing changes.
function rlLoopFollow() { const q = rlQ(); if (!railsOn() || RL.play || !q || !S.full || !S.playing || !RL.loopArr || S.playLoopArg !== RL.loopArr) return;
  const s = rlSpotOf(q), dur = S.full.dur || 1e9, a = Math.max(0, secAt(s.a)), b = Math.min(dur, secAt(s.b)); if (!(b > a + 0.2)) return;
  if (Math.abs(a - RL.loopArr[0]) < 0.002 && Math.abs(b - RL.loopArr[1]) < 0.002) return;
  let t = S.playBeat != null ? secAt(S.playBeat) : a; if (!(t >= a && t < b)) t = a + ((((t - a) % (b - a)) + (b - a)) % (b - a));
  RL.loopArr = [a, b]; play(null, t, RL.loopArr); }
// Andy 06:28-06:30 Dec 16: in Learn the play-from line always sits left of the question box. rlRoom = the share of the
// waveform left of the box (the loop fits there); rlKeepLeft scrolls the view when the line lands under the box.
function rlBox() { const bx = $('#wavewrap>#rlhint.bubble'), cv = $('#cv'); if (!bx || !cv || !cv.clientWidth || bx.classList.contains('dock')) return null; const L = bx.offsetLeft - cv.offsetLeft;
  return L > cv.clientWidth / 2 ? { L, W: cv.clientWidth } : null; }  // a box on the left edge leaves the line alone
function rlRoom() { const b = rlBox(); return b ? Math.max(0.3, (b.L - 40) / b.W) : 1; }
function rlKeepLeft() { if (!railsOn() || S.playing || S.cursor == null || !S.span) return; const b = rlBox(); if (!b) return;
  const x = beatToX(S.cursor, b.W); if (x <= b.L - 16 || RL.keeping) return; RL.keeping = true; try { S.p0 += ((x - (b.L - 40)) / b.W) * S.span; draw(); } finally { RL.keeping = false; } }  // once: draw's clamp at the song's end can undo it
function rlSig() { const q = rlQ(); if (!q || !S.info) return null;
  if (q.k === 'one' || q.k === 'count' || q.k === 'key') return (+secAt(0)).toFixed(3);
  if (q.k === 'end') return JSON.stringify((S.warp || []).length) + '|' + (+secAt(rlSpotOf(q).a)).toFixed(3);
  if (q.k === 'intro') return String(introBeat()) + '|' + partsNow().map((p) => p.b + p.name).join(',');
  if (q.kind === 'part') { const p = rlPartNear(q.b); return p ? p.b + '|' + p.name : 'none'; }
  if (q.kind === 'fill') return JSON.stringify(rlFillNear(q.b) || null);
  return null; }
// a fix moves the spot: the loop starts again on it once the mouse is up (the draw hook calls this)
function rlWatch() { const q = rlQ(); if (!q || !railsOn() || RL.play || RL.sig == null || ptrDown || !S.playing) return; const s = rlSig(); if (s === RL.sig) return;
  RL.sig = s; if (q.kind === 'part') { const p = rlPartNear(q.b, 2 * barLen()); if (p) q.b = p.b; } else if (q.kind === 'fill') { const f = rlFillNear(q.b, 2 * barLen()); if (f) q.b = f.end; }
  clearTimeout(RL.sigT); RL.sigT = setTimeout(() => { if (railsOn() && rlQ() === q) { rlLoopFollow(); rlBar(); } }, 250); }
function rlPartNear(b, within = 0.6) { let best = null, d = within; for (const p of partsNow()) { const e = Math.abs(p.b - b); if (e <= d) { d = e; best = p; } } return best; }
function rlFills() { return ((M().fills) || []).filter((f) => f && f.t && !f.removed).map((f) => ({ start: beatAt(+f.t[0]), end: beatAt(+f.t[1]) })); }
function rlFillNear(b, within = 0.6) { let best = null, d = within; for (const f of rlFills()) { const e = Math.abs(f.end - b); if (e <= d) { d = e; best = f; } } return best; }

// ---------- the question (Andy 2026-12-15 22:56-23:08, thread "Simplify the Learn question box") ----------
// One layout for every question: a short question, its choices as buttons (key shown, a click = the key), a "Not right:"
// line shown only on hover, then Next (Set song on the last, as it saves) and a small Skip song link. No progress line.
const rlChip = (k, label, on) => [k, label, !!on];
const rlPartPicks = () => (typeof handPartTempos === 'function' && S.hand ? handPartTempos(null, S.hand.guess).filter((o) => !handPicks().some((x) => x.bpm === o.bpm)).slice(0, 2) : []);  // keys 8, 9: tempos of other parts (Andy 04:45 Dec 21)
// Andy 07:25 UTC Dec 29: the rule for the part being asked about, and what in this song looks off it (partRuleOff)
function rlRule(ps, j) { const p = ps[j], t = p && PART_TYPE[p.name]; if (!p) return ''; if (!t) return 'Pick its name with a number.';
  const off = partRuleOff(ps, j); return `${off ? `<span class="rloff">${esc(off)}</span> ` : ''}${esc(t.rule)}`; }
function partRuleOff(ps, j) { const p = ps[j], a = ps[j - 1], was = a && a.name;
  const z = ps[j + 1], n = z ? (z.b - p.b) / barLen() : 99;  // Andy's card 08:11 UTC Dec 29: 4 bars at least, only the opening can be shorter
  const least = ['Pre', 'Instrumental'].includes(p.name) ? 2 : 4;  // Andy 23:55 UTC Dec 29: "pres and instrumentals can be 2 bars"
  if (j && n < least - 0.25) return `It\u2019s only ${n < 1.25 ? '1 bar' : Math.round(n) + ' bars'}, so it joins the part before.`;
  if (['Verse', 'Chorus'].includes(p.name) && was === p.name) return `It touches the ${p.name} before.`;
  if (p.name === 'Post' && !ps.slice(0, j).some((x) => x.name === 'Chorus')) return 'There\u2019s no Chorus before it.';  // anywhere after a Chorus (his card 23:44 UTC Dec 29)
  if (p.name === 'Bridge' && ps.some((x, i) => x.name === 'Bridge' && i < j - 1)) return 'This song already has a Bridge.';
  return ''; }
function rlText(q) { const m = S.info ? M() : {};  // [question, fix line, chips]
  if (!q) return ['', '', []];
  if (q.k === 'grid') { const l = typeof gridList === 'function' ? gridList() : [], on = gridPicked();  // grids.js (Andy's card 19:35 Dec 27)
    return ['Which beat grid is closest?', 'Each row is one beat finder\u2019s beats; the tall ticks are its 1s. Press a number or click a row to use it, then Enter', l.map(([k, g], j) => rlChip(String(j + 1), esc(g.name), k === on))]; }
  if ((typeof handOn === 'function' && handOn()) && q.k === 'count' && !S.hand.bpm) { const pk = handPicks();  // Andy 01:24 Dec 21: pick from Scan's tempo, Tap if none fits
    // Andy's grill Dec 23: tempo + time signature as pairs (Scan's first); keys 2-7 the other readings
    return [pk.length ? `Scan hears ${pk[0].label}` : 'Tap the tempo', pk.length ? 'Enter takes it; or pick another reading, another part\u2019s tempo, Tap (T), or drag the tempo box up or down' : 'T along with the beat, then Set to N',
      [...pk.slice(1, 7).map((o, j) => rlChip(String(j + 2), o.label)), ...rlPartPicks().map((o, j) => rlChip(String(j + 8), o.label)), rlChip('t', 'Tap')]]; }
  if ((typeof handOn === 'function' && handOn()) && q.k === 'one') return [`Bar 1 on its hit? Grid at ${wpBpmTxt(handGridBpm())} BPM`, 'Drag the 1 onto the first beat\u2019s hit on the bar numbers. The grid moves with it; nothing is rebuilt. Drag the tempo box up or down to nudge it 1 BPM; the 1 stays put', []];  // Andy 19:47 Dec 21: show the BPM it sets
  if ((typeof handOn === 'function' && handOn()) && q.k === 'end') return [`Whole song on the grid at ${wpBpmTxt(handGridBpm())} BPM?`, 'Drag a warp marker onto its beat, or highlight a stretch, right-click, Quantize. The % under the waveform = how much each stretch is sped up or slowed down', [rlChip('q', 'Whole song: every beat'), rlChip('Q', 'every bar (\u21e7Q)')]];
  if (q.k === 'one') return [`Bar 1 right? Grid at ${wpBpmTxt(tempoNow())} BPM`, 'Not right: drag the 1 onto the hit on the bar numbers. The grid rebuilds from it at this tempo; your warp markers\u2019 hits stay on beats', []];
  if (q.k === 'count') { const c = typeof tfCur === 'function' ? tfCur() : null, l = typeof tfList === 'function' ? tfList().slice(0, 7) : [];  // Andy's grill Dec 23: tempo + time pairs
    return [`${esc(c ? tfLabel(c) : '')}?`, 'Not right: pick another reading (keys 1-7), or T to tap the beat',
      [...l.map((o, j) => rlChip(String(j + 1), tfLabel(o), c && tfSame(o, c))), rlChip('t', 'Tap')]]; }
  if (q.k === 'end') return ['Still on the beat at the end?', 'Not right: drag a warp flag onto the hit where it drifts. To clear flags: highlight the waveform, drag up into the flag strip, press Delete', []];
  if (q.k === 'intro') { const ib = introBeat(), on = partsNow().some((p) => Math.abs(p.b) < 0.01 && p.name === 'Intro'), has = ib != null || on;
    return [has ? 'Intro here?' : 'No Intro?', has ? 'Not right: press 1 where it starts (near Bar 1 = on Bar 1)' : 'Not right: press 1 where the Intro starts', [rlChip('1', 'Intro')]]; }
  if (q.k === 'key' && !((m.key_check || {}).options || []).length) return [`Key: ${esc(S.info.key || 'none')} right?`, 'Not right: click the key in the toolbar', []];  // a test song asks even when Scan had one key
  if (q.k === 'key') { const o = ((m.key_check || {}).options || []), cur = RL.keyPick != null ? RL.keyPick : S.info.key;
    return [`Key: ${o.map((x) => esc(x.key)).join(' or ')}?`, 'A key plays its chord over the loop', o.map((x, j) => rlChip(String(j + 1), esc(x.key), x.key === cur))]; }
  if (q.k === 'play') return ['Tap each part', rlSkipOn() ? '→ skips ahead' : '',
    [...PART_TYPES.slice(1).map((t) => rlChip(t.key, t.short)), ...(RL.introInParts ? [rlChip('1', 'Intro')] : []), rlChip('f', 'Fill'), rlChip('d', 'Drift')]];
  if (q.k === 'pline') { const ps = partsNow(), j = ps.findIndex((p) => Math.abs(p.b - q.b) < 0.6), p = ps[j], n = RL.qs.filter((x) => x.k === 'pline'), i = n.indexOf(q);
    const tg = rlTarget(), names = (on) => PART_TYPES.map((t) => [...rlChip(t.key, t.short, on === t.name), t.rule]);
    if (tg === 'range') return [`Name bars ${rlBarTxt(S.selRange[0])} to ${rlBarTxt(S.selRange[1])}`, '', names(null), 'Only the highlight changes. The part it sits in carries on after it.'];
    if (tg === 'spot') return [`Start a part at bar ${rlBarTxt(BAR_FUL.snap(RL.spot))}?`, '', names(null), `${esc(partLabels(ps)[ps.reduce((o, x, k) => (x.b <= RL.spot ? k : o), 0)] || 'The part before')} ends there. Click a part\u2019s name to change that part instead.`];
    const again = tPartsAgain(), lab = p ? partLabels(ps)[j] || p.name || 'A part with no name' : 'Part', kept = p && p.by === 'andy', un = p && p.unsure && !kept;
    return [`${esc(lab)} starts here?${kept && !again ? ' ✓' : ''} <span class="mut">${i + 1} of ${n.length}${un ? ' · Scan isn’t sure of this one' : ''}</span>`, 'Enter keeps it · a number renames it · drag its line to move it · ⇧Delete joins it to the part before' + (again ? ' · grid off? Fix the tempo, Bar 1 or Warp here, the parts stay on the music' : ''),
      PART_TYPES.map((t) => [...rlChip(t.key, t.short, p && p.name === t.name), t.rule]), rlRule(ps, j)]; }
  if (q.kind === 'part') { const ps = partsNow(), j = ps.findIndex((p) => Math.abs(p.b - q.b) < 0.6), lab = j >= 0 ? partLabels(ps)[j] || 'Blank' : 'Part'; return [`${esc(lab)} here?`, 'Not right: drag its edge, or a number renames it', []]; }
  if (q.kind === 'fill') return ['Fill right?', 'Not right: drag its edges, highlight + F to re-set it, or Delete', []];
  if (q.kind === 'drift') return ['Grid on the drums?', 'Not right: drag the warp flag onto the hit (dashed = old grid)', []];
  if (q.kind === 'none') return ['Nothing tapped', 'Next keeps no parts · Shift+Enter plays it again', []];
  if (q.k === 'done') return ['All right?', 'Shift+Enter goes back', []];
  if (q.k === 'wait') return ['Listening…', '', []];
  if (q.k === 'lane') { const n = RL.qs.filter((x) => x.k === 'lane'), j = n.indexOf(q);
    return [`${esc(q.name || 'Part')}: ${LANE_Q[q.st] || 'Right?'}${q.done ? ' ✓' : ''} <span class="mut">${j + 1} of ${n.length}</span>`, 'Not right: right-click a block in the Lane', []]; }
  if (q.k === 'drums') return ['Play the groove', 'R starts a new take', [rlChip('1', 'Kick'), rlChip('2', 'Snare'), rlChip('3', 'Hats'), rlChip('4', esc(typeof bbName === 'function' ? bbName() : 'Clap')), rlChip('r', 'New take')]];
  return ['', '', []]; }
// the question gets its own strip (the shell turns it into the box on the waveform)
function rlHint(h) { let el = $('#rlhint'); const sb = $('#songbar');
  if (!h || !sb) { if (el) el.remove(); return; } if (!el || el.nextElementSibling !== sb) { if (el) el.remove(); el = document.createElement('div'); el.id = 'rlhint'; sb.before(el); }
  if (el.innerHTML !== h) el.innerHTML = h; }
function rlBar() { const el = $('#tqbar'); if (!el || !railsOn() || !S.song || RL.rel !== S.song) return rlHint(null);
  const q = rlQ(), [t, fix, chips, rule] = rlText(q), last = !RL.review && (q && q.k === 'pline' ? rlUnseen() == null : RL.i >= RL.qs.length - 1) && typeof tNext === 'function' && tNext(S.tstep || 0) == null && !(q && q.k === 'play');
  const lastRev = RL.review && RL.review.i >= RL.review.items.length - 1 && tNext(S.tstep || 0) == null, set = !!(last || lastRev);
  const co = set && typeof tChordsOnly === 'function' && tChordsOnly(), po = set && typeof tPartsOnly === 'function' && tPartsOnly(), wo = po || co || (set && typeof tWarpOnly === 'function' && tWarpOnly());  // warp first (Andy 16:33 Dec 18) / a Parts test (Dec 22): the last Enter opens the next test song, no Set
  RL.panelQ = { btn: wo ? 'Next song' : set ? 'Set song' : 'Next', set };
  if (typeof learnFoot === 'function') learnFoot();
  // Andy 22:57: Next everywhere, Set song on the last (it saves the song); 22:58: Skip = a small grey link
  const h = `<button class="tb go" data-rl="yes" title="${co ? 'Next song (Enter)\nKeeps your chords, opens the next song of the Chords test' : po ? `Next song (Enter)\nKeeps your parts, opens the next song of ${tPartsAgain() ? 'this round' : 'the Parts test'}` : wo ? 'Next song (Enter)\nKeeps your answers, opens the next test song\n⌘Enter: Scan is right on the rest, save and next' : set ? 'Set and next (Enter)\nSets this song, opens the next one' : `Next question (Enter)${typeof tWarpOnly === 'function' && tWarpOnly() ? '\n⌘Enter: Scan is right on the rest, save and next' : ''}`}">${document.body.classList.contains('rlbusy') ? 'Saving…' : `${wo ? 'Next song' : set ? 'Set song' : 'Next'} ↵`}</button><button class="rlskip" data-rl="skip" title="Skip\nNot now, Bad file or No beat">Skip song</button>`;
  const open = q && q.k === 'pline' && !set ? `<button class="tb go" data-rl="done" title="Song done (\u2318Enter)\nKeeps every part as it is now, opens the next song">${document.body.classList.contains('rlbusy') ? 'Saving\u2026' : 'Song done \u2318\u21b5'}</button>${h.replace('class="tb go"', 'class="rlskip"').replace('Next \u21b5', 'Next part \u21b5')}` : h;
  const ch = chips.map(([k, l, on, tip]) => `<button class="rlchip${on ? ' on' : ''}" data-rlpress="${esc(k)}" title="Press ${k === '`' ? '`' : k.toUpperCase()}${tip ? `\n${esc(tip)}` : ''}"><b>${k === '`' ? '`' : esc(k.toUpperCase())}</b>${l}</button>`).join('');
  /* Andy 06:25 Dec 16: no "Not right: …" help text in the question box (it made Next jump) */ rlHint(`<span class="rlhq">${t}</span>${ch ? `<span class="rlch">${ch}</span>` : ''}${rule ? `<span class="rlrule">${rule}</span>` : ''}<span class="rlgo">${open}</span>`);
  if (el.innerHTML !== '') el.innerHTML = ''; }
// a choice button does what its key does
document.addEventListener('click', (e) => { const b = e.target.closest('#rlhint [data-rlpress]'); if (!b) return; e.preventDefault(); e.stopImmediatePropagation();
  document.body.dispatchEvent(new KeyboardEvent('keydown', { key: b.dataset.rlpress, bubbles: true, cancelable: true })); }, true);
document.addEventListener('click', (e) => { const b = e.target.closest('#tqbar [data-rl], #tqbar [data-rlkey], #proc [data-rl], #rlhint [data-rlkey], #rlhint [data-rl]'); if (!b) return; e.preventDefault(); e.stopImmediatePropagation();
  if (b.dataset.rlkey != null) return rlKeyPick(+b.dataset.rlkey); if (b.dataset.rl === 'done') return rlPartsDone(); if (b.dataset.rl === 'yes') return rlYes(); if (b.dataset.rl === 'skip') return rlSkipMenu(b); }, true);

// ---------- yes / back ----------
// Andy 05:38-05:39 Dec 16: "after I set something it seems to not be doing something then it jumps": a save that takes
// more than 150 ms (new tempo/feel, key, the step's save at trainEnter) shows "Saving…" on the button and dims the box.
async function rlSaving(fn) { if (RL.busy) return; RL.busy = true; const t = setTimeout(() => { document.body.classList.add('rlbusy'); const b = $('#rlhint [data-rl=yes]'); if (b) b.textContent = 'Saving…'; }, 150);
  try { return await fn(); } finally { clearTimeout(t); RL.busy = false; if (document.body.classList.contains('rlbusy')) { document.body.classList.remove('rlbusy'); rlBar(); const b = $('#rlhint [data-rl=yes]'); if (b && b.textContent === 'Saving…') b.textContent = `${(RL.panelQ || {}).btn || 'Next'} ↵`; } } }
function rlYes() { return rlSaving(rlYes_); }
// ⌘Enter on a test song (Andy 19:08 Dec 24): Scan is right on every step left (his fixes so far stay); saves it and opens the next test song,
// the same as Enter through each step. Stops if a step asks for something Enter can't answer (Tap the tempo first).
async function rlAllRight() { const rel = S.song; if (!rel || RL.allRight) return; RL.allRight = true;
  try { for (let i = 0; i < 40; i++) { const was = `${RL.step}|${JSON.stringify(rlQ() || null)}|${(S.hand && S.hand.bpm) || ''}`; await rlYes();
      if (!railsOn() || S.song !== rel || RL.rel !== rel) return;
      if (`${RL.step}|${JSON.stringify(rlQ() || null)}|${(S.hand && S.hand.bpm) || ''}` === was) return; } }
  finally { RL.allRight = false; } }
async function rlYes_() { const q = rlQ(); if (!q) return await trainEnter();
  {
    if (q.k === 'count' && (typeof handOn === 'function' && handOn()) && !S.hand.bpm) { const pk = handPicks(); if (!pk.length) return toast('Tap the tempo first (T)', 2500, 'Then Set to N.'); return handPickPair(pk[0]); }  // Enter = Scan's tempo; he hears it on the grid, then Enter again
    if (q.k === 'count') { if (typeof tapWarpBack === 'function') tapWarpBack(); if (S.tf) await tfKeep(); if (RL.clickWas === false && S.click) toggleClick(); RL.clickWas = null; ttick('count'); }
    if (q.k === 'one') { ttick('one'); if (!(typeof handOn === 'function' && handOn())) { await gridSettled(); await rlFeelFromGroove(); } }  // by hand: nothing re-heard from Bar 1
    if (q.k === 'intro') ttick('intro');
    if (q.k === 'end') { if (RL.clickWas === false && S.click) toggleClick(); RL.clickWas = null; ttick('end'); }
    if (q.k === 'key') { const o = ((M().key_check || {}).options || [])[RL.keyIdx]; rlStopChord(); if (o && RL.keyPick && RL.keyPick !== S.info.key) { setKey(o.key); }  /* song.js: shows at once, saved behind */ RL.keyPick = null; ttick('key'); }
    if (q.k === 'play') { if (RL.play) return rlEndPlay(); return rlPlayThrough(); }
    if (q.k === 'wait') return;
    if (q.k === 'pline') { const ps = partsNow(), j = ps.findIndex((p) => Math.abs(p.b - q.b) < 0.6);  // Enter keeps Scan's line: it is his answer now
      if (j >= 0 && ps[j].by !== 'andy' && !isLocked() && !tPartsAgain()) { partUndo(); const { unsure, at, src, ...p } = ps[j]; setParts(ps.map((x, i) => (i === j ? { ...p, by: 'andy' } : x))); }
      ttick('starts'); ttick('names');
      for (const p of rlStopParts()) if (p.name && p.b > q.b + 0.6 && !RL.qs.some((x) => x.k === 'pline' && Math.abs(x.b - p.b) < 0.6)) RL.qs.push({ k: 'pline', kind: 'part', b: p.b });  // a part he added on the way gets its own stop
      RL.qs.sort((a, c) => (a.k === 'pline' && c.k === 'pline' ? a.b - c.b : 0)); RL.i = RL.qs.indexOf(q); q.seen = true;
      const nx = rlUnseen(); if (nx != null) { RL.i = nx; return rlGo(); } RL.i = RL.qs.length - 1; }
    if (q.k === 'lane') { const rel = S.song;  // Enter finishes the section: its untouched blocks count as right; the rest of the song is heard again with his fixes
      try { const r = await api('/api/song/lane-section', { rel, stem: q.st, b0: q.b, draft: true }); q.done = true; if (S.song === rel) sbPut(q.st, rel, r); } catch (x) { return toast('Not saved: ' + x.message, 3000); } }
    if (RL.review) { if (RL.review.i < RL.review.items.length - 1) { RL.review.i++; return rlGo(); } RL.review = null; ['starts', 'names', 'fills'].forEach((k) => ttick(k)); stop(); return await trainEnter(); }
    if (RL.i < RL.qs.length - 1) { RL.i++; return rlGo(); }
    stop(); return await trainEnter();
  } }
// Andy 17:57 Dec 16: "when I fix the groove for a song make it update for the next feel question". The BPM already
// counts from the Groove on (tempoNow); the feel guess (Straight / Swung / Triplet, Live) is heard again from the new
// Groove on the server and the tray row takes it, so the next question shows it. His own feel pick still wins.
async function rlFeelFromGroove() { const rel = S.song, gm = S.grooveMoved && S.grooveMoved.rel === rel ? S.grooveMoved.t : null, t = (S.edit && S.edit.drop) ?? gm; if (t == null || !rel) return;
  try { const g = await api('/api/song/feel-guess', { rel, drop: +t }); const x = trayOf(rel); if (!x || S.song !== rel) return;
    const was = { feel: x.feel, live: !!x.live }; x.feel = g.feel; x.live = !!g.live; S.tf = null;
    if (was.feel !== x.feel || was.live !== x.live) { if (!RL.qs.some((q) => q.k === 'count')) RL.qs.splice(RL.i + 1, 0, { k: 'count' });
      toast(`From your Bar 1 on it sounds ${FEELS[x.feel] || x.feel}${x.live ? ' + Live' : ''}`, 2500); } }
  catch (y) { /* keep the scan's guess */ } }
function rlBack() { if (RL.play) { rlEndPlay(true); return rlGo(); }
  if (RL.review) { if (RL.review.i > 0) { RL.review.i--; return rlGo(); } RL.review = null; return rlGo(); }  // back from the first review item = the play-through again
  if (RL.i > 0) { RL.i--; return rlGo(); }
  const p = tPrev(S.tstep || 0); if (p === (S.tstep || 0)) return toast('This is the first question.', 1200);
  RL.backTo = 'last'; trainGo(p); }

// ---------- Parts: one play-through, then a review of what was tapped ----------
function rlLikely() {  // where the song probably changes (beats): the app's own part guesses + big jumps in loudness
  const out = [], bl = barLen(), add = (b) => { if (b != null && isFinite(b) && b > 0.01 && !out.some((x) => Math.abs(x - b) < 2 * bl)) out.push(b); };
  for (const p of ((S.tg && S.tg.marks && S.tg.marks.parts) || [])) add(p.b != null ? +p.b : beatAt(+p.t));
  for (const p of RL.appParts || []) add(p.b);
  const R = rowInfo[S.song], pk = R && miniPk(R), hop = (R && R.hop) || 0.1;
  if (pk) { const end = tLastSoundBeat(), E = [];
    for (let b = 0; b < end; b += bl) { const i0 = Math.floor(secAt(b) / hop), i1 = Math.max(i0 + 1, Math.floor(secAt(b + bl) / hop)); let s = 0, n = 0; for (let i = i0; i < i1 && i < pk.length; i++) { s += pk[i] * pk[i]; n++; } E.push(n ? Math.sqrt(s / n) + 1 : 1); }
    for (let k = 2; k < E.length - 1; k++) { const before = (E[k - 2] + E[k - 1]) / 2, after = (E[k] + E[k + 1]) / 2; if (Math.abs(Math.log(after / before)) > 0.35) add(k * bl); } }
  return out.sort((a, b) => a - b); }
function rlPlayThrough() { if (!S.full || !S.info) return; const q = rlQ(); if (!q || q.k !== 'play') return;
  const ps = partsNow(), mine = ps.some((p) => p.by === 'andy' && p.b > 0.01);
  RL.appParts = ps.filter((p) => p.by !== 'andy').map((p) => ({ b: p.b, name: p.name }));
  if (!mine && !isSet()) { const keep = ps.filter((p) => p.b < -0.01 || (p.by === 'andy') || (Math.abs(p.b) < 0.01 && p.name === 'Intro'));  // the app's own parts go: only what he taps counts (Andy 06:55)
    if (keep.length !== ps.length) { partUndo(); S.edit.parts = keep; RL.cleared = S.song; } }  // audit Dec 16: not a change of his (no "1 change" tag on a song he hasn't touched); his taps set S.dirty
  RL.likely = rlLikely(); RL.taps = []; RL.drift = []; RL.stretch = []; RL.fills0 = rlFills().map((f) => f.end);
  RL.guessWas = S.tguessHide; if (!rlTicksOn()) S.tguessHide = true;  // the app's guesses could sway his taps (his choice in Settings)
  RL.clickWas = S.click; if (!S.click) toggleClick();
  if (typeof tZoom === 'function') tZoom(2); S.followPaused = false;
  RL.play = { t0: Date.now() }; S.selRange = null; play(null, Math.max(0, secAt(0) - 0.05), null); rlBar();
  setTimeout(() => { if (railsOn() && RL.play && S.playing && S.playL) play(null, secAt(S.playBeat != null ? S.playBeat : 0), null); }, 400); }  // never stuck in the last question's loop (install check B2)
function rlEndPlay(quiet) { if (!RL.play) return; RL.play = null; stop(); S.tguessHide = RL.guessWas; if (RL.clickWas === false && S.click) toggleClick(); RL.clickWas = null; draw();
  if (quiet) return rlBar();
  const items = []; for (const p of partsNow()) if (p.by === 'andy' && p.name) items.push({ kind: 'part', b: p.b });
  for (const f of rlFills()) if (!RL.fills0.some((e) => Math.abs(e - f.end) < 0.01)) items.push({ kind: 'fill', b: f.end });
  // D warps at once (Andy 15:09): no check after the play-through, the stretch stays drawn instead
  items.sort((a, b) => a.b - b.b);
  if (!items.length) { toast('Nothing tapped', 3500, 'Enter again moves on (the song keeps no parts), Shift+Enter plays it again.'); RL.review = { items: [{ kind: 'none', b: 0 }], i: 0 }; return rlBar(); }
  RL.review = { items, i: 0 }; rlGo(); }
function rlReview(i) { const ps = partsNow(), items = ps.filter((p) => p.by === 'andy' && p.name).map((p) => ({ kind: 'part', b: p.b }));
  if (!items.length) return rlGo(); RL.review = { items, i: Math.min(i || 0, items.length - 1) }; rlGo(); }
function rlTapPart(nm) { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const ts = tapSpot(); if (!ts) return; const at = ts.b;
  let b = rlLean(at); 
  const ps = partsNow().filter((p) => nm !== 'Intro' || p.name !== 'Intro'), k = ps.findIndex((p) => Math.abs(p.b - b) < 0.01); partUndo();
  if (setParts(k >= 0 ? ps.map((p, j) => (j === k ? { ...p, name: nm, by: 'andy' } : p)) : ps.concat([{ b, name: nm, by: 'andy' }])) === false) return;
  RL.taps.push(b); draw(); updateHdr(); toast(`${nm} · bar ${barNo(b)}`, 900); }
function rlTapFill() { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const at = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (at == null) return;
  const T = rlLean(at), a = rlFillStart(T); partUndo(); setRegion('fnew', a, T); draw(); updateHdr(); toast(`Fill into bar ${barNo(T)}`, 900); }
// where the fill starts: the drum stem in the bar before the 1 it leads into, compared with the same spots a bar earlier
function rlFillStart(T) { const A = S.stemAudio && S.stemAudio.drm, bl = barLen(), fb = T - 1; if (!A || !A.mx) return fb;
  const pk = (i) => Math.max(Math.abs(A.mx[i] || 0), Math.abs(A.mn[i] || 0)), en = (b0, b1) => { const i0 = Math.max(0, Math.floor(secAt(b0) * A.sr / A.B)), i1 = Math.min(A.mx.length, Math.ceil(secAt(b1) * A.sr / A.B)); let s = 0; for (let i = i0; i < i1; i++) s += pk(i); return i1 > i0 ? s / (i1 - i0) : 0; };
  let best = fb, br = 1.1; for (const s of [T - 4, T - 3, T - 2, T - 1, T - 0.5]) { const r = en(s, T) / Math.max(1e-6, en(s - bl, T - bl)); if (r > br * 1.05) { br = r; best = s; } }
  return best; }
// D (Andy 14:55): the grid always moves underneath. A warp flag goes on that bar's 1, on the drum hit nearest it (the
// drum stem's attack, else the beat tracker's beat); with no clear hit it still goes in at the grid, to drag onto the
// hit. The old grid stays as faint dashed lines with the tempo either side (old → new), so the stretch can be seen.
function rlDrumHit(t, win = 0.15) { const A = S.stemAudio && S.stemAudio.drm; if (!A || !A.mx) return null; const per = A.B / A.sr, pk = (i) => Math.max(Math.abs(A.mx[i] || 0), Math.abs(A.mn[i] || 0));
  const i0 = Math.max(2, Math.floor((t - win) / per)), i1 = Math.min(A.mx.length - 1, Math.ceil((t + win) / per)); let best = -1, bi = -1, top = 0;
  for (let i = i0; i <= i1; i++) { top = Math.max(top, pk(i)); const r = pk(i) - pk(i - 2); if (r > best) { best = r; bi = i; } }
  return bi >= 0 && best > 0.25 * top && top > 0.02 ? (bi - 1) * per : null; }
function rlDrift() { const at = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (at == null) return; if (!S.warp) return toast('This song has no grid yet, so the drift can\'t be fixed here.', 2000); if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  // never further than under half a 16th, so a hat or ghost note next to the 1 can't win (install check: ±130 ms jumps)
  const B = rlLean(at), t = secAt(B), win = Math.min(0.15, 0.45 * (secAt(B + 0.25) - t));
  let beat = null, d = win; for (const h of (S.info.beats || [])) { const e = Math.abs(h - t); if (e < d) { d = e; beat = h; } }
  const anchor = beat != null ? beat : t; let hit = rlDrumHit(anchor, Math.min(0.04, win)), how = 'drums';  // the drum attack right at the tracker's beat
  if (hit != null && Math.abs(hit - anchor) > 0.04) hit = null;  // the attack's bin can land past the window: then trust the beat (install check, bar 6 -49 ms)
  if (hit == null && beat != null) { hit = beat; how = 'beat'; }
  if (hit == null) { hit = t; how = 'grid'; }
  const old = S.warp.map((m) => m.slice()); partUndo();
  S.warp = S.warp.filter((m) => Math.abs(m[0] - B) > 0.01).concat([[B, +hit.toFixed(4)]]).sort((a, c) => a[0] - c[0]); S.edit.markers = true; S.dirty = true;
  RL.drift.push(B); (RL.stretch = RL.stretch || []).push({ B, old }); draw(); updateHdr();
  const ms = Math.round((hit - t) * 1000);
  toast(how === 'grid' ? `Bar ${barNo(B)}: warp flag set on the grid` : `Bar ${barNo(B)}: warp flag set, grid moved ${ms > 0 ? '+' : ''}${ms} ms onto the ${how === 'drums' ? 'drum hit' : 'beat'}`, 2200, how === 'grid' ? 'No clear drum hit here. Drag the flag onto the hit when you check it.' : ''); }
// ---------- Live tempo: follow the drummer (Andy 15:17 Dec 15) ----------
// A loose song (feel Live tempo) gets a warp flag on EVERY bar's 1, walked beat by beat along the beat tracker
// (so it follows the drummer, not a straight line), each flag nudged onto the drum attack within 40 ms. The One
// stays where it is. The grid before stays on screen as faint dashed lines, so he sees where it warped.
// a real kick/snare at this beat: the drum stem's peak here is at least 35% of the loudest hit in the 2 beats around it
function rlLoud(t, w, sp) { const A = S.stemAudio && S.stemAudio.drm; if (!A || !A.mx) return false; const per = A.B / A.sr, pk = (i) => Math.max(Math.abs(A.mx[i] || 0), Math.abs(A.mn[i] || 0));
  const mx = (a, b) => { let m = 0; for (let i = Math.max(0, Math.floor(a / per)); i <= Math.min(A.mx.length - 1, Math.ceil(b / per)); i++) m = Math.max(m, pk(i)); return m; };
  const here = mx(t - w, t + w), round = mx(t - sp, t + sp); return round > 0.02 && here >= 0.35 * round; }
function rlFollowMarks() { const bs = (S.info && S.info.beats) || [], W = S.warp; if (bs.length < 16 || !W) return null;
  const t0 = secAt(0), bl = barLen(), near = (want) => { let j = -1, d = 1e9; for (let i = 0; i < bs.length; i++) { const e = Math.abs(bs[i] - want); if (e < d) { d = e; j = i; } } return j; };
  const k0 = near(t0), spb0 = (() => { const g = []; for (let i = Math.max(1, k0 - 16); i < Math.min(bs.length, k0 + 17); i++) g.push(bs[i] - bs[i - 1]); g.sort((a, b) => a - b); return g[g.length >> 1] || 0.5; })();
  const walk = (dir) => { const out = [], gaps = Array(8).fill(spb0); let t = t0; const end = dir > 0 ? (S.info.dur || bs[bs.length - 1] + 2 * spb0) : 0;
    for (;;) { const sp = gaps.slice(-8).sort((a, b) => a - b)[4], want = t + dir * sp; if (dir > 0 ? want > end - 0.05 : want < 0) return out;
      const j = near(want), got = Math.abs(bs[j] - want) <= 0.15 * sp ? bs[j] : want; out.push({ t: got, tracked: got === bs[j], sp }); gaps.push(Math.abs(got - t)); t = got; } };
  // Andy 15:40: a flag on every humanised hit made the click wobble. Each beat takes its drum hit (within 60 ms) when
  // there is one, then every beat is smoothed (straight-line fit over +-6 beats, hits only when there are 4+) and a
  // flag goes on each bar's 1: the click follows the drummer's slide and stays steady (same as the server's grid)
  const back = walk(-1).reverse(), fwd = walk(1), L = back.concat([{ t: t0, tracked: true, sp: spb0, one: true }], fwd), z = back.length;
  const T = L.map((o) => { const w = Math.min(0.06, 0.45 * o.sp / 4); let h = rlLoud(o.t, w, o.sp) ? rlDrumHit(o.t, w) : null; if (h != null && Math.abs(h - o.t) > w) h = null; o.hit = h != null; return h != null ? h : o.t; });
  const nHit = L.filter((o) => o.hit).length, mk = [];
  for (let k = 0; k < L.length; k++) { const B = k - z; if (Math.abs(B % bl) > 1e-6) continue;
    if (B === 0) { mk.push([0, +t0.toFixed(4)]); continue; }  // Groove stays where he put it
    const lo = Math.max(0, k - 6), hi = Math.min(L.length - 1, k + 6), all = []; for (let i = lo; i <= hi; i++) all.push(i);
    const hs = all.filter((i) => L[i].hit), use = hs.length >= 4 ? hs : all; if (use.length < 3) continue;
    const n = use.length, mx = use.reduce((a, i) => a + i, 0) / n, my = use.reduce((a, i) => a + T[i], 0) / n;
    let sxy = 0, sxx = 0; use.forEach((i) => { sxy += (i - mx) * (T[i] - my); sxx += (i - mx) * (i - mx); });
    const t = sxx ? my + sxy / sxx * (k - mx) : T[k]; if (t >= 0) mk.push([B, +t.toFixed(4)]); }
  mk.sort((a, b) => a[0] - b[0]); return { mk, nHit, nBeat: mk.length, nNone: 0 }; }
function rlFollow(quiet) { if (!S.warp || !S.info) return; if (isLocked()) return quiet ? null : toast(VER_MSG, 3000, VER_TIP);
  const r = rlFollowMarks(); if (!r || r.mk.length < 4) return quiet ? null : toast('Not enough beats heard to follow the drummer here.', 2000);
  const old = S.warp.map((m) => m.slice()); partUndo(); RL.follow = { rel: S.song, old, kind: 'live' }; S.warp = r.mk; S.edit.markers = true; S.dirty = true; RL.stretch = []; draw(); updateHdr();
  toast(`Live tempo: a warp flag on every bar's 1 (${r.mk.length})`, 4000, `Follows ${r.nHit} drum hits, smoothed so the click stays steady. Dashed lines = the old grid.`); }
function rlUnfollow() { const f = RL.follow; if (!f || f.rel !== S.song) return; S.warp = f.old; RL.follow = null; S.edit.markers = true; S.dirty = true; draw(); updateHdr(); }
// Andy 15:51: picking Straight / Shuffle / Triplet after a Live tempo grid shows the fix at once: a straight grid
// from The One, its tempo the one that puts the most drum-stem hits on a 16th (searched +-8% around the grid's
// average, like the server's straight test). Night and Morning: the tracker wandered on a steady 128 groove.
function rlStraightFit() { const A = S.stemAudio && S.stemAudio.drm, W = S.warp; if (!A || !A.mx || !W || W.length < 2) return null;
  const per = A.B / A.sr, n = A.mx.length, pk = (i) => Math.max(Math.abs(A.mx[i] || 0), Math.abs(A.mn[i] || 0)), v = new Float32Array(n);
  for (let i = 0; i < n; i++) v[i] = Math.max(0, pk(i) - pk(Math.max(0, i - 2)));  // the rise = the attack
  const srt = Array.from(v).sort((a, b) => a - b), top = srt[Math.floor(0.995 * (n - 1))], r = Math.max(1, Math.round(0.05 / per)), on = [];
  for (let i = r; i < n - r; i++) { if (v[i] < 0.3 * top) continue; let m = true; for (let j = i - r; j <= i + r; j++) if (v[j] > v[i]) { m = false; break; } if (m) on.push((i - 1) * per); }
  if (on.length < 32) return null;
  const t0 = secAt(0), a = W[0], z = W[W.length - 1], bpm0 = 60 * (z[0] - a[0]) / (z[1] - a[1]); if (!(bpm0 > 0)) return null;
  const k = bpm0 < 90 ? 2 : 1; let best = { share: -1 };
  for (let f = -0.08; f <= 0.08001; f += 0.00025) { const step = 60 / (bpm0 * k * (1 + f)) / 4;
    for (let ph = -0.01; ph <= 0.01001; ph += 0.005) { let c = 0; for (const t of on) { let q = (t - t0 - ph) % step; if (q < 0) q += step; if (Math.min(q, step - q) <= 0.025) c++; }
      if (c > best.share) best = { share: c, bpm: bpm0 * (1 + f), ph }; } }
  best.share /= on.length; return best; }
function rlStraight() { if (isLocked()) return; const f = rlStraightFit(); if (!f) return toast('The drums are still loading, so the straight grid can\'t be fitted yet.', 2000);
  const t0 = secAt(0) + f.ph, spb = 60 / f.bpm, dur = S.stemAudio.drm.mx.length * S.stemAudio.drm.B / S.stemAudio.drm.sr, bl = barLen();
  const pre = Math.floor(t0 / spb / bl) * bl, post = Math.floor((dur - t0) / spb / bl) * bl, old = S.warp.map((m) => m.slice()); partUndo();
  S.warp = [[0, +t0.toFixed(4)], [post, +(t0 + post * spb).toFixed(4)]]; if (pre > 0) S.warp.unshift([-pre, +(t0 - pre * spb).toFixed(4)]);
  RL.follow = { rel: S.song, old, kind: 'straight' }; S.edit.markers = true; S.dirty = true; RL.stretch = []; draw(); updateHdr();
  toast(`Straight grid from Bar 1: ${f.bpm.toFixed(2)} BPM`, 4000, `${Math.round(f.share * 100)}% of the drum hits land on a 16th. Dashed lines = the grid before. Enter keeps it.`); }
const rlManyFlags = () => S.warp && S.info && S.warp.length > 0.5 * ((S.info.beats || []).length / barLen());
const rlIsLive = () => typeof tfCur === 'function' && !!tfCur().live;
function rlDrawFollow() { const f = RL.follow; if (!f || f.rel !== S.song || !S.warp) return; const cv = $('#cv'); if (!cv) return; const g = cv.getContext('2d'), Wd = cv.clientWidth, H = cv.clientHeight, bl = barLen();
  const b0 = Math.floor(((S.p0 || 0) - 16) / bl) * bl, b1 = b0 + 2000 * bl; g.save(); g.strokeStyle = 'rgba(255,165,41,.45)'; g.lineWidth = 1; g.setLineDash([3, 3]);
  for (let b = b0; b <= b1; b += bl) { const x = Math.round(beatToX(beatAt(secAt(b, f.old)), Wd)) + .5; if (x < 0) continue; if (x > Wd) break; g.beginPath(); g.moveTo(x, WARP_LANE); g.lineTo(x, H); g.stroke(); }
  g.restore(); }
// the stretch around each D flag: the grid before (faint dashed lines) and the tempo either side, old → new
function rlBpm(W, b0, b1) { const t0 = secAt(b0, W), t1 = secAt(b1, W); return t1 > t0 ? 60 * (b1 - b0) / (t1 - t0) : null; }
function rlDrawStretch() { const L = RL.stretch; if (!L || !L.length || !S.warp) return; const cv = $('#cv'); if (!cv) return; const g = cv.getContext('2d'), Wd = cv.clientWidth, H = cv.clientHeight, q = rlQ();
  for (const st of L) { if (beatToX(st.B, Wd) < -200 || beatToX(st.B, Wd) > Wd + 200) continue; const k = S.warp.findIndex((m) => Math.abs(m[0] - st.B) < 0.01); if (k < 0) continue;
    const a = k > 0 ? S.warp[k - 1][0] : st.B - 8, b = k < S.warp.length - 1 ? S.warp[k + 1][0] : st.B + 8, on = q && q.kind === 'drift' && Math.abs(q.b - st.B) < 0.01;
    g.save(); g.strokeStyle = on ? 'rgba(255,165,41,.85)' : 'rgba(255,165,41,.6)'; g.lineWidth = 1; g.setLineDash([3, 3]);
    for (let x0 = Math.ceil(a); x0 <= b; x0++) { const x = Math.round(beatToX(beatAt(secAt(x0, st.old)), Wd)) + .5; if (x < 0 || x > Wd) continue; g.beginPath(); g.moveTo(x, WARP_LANE); g.lineTo(x, H); g.stroke(); }  // where each beat sat before
    g.setLineDash([]); g.font = `400 12px ${FONT}`; g.textBaseline = 'top';
    const lab = (x, s0, s1) => { const o = rlBpm(st.old, s0, s1), n = rlBpm(S.warp, s0, s1); if (!o || !n) return; const tx = `${o.toFixed(1)} → ${n.toFixed(1)} BPM`, w = g.measureText(tx).width + 10;
      g.fillStyle = 'rgba(20,20,20,.8)'; g.fillRect(x - w / 2, WARP_LANE + 4, w, 17); g.fillStyle = on ? '#ffa529' : '#ddd'; g.fillText(tx, x - w / 2 + 5, WARP_LANE + 7); };
    lab(beatToX(Math.max((a + st.B) / 2, st.B - 3), Wd), a, st.B); lab(beatToX(Math.min((st.B + b) / 2, st.B + 3), Wd), st.B, b); g.restore(); } }  // labels beside the flag, so they show when zoomed in
function rlSkipAhead() { if (!RL.play) return; const at = S.playBeat != null ? S.playBeat : 0, bl = barLen(), nx = (RL.likely || []).find((b) => b - 2 * bl > at + bl * 0.5);
  if (nx == null) return toast('No more likely changes', 1800, 'Enter ends the play-through.'); play(null, Math.max(0, secAt(nx - 2 * bl))); }

// ---------- key: each choice's chord over the loop ----------
const RL_PC = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
function rlChord(key) { rlStopChord(); if (typeof actx === 'undefined' || !actx) return; const m = /^([A-G])([#b]?)(m?)/.exec(String(key || '')); if (!m) return;
  const pc = (RL_PC[m[1]] + (m[2] === '#' ? 1 : m[2] === 'b' ? -1 : 0) + 12) % 12, root = 48 + pc, notes = [root - 12, root, root + (m[3] ? 3 : 4), root + 7], w = actx.currentTime, g = actx.createGain();
  g.gain.setValueAtTime(0, w); g.gain.linearRampToValueAtTime(0.06, w + 0.25); g.connect(actx.destination);
  const os = notes.map((n) => { const o = actx.createOscillator(); o.type = 'triangle'; o.frequency.value = 440 * Math.pow(2, (n - 69) / 12); o.connect(g); o.start(w); return o; });
  RL.chord = { g, os }; }
function rlStopChord() { const c = RL.chord; RL.chord = null; if (!c) return; const w = actx.currentTime; try { c.g.gain.cancelScheduledValues(w); c.g.gain.setValueAtTime(c.g.gain.value, w); c.g.gain.linearRampToValueAtTime(0, w + 0.15); c.os.forEach((o) => o.stop(w + 0.2)); } catch (x) {} }
function rlKeyPick(j) { const o = ((M().key_check || {}).options || [])[j]; if (!o) return; RL.keyPick = o.key; RL.keyIdx = j; rlChord(o.key); if (!S.playing) rlLoop(); rlBar(); }

// ---------- Skip asks why ----------
function rlSkipMenu(btn) { let m = $('#rlskipm'); if (m) { m.remove(); return; } m = document.createElement('div'); m.id = 'rlskipm'; m.setAttribute('role', 'menu');
  m.innerHTML = '<button class="on" data-rlw="later" role="menuitem">Not now <small>to the end of the list · Enter</small></button><button data-rlw="bad" role="menuitem">Bad file <small>goes to Problems</small></button><button data-rlw="nobeat" role="menuitem">No beat <small>clips start at the first sound</small></button>';
  const r = btn.getBoundingClientRect(); m.style.left = Math.max(4, r.right - 230) + 'px'; m.style.top = r.bottom + 4 + 'px'; document.body.appendChild(m);
  m.addEventListener('click', (e) => { const b = e.target.closest('[data-rlw]'); if (b) rlSkip(b.dataset.rlw); }); }
async function rlSkip(why) { const m = $('#rlskipm'); if (m) m.remove(); const rel = S.song; if (!rel) return;
  if (why === 'remove') {  // Andy 2026-12-16 05:29-05:30: right-click > Remove on the song being learned (its library row): Remove, then the next song
    const nx = rlNext(rel); rlEndPlay(true); stop(); rlStopChord();
    if (!(await removeSongs(rel))) return;
    const p = rlPos(); delete p[rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p));
    if (nx && nx !== rel) rlOpen(nx); return; }
  if (why === 'nobeat' && !(await askBox('No beat in this song?', 'No beat', 'Enter', 'Every clip starts at the first sound and the song leaves Check.'))) return;
  rlEndPlay(true); stop(); rlStopChord();
  if (why === 'later') rlKeepAppParts(); if (S.dirty && !isLocked() && why === 'later') await saveSong(true, false, false, true);  // his answers so far are kept
  try { const x = await api('/api/train/skip', { rel, why }); trecSet(rel, x.rec || {}); } catch (y) { return toast(y.message, 4000); }
  if (why === 'bad') { const t = trayOf(rel); if (t) { t.st = 'failed'; t.flags = ['damaged file? Andy marked it a bad file in Check'].concat(t.flags || []); } }
  const p = rlPos(); delete p[rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p));
  const nx = rlNext(rel); listChanged(); renderTray(); refreshTray();
  const said = { later: 'Skipped for now (it comes back at the end)', bad: 'Moved to Problems as a bad file', nobeat: 'Marked No beat' }[why];
  if (nx) { toast(`${said} · next: ${rlName(nx)}`, 3000); rlOpen(nx); } else toast(`${said}. No more songs to check here.`, 4000); }

// ---------- the order: runs of 5 songs of one kind, skipped songs at the end ----------
// Andy 06:37 Dec 16: songs loaded for a Groove re-check (train "why" starts "Groove re-check") come first in Learn
const rlRecheck = (rel) => /^Groove re-check/.test((((S.train && S.train.songs) || {})[rel] || {}).why || '');
function rlOrder(rows) { const T = (S.train && S.train.songs) || {}, sk = (d) => (T[d.rel] || {}).skipped_at || 0, un = rows.filter((d) => !sk(d));
  return un.filter((d) => rlRecheck(d.rel)).concat(un.filter((d) => !rlRecheck(d.rel)), rows.filter((d) => sk(d)).sort((a, b) => sk(a) - sk(b))); }
function rlNext(cur) { return checkNext(cur, rlNextOwn); }  // test run, then the main button's list (maingo.js checkNext)
function rlNextOwn(cur) {
  const lib = S.lib || [], open = trainRows(lib, 'open').map((d) => d.rel).filter((r) => r !== cur), todo = trainRows(lib, 'todo').filter((d) => d.rel !== cur);
  if (open.length) return open[0];
  const rc = todo.find((x) => rlRecheck(x.rel) && !((S.train.songs || {})[x.rel] || {}).skipped_at); if (rc) return rc.rel;
  // Andy 16:36 Dec 16: the open test run's songs next, in order, until the run is done
  const tr = typeof inTestRun === 'function' && todo.find((x) => inTestRun(x.rel) && !((S.train.songs || {})[x.rel] || {}).skipped_at); if (tr) return tr.rel;
  const run = S.railsRun; if (run && run.n < 5) { const d = todo.find((x) => kindOf(trayOf(x.rel)) === run.kind && !((S.train.songs || {})[x.rel] || {}).skipped_at); if (d) return d.rel; }
  return (todo[0] || {}).rel || null; }
// Andy 06:40 Dec 16: before Learn moves on to another batch (the Groove re-check songs, a group loaded with a reason,
// a run of one kind of song), it asks: Continue (Enter) or Stay (Esc: the batch he was on, if any of it is left).
function rlBatch(rel) { const why = (((S.train && S.train.songs) || {})[rel] || {}).why || '';
  return rlRecheck(rel) ? 'recheck' : typeof inTestRun === 'function' && inTestRun(rel) ? 'test' : why ? 'why:' + why : 'kind:' + kindOf(trayOf(rel)); }
function rlBatchName(rel) { const b = rlBatch(rel), n = trainRows(S.lib || [], 'todo').filter((d) => rlBatch(d.rel) === b).length, s = n === 1 ? '' : 's';
  if (b === 'test') { const r = testRun(), left = r ? testTodo().size : n; return `${r ? r.name : 'the test run'}: ${left} song${left === 1 ? '' : 's'} to go`; }
  return b === 'recheck' ? `${n} Bar 1 re-check song${s} (yours vs the new rule)` : b.startsWith('why:') ? `${n} song${s} loaded for: ${b.slice(4)}` : `${n} ${kindWords(trayOf(rel))} song${s}`; }
function rlBatchAsk(rel, cur) { let el = $('#rlbatch'); const ww = $('#wavewrap'); if (!ww) return; if (!el) { el = document.createElement('div'); el.id = 'rlbatch'; el.setAttribute('role', 'dialog'); }
  el.innerHTML = `<div class="bq">Next: ${esc(rlBatchName(rel))}</div><div class="bf"><button class="tb go" data-rlb="go">Continue ↵</button><button class="tb" data-rlb="stay">Stay <small>Esc</small></button></div>`;
  RL.batchAsk = { rel, cur }; batchPlace(el); el.style.display = 'flex'; el.querySelector('[data-rlb=go]').focus(); }
function rlBatchEnd(go) { const a = RL.batchAsk, el = $('#rlbatch'), t = $('#rptop .tcheck'); if (el) el.style.display = 'none'; if (t) t.style.display = ''; RL.batchAsk = null; if (!a) return;
  if (go) { RL.batchOk = a.rel; return rlOpen(a.rel); }
  const same = a.cur && trainRows(S.lib || [], 'todo').find((d) => d.rel !== a.cur && rlBatch(d.rel) === rlBatch(a.cur));
  if (same) { RL.batchOk = same.rel; return rlOpen(same.rel); }
  toast('Staying on this song. Nothing left in that batch; Next song moves on when you want.', 3000); }
addEventListener('click', (e) => { const b = e.target.closest('#rlbatch [data-rlb]'); if (b) rlBatchEnd(b.dataset.rlb === 'go'); });
addEventListener('keydown', (e) => { if (!RL.batchAsk) return; if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); rlBatchEnd(e.key === 'Enter'); } }, true);
function rlCountRun(rel) { const k = kindOf(trayOf(rel)), run = S.railsRun; if (run && run.kind === k) run.n++; else S.railsRun = { kind: k, n: 1 }; }
function rlOpen(rel) { S.railsNavUntil = Date.now() + 4000;  // Andy 05:30 Dec 16: the song being learned shows in the library (right-click there to remove it)
  return Promise.resolve(openSong(rel, false, true)).then((r) => { const row = rowEl(rel); if (row) row.scrollIntoView({ block: 'nearest' }); return r; }); }

// ---------- every 10 songs set: a short score check ----------
const RL_BOARD = [['one', 'Bar 1'], ['tempo', 'Tempo'], ['intro', 'Intro'], ['parts', 'Parts'], ['fills', 'Fills']];
function rlBoard() { const B = S.tuning && S.tuning.board, o = {}; if (!B) return null; for (const [k] of RL_BOARD) { const x = (B.markers || {})[k]; if (x && x.of) o[k] = Math.round(100 * x.right / x.of); } return o; }
async function rlPause() { S.railsPause = true; stop(); rlStopChord(); if (typeof loadTuning === 'function') await loadTuning(); const now = rlBoard() || {}, was = S.railsBoard0 || {};
  const rows = RL_BOARD.filter(([k]) => now[k] != null).map(([k, l]) => `<span class="rlsc">${l} <b>${was[k] != null && was[k] !== now[k] ? `${was[k]}% → ` : ''}${now[k]}%</b></span>`).join(' · ');
  let el = $('#rlpause'); if (!el) { el = document.createElement('div'); el.id = 'rlpause'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Score check'); document.body.appendChild(el); }
  el.innerHTML = `<div class="rlpb"><div class="rlpt">${RL.setN} songs set</div><div class="rlps">${rows || 'Scores update after the next check.'}</div><div class="rlpbtn"><button class="tb go" data-rlp="go">Keep going ↵</button><button class="tb" data-rlp="stop">Stop</button></div></div>`;
  el.style.display = 'flex'; el.onclick = (e) => { const b = e.target.closest('[data-rlp]'); if (b) rlPauseEnd(b.dataset.rlp === 'go'); }; }
function rlPauseEnd(go) { const el = $('#rlpause'); if (el) el.style.display = 'none'; S.railsPause = false; S.railsBoard0 = rlBoard() || S.railsBoard0; if (go) { if (S.song === RL.rel) rlGo(); } else railsLeave(); }

// ---------- focus mode ----------
function rlFocus(q) { document.querySelectorAll('#songbar .rlon, #songbar .rlup').forEach((x) => x.classList.remove('rlon', 'rlup'));
  const on = (sel) => { const x = $(sel); if (!x) return; x.classList.add('rlon'); for (let p = x.parentElement; p && p.id !== 'sbmid'; p = p.parentElement) p.classList.add('rlup'); };
  if (q && q.k === 'count') ['#tfbtn', '#tfprev', '#tfnext', '#tftap', '#tempotxt'].forEach(on); if (q && q.k === 'key') on('#keybtn');
  // a round that asks only his parts: the grid can be fixed there too, so the tempo and Warp aren't dimmed (Andy 18:28 Dec 29)
  if (q && q.k === 'pline' && tPartsAgain()) ['#tfbtn', '#warpbtn'].forEach((sel) => { let x = $(sel); while (x && x.parentElement && x.parentElement.id !== 'sbmid') x = x.parentElement; if (x) x.classList.add('rlup'); }); }
// UX audit Dec 15: leaving Learn (another left icon, Esc, folding the panel) stops its loop too; only the Parts
// play-through was stopped, so a question's 2-bar loop kept playing under Folders and Export.
function rlBody() { const on = railsOn(), was = RL.wasOn; RL.wasOn = on; document.body.classList.toggle('rails', on); if (on !== !!was && typeof applySizes === 'function') { applySizes(); if (typeof draw === 'function' && S.full) requestAnimationFrame(() => draw()); } if (!on) rlHint(null); if (!on && RL.play) rlEndPlay(true); else if (!on && was && S.playing) stop(); }
// Andy 2026-12-16 05:31: "open it automatically but go to it in the library row": scroll the list to the Learn song once per song.
// (rowEl draws the row first in folders over 300 songs, which only draw the rows in view)
function rlShowRow() { if (!railsOn() || !S.song) { RL.rowFor = null; return; } if (RL.rowFor === S.song) return;
  const row = rowEl(S.song); if (!row) return; RL.rowFor = S.song; row.scrollIntoView({ block: 'center' }); }
// audit Dec 16: leaving (Esc, Not now) before tapping anything puts the app's parts back, so the song doesn't show
// (or save) a part strip emptied by the play-through
function rlKeepAppParts() { if (RL.cleared !== S.song) return; RL.cleared = null; if (S.dirty || !S.edit || !S.edit.parts) return; delete S.edit.parts; if (typeof draw === 'function' && S.full) draw(); if (typeof updateHdr === 'function') updateHdr(); }
function railsLeave(ok) { if (!ok && typeof hasMoves === 'function' && hasMoves() && !S.leave) return leaveAsk(null, { rails: true });  // moves are a draft: ask before leaving Check (Andy Dec 18)
  rlSavePos(); rlEndPlay(true); rlStopChord(); clearTimeout(RL.sigT); clearTimeout(S.tfT); stop(); const rel = S.song;  // pending loop restarts die too (Night and Morning: the loop kept playing after Esc)
  rlKeepAppParts();  // (his moves were kept or thrown away by the question above)
  S.railsOff = true; rlBody(); setTimeout(() => { if (!railsOn() && S.playing && S.playL) stop(); }, 0); toast('Left Check', 3000, 'Check on the Lab tab brings you back to this song and question.'); }

// ---------- keys (window, capture, registered before train.js and core.js so these come first) ----------
// Andy 06:10 Dec 16: the number pad sets parts too. Numpad keys can arrive as Clear/PageDown/End (Num Lock off), so
// they're re-sent as plain digits; Numpad 0 = ` (Intro), since the pad has no ` key.
addEventListener('keydown', (e) => { const m = /^Numpad([0-9])$/.exec(e.code || ''); if (!m || e.isTrusted === false || e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,select,textarea')) return;
  const key = m[1];  /* Dec 22: Numpad 1 = Intro now (was 0 = `) */ e.preventDefault(); e.stopImmediatePropagation();
  e.target.dispatchEvent(new KeyboardEvent('keydown', { key, code: e.code, shiftKey: e.shiftKey, repeat: e.repeat, bubbles: true, cancelable: true })); }, true);
addEventListener('keydown', (e) => {
  // Enter while the next song is still opening (its questions aren't up yet) used to answer its whole step unseen, or Set it
  if (e.key === 'Enter' && typeof S !== 'undefined' && S.song && railsOn() && RL.rel !== S.song && !S.leave && !S.pv && !e.target.matches('input,select,textarea') && !document.querySelector('.waveask, #rlbatch')) { e.preventDefault(); e.stopImmediatePropagation(); return; }
  if (typeof S === 'undefined' || !railsOn() || !S.song || !S.info || RL.rel !== S.song || S.leave || S.pv || e.target.matches('input,select,textarea')) return;
  if (document.querySelector('#track > .waveask')) return;  // a question over the waveform (Tap's Set to N, bars still off) answers its own keys
  const k = e.key, plain = !e.metaKey && !e.ctrlKey && !e.altKey, stop2 = () => { e.preventDefault(); e.stopImmediatePropagation(); }, q = rlQ();
  if ($('#rlpause') && $('#rlpause').style.display === 'flex') { if (k === 'Enter') { stop2(); rlPauseEnd(true); } else if (k === 'Escape') { stop2(); rlPauseEnd(false); } return; }
  const sm = $('#rlskipm'); if (sm) { if (k === 'Enter') { stop2(); return rlSkip('later'); } if (k === 'Escape') { stop2(); return sm.remove(); } }
  if (k === 'Escape' && plain && !e.shiftKey) { const cm = $('#ctx'); if (cm && cm.style.display === 'block') return; if (S.selRange || S.sel === 'part' || S.sel === 'rg') return; stop2(); return railsLeave(); }
  if (k === 'Enter' && (e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && rlOnParts()) { stop2(); if (!e.repeat) rlPartsDone(); return; }
  if (k === 'Enter' && (e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && typeof tWarpOnly === 'function' && tWarpOnly()) { stop2(); if (!e.repeat) rlAllRight(); return; }  // Andy 19:08 Dec 24: one key when Scan got it all
  if (k === 'Enter' && plain) { stop2(); if (e.repeat) return; if (!e.shiftKey && typeof handNextUnsure === 'function' && handNextUnsure()) return; return e.shiftKey ? rlBack() : rlYes(); }
  if (!q || !plain) return;
  if (q.k === 'grid' && /^[1-9]$/.test(k) && !e.shiftKey) { const l = gridList()[+k - 1]; if (l) { stop2(); return gridUse(l[0]); } }  // grids.js
  if (q.k === 'count' && (typeof handOn === 'function' && handOn()) && !S.hand.bpm && /^[1-7]$/.test(k)) { const o = handPicks()[+k - 1]; if (o) { stop2(); return handPickPair(o); } }  // Andy's grill Dec 23: 1 = Scan's pair (as Enter), 2-7 the other readings
  if (q.k === 'count' && /^[1-7]$/.test(k) && !e.shiftKey) { const o = tfList()[+k - 1]; if (o) { stop2(); tfPick(o); return rlBar(); } }
  if (q.k === 'count' && (typeof handOn === 'function' && handOn()) && !S.hand.bpm && /^[89]$/.test(k)) { const o = rlPartPicks()[+k - 8]; if (o) { stop2(); return handSetTempo(o.bpm); } }
  if (q.k === 'end' && (typeof handOn === 'function' && handOn()) && (k === 'q' || k === 'Q')) { stop2(); return quantizeWhole(k === 'Q' || e.shiftKey ? 'bar' : 'beat'); }  // Andy's card 23:06 Dec 20
  if (q.k === 'key' && /^[1-9]$/.test(k) && !e.shiftKey) { stop2(); return rlKeyPick(+k - 1); }
  if (q.k === 'intro' && k === '1') { stop2(); return rlIntroTap(); }
  if (q.k === 'play' && RL.play) {
    if (/^[1-8]$/.test(k) && !e.shiftKey && partForKey(k)) { stop2(); return rlTapPart(partForKey(k)); }  // 1-8 = the parts (Andy 2026-12-22)
    if ((k === 'f' || k === 'F') && !e.shiftKey) { stop2(); return rlTapFill(); }
    if ((k === 'd' || k === 'D') && !e.shiftKey) { stop2(); return rlDrift(); }
    if (k === 'ArrowRight' && !e.shiftKey && rlSkipOn()) { stop2(); return rlSkipAhead(); }
    return; }
  // a highlight + a number in the Parts test makes a new part there (a post-chorus Scan missed: highlight, 8); else it renames the line
  if ((RL.review || q.k === 'pline') && q.kind === 'part' && /^[1-8]$/.test(k) && !e.shiftKey && partForKey(k) && !(q.k === 'pline' && rlTarget() === 'range')) { stop2(); return q.k === 'pline' && rlTarget() === 'spot' ? rlSpotPart(partForKey(k)) : rlRename(partForKey(k)); }
}, true);
function rlIntroTap() { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const at = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (at == null) return;
  const b = rlLean(at); if (b >= -0.01) { const ps = partsNow().filter((p) => p.name !== 'Intro' || Math.abs(p.b) < 0.01), k = ps.findIndex((p) => Math.abs(p.b) < 0.01); partUndo();  // Andy 10:18: the Intro can start on the Groove
    setParts(k >= 0 ? ps.map((p, j) => (j === k ? { ...p, name: 'Intro', by: 'andy' } : p)) : ps.concat([{ b: 0, name: 'Intro', by: 'andy' }])); toast('Intro starts on Bar 1', 1200); }
  else { tTake({ k: 'intro', t: secAt(b), exact: true }); toast(`Intro starts at bar ${barNo(b)}`, 1200); }
  ttick('intro'); RL.sig = null; setTimeout(() => { if (railsOn() && rlQ() && rlQ().k === 'intro') { rlLoop(); rlBar(); } }, 150); }
// the part a number key names: always the part at the line the question asks about, wherever the play line is (Andy
// 2026-12-22 04:12: the loop starts a bar before the line, and pressing 2 there must name that line's part, not the one playing)
function rlRenameIdx(q, ps) { return ps.findIndex((p) => Math.abs(p.b - q.b) < 0.6); }
function rlRename(nm) { const q = rlQ(), ps = partsNow(), j = rlRenameIdx(q, ps); if (j < 0) return; if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  partUndo(); const { unsure, at, src, ...pj } = ps[j]; if (setParts(ps.map((p, i) => (i === j ? { ...pj, name: nm, by: 'andy' } : p))) === false) return; draw(); updateHdr(); rlBar(); toast(partLabels(partsNow())[j] || nm, 900); }

// ---------- hooks into the other screens (after every screen has loaded and hooked its own) ----------
function railsInit() {
  onAfter('sbPut', 'rails', 40, (r, k, rel) => { if (S.song === rel) rlLaneChanged(k); });  // a stem's answers changed: its lane question ticks
  // hooks into the other screens (hooks.js; order 40: rails runs after train, process and the frame)
  onBefore('tfPick', 'rails', 40, () => { RL.feelWas = tfCur().feel; RL.liveWas = !!tfCur().live; });
  onAfter('tfPick', 'rails', 40, (r, o) => { if (!railsOn() || !S.song || !o) return; const kind = RL.follow && RL.follow.rel === S.song ? RL.follow.kind : null;
    if (!!o.live !== RL.liveWas) {  // Andy 05:41 Dec 16: the Live switch moves the grid; the feel only changes the beat's subdivision
      if (o.live) { if (kind === 'straight') rlUnfollow(); else if (!kind) rlFollow(); }  // back to the drummer-following grid
      else if (kind === 'live') rlUnfollow();
      else if (!kind && rlManyFlags()) rlStraight(); }
    else if (o.feel !== RL.feelWas && !o.live && !kind && rlManyFlags()) rlStraight(); });
  onAfter('trainGo', 'rails', 40, () => { if (railsOn()) { const back = RL.backTo; RL.backTo = null; rlStart(S.tstep || 0, back === 'last' ? 99 : null); } });
  /* the Next lives in the question strip only (Andy 2026-12-15 15:56) */
  // the step's own question would replace the buttons under his mouse
  onBefore('tBar', 'rails', 40, () => { if (!(railsOn() && S.song && RL.rel === S.song && S.info && S.infoRel === S.song && $('#tqbar'))) return null;
    rlBar(); return { skip: true }; });
  onAfter('tBar', 'rails', 40, () => { rlBody(); if (railsOn()) { rlBar(); rlFocus(rlQ()); } });
  onBefore('trainConfirm', 'rails', 40, () => { const on = railsOn(); RL.confirming = { rel: S.song, on }; if (on) { rlEndPlay(true); rlStopChord(); S.railsNavUntil = Date.now() + 6000; } });
  onAfter('trainConfirm', 'rails', 40, () => { const c = RL.confirming || {}; RL.confirming = null;
    if (c.on && c.rel) { const p = rlPos(); delete p[c.rel]; localStorage.setItem('stemapp.railsPos', JSON.stringify(p)); RL.setN++; rlCountRun(c.rel); if (RL.setN % 10 === 0) rlPause(); } });
  onBefore('trainNextAfter', 'rails', 40, (cur) => (railsOn() ? { skip: true, value: rlNext(cur) } : null));
  onFilter('trainRows', 'rails', 40, (r, lib, sub) => (sub === 'todo' || (sub == null && S.tsub !== 'open' && S.tsub !== 'bulk') ? rlOrder(r) : r));
  onBefore('openSong', 'rails-batch', 39, (rel, keepView, force) => { const cur = S.song;
    if (!railsOn() || !force || !cur || !rel || rel === cur || RL.batchOk === rel || rlBatch(rel) === rlBatch(cur)) { if (RL.batchOk === rel) RL.batchOk = null; return null; }
    rlBatchAsk(rel, cur); return { skip: true }; });
  onBefore('openSong', 'rails', 40, (rel, keepView, force) => {
    if (railsOn() && S.song && rel && rel !== S.song && !force) S.railsNavUntil = Date.now() + 4000; return null; });  // Andy Dec 19: any library song opens during Check/tests
  onAfter('renderTray', 'rails', 40, () => rlShowRow());  // the Learn song's library row, also on first entry and in long (drawn-in-view) lists
  onAfter('openSong', 'rails', 40, () => setTimeout(rlShowRow, 0));
  if (typeof tfPreview === 'function') onAfter('tfPreview', 'rails', 40, () => { if (railsOn() && rlQ() && rlQ().k === 'count') { rlLoop(); rlBar(); } });
  if (typeof tfTap === 'function') onAfter('tfTap', 'rails', 40, () => rlTapCheck());
  onAfter('draw', 'rails', 40, () => { if (railsOn()) { rlKeepLeft(); rlFollowPick(); rlWatch(); rlDrawTicks(); rlDrawStretch(); rlDrawFollow(); } });
  onAfter('stop', 'rails', 40, () => { if (RL.play && S.playBeat != null && S.full && S.playBeat >= beatAt(S.full.dur) - 0.5) setTimeout(() => { if (RL.play) rlEndPlay(); }, 0); });  // the song ran out: the review starts
  S.railsBoard0 = null; if (typeof loadTuning === 'function' && S.folder) loadTuning().then(() => { S.railsBoard0 = rlBoard(); }).catch(() => {});
  rlBody();
}
// the song he was learning in this folder, if it still needs learning and isn't open
function rlLast() { const last = rlPos()['folder:' + (S.folder || '')]; return last && (S.lib || []).some((d) => d.rel === last) && typeof stepKeyOf === 'function' && stepKeyOf(last) === 'answer' ? last : null; }
function rlResume() { rlBody(); if (!railsOn() || !S.song || !S.info) return; if (RL.rel !== S.song && typeof trainOpened === 'function') trainOpened(S.song); else if (RL.rel === S.song) rlGo(); }
// tapped tempo far from every choice: the song is flagged on its row (Andy 10:08)
function rlTapCheck() { if (!railsOn() || !rlQ() || rlQ().k !== 'count' || typeof tfTaps === 'undefined' || tfTaps.length < 4) return;
  const bpm = 60000 / ((tfTaps[tfTaps.length - 1] - tfTaps[0]) / (tfTaps.length - 1)), b = tfBase(), raw = tfRaw() / b.mult, off = Math.min(...[0.5, 1, 2].map((m) => Math.abs(bpm / (raw * m * b.mult) - 1)));
  setTimeout(() => { if (rlQ() && rlQ().k === 'count') rlBar(); }, 50);
  if (off > 0.08 && !RL.flagged) { RL.flagged = S.song; api('/api/train/skip', { rel: S.song, why: 'flag', note: `tapped ${Math.round(bpm)} BPM, far from every choice` }).then((x) => trecSet(S.song, x.rec || {})).catch(() => {});
    toast(`Tapped ${Math.round(bpm)} BPM: no close match, song flagged`, 3500, 'Pick the closest.'); } }
// "Show likely changes" (Settings, off by default): faint ticks where the app thinks the song changes, during the play-through
function rlDrawTicks() { if (!RL.play || !rlTicksOn() || !RL.likely) return; const cv = $('#cv'); if (!cv) return; const g = cv.getContext('2d'), W = cv.clientWidth;
  g.save(); g.strokeStyle = 'rgba(255,165,41,.75)'; g.lineWidth = 2; g.setLineDash([3, 3]); for (const b of RL.likely) { const x = Math.round(beatToX(b, W)) + .5; if (x < 0 || x > W) continue; g.beginPath(); g.moveTo(x, 18); g.lineTo(x, 34); g.stroke(); } g.restore(); }
addEventListener('DOMContentLoaded', () => setTimeout(railsInit, 0));
addEventListener('pointerdown', (e) => { const m = document.getElementById('rlskipm'); if (m && !e.target.closest('#rlskipm,.rlskip')) m.remove(); }, true);
