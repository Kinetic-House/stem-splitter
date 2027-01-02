'use strict';
// ---------- save / confirm ----------
// the one warp marker dragged onto a later 1 since the last save (Andy 05:09): it becomes the Section
function movedSection() {
  if (((S.info && S.info.mark && S.info.mark.my_markers) || []).length > 1) return null;  // a song he already warped by hand: one more marker is just a marker (Speed of Life, Dec 29: it became the Section and took his Post from bar 17 to 35)
  if (!S.edit.markers || !S.info || !S.info.warp || !S.info.warp.markers || !S.warp) return null;
  const old = new Map(S.info.warp.markers.map((m) => [m[0], m[1]]));
  const moved = S.warp.filter((m) => Math.abs(m[0]) >= 2 && (!old.has(m[0]) || Math.abs(old.get(m[0]) - m[1]) > 0.002));
  const added = S.warp.length - S.info.warp.markers.length, removed = S.info.warp.markers.some((m) => !S.warp.some((q) => q[0] === m[0]));
  return moved.length === 1 && added <= 1 && !removed && moved[0][0] >= barLen() && onOne(moved[0][0]) ? moved[0] : null;
}
// Andy 20:44 Dec 16: "groove rebuild as I edit it but make it smooth when they move the groove flag" (it was off since
// 13 Dec). The flag moves at once; 0.15 s after the last move the grid is rebuilt from it on the server, in the
// background: no reload, playback and the view stay, more moves while it works just run it again. A step save (not
// a Confirm). ⌘Z puts the grid back (grid-undo).
// Andy's card 17:01 Dec 20 (thread "Find what in the app could be unified"): a new 1 ALWAYS redraws the grid from it,
// wherever it was set (drag, guess A/B, a Check guess, ⌘⇧←/→), his hand markers kept as hints. Only ⌥ (⌥-drag, ⌥←/→)
// moves the 1 alone.
function bar1Regrid() { if (isLocked()) return; if (typeof handWake === 'function') handWake(); S.edit.drop = dropTime(); S.edit.regrid = true; S.edit.rebuild = true; S.dirty = true; autoGrid(); }
function autoGrid() { if (typeof handWake === 'function') handWake();
  if (!S.song || isLocked() || isSet() || (typeof handOn === 'function' && handOn())) return;  // By hand: the grid is his, nothing is rebuilt  // a Set song saves only when he presses Set song (Dec 16 rule)
  if (!(S.edit.drop !== undefined || (S.edit.section && S.edit.section.length) || movedSection())) return;
  if (S.edit.drop !== undefined) S.edit.regrid = true;  // rebuilt from the Groove, not just renumbered
  S.autoGen = (S.autoGen || 0) + 1; clearTimeout(S.autoT); S.autoT = setTimeout(gridRebuild, 150);
}
// ---------- the draft (Andy Dec 18, walkthrough): every move shows as it will look, but nothing is KEPT until he confirms.
// The grid rebuild still writes the song (the warp lives in files), so the page remembers where the song stood before his
// first move (history spot + how many grid steps) and puts it back on "Throw away". Keep, Set or Next song confirm it.
async function draftBegin(rel) {
  if (S.draft && S.draft.rel === rel) return;
  let i = null; try { const h = await api('/api/song/history?rel=' + encodeURIComponent(rel)); i = h.rows && h.rows[0] ? h.rows[0].i : null; } catch (x) { /* no history yet: grid steps alone come back */ }
  S.draft = { rel, i, grids: 0 };
}
const hasMoves = () => !!(S.song && !isLocked() && (S.dirty || (S.draft && S.draft.rel === S.song && S.draft.grids > 0)));
async function draftDiscard(rel) {
  const d = S.draft; S.draft = null; if (!d || d.rel !== rel) return;
  if (d.grids > 0) { try { await api('/api/song/grid-undo', { rel, n: d.grids }); } catch (x) { /* nothing left to undo */ } }  // every rebuild in one ask
  if (d.i != null) { try { await api('/api/song/version/use', { rel, i: d.i }); } catch (x) { /* nothing newer to undo */ } }
  S.gridUndo = null; S.flash1 = null;
}
async function gridRebuild() {
  S.autoT = null; if (S.autoBusy) { S.autoAgain = true; return; }
  const rel = S.song, gen = S.autoGen, drop = S.edit.drop, rebuilt = !!S.edit.rebuild; if (!rel) return;
  const oldDrop = S.info && S.info.mark ? S.info.mark.drop : null;
  S.autoBusy = true; document.body.classList.add('gridbusy');
  // Andy 20:50 Dec 16: any wait shows a black cover over the waveform (only past 150 ms, so a quick rebuild doesn't flash)
  const GL = S.edit.rebuild || S.edit.drop === undefined ? 'Rebuilding the grid from your Bar 1…' : 'Moving your Bar 1…',  // Andy 23:49 Dec 18: a plain drag keeps the markers, so it doesn't say rebuilding
    cov = setTimeout(() => { SAVING.push(GL); savingSet(); }, 150);
  try {
    if (S.edit.rebuild && S.tf && S.tf.mult !== tfBase().mult) await tfKeep();  // Andy 22:21 Dec 19: a regrid uses the tempo he's trying out (65), not the saved one
    S.edit.stems_later = true;  // the server answers once the song's grid is written; the stems follow (Andy 20:51)
    await draftBegin(rel); S.lastSaved = null; const ok = await saveSong(true, true, true, true); delete S.edit.stems_later; delete S.edit.rebuild; delete S.edit.drop_mine; if (!ok || S.song !== rel) return;
    const info = S.lastSaved && S.lastSaved.rel === rel && S.lastSaved.warp ? S.lastSaved : await api('/api/song?fast=1&rel=' + encodeURIComponent(rel)); if (S.song !== rel) return;
    if (gen !== S.autoGen) { S.autoAgain = true; return; }  // moved again meanwhile: the next run takes it
    if (drop !== undefined) { S.grooveMoved = { rel, t: +drop }; S.flash1 = { rel, until: Date.now() + 2200, oldT: oldDrop }; setTimeout(() => { if (S.flash1 && Date.now() >= S.flash1.until - 20) { S.flash1 = null; if (S.song === rel) draw(); } }, 2300); }
    if (S.draft && S.draft.rel === rel) S.draft.grids++;
    (S.gridSteps = S.gridSteps || []).push(Date.now());
    S.edit = {}; S.dirty = false; S.undo = []; S.gridUndo = rel; if (S.warpOff && rebuilt) toggleWarp();  // a new grid: hear it warped
    S.info.mark = info.mark; S.info.warp = info.warp; if (info.warp && info.warp.markers) S.warp = info.warp.markers.map((m) => [m[0], m[1]]);
    if (S.warp) { loadParts(rel, S.info, S.warp); loadChords(rel); }  // the save drops Scan's guesses (they were counted from the old Bar 1): ask for them on the new grid (Andy 22:37 Dec 28)
    buildTrack(); draw(); updateHdr();
  } catch (x) { toast('Grid not rebuilt: ' + x.message, 5000); }
  finally { clearTimeout(cov); const k = SAVING.lastIndexOf(GL); if (k >= 0) { const o = document.getElementById('saveov'), w = o && o.cloneNode(true);  // the cover wipes off left to right over the new grid (Andy 20:51)
      SAVING.splice(k, 1); savingSet(); if (w && document.getElementById('wavewrap')) { w.id = 'gridwipe'; w.textContent = ''; document.getElementById('wavewrap').append(w); setTimeout(() => w.remove(), 400); } } S.autoBusy = false; document.body.classList.remove('gridbusy'); if (S.autoAgain) { S.autoAgain = false; gridRebuild(); } }
}
// Learn's Next after the Groove waits for a rebuild that is due or running, so the next question has the new grid
async function gridSettled() { if (S.autoT) { clearTimeout(S.autoT); await gridRebuild(); } for (let i = 0; i < 100 && (S.autoBusy || S.autoT); i++) await new Promise((r) => setTimeout(r, 100)); }
// ---------- Set tag (Andy 00:07-00:18 Dec 16, replaces the padlock of ADR 0089): no locks. A finished song shows a green "✓ Set" tag
// (notebook "locked"/"confirmed" = Set). Editing it turns the tag orange "● N changes · Set song ↵"; nothing saves until he presses it
// (or Enter). Right-click the tag: what changed + Revert. Only an earlier version (History) is read-only.
const isLocked = () => !!S.version;  // read-only: just an earlier version being looked at
const isSet = () => !!(S.info && S.infoRel === S.song && S.info.mark && S.info.mark.locked);
const VER_MSG = 'This is an earlier version', VER_TIP = 'Click "Use this version" to edit it.';
function showLock() { const b = $('#lockbtn'); if (!b) return; const ch = S.dirty ? changeList() : [], n = ch.length + (S.tf ? 1 : 0);
  b.className = 'settag'; b.removeAttribute('aria-label');
  if (S.version) { b.classList.add('ver'); b.textContent = 'Earlier version · Use this version'; b.title = 'Earlier version\nClick: make it the current one, to edit it'; }
  // Andy 20:09 Dec 16: one save icon instead of "● N changes · Set song ↵"; hovering it lists what changed
  // Andy 21:08 Dec 19: one Set icon in every state (no floppy, no box); only its colour changes: grey not set, orange unsaved changes, yellow set
  else if (n) { b.classList.add('chg', 'ico', 'lk'); b.innerHTML = LOCK_SVG(); b.setAttribute('aria-label', `Set song: ${n} change${n === 1 ? '' : 's'}`);
    b.title = `Set song (Enter)\n${n} change${n === 1 ? '' : 's'}:\n` + ch.concat(S.tf ? ['tempo + time'] : []).map((x) => '• ' + x).join('\n') + '\nRight-click: Revert'; }
  // Andy 22:08 Dec 16: Set is a lock icon, yellow when set, grey (open) when not; clicking the grey lock sets the song.
  // Setting it here doesn't train the app: the library's lightbulb does (Andy 22:04).
  else if (isSet()) { b.classList.add('on', 'ico', 'lk'); b.innerHTML = LOCK_SVG(true); b.setAttribute('aria-label', 'Set'); b.title = 'Set\nA change waits here until you set it again (Enter)'; }
  else { b.classList.add('off', 'ico', 'lk'); b.innerHTML = LOCK_SVG(false); b.setAttribute('aria-label', 'Set this song'); b.title = 'Not set\nClick: set this song'; }
  const c = $('#chglist'); if (c) { if (!n) c.classList.remove('open'); else c.innerHTML = '<b>Not saved yet</b>' + ch.map((x) => `<div>• ${esc(x)}</div>`).join('') + (S.tf ? '<div>• tempo + time</div>' : '') + '<button class="tb" id="revertbtn" title="Throw away the unsaved changes">Revert</button>'; } }
const LOCK_SVG = () => ic('save', 16);  // Set = arrow down onto a line: grey not set, orange unsaved changes, yellow set
async function setSong(force) {  // the orange tag / Enter: save the edits and mark the song Set (force: the grey lock, nothing changed)
  if (!S.song || S.version || S.plain) return; if (S.tf) await tfKeep(); if (!S.dirty && !force) return showLock();  // plain playback (Downloads) saves nothing
  const ok = await saveSong(true); if (ok) toast('Set', 1600); }
addEventListener('click', (e) => { if (!e.target.closest('#lockbtn')) return; if (S.version) return useVersion(false); const b = $('#lockbtn'); if (b.classList.contains('chg')) setSong(); else if (b.classList.contains('off') && S.song && !(typeof railsOn === 'function' && railsOn())) setSong(true); });
addEventListener('contextmenu', (e) => { if (!e.target.closest || !e.target.closest('#lockbtn')) return; e.preventDefault(); e.stopPropagation(); const c = $('#chglist'); if (c && $('#lockbtn').classList.contains('chg')) c.classList.toggle('open'); }, true);
addEventListener('keydown', (e) => {  // Enter on a Set song with edits = Set song (not Confirm & next)
  if (e.key !== 'Enter' || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || !S.song || !isSet() || reviewing() || !(S.dirty || S.tf) || S.leave || $('.waveask:not(#leaveask)') || e.target.matches('input,select,textarea')) return;
  e.preventDefault(); e.stopImmediatePropagation(); setSong(); }, true);
async function saveSong(silent, auto, noReload, draft) {  // draft: a Learn step's save (Andy 07:44 Dec 15): kept on the song, not confirmed, not locked, not scored  // returns true when saved (noReload: Confirm opens the next song, so don't reload this one)
  if (!S.song || S.plain) return false;  // plain playback (Downloads) saves nothing
  if (isLocked()) { if (!silent && !auto) toast(VER_MSG, 3000, VER_TIP); return false; }
  if (!auto && !draft) { S.answeredHere = (S.answeredHere || []).filter((r) => r !== S.song).concat([S.song]); const t0 = openTopics(trayOf(S.song))[0]; if (t0) (S.answeredQ = S.answeredQ || {})[S.song] = { drop: 'Bar 1', section: 'Section', intro: 'Intro', tempo: 'Tempo', meter: 'Feel', key: 'Key' }[t0] || ''; }  // ticked in the Analyze tray's answer list
  const edit = Object.assign({}, S.edit); delete edit.tempoMult;  // tempoMult is only for the page's tempo box
  if (auto) { edit.grid_only = true; edit.snapshot = true; } if (draft) { edit.draft = true; edit.stems_later = true; }  // a draft (Check, Keep my moves): the stems' Live files are made after the answer (Dec 27)
  // the Intro is a warp marker too: pin its hit to its whole beat before the Drop (counted on the screen's grid)
  const mi = M(); if (mi.intro && mi.intro !== 'none' && mi.intro_time != null) { const ib = beatAt(mi.intro_time) - beatAt(dropTime()); edit.intro_beat = edit.fit_intro ? Math.round(ib / barLen()) * barLen() : Math.round(ib); }  // ADR 0083: an Intro on any whole beat; Fix (Andy 02:32 Dec 15) = on a 1
  if (mi.pickup_time != null) edit.pickup_beat = Math.round(2 * (beatAt(mi.pickup_time) - beatAt(dropTime()))) / 2;
  const shift = S.dispPts && edit.drop !== undefined ? Math.round(beatAt(edit.drop)) : 0; // keep the same audio on screen after the re-grid
  // Set keeps the grid on screen even when the song has no saved warp yet (Pearls, Dec 28: Set with its parts, and no warp
  // was written). It is Scan's grid (startWarp), so none of its markers count as his.
  if (!auto && !draft && S.info && !(S.info.warp && S.info.warp.markers) && S.warp && S.warp.length >= 2
    && !['markers', 'regrid', 'drop', 'half', 'double', 'tempo', 'fit_intro'].some((k) => edit[k] !== undefined && edit[k] !== false)) { edit.markers = S.warp; edit.auto_mk = S.warp.map((m) => m[1]); }
  if (edit.markers) edit.markers = S.warp;
  /* Andy 01:29 Dec 15: parts and loops warp with the audio: send where each sits in seconds, so a new grid from Confirm puts them back on the same hit */
  if (edit.fit_intro || edit.tempo || edit.half || edit.double) { const mk = S.info.mark || {};  /* Andy Dec 19: a Set song keeping a new tempo lost its parts (warpFollow skips Set songs), so they go along like Fix */ if (!edit.parts && (mk.parts || []).length) { edit.parts = mk.parts.map((p) => Object.assign({}, p)); } if (!edit.loops && (mk.loops || []).length) edit.loops = mk.loops.map((l) => Object.assign({}, l)); }  // Fix re-tracks the grid: everything in beats goes along
  if (edit.markers || edit.regrid || edit.drop !== undefined || edit.half || edit.double || edit.tempo || edit.fit_intro) { for (const k of ['parts', 'loops']) if (Array.isArray(edit[k])) edit[k] = edit[k].map((q) => ({ ...q, t: Math.round(secAt(q.b) * 10000) / 10000 }));
    if (edit.fit_intro && mi.intro_time != null && Array.isArray(edit.parts)) edit.parts = edit.parts.map((q) => (q.name === 'Intro' && q.b < -0.01 ? { ...q, t: +mi.intro_time } : q));  // the Intro part lands on the Intro's hit
    for (const k of ['secA', 'secB']) { const v = M()[k]; if (Array.isArray(v)) edit[k + '_t'] = v.map((b) => Math.round(secAt(b) * 10000) / 10000); } }  // loop1/loop2 stay on their music (Andy 02:41 Dec 15)
  // Andy 2026-12-12 05:09: Drop + one warp marker dragged onto a later 1 → the app rebuilds the grid from those two
  { const ms = movedSection(); if (ms) { edit.anchor = ms; edit.section = ms; } }
  // a Section label (kept on the song) also anchors the grid: its marker's current beat and hit
  const secRenumbered = edit.drop !== undefined && M().section && edit.section && Math.abs(+M().section[1] - +edit.section[1]) < 0.001;  // Andy 21:22 Dec 18: moving the 1 only renumbers the Section (same hit); that is no reason to rebuild the grid
  if (!edit.anchor && !secRenumbered && edit.section && S.warp) { const w = S.warp.find((m) => m[0] === edit.section[0]); if (w) edit.anchor = edit.section = [w[0], w[1]]; }
  // Andy 21:22 Dec 18: moving the 1 on a song that has a Section only slides the audio under the 1; the Section triggers a rebuild only when he marks or moves it (above)
  if (edit.regrid && edit.markers && !edit.rebuild) delete edit.markers; // a new One or tempo rebuilds the grid
  if (typeof handEdit === 'function') handEdit(edit);  // By hand (hand.js): his markers saved as they are, nothing rebuilt
  const rel = S.song;
  try { const sv = await api('/api/song/save', { rel, edit }); S.lastSaved = sv; if (edit.lane_cuts && typeof stemBarLoad === 'function') Object.keys(edit.lane_cuts).forEach((k) => stemBarLoad(k, rel).catch(() => {}));  // the stem bars' saved starts
  if (edit.lane_cuts && 'ton' in edit.lane_cuts && S.song === rel) loadChords(rel);  // his Tonal chords are the parts' chords now
  const z = auto ? ' ⌘Z undoes it.' : ''; if (noReload && draft) { if (S.song === rel) S.dirty = false; return true; } if (noReload) { const d0 = libItem(rel); if (d0) d0.locked = true; if (S.song === rel && S.info) { S.info.mark = S.info.mark || {}; S.info.mark.locked = true; S.dirty = false; } return true; }  // Confirm saves in the background: the next song may already be open
    if (auto) S.gridUndo = S.song; if (!auto && S.draft && S.draft.rel === rel) S.draft = null; if (!auto && !draft && S.info) { S.info.mark = S.info.mark || {}; S.info.mark.locked = true; const d0 = libItem(S.song); if (d0) d0.locked = true; listChanged(); setTimeout(showLock, 0); }
    if (sv && sv.refit) toast((edit.anchor ? 'Grid rebuilt from your Bar 1 and the next part: ' : (edit.fit_intro ? 'Intro and Bar 1 now both on a 1: ' : 'Grid rebuilt to fit your Pickup and Bar 1: ')) + sv.refit.replace(/ \[marks\]$/, '') + z, 7000); else if (auto) toast((edit.anchor ? 'Grid rebuilt from your Bar 1 and Section.' : edit.drop !== undefined && edit.drop !== null ? `Bar 1 moved to ${(+edit.drop).toFixed(2)} s.` : 'Grid rebuilt from your Bar 1.') + z, 5000); else if (!silent) toast('Saved. Stems use the new warp.'); S.dirty = false; if (noReload) return true; await openSong(S.song, true); if (shift) { S.p0 -= shift; draw(); } refreshTray(); return true; }
  catch (x) { toast('Not saved: ' + x.message, 8000); return false; }
}
// what the unsaved edits change, in plain words (shown on hover over Save and in the Save confirm)
function changeList() {
  const e = S.edit, o = (S.info && S.info.mark) || {}, out = [], sec = (t) => (t == null ? '–' : (+t).toFixed(2) + ' s');
  if (e.drop !== undefined && Math.abs((e.drop || 0) - (o.drop || 0)) > 0.005) out.push(`Bar 1 moved ${sec(o.drop)} → ${sec(e.drop)}`);
  if (e.markers && S.info) { const a = (S.info.warp && S.info.warp.markers) || [], b = S.warp || [], key = (m) => m[1].toFixed(3);
    const at = new Set(a.map(key)), bt = new Set(b.map(key)), add = b.filter((m) => !at.has(key(m))).length, del = a.filter((m) => !bt.has(key(m))).length;
    const ab = new Map(a.map((m) => [key(m), m[0]])), mv = b.filter((m) => ab.has(key(m)) && Math.abs(ab.get(key(m)) - m[0]) > 0.0005).length;
    const n = (k, w) => `${k} warp marker${k > 1 ? 's' : ''} ${w}`;
    if (add) out.push(n(add, 'added')); if (del) out.push(n(del, 'removed')); if (mv && !(e.drop !== undefined)) out.push(n(mv, 'moved')); }
  if (e.section !== undefined && e.section !== S.qGuessSec) out.push(e.section ? `Next part at ${fmtBeat(e.section[0])}` : 'Next part start removed');
  if (e.intro !== undefined || e.intro_time !== undefined) out.push(e.intro === 'none' ? 'Intro label removed' : `Intro at ${e.intro_time != null && S.warp ? 'bar ' + fmtBeat(beatAt(e.intro_time)) : sec(e.intro_time)}`);
  if (e.half === true) out.push('Tempo ÷2 (re-grid on save)'); else if (e.double) out.push('Tempo ×2 (re-grid on save)');
  else if (e.regrid) out.push('Grid rebuilt on save');
  if (e.fill !== undefined) out.push(e.fill ? `Fill box ${sec(e.fill[0])} to ${sec(e.fill[1])}` : 'Fill removed');
  if (e.parts) out.push('Parts changed');
  for (const k of Object.keys(e.lane_cuts || {})) out.push(`${{ drm: 'Drums', ton: 'Tonal', vox: 'Vocals' }[k] || k} bar ${e.lane_cuts[k] === null ? "back to Scan's" : 'changed'}`);  // Andy 19:43 Dec 17: stem bars wait for Set too
  if (e.launch) out.push('Launch settings'); if (e.velocity !== undefined) out.push('Velocity');
  if (e.quant_all) out.push('Launch quantize for all');
  if (!out.length && S.dirty) out.push('Other edits');
  return out;
}
addEventListener('click', (ev) => { if (ev.target.closest('#revertbtn')) revertSong(); });
// ---------- Tempo + feel (Andy 2026-12-13 18:29-18:42, tempo-feel-unify) ----------
// One control for ÷2 / ×2 and the feel. Picking an option TRIES IT ON: the name shows at once (amber, "?"), ~1.5 s after the
// last pick the grid redraws that way and plays from The One. Confirm (Push Select) keeps it, Revert goes back. Nothing saved before.
// Andy's grill Dec 23 2026 ("unify these with tempo ... easily digestible"): ONE box, like Live's transport, showing the
// tempo and the time signature together ("59 · 12/8"). Its list holds readings of the same song as PAIRS, so the
// maths is done for him: a slow 12/8 ballad Scan hears at 176 is "59 · 12/8" (the big beat, triplet grid), a waltz
// keeps its real tempo as "176 · 3/4" (its loop resets every 12 beats, 3 Live bars). The Feel box is gone: a shuffle
// is a Groove name now (Shuffle, Half-time shuffle, Swing), and the triplet is the 12/8 / 6/8 time.
const TIMES = ['4/4', '3/4', '6/8', '12/8'];
const TRIPLE_TIMES = ['12/8', '6/8'];  // counted at the big beat, on the triplet grid
const isTriple = (t) => TRIPLE_TIMES.includes(t);
const feelOfTime = (t, was) => (isTriple(t) ? 'slow128' : was === 'swung' ? 'swung' : 'straight');
function tfRaw() { if (!S.tfOrig) return tempoNow(); const w = S.warp; S.warp = S.tfOrig; const t = tempoNow(); S.warp = w; return t; }  // the tempo before any try-on
const tfPend = () => (S.edit.half ? 0.5 : S.edit.double ? 2 : S.edit.tempoMult || 1);  // a tempo change waiting for Set
function tfBase() { const x = trayOf(S.song), t = timeNow(), was = x && x.feel === 'in3' ? 'slow128' : (x && x.feel); return { mult: tfPend(), time: t, feel: feelOfTime(t, was), live: false }; }  // Andy 08:27 Dec 18: no Live tempo
function tfCur() { return S.tf || tfBase(); }
const tfSame = (a, b) => a && b && Math.abs(a.mult - b.mult) < 1e-6 && a.time === b.time;
function tfLabel(o) { return `${wpBpmTxt(tfBpm(o))} · ${o.time || '4/4'}`; }
// The readings of a song as tempo + time pairs, the given one first: as heard in 4/4, a waltz in 3/4, a ballad at its
// big beat (12/8, 6/8), half, double, two thirds and three halves (swung notes counted as beats). 40-220 BPM (big beats
// from 30). Each {bpm (exact), time, label}.
function tsPairs(bpm, time) {
  const P = isTriple(time) ? bpm * 3 : bpm, seen = new Set(), out = [];
  const add = (v, t) => { const r = Math.round(v * 100) / 100, lo = isTriple(t) ? 30 : 40; if (!(r >= lo && r <= 220) || seen.has(r + t)) return; seen.add(r + t); out.push({ bpm: v, time: t, label: `${wpBpmTxt(r)} · ${t}` }); };  // Andy 23:33 Dec 26: Scan's tempos keep their hundredths
  add(bpm, time || '4/4'); add(P, '4/4'); add(P, '3/4'); add(P / 3, '12/8'); add(P / 2, '4/4'); add(P * 2, '4/4'); add(P * 2 / 3, '4/4'); add(P * 1.5, '4/4'); add(P / 3, '6/8');
  return out; }
// Scan's own pair for the song: its tempo as heard (a ballad already at its big beat) and its guessed time
function scanTime() { const mk = (S.info && S.info.mark) || {}; return TIMES.includes(mk.time_scan) ? mk.time_scan : '4/4'; }
function tfList() {  // the pairs for the open song, the one on now first
  const b = tfBase(), per = tfRaw() / tfPend();
  return tsPairs(tfBpm(b), b.time).map((p) => ({ mult: p.bpm / per, time: p.time, feel: feelOfTime(p.time, b.feel), live: false })); }
function tfPick(o) { o = { ...o, time: o.time || tfCur().time }; o.feel = feelOfTime(o.time, tfBase().feel); if (typeof handWake === 'function') handWake();
  const near = Math.abs(o.mult / tfBase().mult - 1);  // over 10% away (half, double): the old way, parts and loops recounted
  if (near > 1e-6 && near < 0.1 && typeof handLive === 'function') { const want = tfBpm(o); if (handLive()) { if (o.time !== timeNow()) tsTime(o.time); handSetTempo(want, true); const old = handStale();
    if (old.length) { S.warp = S.warp.filter((m) => !old.includes(m)); buildTrack(); draw(); updateHdr(); toast(`Grid at ${wpBpmTxt(hR2(want))} BPM`, 3000, `Bar 1 stays put. ${old.length} saved warp markers cleared so you see it straight (⌘Z brings them back). Q warps it again.`); } return; } }  // as a drag: no try-on, and Set adds no markers
  if (typeof handOn === 'function' && handOn()) { const tc = o.time !== tfCur().time; if (tc) tsTime(o.time); if (Math.abs(o.mult - tfBase().mult) > 1e-6 || !S.hand.bpm) return handSetTempo(tfBpm(o));  /* to the hundredth (hand.js handSetTempo) */ if (tc) { buildTrack(); draw(); updateHdr(); } return; }  // by hand: the grid's tempo + the time, at once
  S.tf = tfSame(o, tfBase()) ? null : o; updateHdr(); if (typeof PUSH !== 'undefined') PUSH.leds();
  toast((S.tf ? 'Trying ' : 'Back to ') + tfLabel(o), 2500, S.tf ? 'Set keeps it, Revert goes back' : ''); clearTimeout(S.tfT); tfView(); S.tfT = setTimeout(tfPreview, 1500); }  // the picture at once; Bar 1 plays once he stops picking
function tfStep(d) { if (!S.info) return; const l = tfList(), i = l.findIndex((o) => tfSame(o, tfCur())); tfPick(l[((i < 0 ? 0 : i) + d + l.length) % l.length]); }
function tfUndoView() { if (S.tfOrig) { S.warp = S.tfOrig; S.tfOrig = null; } if (S.tfTrip != null) { S.triplet = S.tfTrip; S.tfTrip = null; } S.tfMeter = null; }
function tfPreview() { tfView(); if (S.info && S.warp && S.tf) play(null, secAt(0)); }
function tfView() { if (!S.info || !S.warp) return; tfUndoView(); const o = S.tf;
  if (o) { const k = o.mult / tfBase().mult; if (Math.abs(k - 1) > 1e-6) { S.tfOrig = S.warp; S.warp = S.warp.map((m) => [Math.round(m[0] * k * 1000) / 1000, m[1]]); }
    S.tfTrip = S.triplet; S.triplet = isTriple(o.time); S.tfMeter = null; }
  buildTrack(); draw(); updateHdr(); }
function tfClear() { clearTimeout(S.tfT); S.tf = null; tfUndoView(); }
async function tfKeep() { const o = S.tf; if (!o) return; const b = tfBase(), bpm = tfBpm(o), mc = Math.abs(o.mult - b.mult) > 1e-6; tfClear(); if (mc) warpFollow();  /* Andy 22:4x Dec 19: tfClear put the old grid back, so parts/loops are re-timed from it before the save (Chorus 2:09 went to 1:03) */  // the try-on becomes real edits; the grid is rebuilt by the save
  if (mc) { delete S.edit.half; delete S.edit.double; delete S.edit.tempo; delete S.edit.tempoMult; if (Math.abs(o.mult - 0.5) < 1e-6) S.edit.half = true; else if (Math.abs(o.mult - 2) < 1e-6) S.edit.double = true; else { S.edit.tempo = Math.round(bpm * 100) / 100; S.edit.tempoMult = o.mult; } /* any other tempo: the BPM he hears; the server works out the ratio */ S.edit.regrid = true; S.dirty = true; }
  if (o.time !== b.time) { S.triplet = isTriple(o.time); await tsTime(o.time); S.dirty = true; } }
function tfBpm(o) { return tfRaw() / tfPend() * o.mult; }
/* Andy 05:11 Dec 17: a Live-style box opening a short plain list like Live's key menu */
function tfList2(b, items) { let m = $('#lvlist'); if (m && m.dataset.for === b.id) return m.remove();  // a second click on the box closes it, as in Live
  if (m) m.remove(); m = document.createElement('div'); m.id = 'lvlist'; m.dataset.for = b.id; m.setAttribute('role', 'listbox');
  m.innerHTML = items.map((x, i) => (x.sep ? '<div class="lvsep" role="separator"></div>' : '') + `<button data-i="${i}" role="option" aria-selected="${!!x.on}" class="${[x.on ? 'on' : '', x.cols ? 'ts' : ''].join(' ').trim()}">${x.cols ? x.cols.map((c, k) => `<span class="c${k}">${esc(c)}</span>`).join('') : esc(x.t) + (x.key ? `<span class="key">${esc(x.key)}</span>` : '') + (x.tag ? ` <span class="mut">${esc(x.tag)}</span>` : '')}</button>`).join('');
  if (items.some((x) => x.cols)) m.classList.add('tsl');
  const r = b.getBoundingClientRect(); Object.assign(m.style, { left: r.left + 'px', top: r.bottom + 'px', minWidth: r.width + 'px' }); document.body.append(m);
  m.onclick = (e) => { const t = e.target.closest('[data-i]'); if (!t) return; m.remove(); items[+t.dataset.i].go(); }; }
addEventListener('pointerdown', (e) => { const m = $('#lvlist'); if (m && !e.target.closest('#lvlist') && !e.target.closest('#' + m.dataset.for)) m.remove(); });
addEventListener('keydown', (e) => { const m = $('#lvlist'); if (e.key === 'Escape' && m) { m.remove(); e.stopImmediatePropagation(); } }, true);
const TS_HINT = { '4/4': '', '3/4': 'waltz', '12/8': 'big beat, 3s', '6/8': '2 big beats' };  // short: the list is read at a glance (Andy 01:08 Dec 23)
function tfMenuTempo(b) { const cur = tfCur(), l = tfList(), per = tfRaw() / tfPend(), st = scanTime();
  // Scan's own pair carries "Scan" (it heard the song at today's grid unless he changed it)
  // Andy 01:08 Dec 23 ("more balanced and legible"): columns, tempo | time | what it is | Scan
  const b0 = tfBpm(tfBase()), sp = (o) => { const r = tfBpm(o) / b0; return [[0.5, 'half'], [2, 'double'], [2 / 3, '⅔ speed'], [1.5, '1½ speed']].reduce((a, [v, w]) => (Math.abs(r - v) < 0.02 ? w : a), ''); };
  const items = l.map((o) => ({ cols: [wpBpmTxt(tfBpm(o)), o.time || '4/4', TS_HINT[o.time] || sp(o), o.time === st && Math.abs(o.mult - tfBase().mult) < 1e-6 && !S.edit.tempo && !S.edit.half && !S.edit.double ? 'Scan' : ''], on: tfSame(o, cur), go: () => tfPick(o) }));
  // Andy 04:45 Dec 21: the tempos Scan hears in other parts of the song, with where they play (same time signature)
  const pt = typeof handPartTempos === 'function' ? handPartTempos(null, tfBpm(cur)) : [];
  pt.forEach((o, i) => items.push({ sep: i === 0, cols: [o.bpm, cur.time, `${hMSS(o.t0)}–${hMSS(o.t1)}`, ''], on: false, go: () => (typeof handWake === 'function' && handWake(), typeof handOn === 'function' && handOn() ? handSetTempo(o.bpm) : tfPick({ ...cur, mult: o.bpm / per })) }));
  items.push({ sep: true, t: 'Tap', key: 'T', on: false, go: () => tfTap() });
  tfList2(b, items); }
// The song's time signature: his pick, else Scan's guess for a song heard in 3s, else the old count/feel answers.
function timeNow() { const mk = (S.info && S.info.mark) || {}, x = trayOf(S.song); if (TIMES.includes(mk.time)) return mk.time; if (TIMES.includes(mk.time_scan)) return mk.time_scan; if (mk.meter === '3') return '3/4';
  return mk.meter === '12/8' || (x && ['slow128', 'in3'].includes(x.feel)) ? '12/8' : '4/4'; }
// a waltz: its 1s every 3 beats from Bar 1 (faint lines; parts snap there; loops are 12 beats)
function waltzOn() { return !!S.info && (S.tf && S.tf.time ? S.tf.time : timeNow()) === '3/4'; }
const WALTZ_LOOP = 12;
// keep a time he picked (a tag for Live, and the triplet grid for 12/8 / 6/8); a Beats answer, like a feel pick was
async function tsTime(t) { if (!S.info) return; try { const r = await api('/api/song/time', { rel: S.song, time: t, answer: true }); S.info.mark = { ...(S.info.mark || {}), time: t };
  const x = trayOf(S.song); if (x) { x.time = r.time; x.feel = feelOfTime(t, x.feel); } S.triplet = isTriple(t); updateHdr(); } catch (y) { toast(y.message); } }
let tfTaps = [];
// Andy's card 23:47 Dec 19: tapping turns Warp off by itself (he hears the song as recorded while he taps); Set to N,
// Keep, a match, or Next on the tempo question turns it back on.
function tapWarpOff() { if (!S.warpOff && typeof toggleWarp === 'function') { toggleWarp(); S.tapWarp = true; } }
function tapWarpBack() { if (S.tapWarp && S.warpOff && typeof toggleWarp === 'function') toggleWarp(); S.tapWarp = false; }
function tfTap() { if (!S.info) return; tapWarpOff(); const t = performance.now(); if (tfTaps.length && t - tfTaps[tfTaps.length - 1] > 2000) tfTaps = []; tfTaps = tfTaps.slice(-8).concat([t]);  /* a 2 s gap starts over, so slow half-time taps count */ if (tfTaps.length < 4) return toast(`Tap ${tfTaps.length}…`, 800);
  const bpm = 60000 / ((tfTaps[tfTaps.length - 1] - tfTaps[0]) / (tfTaps.length - 1)), shown = tfBpm(tfCur()), want = Math.round(bpm);
  // Andy 21:07 Dec 19: Tap tells him what he tapped and asks, in a pop-up under Tap, whether to set the song to that tempo.
  // (Before: it snapped to the nearest of half / as is / double, so 65 on a 97.5 song said "closest is 98".)
  // Andy 09:46 UTC Dec 28: a steady song's exact tempo is offered first when he taps close to it, also over an old tap (167 for 164)
  const exact = typeof steadyNear === 'function' ? steadyNear(bpm) : null, other = exact && Math.abs(exact - shown) > 0.02;
  if (!$('#tappop') && !other && !(typeof handOn === 'function' && handOn() && !S.hand.bpm) && Math.abs(Math.log(bpm / shown)) <= Math.log(1.03)) { tapWarpBack(); return toast(`Tapped ${want} BPM: matches ${wpBpmTxt(shown)}`, 2500); }
  tapPop(want, shown, exact); }
function tapPopClose() { const m = $('#tappop'); if (m) m.remove(); }
function tapPop(want, shown, exact) { let m = $('#tappop'), tr = $('#track'); if (!tr) return;
  if (!m) { m = document.createElement('div'); m.id = 'tappop'; m.className = 'waveask'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-label', 'Set the tapped tempo?'); tr.append(m); }
  // Andy 21:16 Dec 19: on the black overlay over the waveform, like "You moved things"
  // The first button is the one Enter presses: the song's exact tempo when it holds one, else what he tapped.
  const keep = wpBpmTxt(shown), same = exact && Math.abs(exact - shown) <= 0.02, card = (bpm, t, sub, pri) => `<button class="la-card${pri ? ' pri' : ''}" data-tp="${bpm}"><b>${t}</b><span>${sub}</span></button>`;
  const cards = !exact ? [card(want, `Set to ${want}`, `Redraws the grid at ${want}. Enter`, true), card('no', `Keep ${keep}`, 'Nothing changes. Esc')]
    : [same ? card('no', `Keep ${keep}`, 'The song’s exact tempo. Enter', true) : card(exact, `Set to ${wpBpmTxt(exact)}`, 'The song’s exact tempo. Enter', true),
      ...(Math.abs(want - exact) > 0.02 && Math.abs(want - shown) > 0.02 ? [card(want, `Set to ${want}`, 'What you tapped')] : []), ...(same ? [] : [card('no', `Keep ${keep}`, 'Nothing changes. Esc')])];
  m.innerHTML = `<div class="la-box"><div class="la-q">You tapped <b>${want} BPM</b>${exact ? `. The song holds a steady <b>${wpBpmTxt(exact)}</b>` : ''}</div><div class="la-b">${cards.join('')}</div><div class="mut la-hint">Keep tapping (T, or click anywhere off this box): the number follows your taps. Set saves the new tempo.</div></div>`;
  // Andy 00:22 Dec 20: the box went away when he tapped on (the Tap button sits under the cover, so a click there closed it).
  // A click off the box is now a tap, timed on press; only Set / Keep / Enter / Esc close it.
  m.onpointerdown = (e) => { if (e.button === 0 && !e.target.closest('.la-box')) { e.preventDefault(); tfTap(); } };
  m.onclick = (e) => { const b = e.target.closest('[data-tp]'); if (b) tapPopAnswer(+b.dataset.tp || 0); }; }
function tapPopAnswer(want) { if (!$('#tappop')) return; tapPopClose(); tfTaps = []; tapWarpBack(); if (!(want > 0) || !S.info) return; if (typeof handWake === 'function') handWake();  // want: the tempo to set, 0 = keep
  if (typeof handOn === 'function' && handOn()) return handSetTempo(want);  // by hand: the grid goes to what he tapped
  const cur = tfCur(); tfPick({ ...cur, mult: want * tfPend() / tfRaw() }); }  // tfBpm of this = want; Set sends it as edit.tempo
addEventListener('keydown', (e) => { const k = $('#keypop'), r = $('#revask'); if ((!k && !r) || !['Enter', 'Escape'].includes(e.key)) return; e.preventDefault(); e.stopImmediatePropagation();
  if (r) r.remove(); if (k) { S.keyOpen = false; S.keyShut = true; buildTrack(); draw(); } }, true);
addEventListener('keydown', (e) => { if (!$('#tappop') || !['Enter', 'Escape'].includes(e.key)) return; e.preventDefault(); e.stopImmediatePropagation(); tapPopAnswer(e.key === 'Enter' ? +$('#tappop .pri').dataset.tp || 0 : 0); }, true);
// Andy 19:01 Dec 24: nudge the tempo 1 BPM, Bar 1 held where it is (dragging the tempo box, below). By hand (Check) the grid moves at once
// (hand.js handNudge), and since Jan 2 2027 on every other song too (handLive); Set keeps it, Revert goes back.
// Andy 23:28 Dec 26 ("tempos be able to be 88.23 ... shift drag the tempo to adjust finely"): fine = 0.01 BPM a step.
function tempoNudge(d, first, fine) { if (!S.info || !S.warp) return; if (typeof handWake === 'function') handWake();
  if (typeof handLive === 'function' && handLive()) first = false;  // any song: live from here (its undo step is already in)
  if (typeof handOn === 'function' && handOn()) { handNudge(d, first, fine); if (typeof rlBar === 'function' && typeof railsOn === 'function' && railsOn()) rlBar(); return; }
  const cur = tfCur(), now = tfBpm(cur), want = Math.max(30, Math.min(250, fine ? Math.round((now + d * 0.01) * 100) / 100 : d > 0 ? Math.floor(now + 1e-6) + d : Math.ceil(now - 1e-6) + d));
  tfPick({ ...cur, mult: want * tfPend() / tfRaw() }); }
// Andy 19:05 Dec 24 ("do it by clicking and holding tempo box and dragging up or down"): as in Live, press on the tempo
// box and drag: up = faster, down = slower, 1 BPM every few pixels, Bar 1 held. A press without a drag still opens the list.
// Holding Shift (at any point of the drag) makes it fine: 0.01 BPM every TF_FINE_PX pixels.
const TF_DRAG_PX = 5, TF_FINE_PX = 2;
let tfDrag = null;
document.addEventListener('pointerdown', (e) => { const b = e.target.closest('#tfbtn'); if (!b || e.button !== 0 || !S.info || !S.warp) return;
  tfDrag = { y: e.clientY, last: e.clientY, acc: 0, moved: false, id: e.pointerId }; try { b.setPointerCapture(e.pointerId); } catch (x) { /* fine */ } });
document.addEventListener('pointermove', (e) => { if (!tfDrag || e.pointerId !== tfDrag.id) return; const dy = tfDrag.y - e.clientY;
  if (!tfDrag.moved && Math.abs(dy) < TF_DRAG_PX) return; tfDrag.moved = true; document.body.classList.add('tfdragging');
  tfDrag.acc += tfDrag.last - e.clientY; tfDrag.last = e.clientY; const fine = e.shiftKey, px = fine ? TF_FINE_PX : TF_DRAG_PX;
  while (Math.abs(tfDrag.acc) >= px) { const d = tfDrag.acc > 0 ? 1 : -1; tfDrag.acc -= d * px; tempoNudge(d, !tfDrag.done, fine); tfDrag.done = true; } e.preventDefault(); });
let tfDragAt = 0;  // when the last drag ended: the click that follows it is not a click on the box
const tfDragEnd = (e) => { if (!tfDrag || e.pointerId !== tfDrag.id) return; if (tfDrag.moved) tfDragAt = performance.now(); tfDrag = null; document.body.classList.remove('tfdragging'); };
addEventListener('click', (c) => { if (performance.now() - tfDragAt < 400 && c.target.closest && c.target.closest('#tfbtn')) { c.stopImmediatePropagation(); c.preventDefault(); } }, true);
document.addEventListener('pointerup', tfDragEnd); document.addEventListener('pointercancel', tfDragEnd);
addEventListener('keydown', (e) => { if (e.key !== 't' || e.metaKey || e.ctrlKey || e.altKey || !S.info || e.target.matches('input,select,textarea')) return; e.preventDefault(); tfTap(); });
function revertSong(sure) { if (!S.tf && !S.dirty) return toast('Nothing to revert.'); if (S.tf) { tfClear(); buildTrack(); draw(); updateHdr(); if (typeof PUSH !== 'undefined') PUSH.leds(); return toast('Back to ' + tfLabel(tfBase())); } if (!S.song) return; /* walkthrough: no browser dialog (the Push can't answer it); press Revert again within 3 s to throw the changes away */
  if (sure || $('#revask')) { const q = $('#revask'); if (q) q.remove(); S.dirty = false; openSong(S.song, true); return toast('Changes thrown away.'); }  // Revert again (Push) = yes
  const tr = $('#track'); if (!tr) return; const m = document.createElement('div'); m.id = 'revask'; m.className = 'waveask'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-label', 'Throw away your changes?');  // Andy 21:16 Dec 19: asked on the black overlay
  m.innerHTML = `<div class="la-box"><div class="la-q">Throw away your changes?</div><div class="la-b"><button class="la-card" id="rv-yes"><b>Throw away</b><span>Goes back to how it was.</span></button><button class="la-card pri" id="rv-no"><b>Keep editing</b><span>Stay on this song. Esc</span></button></div></div>`;
  tr.append(m); };
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('#nextbtn'); if (!btn || !S.song) return;
  if (S.tf) await tfKeep();  // Andy 18:40: Confirm (Push Select) keeps a tried-on tempo + feel
  const cur = S.song, wasCheck = isCheckSong(cur), name = (rel) => { const d = libItem(rel); return d && d.artist ? `${d.artist} – ${d.title}` : qName(rel); };
  // Andy 07:23: Confirm shows it's working (Saving… → ✓ Confirmed), ticks the tray, then opens the next song with a line saying so
  // Andy 07:34: tick at once, save in the background, open the next song straight away
  const tempoChanged = !!(S.edit.double || S.edit.tempo || S.edit.half !== undefined);  // read before saveSong clears the edits
  const locked = isLocked() || (isSet() && !S.dirty), save = locked ? Promise.resolve(true) : saveSong(true, false, true);  // saveSong reads the song's edits before its first await
  S.learnKey = null; learnTray();  // the tray ticks this song now (saveSong marked it answered)
  let nx = null;  // a check song leads to the next check song; otherwise the next song in To answer (ADR 0077: biggest song type first)
  if (wasCheck) nx = ((S.checks || []).find((c) => c.status === 'todo' && c.rel !== cur) || {}).rel || null;
  const regList = ['fills', 'loops'].includes(S.lfilter) ? S.lfilter : null, regX = trayOf(cur);  // Andy 18:19: Confirm in Fills/Loops to check = checked
  if (regList && regX && regX[regList + '_open']) { regX[regList + '_open'] = false; api('/api/song/checked', { rel: cur, what: regList }).then(() => refreshTray()).catch((x) => toast(x.message)); nx = (libShown().find((d) => d.rel !== cur && (trayOf(d.rel) || {})[regList + '_open']) || {}).rel || null; }
  else if (regList) nx = null;
  const viaTrain = !regList && S.lfilter === 'answer' && S.tLoopsDone === cur;  // Train's Loops + fills step checks them (Fills / Loops tabs folded into Train, Andy 2026-12-15)
  if (!nx && !regList && S.lfilter === 'answer' && typeof trainNextAfter === 'function') nx = trainNextAfter(cur);  // 4 Train: next song in the training list
  if (!nx && !regList) { const order = (S.qs && S.qs.order) || [], i = order.indexOf(cur); nx = order.slice(i + 1).concat(order.slice(0, Math.max(0, i))).find((r) => r !== cur && unsure(trayOf(r))) || null; }
  const only = S.learnOnly === cur; if (only) { nx = null; S.learnOnly = null; }  // Andy 22:17: a grey bulb was Learn for just this song: back to the library after it
  const head = locked ? 'Already set, nothing saved' : '✓ Set';
  if (only) { toast(`${head} · back to the library`, 3000); setTimeout(() => { if (S.tab === 'learn') setTab(S.panel && S.panel !== 'learn' ? S.panel : 'home'); }, 400); } else if (nx) { toast(`${head} · next: ${name(nx)}`, 4000); openSong(nx, false, true); } else toast(`${head}. That was the last one.`, 5000);
  const ok = await save;
  if (ok && viaTrain) { for (const w of ['fills', 'loops']) await api('/api/song/checked', { rel: cur, what: w }).catch(() => {}); }
  if (!ok) { S.answeredHere = (S.answeredHere || []).filter((r) => r !== cur); S.learnKey = null; learnTray(); toast(`${name(cur)} was NOT saved. Open it and Set it again.`, 10000); return; }
  if (!locked) try { const qa = await api('/api/questions/confirm', { rel: cur, prefix: qPrefix(), tempo_changed: tempoChanged }); if (qa.learning) S.qLearning = qa.learning; } catch (x) { /* older server */ }  // Andy 08:25: Confirm answers the open questions, so lessons can open
  await refreshTray(); S.learnKey = null; learnTray();
  if (!nx && S.song === cur) openSong(cur, true);
  if (S.qLearning || Object.values((S.qs && S.qs.types) || {}).some((y) => y.status === 'learning' || y.status === 'result')) fixWait().then(() => { S.learnKey = null; learnTray(); });  // ADR 0082 item 19: no pop-up while answering; Fix similar songs turns amber
});
// ---------- undo / redo: every edit (a drag, a key, a menu pick) is one step; ⌘Z undo, ⇧⌘Z redo ----------
const snapNow = () => JSON.stringify([S.edit, S.warp, S.dirty, S.hand && S.hand.rel === S.song ? S.hand.bpm : undefined]);  // by hand: his tempo too (a tempo drag is undone with the grid, Dec 24)
let undoPre = null;
function undoBegin() { if (S.info) undoPre = snapNow(); }
function undoEnd() { setTimeout(() => { if (typeof warpSnap === 'function' && S.wfMoved && warpSnap()) draw(); if (undoPre == null || !S.info) return; const now = snapNow(); if (now !== undoPre && S.undo[S.undo.length - 1] !== undoPre) { S.undo.push(undoPre); if (S.undo.length > 200) S.undo.shift(); S.redo = []; } undoPre = null; }, 0); }
async function gridUndo() {
  // one press undoes the whole move: a drag can rebuild the grid twice, and every rebuild keeps its own step (Andy Dec 18)
  const gs = S.gridSteps || []; let n = 1; for (let k = gs.length - 1; k > 0 && gs[k] - gs[k - 1] < 1500; k--) n++;
  S.gridSteps = gs.slice(0, Math.max(0, gs.length - n)); if (S.draft && S.draft.rel === S.song) S.draft.grids = Math.max(0, S.draft.grids - n);
  try { const r = await api('/api/song/grid-undo', { rel: S.song, n }); if (!r.undo_left) S.gridUndo = null; S.edit = {}; S.dirty = false; await openSong(S.song, true); toast('Grid put back.'); refreshTray(); }
  catch (x) { S.gridUndo = null; toast('Nothing to undo: ' + x.message); }
}
function undoStep(back) {
  // one ⌘Z undoes the 1 and the drift markers the app added after it (Andy Dec 18): drop that auto step, then put the grid back
  if (back && S.gridUndo && S.gridUndo === S.song && S.autoUndoAt != null && S.undo.length === S.autoUndoAt && S.undo.length) { S.undo.pop(); S.autoUndoAt = null; S.edit = {}; S.dirty = false; return gridUndo(); }
  if (back && !S.dirty && !S.undo.length && S.gridUndo && S.gridUndo === S.song) return gridUndo();
  const from = back ? S.undo : S.redo, to = back ? S.redo : S.undo; if (!from.length) return toast(back ? 'Nothing to undo' : 'Nothing to redo');
  to.push(snapNow()); const [ed, w, d, hb] = JSON.parse(from.pop()); S.edit = ed; S.warp = w; S.dirty = d; S.wfSkip = true;  // the parts come back with the grid
  if (hb == null && S.hand && S.hand.woke) handSleep(); else if (hb !== undefined && S.hand && S.hand.rel === S.song && hb !== S.hand.bpm) { S.hand.bpm = hb; if (typeof handBpmKeep === 'function') handBpmKeep(S.song, hb); }
  S.dispPts = null; renderStemCol(); buildTrack(); draw(); updateHdr(); toast(back ? 'Undo' : 'Redo');
}
S.undo = []; S.redo = [];
addEventListener('pointerdown', undoBegin, true); addEventListener('pointerup', undoEnd, true);
addEventListener('change', (e) => { if (S.info && e.target.closest('#stemcol,#songbar')) { S.undo.push(snapNow()); S.redo = []; } }, true); // menus: capture runs before their handler, so this is the state before
addEventListener('keydown', (e) => {
  if ((e.metaKey || e.ctrlKey) && (e.key === 'z' || e.key === 'Z') && S.info && !e.target.matches('input,textarea')) { e.preventDefault(); undoStep(!e.shiftKey); return; }
  if (!e.metaKey && !e.ctrlKey) undoBegin();
}, true);
addEventListener('keyup', undoEnd, true);
addEventListener('keydown', (e) => {
  // audit 2026-12-13: Esc closes Settings and the Beat finder panel, like any other panel
  if (e.key === 'Escape' && $('#overlay').style.display !== 'flex') { if (S.settingsOpen) { e.preventDefault(); COG.click(); return; } }
  if ($('#track').classList.contains('loading') && e.code === 'Space' && !e.target.matches('input,select,textarea')) { e.preventDefault(); if (S.playing || S.playAsk || S.pv) stop(); else play(); return; }  // Space still plays (once the song is open) or stops while it loads
  if ($('#track').classList.contains('loading') && !e.target.matches('input,select,textarea')) return;  // no edits to the old song while the next one loads
  if (e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') { if (e.key === 'Escape') $('#overlay').style.display = 'none'; return; }
  if ((e.metaKey || e.ctrlKey) && ['3', '4'].includes(e.key) && S.info) { e.preventDefault(); if (e.key === '3') { S.triplet = !S.triplet; toast('Triplet grid ' + (S.triplet ? 'on' : 'off')); draw(); } else { S.snap = S.snap === false; toast('Snap ' + (S.snap ? 'on' : 'off')); draw(); } return; }
  if ((e.metaKey || e.ctrlKey) && (e.key === 'u' || e.key === 'U') && S.warp) { e.preventDefault(); if (typeof handOn === 'function' && handOn() && S.quantLast) quantize(S.quantLast); else quantizeMarkers(); return; }
  if (!e.metaKey && !e.ctrlKey && e.key === '0' && S.full) { zoomWhole(); return; }
  /* Andy 01:15 Dec 15: the old Q W E R / A S D F / Z X C V pad keys are gone everywhere (pads are click only) */
  if (S.info && ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key) && arrowKey(e)) { e.preventDefault(); return; }
  if ((e.metaKey || e.ctrlKey) && (e.key === 'i' || e.key === 'I') && S.warp) { e.preventDefault(); warpAtPlayhead(e.altKey); return; }
  if ((e.metaKey || e.ctrlKey) && (e.key === 'a' || e.key === 'A') && S.info && S.full) { e.preventDefault(); S.sel = 'cursor'; S.selRange = [beatAt(0), beatAt(S.full.dur)]; S.cursor = S.selRange[0]; draw(); updateHdr(); return; }
  if (!e.metaKey && !e.ctrlKey && (e.key === '=' || e.key === '+') && S.selRange) { S.zoomStack = (S.zoomStack || []).concat([[S.p0, S.span]]); zoomTo(S.selRange[0], S.selRange[1] - S.selRange[0]); return; }
  if (!e.metaKey && !e.ctrlKey && (e.key === '-' || e.key === '_') && (S.zoomStack || []).length) { const [p, sp] = S.zoomStack.pop(); zoomTo(p, sp); return; }
  if (e.code === 'Space') { e.preventDefault(); if (S.playing || S.playAsk || (S.pv && S.pv.hand)) stop(); else play(); }  // a press while the song loads (or the quick player stands in for it) stops too
  else if (e.key === 'k' || e.key === 'K') toggleClick();
  else if ((e.key === 'Delete' || e.key === 'Backspace') && (S.sel === 'part' || S.sel === 'rg') && removePicked()) e.preventDefault();  // Andy 00:43: remove a part, loop or fill from the bands
  else if ((e.key === 'Delete' || e.key === 'Backspace') && S.sel === 'rg' && S.selRegion) { const g = [...((S.bandItems || {}).loops || []), ...((S.bandItems || {}).fills || [])].find((x) => x.id === S.selRegion); partUndo(); setRegion(S.selRegion, null); S.selRegion = null; S.selRange = null; S.sel = 'cursor'; unloopPlay(); draw(); updateHdr(); toast(`Removed ${g ? g.label : 'it'}`, 1200); }
  else if ((e.key === 'Delete' || e.key === 'Backspace') && (S.sel === 'fill' || S.sel === 'intro')) removeMarker(S.sel);
  else if ((e.key === 'Delete' || e.key === 'Backspace') && S.sel.startsWith('w')) {
    const gone = new Set([...wSelSet()].filter((i) => S.warp[i][0] !== 0)), keep = S.warp.length - gone.size;  // all the ⌘-picked markers go (Live)
    if (!gone.size || keep < 2) return toast('Bar 1 marker and the last two markers stay.');
    S.warp = S.warp.filter((_, i) => !gone.has(i)); S.wmulti = []; S.edit.markers = true; S.dirty = true; S.sel = 'drop'; draw(); if (gone.size > 1) toast(`Removed ${gone.size} warp markers`, 1400);
  } else if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && isSet()) setSong();
});
addEventListener('beforeunload', (e) => { if (S.dirty) { e.preventDefault(); e.returnValue = ''; } });

(async function init() {
  applySizes();
  try { S.settings = await api('/api/settings'); renderSettings(); } catch (x) {}
  try { S.tune = await api('/api/tuning'); } catch (x) {}
  await refreshTray();
  // Andy 14:21 Dec 24: a failed first read of the folders left the Library empty for good; now it says so and tries again
  for (let t = 0; ; t++) { try { await loadTree(); break; } catch (x) { const wait = [1, 2, 4, 8, 15][Math.min(t, 4)];
    $('#crumbs').innerHTML = `<span class="empty">${esc(x.message)}</span>`; S.libLoading = false; S.libErr = `Couldn't read the library (${x.message || 'no answer'}). Trying again in ${wait} s…`; S.trayKey = null; renderTray();
    await new Promise((f) => setTimeout(f, wait * 1000)); S.libErr = null; S.libLoading = true; S.trayKey = null; renderTray(); } }
  $('#trhold').append(TR_B); $('#track').innerHTML = '<div class="empty">Click a song to see its waveform.</div>';
})();
addEventListener('resize', () => placeLoopsBtn());

// the app's Fill/tonA/tonB guesses for the open song (the waveform regions show them until Andy keeps or moves them)
async function loadPred() { if (!S.song || S.predBusy === S.song || (S.pred && S.pred.rel === S.song)) return; const rel = S.song; S.predBusy = rel;
  try { const r = prePred[rel] || await api('/api/cut/predict', { rel }); delete prePred[rel]; S.pred = Object.assign(r, { rel }); } catch (x) { S.pred = { rel, why: [String(x.message || x)] }; }
  S.predBusy = null; if (S.song === rel) draw(); }

// Andy 2026-12-14 20:10: send songs passed with Confirm all back to Skim easy, to check one by one (each Confirm teaches)
document.addEventListener('click', async (e) => {
  if (!e.target.closest('#easyredo')) return;
  try { const d = await api('/api/easy-redo', { prefix: qPrefix(), dry: true }); if (!d.n) return status('No Set-all songs here');
    if (!(await askBox(`Bring ${d.n} song${d.n === 1 ? '' : 's'} you passed with Set all back into Check?`, 'Bring them back', 'Enter', 'They unlock for one-by-one checks. Nothing changes until you Set them. You can undo it in History.'))) return;
    const r = await api('/api/easy-redo', { prefix: qPrefix() }); listChanged(); S.bulkFor = null;
    status(`${r.n} song${r.n === 1 ? '' : 's'} back in Check`, 8000); undoListRefresh();
    await refreshTray(); } catch (x) { status(x.message, 6000); }
});
// Confirm every Easy song in the list at once
document.addEventListener('click', async (e) => {
  const b = e.target.closest('#confirmeasy'); if (!b) return;
  const rels = libShown().map((d) => d.rel).filter((r) => songState(trayOf(r)) === 'easy'); // only the shown songs (ADR 0080)
  if (!rels.length) return;
  if (!(await askBox(`Set all ${rels.length} Easy song${rels.length === 1 ? '' : 's'}?`, 'Set all', 'Enter', 'Their fills get cut.'))) return;
  b.disabled = true; await api('/api/confirm-easy', { rels });
  status(`Setting ${rels.length} Easy song${rels.length === 1 ? '' : 's'}…`, 6000);
  setTimeout(refreshTray, 4000);
});

