'use strict';
// ---------- Push 2 control (Andy 2026-12-13 22:40, app-specs/midi-push2-spec.md) ----------
// Web MIDI (Chrome) with Push 2 in User mode. Rows from the top: 1-2 part names, 3 spare, 4 this song's parts (7 a page),
// 5-8 the ful/drm/ton/vox rows (col 1 picks the stem, cols 2-8 = that stem's loop on each part; drm also holds fills).
// The ▦ Pads pop-out shows the same grid (click = tap, ⇧-click = Shift + tap (drop on the line), ⌥-click = Delete + tap (remove)).
const PUSH = (() => {
  const ROWS = ['ful', 'drm', 'ton', 'vox'], NAMES = PART_NAMES, P = { out: null, in: null, held: {}, partHeld: null, page: 0, selUsed: false, touch6: false };
  const SWAP = (c) => (c >= 20 && c <= 27 ? c + 82 : c >= 102 && c <= 109 ? c - 82 : c);  // Andy 18:23: the rows above and below the screen swapped (jobs stay keyed by their old CCs)
  const note = (r, c) => 36 + (7 - r) * 8 + c;  // Push 2: bottom-left pad is note 36, top-right 99
  const at = () => (S.playing && S.playBeat != null ? S.playBeat : S.cursor ?? 0);
  const nearest1 = (b) => { const bl = barLen(); return Math.round(b / bl) * bl; };
  const parts = () => (S.info && S.warp ? partsNow() : []);
  const pageParts = () => { const ps = parts(); P.page = Math.max(0, Math.min(P.page, Math.max(0, Math.ceil(ps.length / 7) - 1))); return ps.slice(P.page * 7, P.page * 7 + 7).map((p, j) => ({ p, i: P.page * 7 + j })); };
  const partEnd = (i) => { const ps = parts(); return i + 1 < ps.length ? ps[i + 1].b : (S.full ? beatAt(S.full.dur) : ps[i].b + 32); };
  const loopOn = (stem, i) => { const p = parts()[i]; if (!p) return -1; const e = partEnd(i); return loopsNow().findIndex((l) => l.stem === stem && +l.b >= p.b - 0.01 && +l.b < e - 0.01); };
  // Andy 17:57: a fill shows on the drm pad of the part it leads into (first part starting at or after its end), else the last part
  const fillPart = (f) => { const ps = parts(), e = beatAt(+f.t[1]), k = ps.findIndex((p) => p.b >= e - 1.01); return k >= 0 ? k : ps.length - 1; };
  const fillOn = (i) => (parts()[i] ? fillsNow().find((f) => !f.removed && fillPart(f) === i) || null : null);
  // ...and the waveform's loop1/loop2 (secA/secB, Andy's or the app's guess) show on the ton pad of the part they start in
  const secOn = (stem, i) => { if (stem !== 'ton' || !parts()[i]) return null; const a = parts()[i].b, e = partEnd(i), ps = parts();
    return regions().find((g) => (g.id === 'secA' || g.id === 'secB') && (i === 0 && g.b0 < a ? true : g.b0 >= a - 0.01 && (g.b0 < e - 0.01 || i === ps.length - 1))) || null; };
  const undoMark = () => { if (S.info) { S.undo.push(snapNow()); S.redo = []; } };
  const redraw = () => { S.dirty = true; draw(); updateHdr(); renderStemCol(); };
  const playFrom = (b) => { S.sel = 'cursor'; S.cursor = b; play(null, secAt(b)); draw(); };
  function cell(r, c) {  // what each pad shows: {lab, col, lit, ring, now, tip}
    if (r <= 1) { const nm = NAMES[r * 8 + c]; return nm ? { lab: nm, col: PARTC[nm], lit: true, tip: `${nm}: tap = a ${nm} starts on the 1 nearest the playhead · hold a part + tap = rename it` } : null; }
    if (r === 2) return null;
    const pp = pageParts();
    if (r === 3) { if (c === 0) return parts().length > 7 ? { lab: `${P.page + 1}/${Math.ceil(parts().length / 7)}`, col: '#888', lit: true, tip: '◀ ▶ page the parts (7 a page)' } : null;
      const x = pp[c - 1]; if (!x) return { lab: '', col: '#444', lit: false, tip: 'Empty: tap = start a new part at the playhead' };
      const labs = partLabels(parts()), on = S.playBeat != null && S.playing && S.playBeat >= x.p.b && S.playBeat < partEnd(x.i);
      return { lab: labs[x.i], col: PARTC[x.p.name] || '#ccc', lit: true, ring: Math.abs(x.p.b) < 0.01, now: on, tip: `${labs[x.i]}: tap = play from it (while held) · hold + ◀▶ = move a bar (Shift a beat) · Shift + tap = drop its start on the line · Delete + tap = remove its start` }; }
    const stem = ROWS[r - 4];
    if (c === 0) return { lab: stem.toUpperCase(), col: TAGC[stem], lit: S.clip === stem, sel: S.clip === stem, tip: `${stem}: show this stem (FUL = all)` };
    const x = pp[c - 1]; if (!x) return { lab: '', col: '#2a2a2a', lit: true, off: true };
    const li = loopOn(stem, x.i), fl = stem === 'drm' ? fillOn(x.i) : null, labs = partLabels(parts());
    if (li >= 0) return { lab: (fl ? 'loop+fill' : 'loop'), col: fl ? '#ff2b2b' : TAGC[stem], lit: true, tip: `${stem} loop on ${labs[x.i]}: tap = play it · hold + ◀▶ = move · Shift + tap = drop it on the line · Delete + tap = remove` };
    if (fl) return { lab: 'fill', col: '#f2a0a0', lit: true, tip: `Fill into ${labs[x.i]}: tap = play it · hold + ◀▶ = move · Shift + tap = drop it on the line · Delete + tap = remove` };
    const sg = secOn(stem, x.i);
    if (sg) return { lab: sg.label, col: sg.c, lit: !sg.guess, tip: `${sg.label}${sg.guess ? " (the app's guess)" : ''} on ${labs[x.i]}: tap = play it · Shift + tap = drop it on the line · Delete + tap = remove` };
    return { lab: '', col: '#2a2a2a', lit: true, off: true, tip: stem === 'drm' ? `Empty: tap = a drum loop on ${labs[x.i]} · Shift + tap = a fill into it` : `Empty: tap = a ${stem} loop on ${labs[x.i]} · fills come from the drums (Shift + an empty drm pad)` };
  }
  function html() {
    let h = `<div class="phd"><span class="mut">${esc(pushStatus())}</span><button class="tb" id="pushconn" title="Connect Ableton Push 2 over MIDI (Chrome). Press User on the Push to hand it to the app.">${P.out ? 'Reconnect' : 'Connect Push'}</button></div><div class="pgrid">`;
    for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) { const x = cell(r, c);
      h += x ? `<button class="pc ${x.lit ? '' : 'dim'} ${x.ring ? 'ring' : ''} ${x.now ? 'now' : ''} ${P.down && P.down.has(r * 8 + c) ? 'hit' : ''} " data-pr="${r}" data-pcc="${c}" style="background:${x.col};color:${inkOn(x.col)};--wl:${Math.max(4, ...String(x.lab).split(/[\s-]/).map((w) => w.length))}" title="${esc(x.tip || x.lab)}">${esc(x.lab)}</button>` : '<span class="pc off"></span>'; }
    return h + '</div>';
  }
  // ----- pad taps -----
  function press(r, c, mods = {}) {
    if (!S.info || !S.warp) return toast('Open a song first.');
    // Andy 23:37: Shift + tap a loop/fill pad (right of the stem pads) deletes it (Push Shift, or ⇧-click on screen)
    // Andy 19:36-19:38 (unify): Shift + tap = drop it on the line now (also while playing, no jump); Delete + tap = remove; Record no longer needed
    const drop = r >= 3 && c > 0 && (mods.shift ?? P.held.shift), rec = false, del = !drop && (mods.del ?? P.held.del), sel = !!mods.sel; const shiftDel = drop;  /* Andy 19:38: Select is never a modifier on the Push (only ⌘-click on screen picks without playing) */
    const ps = parts(), labs = partLabels(ps), pp = pageParts();
    if (r <= 1) { const nm = NAMES[r * 8 + c]; if (!nm) return; undoMark();
      if (P.partHeld != null && ps[P.partHeld]) { setParts(ps.map((p, j) => (j === P.partHeld ? { ...p, name: nm, by: 'andy' } : p))); P.renamed = true; return toast(`${labs[P.partHeld]} is now ${/^[AEIOU]/.test(nm) ? 'an' : 'a'} ${nm}`); }
      const b = nearest1(at()), k = ps.findIndex((p) => Math.abs(p.b - b) < 0.01);
      setParts(k >= 0 ? ps.map((p, j) => (j === k ? { ...p, name: nm, by: 'andy' } : p)) : ps.concat([{ b, name: nm, by: 'andy' }])); return toast(`${nm} starts at ${fmtBeat(b)}`); }
    if (r === 2) return;
    if (r === 3) { if (c === 0) { P.page = (P.page + 1) % Math.max(1, Math.ceil(ps.length / 7)); return renderPads(); }
      const x = pp[c - 1];
      if (!x) { const b = nearest1(at()); if (ps.some((p) => Math.abs(p.b - b) < 0.01)) return toast(`A part already starts at ${fmtBeat(b)}.`); undoMark(); const prev = ps.filter((p) => p.b < b).pop(); setParts(ps.concat([{ b, name: (prev || {}).name || 'Verse', by: 'andy' }])); return toast(`New part at ${fmtBeat(b)}`); }
      if (del) { if (Math.abs(x.p.b) < 0.01) return toast("The One's part stays (move The One instead)."); undoMark(); setParts(ps.filter((_, j) => j !== x.i)); return toast(`Removed the start of ${labs[x.i]}`); }
      if (drop) { const b = nearest1(at()); if (Math.abs(x.p.b) < 0.01) return toast("The One's part moves with The One."); if (Math.abs(x.p.b - b) < 0.01) return toast(`${partLabels(ps)[x.i]} already starts there.`, 1200); if (ps.some((p, j) => j !== x.i && Math.abs(p.b - b) < 0.01)) return toast(`A part already starts at ${fmtBeat(b)}.`); undoMark(); setParts(ps.map((p, j) => (j === x.i ? { ...p, b, by: 'andy' } : p))); return toast(`${labs[x.i]} now starts at ${fmtBeat(b)}`); }
      P.partHeld = x.i; P.renamed = false; S.selPart = x.i;
      if (sel) { S.sel = 'cursor'; S.cursor = x.p.b; draw(); updateHdr(); } else { P.gate = mods.mouse ? null : x.i; playFrom(x.p.b); } return; }
    const stem = ROWS[r - 4];
    if (c === 0) { S.clip = stem; renderStemCol(); if (S.playing && S.playBeat != null) play(stem, secAt(S.playBeat)); draw(); return renderPads(); }  // Andy 23:31: a stem pad switches what you hear right away, also while a part pad is held
    const x = pp[c - 1]; if (!x) return;
    const li = loopOn(stem, x.i), fl = stem === 'drm' ? fillOn(x.i) : null, bl = barLen();
    const sg = li < 0 && !fl ? secOn(stem, x.i) : null;
    if (sg) { if (del) { undoMark(); setRegion(sg.id, null); redraw(); return toast(`Removed ${sg.label}`); }
      if (drop) { const ln = sg.b1 - sg.b0, a = nearest1(at()); undoMark(); setRegion(sg.id, a, a + ln); redraw(); return toast(`${sg.label} moved to ${fmtBeat(a)}`); }
      S.sel = 'rg'; S.selRegion = sg.id; S.selRange = [sg.b0, sg.b1]; if (!sel) playFrom(sg.b0); else { S.cursor = sg.b0; draw(); } updateHdr(); return; }
    if (drop && li < 0 && !fl) { if (stem !== 'drm') return toast('Fills come from the drums: Shift + an empty drm pad.'); undoMark(); const h = at(), pb = x.p.b, a = h < pb && h >= pb - 2 * bl ? Math.max(pb - 2 * bl, Math.floor(h * 2) / 2) : pb - bl;  // Andy 18:00: Shift + empty pad = a drum fill into this part (from the playhead when it's in the 2 bars before, else the last bar)
      S.edit.fills = fillsNow().filter((f) => !(fillPart(f) === x.i && f.by !== 'andy')).concat([{ kind: fillKind(a), t: [+secAt(a).toFixed(4), +secAt(pb).toFixed(4)], by: 'andy' }]).sort((p, q) => p.t[0] - q.t[0]);
      redraw(); return toast(`Fill into ${labs[x.i]} from ${fmtBeat(a)}`); }
    if (li >= 0 || fl) {
      if (del) { undoMark(); if (li >= 0) { const ls = loopsNow().slice(); ls.splice(li, 1); setLoops(ls); } else { S.edit.fills = fillsNow().filter((f) => f !== fl); } redraw(); return toast('Removed'); }
      if (drop && li >= 0) { undoMark(); const ls = loopsNow().slice(); ls[li] = { ...ls[li], b: nearest1(at()) }; if (!setLoops(ls, li)) return; redraw(); return toast(`Loop moved to ${fmtBeat(ls[li].b)}`); }
      if (drop && fl) { undoMark(); const ln = +fl.t[1] - +fl.t[0], a0 = secAt(Math.round(at() * 2) / 2); S.edit.fills = fillsNow().map((f) => (f === fl ? { ...f, t: [+a0.toFixed(4), +(a0 + ln).toFixed(4)], by: 'andy' } : f)).sort((p, q) => p.t[0] - q.t[0]); redraw(); return toast(`Fill moved to ${fmtBeat(beatAt(a0))}`); }
      P.laneHeld = { li, fl };
      const a = li >= 0 ? +loopsNow()[li].b : beatAt(+fl.t[0]), z = li >= 0 ? a + bl * (+loopsNow()[li].bars || 8) : beatAt(+fl.t[1]);
      S.sel = 'rg'; S.selRegion = li >= 0 ? 'L' + li : 'f' + fl.kind; S.selRange = [a, z]; if (!sel) playFrom(a); else { S.cursor = a; draw(); } updateHdr(); return; }
    undoMark();
    const h = at(), pb = x.p.b;
    // Andy 18:08: a plain tap on an empty pad is always a loop (drm = a drum loop); fills only with Shift + tap
    const len = (partEnd(x.i) - pb) / bl, bars = len >= 8 ? 8 : len >= 4 ? 4 : Math.max(1, Math.round(len));
    setLoops(loopsNow().concat([{ b: pb, bars, stem, part: labs[x.i], by: 'andy' }]).sort((p, q) => p.b - q.b || ROWS.indexOf(p.stem) - ROWS.indexOf(q.stem)));
    redraw(); toast(`${stem} loop on ${labs[x.i]} (${bars} bar${bars === 1 ? '' : 's'})`);
  }
  function release(r, c) { if (r === 3 && P.gate != null && pageParts()[c - 1] && pageParts()[c - 1].i === P.gate) { P.gate = null; if (S.playing) stop(); } if (r === 3) P.partHeld = null; if (r >= 4) P.laneHeld = null; }
  // ----- buttons (Push 2 CC numbers) -----
  const songs = () => { const r = [...tray.querySelectorAll('.lrow[data-rel]')].map((x) => x.dataset.rel); return r.length ? r : libShown().map((d) => d.rel); };  // the rows on screen (the open tab, its order), not the whole folder
  const goSong = (rel) => { if (rel) { setLibSel(rel); openSong(rel); } };
  function selected() { if (S.sel === 'rg' && S.selRegion) return { kind: 'region', id: S.selRegion }; if (S.selPart != null && parts()[S.selPart]) return { kind: 'part', i: S.selPart }; return null; }
  function moveSel(d) { const x = selected(); if (!x) return toast('Pick a loop, fill or part first.'); undoMark();
    if (x.kind === 'part') { const ps = parts(); if (Math.abs(ps[x.i].b) < 0.01) return; setParts(ps.map((p, j) => (j === x.i ? { ...p, b: p.b + d, by: 'andy' } : p))); return; }
    const g = regions().find((y) => y.id === x.id); if (!g) return; const id = setRegion(x.id, g.b0 + d, g.b1 + d); S.selRegion = id; S.selRange = [g.b0 + d, g.b1 + d]; redraw(); }
  const ACT = {
    48: (on) => { if (S.leave) { if (on) leaveAnswer('yes'); return; } if (on && $('#nextbtn')) $('#nextbtn').click(); },  // Select = Confirm, on press; never a modifier (Andy 19:38)
    85: (on) => { if (!on) return; if (P.gate != null && S.playing) { P.gate = null; return toast('Keeps playing: let go of the pad', 1200); }  /* Andy 19:21: Play while a part pad is held latches it */ if (S.playing) stop(); else { P.playFrom = S.cursor; play(); } },  // Play
    29: (on) => { if (!on) return; stop(); if (P.playFrom != null) { S.cursor = P.playFrom; draw(); updateHdr(); } },  // Stop Clip = Stop (back to where Play was pressed)
    86: (on) => { P.held.rec = on; }, 49: (on) => { P.held.shift = on; if (on && S.leave) { P.held.shift = false; leaveAnswer('no'); } }, 118: (on) => { P.held.del = on; }, 110: (on) => { P.held.dev = on; },
    119: (on) => on && undoStep(!P.held.shift),  /* Andy 18:42: Shift + Undo = redo */ 9: (on) => on && toggleClick(),
    44: (on) => { if (!on) return; const ps = parts(), b = at(), p = ps.filter((q) => q.b < b - 0.01).pop(); if (p) { S.selPart = ps.indexOf(p); S.cursor = p.b; if (S.playing) play(null, secAt(p.b)); draw(); updateHdr(); } },
    45: (on) => { if (!on) return; const ps = parts(), b = at(), p = ps.find((q) => q.b > b + 0.01); if (p) { S.selPart = ps.indexOf(p); S.cursor = p.b; if (S.playing) play(null, secAt(p.b)); draw(); updateHdr(); } },
    46: (on) => { if (!on) return; const l = songs(), i = l.indexOf(S.song); if (i === 0) return toast('First song in this list'); goSong(l[i < 0 ? 0 : i - 1]); },
    47: (on) => { if (!on) return; const l = songs(), i = l.indexOf(S.song); if (i === l.length - 1) return toast('Last song in this list'); goSong(l[i + 1]); },
    62: (on) => { if (on && P.partHeld != null) return movePart(-(P.held.shift ? 1 : barLen())); if (on && P.laneHeld) return moveLane(-(P.held.shift ? 1 : barLen())); if (on && P.held.one) return moveOne(-(P.held.shift ? 1 : barLen())); if (on && P.held.pick) return movePick(-(P.held.shift ? 1 : barLen())); if (on) { S.cursor = at() - (P.held.shift ? 1 : barLen());  /* Andy 18:15: Shift + Page = a beat */ if (S.playing) play(null, secAt(S.cursor)); draw(); updateHdr(); } },
    63: (on) => { if (on && P.partHeld != null) return movePart(+(P.held.shift ? 1 : barLen())); if (on && P.laneHeld) return moveLane(+(P.held.shift ? 1 : barLen())); if (on && P.held.one) return moveOne(+(P.held.shift ? 1 : barLen())); if (on && P.held.pick) return movePick(+(P.held.shift ? 1 : barLen())); if (on) { S.cursor = at() + (P.held.shift ? 1 : barLen());  /* Andy 18:15: Shift + Page = a beat */ if (S.playing) play(null, secAt(S.cursor)); draw(); updateHdr(); } },
    55: (on) => { if (!on) return; const o = ((S.qs && S.qs.order) || []), i = o.indexOf(S.song); goSong(o[i > 0 ? i - 1 : 0]); },
    54: (on) => { if (!on) return; const o = ((S.qs && S.qs.order) || []), i = o.indexOf(S.song); goSong(o[i + 1] || o[0]); },
    3: (on) => { if (!on) return; return P.held.shift ? tfStep(1) : tfTap(); },  // Andy 18:38: Tap Tempo = tap; Shift + Tap = next tempo + feel option
    116: (on) => on && quantizeMarkers(),
    117: (on) => { if (!on) return; const x = selected(), h = P.laneHeld; /* walkthrough: also works while holding a loop pad */ const i = h && h.li >= 0 ? h.li : x && x.kind === 'region' && x.id[0] === 'L' ? +x.id.slice(1) : -1; if (i < 0 || !loopsNow()[i]) return toast('Hold a loop pad (or pick a loop), then Double Loop.'); const was = +loopsNow()[i].bars || 8, ls = loopsNow().slice(); ls[i] = { ...ls[i], bars: was * 2 }; const f = fitLoop(ls, i); if (!f || f.bars === was) return toast(`Can't double: the next loop starts right after it.`); undoMark(); const r = setLoops(ls, i); redraw(); toast(`Loop is ${r.bars} bars${r.clamped ? ' (stops at the next loop)' : ''}`); },
    111: (on) => { if (!on) return; const l = $('#lib'); if (l) l.style.display = l.style.display === 'none' ? '' : 'none'; },
    // the row under the screen: The One, Pickup, -, -, answer 1, 2, 3, Neither
    // Andy 23:51: hold The One and turn knob 1/2 to move it by a bar/beat (knob 6 nudges its exact time); a plain tap still plays from it
    20: (on) => { if (!S.warp) return; if (!on) { P.held.one = false; const lng = P.cdLong; cdStop('one'); if (!P.oneUsed && !lng) playFrom(0); return; }
      P.held.one = true; P.oneUsed = false; P.oneOrig = S.warp.map((m) => m[1]);  /* markers before this hold: the ones a knob move may leave */ { const k0 = S.warp.findIndex((m) => Math.abs(m[0]) < 0.002); if (k0 >= 0) { S.sel = 'w' + k0; draw(); updateHdr(); } }
      if (P.held.shift) { P.oneUsed = true; return dropOne(); }  // Andy 19:36: Shift + The One = drop it on the line now
      cdStart('one'); },  // Andy 19:06: hold The One = 3-2-1 countdown, then The One drops at the playhead (replaces Shift + The One)
    21: (on) => { if (on) { P.held.pick = true; P.pickUsed = false; if (P.held.shift) { P.pickUsed = true; undoMark(); return padSet('pickup'); } if (P.held.del) { P.pickUsed = true; if (M().pickup_time == null) return toast('No Pickup on this song.'); undoMark(); removeMarker('pickup'); S.dirty = true; draw(); updateHdr(); return toast('Pickup removed'); } cdStart('pick'); return; }  // Andy 19:06: hold Pickup = same countdown, then the Pickup drops at the playhead
      P.held.pick = false; const lng = P.cdLong; cdStop('pick'); if (P.pickUsed || lng) return; const pb = pickupBeat(); if (pb == null) return toast('No Pickup on this song: hold Pickup to set one at the playhead.'); playFrom(pb); },
    24: (on) => on && answer(0), 25: (on) => on && answer(1), 26: (on) => on && answer(2), 27: (on) => on && answer(3),
    // the row above the screen: ÷2, ×2, Feel ◀, Feel ▶, Lock, WARP, Revert

    60: (on) => on && S.song && toggleLock(S.song),  // Andy 20:17: Lock = Mute (left side, RGB so it can be yellow); the screen button is free
    107: (on) => { if (!on || !S.warp) return; if (P.held.rec) { undoMark(); return warpAtPlayhead(false); } const k = nearestWarp(); if (k < 0) return;
      if (P.held.del) { if (S.warp.length <= 2 || S.warp[k][0] === 0) return toast('The One marker and the last two markers stay.'); undoMark(); S.warp = S.warp.filter((_, i) => i !== k); S.edit.markers = true; S.dirty = true; S.sel = 'cursor'; draw(); return toast('Warp marker removed', 1200); }
      S.sel = 'w' + k; draw(); updateHdr(); toast(`Warp marker at ${fmtBeat(S.warp[k][0])} picked: knob 6 nudges it, knob 5 picks the next one`, 1800); },
    108: (on) => on && revertSong(), 28: (on) => on && S.full && zoomSound(),  /* Master button: zoom to the part that has sound */
  };
  [[36, 1, false], [37, 1, true], [38, 0.5, false], [39, 0.5, true], [40, 0.25, false], [41, 0.25, true], [42, 0.125, false], [43, 0.125, true]].forEach(([cc, g, t]) => { ACT[cc] = (on) => { if (!on) return; if (S.gridFixed === g && !!S.triplet === t) { S.gridFixed = null; S.triplet = false; toast('Adaptive grid (follows the zoom)'); return draw(); }  /* Andy 19:53: tap the lit one again = back to adaptive */ S.gridFixed = g; S.triplet = t; S.snap = true; toast('Grid ' + gridName(g) + (t ? 'T' : '') + ': tap again for adaptive'); draw(); }; });
  function nearestWarp() { const t = secAt(at()); let k = -1, best = 1e9; (S.warp || []).forEach((m, i) => { const d = Math.abs(m[1] - t); if (d < best) { best = d; k = i; } }); return k; }
  function answer(i) { const b = document.querySelectorAll('#qslot .qpick')[i]; if (!b) return toast(i === 3 ? 'No Neither on this question.' : `No answer ${i + 1} on this question.`); if (P.held.rec) b._pick = true; b.click(); }
  async function feelStep(d) { if (!S.song) return; const ks = ['straight', 'swung', 'slow128', 'in3', 'live'], x = trayOf(S.song), i = ks.indexOf((x && x.feel) || 'straight'), f = ks[(i + d + ks.length) % ks.length];
    try { await api('/api/song/feel', { rel: S.song, feel: f }); if (x) x.feel = f; const b = $('#feelbtn'); if (b) b.textContent = FEELS[f]; toast('Feel: ' + FEELS[f]); } catch (y) { toast(y.message); } }
  // ----- knobs (relative: 1..63 right, 65..127 left) -----
  let replayT = 0;
  // Andy 18:27: hold The One + Page ◀▶ moves it a bar (Shift = a beat); a warp marker the move added goes again when The One moves on
  // Andy 19:06: holding The One or Pickup shows a see-through 3-2-1 over the waveform, naming what is about to happen.
  // It waits a moment first so a quick tap still just plays; a knob or Page move while held (a nudge) cancels it; letting go cancels it.
  const CD_WAIT = 600, CD_STEP = 600;
  function cdUsed(kind) { return kind === 'one' ? P.oneUsed : P.pickUsed; }
  function cdEl() { let el = $('#cdown'); if (!el) { el = document.createElement('div'); el.id = 'cdown'; document.body.appendChild(el); } const w = ($('#track') || document.body).getBoundingClientRect();
    Object.assign(el.style, { left: w.left + 'px', top: w.top + 'px', width: w.width + 'px', height: w.height + 'px' }); return el; }
  function cdShow(html) { const el = cdEl(); el.innerHTML = html; el.style.display = 'flex'; }
  function cdHide() { const el = $('#cdown'); if (el) el.style.display = 'none'; }
  function cdStart(kind) { cdStop(); P.cdLong = false; const name = kind === 'one' ? 'The One' : 'Pickup', t0 = performance.now();
    P.cd = { kind, iv: setInterval(() => { const held = kind === 'one' ? P.held.one : P.held.pick;
      if (!held || cdUsed(kind)) return cdStop(); const e = performance.now() - t0; if (e < CD_WAIT) return; P.cdLong = true;  /* past the wait, letting go cancels instead of playing */
      const n = 3 - Math.floor((e - CD_WAIT) / CD_STEP);
      if (n > 0) return cdShow(`<div class="cd-what">Setting <b>${name}</b> at the playhead</div><div class="cd-n">${n}</div><div class="cd-hint">Let go to cancel</div>`);
      clearInterval(P.cd.iv); P.cd = null; if (kind === 'one') { P.oneUsed = true; dropOne(); } else { P.pickUsed = true; undoMark(); padSet('pickup'); }
      cdShow(`<div class="cd-what"><b>${name}</b> set at the playhead</div><div class="cd-n">✓</div>`); setTimeout(cdHide, 700); }, 50) }; }
  function cdStop(kind) { if (!P.cd || (kind && P.cd.kind !== kind)) return; clearInterval(P.cd.iv); P.cd = null; cdHide(); }
  function dropOne() { const b = at(); if (Math.abs(b) < 0.01) return toast('The One is already here.', 1200); undoMark(); let k = S.warp.findIndex((m) => Math.abs(m[0] - b) < 0.05); if (k < 0) { addWarpAt(b); k = S.warp.findIndex((m) => Math.abs(m[0] - b) < 0.05); } if (k >= 0) { const cs = S.cursor != null ? secAt(S.cursor) : null; set111(k); autoGrid(); if (cs != null) { S.cursor = beatAt(cs); draw(); updateHdr(); } } }  /* walkthrough: the play-from line keeps its place in the song when the grid re-counts */
  // Andy 19:07: move a part without Record: hold its pad + Page ◀▶ = a bar (Shift = a beat), like holding The One
  function movePart(d) { const ps = parts(), i = P.partHeld, p = ps[i]; if (!p) return; if (Math.abs(p.b) < 0.01) return toast("The One's part moves with The One.");
    const b = p.b + d, lo = i > 0 ? ps[i - 1].b : -1e9, hi = i < ps.length - 1 ? ps[i + 1].b : 1e9; if (b <= lo || b >= hi || Math.abs(b) < 0.01) return toast("A part can't pass its neighbour.");
    undoMark(); setParts(ps.map((q, j) => (j === i ? { ...q, b, by: 'andy' } : q))); toast(`${partLabels(parts())[i]} now starts at ${fmtBeat(b)}`, 1200); if (P.gate != null) playFrom(b); }
  // Andy 19:25 (unify): hold a loop or fill pad + Page ◀▶ = move it a bar (Shift = a beat), like parts / The One / Pickup
  function moveLane(d) { const h = P.laneHeld; if (!h) return; undoMark();
    if (h.li >= 0) { const ls = loopsNow().slice(), L = ls[h.li]; if (!L) return; ls[h.li] = { ...L, b: +L.b + d, by: 'andy' }; if (!setLoops(ls, h.li)) return; redraw(); toast(`Loop moved to ${fmtBeat(ls[h.li].b)}`, 1200); return playFrom(ls[h.li].b); }
    const fl = h.fl, f = fillsNow().find((q) => q === fl); if (!f) return; const a = secAt(beatAt(+f.t[0]) + d), z = secAt(beatAt(+f.t[1]) + d), nf = { ...f, t: [+a.toFixed(4), +z.toFixed(4)], by: 'andy' };
    S.edit.fills = fillsNow().map((q) => (q === f ? nf : q)).sort((p, q) => p.t[0] - q.t[0]); h.fl = nf; redraw(); toast(`Fill moved to ${fmtBeat(beatAt(a))}`, 1200); playFrom(beatAt(a)); }
  function moveOne(b) { if (!S.warp) return; P.oneUsed = true;
      if (!P.oneT) { undoMark(); P.oneTmp = null; if (!P.oneOrig) P.oneOrig = S.warp.map((m) => m[1]); } clearTimeout(P.oneT);
      const had = S.warp.some((m) => Math.abs(m[0] - b) < 0.05), leave = S.warp.find((m) => Math.abs(m[0]) < 0.002);
      addWarpAt(b); const k = S.warp.findIndex((m) => Math.abs(m[0] - b) < 0.05); if (k < 0) return; const tNew = S.warp[k][1]; set111(k, true);
      if (P.oneTmp != null && leave && Math.abs(leave[1] - P.oneTmp) < 0.001) S.warp = S.warp.filter((m) => Math.abs(m[1] - P.oneTmp) > 0.001);
      P.oneTmp = had ? null : tNew; S.sel = 'w' + S.warp.findIndex((m) => Math.abs(m[0]) < 0.002); draw(); updateHdr();
      toast(`The One moved ${b > 0 ? 'later' : 'earlier'} by a ${Math.abs(b) >= barLen() ? 'bar' : 'beat'}`, 1200);
      P.oneT = setTimeout(() => { P.oneT = null; P.oneTmp = null; const o = P.oneOrig || []; S.warp = S.warp.filter((m) => Math.abs(m[0]) < 0.002 || o.some((t) => Math.abs(t - m[1]) < 0.001)); buildTrack(); draw(); updateHdr(); }, 500); return; }  /* a marker the gesture added is kept only if The One sits on it */
  function movePick(b) { P.pickUsed = true; const m = M(); if (m.pickup_time == null) return toast('No Pickup on this song: hold Pickup to set one at the playhead.'); undoMark();
    S.edit.pickup_time = +secAt(beatAt(+m.pickup_time) + b).toFixed(4); S.dirty = true; draw(); updateHdr(); toast(`Pickup moved ${b > 0 ? 'later' : 'earlier'} by a ${Math.abs(b) >= barLen() ? 'bar' : 'beat'}`, 1200); }
  function knob(n, v) { const d = v < 64 ? v : v - 128, bl = barLen();
    // Andy 18:26: hold The One + knob 1 = nudge it finely (off the grid); hold Pickup + knob 2 = nudge the Pickup finely. Bars/beats: hold + Page ◀▶ (Shift = beat)
    const fine = (t, dd) => t + (Math.abs(dd) > 3 ? 0.005 : 0.001) * Math.sign(dd);
    if (P.held.one && n === 0 && S.warp) { P.oneUsed = true; const k = S.warp.findIndex((m) => Math.abs(m[0]) < 0.002); if (k < 0) return; const w = S.warp, t = fine(w[k][1], d);
      if ((k > 0 && t <= w[k - 1][1]) || (k < w.length - 1 && t >= w[k + 1][1])) return; if (!P.k6) { undoMark(); P.k6 = setTimeout(() => (P.k6 = null), 800); }
      S.warp = w.map((m, i) => (i === k ? [m[0], +t.toFixed(4)] : m)); S.edit.markers = true; S.edit.drop = +t.toFixed(4); S.dirty = true; S.sel = 'w' + k; draw(); updateHdr();
      clearTimeout(replayT); replayT = setTimeout(() => play(null, secAt(-barLen())), 250); return; }
    if (P.held.pick && n === 1) { P.pickUsed = true; const m = M(); if (m.pickup_time == null) return toast('No Pickup on this song: hold Pickup to set one at the playhead.');
      if (!P.k6) { undoMark(); P.k6 = setTimeout(() => (P.k6 = null), 800); } S.edit.pickup_time = +fine(+m.pickup_time, d).toFixed(4); S.dirty = true; draw(); updateHdr();
      clearTimeout(replayT); replayT = setTimeout(() => play(null, Math.max(0, S.edit.pickup_time - 1)), 250); return; }
    if ((P.held.one || P.held.pick) && n <= 1) return;  // nothing else on knobs 1-2 while The One / Pickup is held
    if (P.held.one && n === 5) P.oneUsed = true;
    if (n === 0) return moveSel(d * bl);
    if (n === 1) return moveSel(d);
    if (n === 2) { const x = selected(); if (!x || x.id == null || x.id[0] !== 'L') return toast('Pick a loop first.'); const i = +x.id.slice(1), ls = loopsNow().slice(); undoMark(); ls[i] = { ...ls[i], bars: Math.max(1, (+ls[i].bars || 8) + Math.sign(d)) }; const r = setLoops(ls, i); const nb = r && r.bars || ls[i].bars; S.selRange = [+ls[i].b, +ls[i].b + bl * nb]; redraw(); return; }
    if (n === 3) { const x = selected(); const g = x && x.kind === 'region' ? regions().find((y) => y.id === x.id) : null; if (!g || x.id[0] !== 'f') return toast('Pick a fill first.'); undoMark(); const a = Math.min(g.b1 - 0.5, g.b0 - Math.sign(d) * 0.5); const id = setRegion(x.id, a, g.b1); S.selRegion = id; S.selRange = [a, g.b1]; redraw(); return; }
    if (n === 4) { if (!S.warp) return; const k = Math.max(0, Math.min(S.warp.length - 1, (S.sel.startsWith('w') ? +S.sel.slice(1) : nearestWarp()) + Math.sign(d))); S.sel = 'w' + k; S.cursor = S.warp[k][0]; draw(); updateHdr(); return; }
    if (n === 5) { if (!S.warp) return; let k = S.sel.startsWith('w') ? +S.sel.slice(1) : nearestWarp(); if (k < 0) return; S.sel = 'w' + k;
      const step = Math.abs(d) > 3 ? 0.005 * Math.sign(d) : 0.001 * Math.sign(d), w = S.warp, t = w[k][1] + step;
      if ((k > 0 && t <= w[k - 1][1]) || (k < w.length - 1 && t >= w[k + 1][1])) return; if (!P.k6) { undoMark(); P.k6 = setTimeout(() => (P.k6 = null), 800); }
      S.warp = w.map((m, i) => (i === k ? [m[0], +t.toFixed(4)] : m)); S.edit.markers = true; S.dirty = true; draw(); updateHdr();
      clearTimeout(replayT); replayT = setTimeout(() => { const b0 = Math.floor(w[k][0] / bl) * bl; play(null, secAt(b0)); }, 250); return; }
  }
  function master(v) { const d = v < 64 ? v : v - 128; if (!S.full) return; if (!P.held.dev) { const sp = S.span * Math.pow(0.9, d), ph = S.playing && S.playBeat != null ? S.playBeat : (S.cursor ?? S.p0 + S.span / 2);  // Andy 20:04: plain turn = zoom into the playhead, Device + turn = scroll (swapped)
      const f = ph >= S.p0 && ph <= S.p0 + S.span ? (ph - S.p0) / S.span : 0.5; S.followPaused = false; zoomTo(ph - f * sp, sp); } else zoomTo(S.p0 + d * S.span / 40, S.span); }
  // ----- MIDI in -----
  function padDown(r, c, on) { P.down = P.down || new Set(); on ? P.down.add(r * 8 + c) : P.down.delete(r * 8 + c); if (on) P.last = r * 8 + c; }  // DESIGN.md §6: the last pad hit is the picked one (full brightness)
  function pushStatus() { return !P.out ? (P.in ? 'Push 2 found, no MIDI out' : (P.acc ? 'No Push 2 found' : 'Push 2 not connected')) : 'Push 2 connected'; }
  function onMsg(ev) { const [st, a, b] = ev.data, k = st & 0xf0; 
    if (st === 0xf0 && ev.data[1] === 0x00 && ev.data[2] === 0x21 && ev.data[3] === 0x1d && ev.data[6] === 0x04 && ev.data.length >= 17 && !P.palOrig[ev.data[7]]) P.palOrig[ev.data[7]] = Array.from(ev.data.slice(8, 16));  // Live's palette entry, kept for hand-back
    if (st === 0xf0) { const d = ev.data; if (!P.safe && ((d[1] === 0x7e && d[3] === 0x06 && d[4] === 0x02) || (d[1] === 0x00 && d[2] === 0x21 && d[3] === 0x1d))) { P.safe = true; clearTimeout(P.helloT); P.status = ''; pulse(); } return; }
    if (!P.safe) { P.safe = true; clearTimeout(P.helloT); pulse(); return; }  /* a pad or button heard from the Push also proves the link; that first press only wakes it */
    if ((k === 0x90 || k === 0x80) && a >= 36 && a <= 99) { const on = k === 0x90 && b > 0, i = a - 36, r = 7 - Math.floor(i / 8), c = i % 8; padDown(r, c, on); if (on) press(r, c); else release(r, c); renderPads(); return; }
    if ((k === 0x90 || k === 0x80) && a === 12) { P.tsTouch = k === 0x90 && b > 0; P.tsLast = null; P.tsScr = null; return; }  // Andy 18:19: the strip springs back to the centre on release; only a touched strip moves anything
    if (k === 0x90 && a === 5 && b > 0) { const n = nearestWarp(); if (n >= 0) { S.sel = 'w' + n; draw(); } return; }  // touching knob 6 grabs the nearest warp marker
    if (k === 0xb0 && a === 59 && b > 0) return palRestore();  // User pressed: the Push goes back to Live, so Live's colours go back too
    if (k === 0xb0) { if (a >= 71 && a <= 78) return knob(a - 71, b); if (a === 79) return master(b); const f = ACT[SWAP(a)]; if (f) { f(b > 0); renderPads(); } return; }
    if (k === 0xe0 && P.tsTouch === false) return;
    if (k === 0xe0 && S.full && P.held.shift) { const v = ((b << 7) | a) / 16383, now = performance.now();  // Andy 18:18: Shift + touch strip zooms in/out around the playhead (slide up = in)
      if (P.tsLast == null || now - P.tsT > 250) P.tsLast = v; const dv = v - P.tsLast; P.tsLast = v; P.tsT = now; if (!dv) return;
      const sp = Math.max(1, S.span * Math.pow(2, -dv * 6)), ph = S.playing && S.playBeat != null ? S.playBeat : (S.cursor ?? S.p0 + S.span / 2);
      const f = ph >= S.p0 && ph <= S.p0 + S.span ? (ph - S.p0) / S.span : 0.5; S.followPaused = false; zoomTo(ph - f * sp, sp); return; }
    if (k === 0xe0 && S.full) { const v = ((b << 7) | a) / 16383; if (P.tsScr == null) { P.tsScr = v; return; } const dv = v - P.tsScr; P.tsScr = v; if (!dv) return;  // Andy 20:01: trackpad-like: each touch carries on from where the line is, a full slide = one screen
      S.cursor = (S.cursor ?? S.p0) + dv * S.span; if (!S.playing) { if (dv > 0 && S.cursor > S.p0 + S.span * 0.75) S.p0 = S.cursor - S.span * 0.75; else if (dv < 0 && S.cursor < S.p0 + S.span * 0.25) S.p0 = S.cursor - S.span * 0.25; }  /* keep the line on screen while scrubbing stopped */ if (S.playing) play(null, secAt(S.cursor)); draw(); updateHdr(); }
  }
  // ----- lights: our colours go into Push 2's palette (sysex), pads then light by palette index -----
  const pal = {}; let palN = 1; P.palOrig = {};
  /* DESIGN.md §6: exact colours. Before an entry of the Push's palette is changed, ask for Live's value (sysex 0x04) so it can be put back on hand-back */
  function palRestore() { if (!P.out) return; const ks = Object.keys(P.palOrig); if (!ks.length) return;
    try { for (const i of ks) P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x03, +i, ...P.palOrig[i], 0xf7]); P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x05, 0xf7]); } catch (x) { /* port gone */ }
    for (const k of Object.keys(pal)) delete pal[k]; palN = 1; P.sent = {}; }
  addEventListener('pagehide', palRestore);
  function palIdx(hex, dim) { const key = hex + (dim ? 'd' : ''); if (pal[key]) return pal[key]; if (!P.out || palN > 120) return 0; const i = palN++;
    if (!P.palOrig[i]) try { P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x04, i, 0xf7]); } catch (x) { /* no sysex */ }
    const n = parseInt(hex.slice(1), 16), f = dim ? 0.18 : 1, rgb = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((x) => Math.round(x * f));
    try { P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x03, i, ...rgb.flatMap((x) => [x & 127, x >> 7]), 0, 0, 0xf7]); P.palDirty = true; } catch (x) { return 0; }
    return (pal[key] = i); }
  // Andy 18:51: connecting plays a colour wave across the pads (bottom-left to top-right, ~0.9 s), then the real layout comes in
  // Andy 18:55: a white pulse from the centre over every pad and button, played only once the Push has answered back;
  // until then everything stays dark (no half-open connect lights anything).
  const BTN_POS = (() => { const m = {}; for (let c = 0; c < 8; c++) { m[102 + c] = [c, -3]; m[20 + c] = [c, -1.5]; m[43 - c] = [8.6, c]; }
    [3, 9, 119, 118, 28, 29, 85, 86].forEach((cc, i) => { m[cc] = [-1.6, i - 0.5]; }); m[60] = [-1.6, 7.5]; [110, 111, 116, 117, 44, 45, 46, 47, 48, 49, 54, 55, 62, 63].forEach((cc, i) => { m[cc] = [9.8, i * 0.6 - 0.5]; }); return m; })();
  const RGB_BTN = new Set([60, 85, 86, 20, 21, 22, 23, 24, 25, 26, 27, 102, 103, 104, 105, 106, 107, 108, 109, 36, 37, 38, 39, 40, 41, 42, 43]);
  function dark() { if (!P.out) return; for (let n = 36; n < 100; n++) P.out.send([0x90, n, 0]); Object.keys(BTN_POS).forEach((cc) => P.out.send([0xb0, +cc, 0])); }
  function pulse() { if (!P.out) return; const w = palIdx('#ffffff', false);
    if (P.palDirty) { P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x05, 0xf7]); P.palDirty = false; } P.anim = true; let k = 0;
    const dist = (x, y) => Math.hypot(x - 3.5, y - 3.5), ring = (d) => Math.abs(d - k * 0.6) < 1.1;
    const step = () => { if (!P.out) { P.anim = false; return; }
      for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) P.out.send([0x90, note(r, c), ring(dist(c, r)) ? w : 0]);
      for (const [cc, [x, y]] of Object.entries(BTN_POS)) P.out.send([0xb0, +cc, ring(dist(x, y)) ? (RGB_BTN.has(+cc) ? w : 127) : 0]);
      if (++k < 16) setTimeout(step, 50); else { P.anim = false; P.sent = {}; leds(); } };
    step(); }
  function hello(n) { if (!P.out || P.safe) return; if (n > 5) { P.status = 'Push did not answer: press Reconnect'; toast('The Push did not answer. Check the cable, then press Reconnect.', 5000); try { renderPads(); } catch (x) { /* ignore */ } return; }
    try { P.out.send([0xf0, 0x7e, 0x7f, 0x06, 0x01, 0xf7]); P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x0a, 0xf7]); } catch (x) { /* no sysex */ }
    P.helloT = setTimeout(() => hello(n + 1), 600); }
  function leds() { if (!P.out || P.anim) return; const sent = P.sent || (P.sent = {});
    /* DESIGN.md §6 pad states: dim = set or available, full = picked (last pad hit; the shown stem on the stem column), pulsing in time = playing, white = finger on it */
    for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) { const x = cell(r, c), n = note(r, c), k = r * 8 + c; let v = 0, pv = 0;
      if (x && !x.off) { const pick = x.lit && (x.sel != null ? x.sel : P.last === k); if (P.down && P.down.has(k)) v = palIdx('#ffffff', false); else { v = palIdx(x.col, !pick); if (x.now) pv = palIdx(x.col, false); } }
      const key = v + ':' + pv; if (sent['n' + n] !== key) { P.out.send([0x90, n, v]); if (pv) P.out.send([0x99, n, pv]); sent['n' + n] = key; } }  // channel 10 = pulse every quarter (Push 2 manual, LED animation)
    if (P.palDirty) { P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x05, 0xf7]); P.palDirty = false; }
    // Andy 23:42-23:45 (grill): colour by job; states off = does nothing now, dim = ready, bright = on/held, blinking = needs you.
    // White buttons: 0 off, 20 dim, 127 bright. Colour buttons (the rows by the screen, Play, Record, grid) use our palette.
    const song = !!(S.info && S.warp), held = P.held, W_ = (on, use = true) => (!use ? 0 : on ? 127 : 20);
    const qOpen = song && S.q && S.q.rel === S.song && !S.q.answered, canConfirm = song && !!document.querySelector('#nextbtn.on');
    const C = (col, st) => ({ st, v: st === 'off' ? 0 : palIdx(col, st === 'dim') });
    const btn = {
      85: C(S.playing ? '#00ff40' : '#ffffff', !song ? 'off' : S.playing ? 'bright' : 'dim'),  // DESIGN.md §7: Play white, green while playing
      86: C(held.rec ? '#ff2b2b' : '#ffffff', !song ? 'off' : held.rec ? 'bright' : 'dim'),  // Record: white, red while held (as in Live)
      29: W_(false, song), 28: W_(false, song), 9: W_(!!S.click, song), 118: W_(held.del, song), 49: S.leave ? { st: 'blink', v: 127 } : W_(held.shift), 110: W_(held.dev, song),
      48: canConfirm || S.leave || S.tf ? { st: 'blink', v: 127 } : W_(false, song),  // Select = Confirm: blinks when there's something to confirm
      119: W_(false, song && ((S.undo && S.undo.length) || S.dirty)),
      44: W_(false, song), 45: W_(false, song), 46: 20, 47: 20, 62: W_(false, song), 63: W_(false, song), 54: 20, 55: 20,
      116: W_(false, song), 117: W_(false, song), 3: W_(false, song), 111: 20,
      20: C('#ffffff', song ? 'dim' : 'off'), 21: C('#ffffff', song ? 'dim' : 'off'),
      102: 0, 103: 0, 104: 0, 105: 0,  // Andy 18:39: ÷2 / ×2 / Feel ◀▶ freed (Tap Tempo does tempo + feel)
      106: 0, 60: C('#ffffff', !song ? 'off' : isLocked() ? 'lit' : 'dim'),  // Lock on Mute: bright white = locked, dim = unlocked (DESIGN.md §7)
      107: C('#efe3a0', song ? 'dim' : 'off'),  // WARP pale cream, like the warp markers (DESIGN.md §7)
      108: C('#ffffff', song && (S.dirty || S.tf) ? 'dim' : 'off') };  // Revert: white, lit only when there's something to revert
    [24, 25, 26, 27].forEach((cc) => { btn[cc] = qOpen ? { st: 'blink', v: palIdx('#ffa529', false) } : C('#ffa529', 'off'); });  // answers blink while a question waits
    if (P.palDirty) { P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x05, 0xf7]); P.palDirty = false; }
    for (const [cc, b] of Object.entries(btn)) { const x = typeof b === 'number' ? { st: 'set', v: b } : b, key = x.st + x.v; if (sent['c' + cc] === key) continue; sent['c' + cc] = key;
      const pc = SWAP(+cc); if (x.st === 'blink') { P.out.send([0xb0, pc, 0]); P.out.send([0xbe, pc, x.v]); } else P.out.send([0xb0, pc, x.v]); }  // channel 14 = blink every quarter (Push 2 manual, LED animation)
    [[36, 1, false], [37, 1, true], [38, 0.5, false], [39, 0.5, true], [40, 0.25, false], [41, 0.25, true], [42, 0.125, false], [43, 0.125, true]].forEach(([cc, g, t]) => { const on = S.gridFixed === g && !!S.triplet === t, v = palIdx('#ffffff', !on); /* grid buttons: white, bright = the one in use (DESIGN.md §7) */ if (sent['c' + cc] !== v) { P.out.send([0xb0, cc, v]); sent['c' + cc] = v; } }); if (P.palDirty) { P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x05, 0xf7]); P.palDirty = false; } }
  async function connect(ask) {
    if (!navigator.requestMIDIAccess) { if (ask) toast('This browser has no MIDI: open the app in Chrome to use the Push.', 6000); return; }
    try { const acc = await navigator.requestMIDIAccess({ sysex: true }); P.acc = acc;
      const pick = (m) => [...m.values()].find((p) => /push 2/i.test(p.name) && /user/i.test(p.name)) || [...m.values()].find((p) => /push 2/i.test(p.name) && !/live/i.test(p.name));
      if (P.in) P.in.onmidimessage = null; P.in = pick(acc.inputs); P.out = pick(acc.outputs) || null; P.sent = {}; Object.keys(pal).forEach((k) => delete pal[k]); palN = 1;
      if (P.in) P.in.onmidimessage = onMsg;
      // Andy 23:09: "Press User" didn't take. Put the Push in User mode ourselves (Push 2 sysex 0x0A, 1 = User),
      // so its pads and buttons talk to the User port the app listens on, then light it up.
      P.names = [...acc.inputs.values()].map((p) => p.name).filter((n) => /push/i.test(n));
      P.safe = false; clearTimeout(P.helloT); if (P.out) { P.anim = true; /* everything dark until the Push answers */ try { dark(); P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x0a, 0x01, 0xf7]); P.out.send([0xf0, 0x00, 0x21, 0x1d, 0x01, 0x01, 0x17, 0x08, 0xf7]); /* touch strip: a point, no spring-back to centre */ } catch (x) { /* no sysex */ } hello(0); }
      acc.onstatechange = () => { if (!P.reconT) P.reconT = setTimeout(() => { P.reconT = null;  /* opening our own ports also fires this: only reconnect when the Push ports really changed (plugged / unplugged), so the pulse plays once */
        const i2 = pick(acc.inputs), o2 = pick(acc.outputs) || null, live = (p) => !p || p.state === 'connected'; if (i2 && P.in && i2.id === P.in.id && (o2 && o2.id) === (P.out && P.out.id) && live(P.in) && live(P.out)) return; connect(false); }, 500); };
      if (ask) toast(P.in ? `Push 2 connected (${P.in.name}). Its pads should light now; press one.` : `No Push 2 found${P.names && P.names.length ? ' (saw: ' + P.names.join(', ') + ')' : ''}: plug it in (USB) and try again.`, 8000);
      renderPads(); } catch (x) { if (ask) toast('MIDI not allowed: ' + x.message, 6000); } }
  // Andy 23:17: a press shows on its own square (lit white while held), from the Push or the mouse
  document.addEventListener('pointerdown', (e) => { const b = e.target.closest('#pads .pc[data-pr]'); if (!b) return; padDown(+b.dataset.pr, +b.dataset.pcc, true); b.classList.add('hit');
    const up = () => { removeEventListener('pointerup', up); padDown(+b.dataset.pr, +b.dataset.pcc, false); const n = document.querySelector(`#pads .pc[data-pr="${b.dataset.pr}"][data-pcc="${b.dataset.pcc}"]`); if (n) n.classList.remove('hit'); }; addEventListener('pointerup', up); });
  document.addEventListener('click', (e) => { if (e.target.closest('#pushconn')) return connect(true);
    const b = e.target.closest('#pads .pc[data-pr]'); if (!b) return; const r = +b.dataset.pr, c = +b.dataset.pcc;
    press(r, c, { mouse: true, shift: e.shiftKey, del: e.altKey, sel: e.metaKey }); P.partHeld = null; renderPads(); });
  if (navigator.permissions && navigator.requestMIDIAccess) navigator.permissions.query({ name: 'midi', sysex: true }).then((p) => { if (p.state === 'granted') connect(false); }).catch(() => {});
  setInterval(() => { if (P.out && S.playing) leds(); }, 250);  // the playing part blinks along
  return { html, leds, press, release, connect, knob, state: P };
})();
