'use strict';
// ---- one editor for every parts bar (architecture idea 3; Andy "explore 3", 19:37 UTC Dec 17) ----
// Full's song parts and the Drums / Tonal / Vocals bars are the same thing: a list of starts, each a beat and a name
// ("" = a blank space, nothing set there). A block runs to the next start; the last one runs to the end of the sound.
// Each bar describes itself below (what it's called, its names, its colour, what can't move); every edit is written
// once here: move a start (drag or ← →), start a new one (double-click), rename (name row: click, type the first
// letters or press its number), remove (a blank first, Delete again joins it to the one before), drag a block onto
// another (swap, ⌥ copies). Every bar's edits wait for Set and share one ⌘Z / ⇧⌘Z history (Andy 19:43 Dec 17).
// The list rule (one start per beat, named wins) is the same as app/starts.py.

const BAR_SAME = 0.01;  // two starts closer than this share a beat
// starts in beat order, one per beat: named wins, then his, then the later one; two blanks at the end keep the first
function barTidy(list) { const rank = (c) => (c.n ? 2 : 0) + (c.by === 'andy' ? 1 : 0), out = [];
  list.filter((c) => c && c.b != null).slice().sort((a, b) => a.b - b.b).forEach((c) => { const q = out[out.length - 1];
    if (q && Math.abs(q.b - c.b) < BAR_SAME) { if (rank(c) >= rank(q)) out[out.length - 1] = c; } else out.push(c); });
  while (out.length > 1 && !out[out.length - 1].n && !out[out.length - 2].n) out.pop();
  return out; }
const barAt = (list, b) => list.findIndex((c) => Math.abs(c.b - b) < BAR_SAME);
const barFine = (raw) => Math.round(raw * 1000) / 1000;
const barBeat = (raw) => Math.round(raw);  // Andy 22:14 Dec 17: every bar's blocks start and end on a beat, at any zoom
function barLocked() { if (S.locked) { toast(VER_MSG, 3000, VER_TIP); return true; } return false; }
function barUndoMark() { partUndo(); }  // one history for every bar: S.undo holds the song's whole edit (parts and stem starts)

// ---- the bars ----
// Full: the song's parts (S.edit.parts via setParts, which also keeps Intro first and Outro last)
const BAR_FUL = {
  k: 'ful', word: 'part',
  list: () => partsNow().map((p) => ({ ...p, n: p.name || '' })),
  put: (list) => setParts(list.map(({ n, ...p }) => ({ ...p, name: n }))) !== false,
  names: () => PART_NAMES,
  keyOf: (i) => (PART_TYPES[i] || {}).key || '',  // the part table's keys: ` Intro, 2-8, 9 Outro (1 is Bar 1)
  color: (n) => PARTC[n] || '#ccc',
  label: (list, i) => partLabels(list.map((c) => ({ ...c, name: c.n })))[i] || 'the blank space',
  pinned: (c) => Math.abs(c.b) < BAR_SAME,  // Bar 1's part moves with Bar 1
  pinnedMsg: "Bar 1's part moves with Bar 1.",
  snap: (raw) => (typeof waltzOn === 'function' && waltzOn() ? Math.round(raw / 3) * 3 : barBeat(raw)),  // Andy 22:14 Dec 17: parts move only by the beat (replaces the Intro's beat-or-&); a waltz: onto its 1s (Dec 23)
  fresh: (prev) => ({ n: (prev && prev.n) || 'Verse' }),
  picked: () => { const p = S.sel === 'part' && S.selPart != null ? partsNow()[S.selPart] : null; return p ? p.b : null; },
  pick: (b) => { const i = barAt(partsNow(), b); S.sel = 'part'; S.selPart = i < 0 ? null : i; },
  unpick: () => { S.selPart = null; S.sel = 'cursor'; },
  blockSel: '.pt', blockB: (el) => { const p = partsNow()[+el.dataset.pi]; return p ? p.b : null; },
  menuSnap: (at) => { const u = typeof waltzOn === 'function' && waltzOn() ? 3 : barLen(); return Math.round(at / u) * u; },  // a new part starts on the nearest 1 (a waltz's 1, Dec 23)
  menuExtra: (list, i) => { const c = list[i], lab = BAR_FUL.label(list, i), out = [];
    if (c.n === 'Intro' && c.b < -0.01 && introOff()) out.push(['↔ Put the Intro on a 1 (⌘Z undoes)', introFix]);  // Andy 03:00 Dec 15
    if (S.chords && S.chords.rel === S.song) { const h = chordOf(c);  // Andy 19:38 Dec 16: right-click a part to fix its chords
      out.push([`Chords: ${h && h.letters.length ? esc(h.letters.join(' ')) : 'none heard'}${h && h.by === 'andy' ? ' (yours)' : ''} · type to fix…`, () => chordBox(c.b, lab)]); }
    return out; },
  menuTail: (list, i) => { const out = [], past = partsPast(list); if (past.length && i >= 0 && !past.includes(list[i]) && past.includes(list[i + 1])) out.push([`Remove ${pastWord(past)} past the end of the song`, () => { if (barLocked()) return; barUndoMark(); if (BAR_FUL.put(BAR_FUL.list().filter((q) => !partsPast([q]).length))) pastGone(past); }]); return out; },  // Andy 01:03 UTC Dec 30: parts he can't scroll to
  // Scan's guess for this spot first (tagged), then every part type in key order
  nameGroups: (b) => { const sc = fulScanAt(b); return sc ? [[{ n: sc, tag: 'Scan' }], PART_NAMES.filter((n) => n !== sc).map((n) => ({ n }))] : [PART_NAMES.map((n) => ({ n }))]; },
  // the ⌘R box lists the parts in key order 1-8 (Intro, Verse, Pre, Chorus…), so the list matches the number keys
  // (audit pick 5, Andy Dec 25; it used to put "what usually follows" first, which read as a jumble)
  suggest: () => PART_NAMES.slice(),
};
// Scan's own name for the part starting at b: from the judged test-song boxes, else a part Scan placed that he hasn't touched
function fulScanAt(b) { const bx = RES.box(2, b, BAR_SAME); if (bx && bx.scan) return bx.scan;
  const p = partsNow().find((q) => Math.abs(q.b - b) < BAR_SAME); return p && p.name && p.by && p.by !== 'andy' ? p.name : null; }
// Drums / Tonal / Vocals: the stem's own starts (S.edit.lane_cuts[stem] until Set; saved to marks "lane_cuts")
const SBCOL = { drm: 'var(--drm-soft)', ton: 'var(--ton)', vox: 'var(--vox)' };
const BAR_WORD = { drm: 'groove', ton: 'chord', vox: 'voice' };
function barStem(k) { return {
  k, word: BAR_WORD[k],
  list: () => sbCuts(k),
  put: (list) => { sbEdit(k, barTidy(list)); return true; },
  names: (b) => sbNames(k, b),
  // Scan's own name for this spot first (tagged), then the rest in name-row order (the rhythm work can rank Drums' further)
  // Drums (Andy 20:28 Dec 17): Scan's three closest rhythms, then the sampling essentials; the rest behind "More… ⌘R"
  nameGroups: (b) => { if (k === 'drm') return sbDrumGroups(b);
    const all = sbNames(k, b), u = sbScan(k).find((x) => x.b0 - 1e-6 <= b && b < x.b1 - 1e-6), sc = u && (k === 'drm' ? u.name : sbLab(k, u));
    const rest = all.filter((n) => n !== sc).slice(0, sc ? 7 : 8).map((n) => ({ n }));  // the rest stay behind "More… ⌘R"
    return sc && all.includes(sc) ? [[{ n: sc, tag: 'Scan' }], rest] : [rest]; },
  ...(k === 'drm' ? { suggest: (b) => sbRanked('drm', b),  // the ⌘R box: all 19, same order
    // "Funk B" typed in the box sets the letter too (coordinator, Dec 17: no "Different beat" row); A-H as Scan uses
    letterOf: (q) => { const m = /^(.*\S)\s+([a-h])$/i.exec(q); return m ? [m[1], m[2].toUpperCase()] : null; } } : {}),
  ...(k === 'ton' ? { suggest: (b) => tonSuggest(b), typed: (q) => tonChord(q), hear: (a, b) => tonHear(a, b), play: (n) => pianoChord(n) } : {}),  // Andy 23:25 Dec 17: chord fixing
  keyOf: (i) => (i < 9 ? String(i + 1) : ''),
  color: () => SBCOL[k],
  label: (list, i) => (!list[i] || !list[i].n ? 'the blank space' : k === 'drm' ? `${list[i].n} ${list[i].l || 'A'}` : list[i].n),
  pinned: () => false,
  snap: (raw) => barBeat(raw),  // Andy 22:14 Dec 17: Drums, Tonal and Vocals blocks move only by the beat
  fresh: (prev) => { const c = { n: (prev && prev.n) || sbNames(k)[0] || '' }; if (k === 'drm') c.l = (prev && prev.l) || 'A'; return c; },
  // Drums: every block with the same groove and letter takes the new name too (Andy 21:39 Dec 16), and so does every
  // block Scan heard playing the same beat that he hasn't named himself (Andy 19:56 Dec 17); a letter is only this block
  rename: (list, i, n, l) => { const was = list[i], tw = sbTwin(k, was.b),
      same = (c) => k === 'drm' && c.by !== 'andy' && ((was.n && c.n === was.n && (c.l || 'A') === (was.l || 'A')) || (tw !== undefined && sbTwin(k, c.b) === tw));
    return list.map((c, j) => (j === i || (l === undefined && same(c)) ? { ...c, n, by: 'andy', ...(k === 'drm' ? { l: l || c.l || 'A' } : {}) } : c)); },
  picked: () => { const p = S.sel === 'sb' && S.sbPick && S.sbPick.rel === S.song && S.sbPick.k === k ? S.sbPick : null; return p ? p.b : null; },
  pick: (b) => { S.sel = 'sb'; S.sbPick = { k, b, rel: S.song }; S.selPart = null; },
  unpick: () => { S.sel = 'cursor'; S.sbPick = null; S.selRange = null; },
  blockSel: '.sb', blockB: (el) => { const x = (stemBarData(k) || [])[+el.dataset.i]; return x ? x.b0 : null; },
  renameNote: k === 'drm' ? 'blocks with the same groove change too' : '',
  menuExtra: (list, i) => sbMenuExtra(k, list, i),
  menuTail: (list, i) => sbMenuTail(k, list, i),
}; }
// the bar on screen: a stem's while its clip is picked, else Full's
function barNow() { const k = stemBarKind(); return k ? barStem(k) : S.warp ? BAR_FUL : null; }
function barEndBeat(list, i) { if (i + 1 < list.length && !(partsPast([list[i + 1]]).length && !partsPast([list[i]]).length)) return list[i + 1].b; const sb = soundBeats();  // a next start past the end of the file: this one ends with the sound
  return sb ? Math.max(sb[3], list[i].b + barLen()) : list[i].b + barLen() * 8; }
function barPickAt(bar, b, span) { const list = bar.list(), i = barAt(list, b); bar.pick(b); S.cursor = b; if (span && i >= 0) S.selRange = [b, barEndBeat(list, i)]; draw(); updateHdr(); }

// ---- the edits ----
// move the start at b0 to b, between its neighbours. Returns the list it put, or null.
function barMove(bar, b0, b, quiet) { if (barLocked()) return null; const list = bar.list(), i = barAt(list, b0); if (i < 0) return null;
  if (bar.pinned(list[i])) { if (!quiet) toast(bar.pinnedMsg); return null; }
  const lo = i > 0 ? list[i - 1].b : -1e9, hi = i + 1 < list.length ? list[i + 1].b : Infinity;
  if (b <= lo + BAR_SAME || b >= hi - BAR_SAME) { if (!quiet) toast(`${cap(bar.label(list, i))} can't pass the next ${bar.word}.`, 1200); return null; }
  list[i] = { ...list[i], b, by: 'andy' }; barUndoMark(); return bar.put(list) ? list : null; }
// ← → on the picked block: plain = a bar, ⇧ = a beat (like the Push)
function barNudge(bar, d) { const b0 = bar.picked(); if (b0 == null) return false; if (barLocked()) return true;
  const b = barFine(b0 + d), list = barMove(bar, b0, b); if (!list) return true;
  bar.pick(b); S.cursor = b; if (S.playing) play(null, secAt(b)); draw(); updateHdr(); toast(`${cap(bar.label(list, barAt(list, b)))} now starts at ${fmtBeat(b)}`, 900); return true; }
// Delete: a named block leaves a blank space; Delete on a blank joins it to the block before (Andy 00:43-00:44 Dec 14)
function barRemove(bar) { const b = bar.picked(); if (b == null) return false; if (barLocked()) return true; const list = bar.list(), i = barAt(list, b); if (i < 0) return true;
  const c = list[i], lab = bar.label(list, i);
  if (c.n) { list[i] = { ...c, n: '', by: 'andy' }; barUndoMark(); if (bar.put(list)) toast(`Removed ${lab}`, 3000, 'A number or double-click names the gap, Delete joins it'); }
  else if (bar.pinned(c)) toast("Bar 1's part can't be joined away", 3000, 'Name it with 1-8, or move Bar 1.');
  else { list.splice(i, 1); barUndoMark(); if (bar.put(list)) { bar.unpick(); toast(`Blank space joined to the ${bar.word} before`, 1500); } }
  draw(); updateHdr(); return true; }
// double-click: a new start on the nearest grid line with the name of the block it splits, then the name row
function barAdd(bar, b, x, y, name, l) { if (barLocked()) return; const list = bar.list();
  if (barAt(list, b) < 0) { const prev = list.filter((c) => c.b < b).pop(), after = list.some((c) => c.b > b);
    if ((!prev && !list.length) || (prev && !prev.n && !after)) list.push({ b: b + barLen() * 4, n: '', by: 'andy' });  // in empty space: a 4-bar block
    list.push({ ...bar.fresh(prev), b, by: 'andy' }); barUndoMark(); if (!bar.put(barTidy(list))) return; }
  if (name) { barRename(bar, b, name, l); barPickAt(bar, b); return; }
  barPickAt(bar, b); if (typeof draw === "function") draw(); barNameRow(bar, b, x, barBlockRect(bar, b).y); }  // y: under the label strip, not the band's foot
function barRename(bar, b, n, l) { if (barLocked()) return false; let list = bar.list(); const i = barAt(list, b); if (i < 0) return false;
  list = bar.rename ? bar.rename(list, i, n, l) : list.map((c, j) => (j === i ? { ...c, n, by: 'andy' } : c));
  barUndoMark(); if (!bar.put(list)) return false; bar.pick(b); draw(); updateHdr(); return true; }
// a block dragged onto another: the names swap (onto a blank = it moves, leaving a blank); ⌥ copies. Starts never move.
function barSwap(bar, bFrom, bTo, copy) { if (barLocked()) return; const list = bar.list(), i = barAt(list, bFrom), j = barAt(list, bTo); if (i < 0 || j < 0 || i === j) return;
  const a = list[i], z = list[j], la = bar.label(list, i), lz = bar.label(list, j); if (a.n === z.n && (a.l || '') === (z.l || '')) return;
  list[j] = { ...z, n: a.n, by: 'andy', ...(a.l ? { l: a.l } : {}) }; if (!copy) list[i] = { ...a, n: z.n, by: 'andy', ...(z.l ? { l: z.l } : {}) };
  barUndoMark(); if (!bar.put(list)) return; barPickAt(bar, bTo);
  toast(copy ? `${cap(la)} copied to ${fmtBeat(bTo)}` : z.n ? `${cap(la)} and ${lz} swapped` : `${cap(la)} moved to ${fmtBeat(bTo)} (old spot left blank)`, 1800); }
const cap = (s) => String(s || '').replace(/^./, (c) => c.toUpperCase());

// ---- the name row: click a name, type its first letters (Enter takes the lit one) or press its number ----
function barNameRow(bar, b, x, y) { let el = $('#namerow'); if (!el) { el = document.createElement('div'); el.id = 'namerow'; document.body.appendChild(el); }
  const ns = bar.names(b), list = bar.list(), cur = (list[barAt(list, b)] || {}).n; let typed = '', hi = -1, tmo = 0;
  const key = (i) => (bar.keyOf ? bar.keyOf(i) : '');
  el.innerHTML = ns.map((n, i) => `<button data-i="${i}" class="${n === cur ? 'on' : ''}" style="border-left:4px solid ${bar.color(n)}">${key(i) ? `<span class="nk">${key(i)}</span>` : ''}${esc(n)}</button>`).join('') + (bar.k === 'ton' ? '<button data-i="t">Type…</button>' : '');
  el.style.display = 'flex'; el.style.left = Math.max(8, Math.min(x - 20, innerWidth - el.offsetWidth - 8)) + 'px'; el.style.top = (y + 4) + 'px';
  // the chord under the mouse, or lit with the arrows, sounds once (Andy 04:56 UTC Dec 29); only a mouse that moves counts,
  // so the box opening under it stays silent
  let last = null, sayT = 0; const say = (n) => { if (!bar.play) return; clearTimeout(sayT); sayT = setTimeout(() => bar.play(n), 60); };
  el.onpointermove = (m) => { if (!m.movementX && !m.movementY) return; const bt = m.target.closest('button[data-i]'), n = bt ? shown[+bt.dataset.i] : null; if (n && n !== last) say(n); last = n; };
  const close = () => { clearTimeout(sayT); BOX.tok++; el.style.display = 'none'; document.removeEventListener('keydown', onKey, true); document.removeEventListener('pointerdown', out, true); };
  const pick = (n) => { close(); if (barRename(bar, b, n)) toast(`${n} starts at ${fmtBeat(b)}`, 1200); };
  const typeChord = async () => { close(); const v = await typeBox('Type the chord', cur || '', 'Use it', 'e.g. Am7, F#, Bbmaj7'); if (v) barRename(bar, b, v); };
  const show = () => el.querySelectorAll('button[data-i]').forEach((bt, i) => bt.classList.toggle('hi', i === hi));
  const onKey = (k) => { if (k.key === 'Escape') { k.preventDefault(); k.stopImmediatePropagation(); return close(); }
    if (k.key === 'Enter') { k.preventDefault(); k.stopImmediatePropagation(); return hi >= 0 ? pick(ns[hi]) : close(); }
    const ki = ns.findIndex((_, i) => key(i) && key(i) === k.key);
    if (ki >= 0 && !k.metaKey && !k.ctrlKey && !k.altKey) { k.preventDefault(); k.stopImmediatePropagation(); return pick(ns[ki]); }
    if (k.key.length === 1 && /[a-z -]/i.test(k.key) && !k.metaKey && !k.ctrlKey) { k.preventDefault(); k.stopImmediatePropagation(); clearTimeout(tmo); typed += k.key.toLowerCase(); tmo = setTimeout(() => { typed = ''; }, 1200);
      const m = ns.map((n, i) => [n, i]).filter(([n]) => n.toLowerCase().startsWith(typed)); if (m.length === 1) return pick(m[0][0]); hi = m.length ? m[0][1] : hi; show(); return; }
    close(); };
  const out = (p) => { if (!el.contains(p.target)) close(); };
  el.onclick = (c) => { const bt = c.target.closest('button[data-i]'); if (!bt) return; if (bt.dataset.i === 't') return typeChord(); pick(ns[+bt.dataset.i]); };
  setTimeout(() => { document.addEventListener('keydown', onKey, true); document.addEventListener('pointerdown', out, true); }, 0); }

// ---- ⌘E splits, like Live (Andy 06:38 UTC Dec 29) ----
// A highlight: a cut at its start and at its end; none: one cut at the play line. Every piece keeps its block's name, so
// ⌘R or a right-click then changes only that piece. Blank spaces and spots where a block already starts aren't cut.
const barSel = () => (S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange.slice() : null);
function barSplit(bar) { if (barLocked()) return; const sr = barSel(); if (!sr && S.cursor == null) return toast('Highlight a stretch first, or set the play line.', 2000);
  const list = bar.list(), at = [...new Set((sr || [S.cursor]).map((b) => bar.snap(b)))], end = list.length ? barEndBeat(list, list.length - 1) : 0, cuts = [];
  at.forEach((b) => { const prev = list.filter((c) => c.b < b - BAR_SAME).pop(); if (barAt(list, b) < 0 && prev && prev.n && b < end - BAR_SAME) cuts.push({ ...prev, b, by: 'andy' }); });
  if (!cuts.length) return toast('Nothing to split here.', 2000, `Highlight part of a ${bar.word}, then ⌘E.`);
  barUndoMark(); if (!bar.put(barTidy(list.concat(cuts)))) return; const b0 = sr ? at[0] : cuts[0].b;
  barPickAt(bar, barAt(bar.list(), b0) >= 0 ? b0 : cuts[0].b, !sr); if (sr) { S.selRange = sr; draw(); updateHdr(); }
  toast(`Split at ${cuts.map((c) => fmtBeat(c.b)).join(' and ')}`, 1500, '⌘Z undoes it'); }
addEventListener('keydown', (e) => { if (!(e.metaKey || e.ctrlKey) || e.shiftKey || e.altKey || (e.key !== 'e' && e.key !== 'E') || !S.info || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  const bar = barNow(); if (!bar || !S.warp || $('#track').classList.contains('loading')) return; e.preventDefault(); e.stopImmediatePropagation(); if (!e.repeat) barSplit(bar); }, true);

// ---- mouse: drag an edge to move a start; the last block's right edge leaves a blank (dragged back to the end, it goes) ----
function barEdgeDrag(e, bar, b0) { if (barLocked()) return; const host = e.currentTarget, list0 = bar.list(); let j = barAt(list0, b0); const endDrag = j < 0;
  if (endDrag) { list0.push({ b: b0, n: '', by: 'andy' }); list0.sort((a, b) => a.b - b.b); j = barAt(list0, b0); }
  if (bar.pinned(list0[j])) return; const lo = j > 0 ? list0[j - 1].b : -1e9, hi = j + 1 < list0.length ? list0[j + 1].b : Infinity, sb = soundBeats(), endB = sb ? sb[3] : Infinity;
  const tail = endDrag || (!list0[j].n && j === list0.length - 1);  // the blank that marks where the last block ends
  const lab = tail ? bar.label(list0, j - 1) : bar.label(list0, j), wasPicked = bar.picked() != null && Math.abs(bar.picked() - b0) < BAR_SAME;
  e.preventDefault(); e.stopPropagation(); host.setPointerCapture(e.pointerId); let moved = false, nb = b0;
  const at = (b) => { const l = list0.map((c, i) => (i === j ? { ...c, b, by: 'andy' } : c)); if (tail && b >= endB - 0.25) l.splice(j, 1); return l; };
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 3) return; if (!moved) { barUndoMark(); moved = true; } else creepDrag(m, mv); S.ptDragAt = Date.now();
    const b = bar.snap(xToBeat(m.clientX, host), list0[j], m); if (b <= lo + BAR_SAME || b >= hi - BAR_SAME || Math.abs(b - nb) < 0.001) return; nb = b;
    if (!bar.put(at(b))) return; if (!tail && (wasPicked || bar.k === 'ful')) bar.pick(b); draw(); updateHdr(); };
  const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); if (!moved) return; S.ptDragAt = Date.now();
    toast(tail ? (nb >= endB - 0.25 ? `${cap(lab)} runs to the end` : `${cap(lab)} now ends at ${fmtBeat(nb)}`) : `${cap(lab)} now starts at ${fmtBeat(nb)}`, 1200); };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }
// drag a block by its middle onto another (swap, ⌥ copy). Full's parts can also be dropped on a Song rack pad (out()).
// A plain click (no move) calls click(m) — the click re-renders the bar, so the browser's own click/dblclick never comes.
function barBodyDrag(e, bar, opts = {}) { const el = e.target.closest(bar.blockSel); if (!el || el.classList.contains('blank')) return; const host = e.currentTarget, b0 = bar.blockB(el); if (b0 == null) return;
  let moved = false, over = null; const hl = (t) => { if (over) over.classList.remove('dropok'); over = t; if (over) over.classList.add('dropok'); };
  const under = (m) => { const t = document.elementsFromPoint(m.clientX, m.clientY).map((q) => q.closest && q.closest('#partsband ' + bar.blockSel)).find(Boolean); return t && t !== el ? t : null; };
  const mv = (m) => { if (!moved && Math.abs(m.clientX - e.clientX) < 6) return; if (!moved) { moved = true; host.setPointerCapture(e.pointerId); host.style.cursor = 'grabbing'; } if (opts.overOut && opts.overOut(m)) return hl(null); hl(under(m)); };
  const up = (m) => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up); host.style.cursor = '';
    if (!moved) return opts.click && opts.click(m, b0); S.ptDragAt = Date.now(); if (opts.out && opts.out(m, b0)) return hl(null);
    const t = under(m); hl(null); if (!t) return; const b1 = bar.blockB(t); if (b1 != null) barSwap(bar, b0, b1, m.altKey); };
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); }

// ---- one right-click menu for every bar's blocks (Andy 2:37 PM Chicago, Dec 17; shorter at 2:40 PM) ----
// Same on every bar: the block's name, its quick names (only the current one ticked; a bar can group them with
// nameGroups(b) -> [[{n, tag}]] and anything left out sits behind "More…"), "Rename… ⌘R", what only this bar has
// (menuExtra), then the same edits: start a new one here, move this start here, remove / join; then menuTail.
const barSw = (c) => `<span class="sw" style="background:${c}"></span>`;
function barSuggest(bar, b) { const all = bar.names(b), g = bar.suggest ? bar.suggest(b) : bar.nameGroups ? bar.nameGroups(b).flat().map((x) => x.n) : []; return [...new Set(g.concat(all))]; }
function barMenuItems(bar, at, e) { const list = bar.list(), i = list.reduce((acc, c, j) => (c.b <= at + 1e-6 ? j : acc), -1), c = i >= 0 ? list[i] : null, items = [];
  const nb = bar.menuSnap ? bar.menuSnap(at) : snapGrid(at), lab = c ? bar.label(list, i) : '';
  if (c && c.n) { bar.pick(c.b); items.push([`<b>${esc(lab)}</b>`, () => {}]);
    const all = bar.names(c.b), groups = bar.nameGroups ? bar.nameGroups(c.b) : [all.map((n) => ({ n }))]; if (!groups.flat().some((x) => x.n === c.n)) groups.unshift([{ n: c.n }]);  // the current name is always there, ticked
    const shown = new Set(groups.flat().map((x) => x.n)), swOn = new Set(all.map((n) => bar.color(n))).size > 1;  // a swatch only where names have their own colours
    groups.forEach((g, gi) => { if (gi && g.length) items.push(null); g.forEach(({ n, tag }) => { const k = bar.keyOf ? bar.keyOf(all.indexOf(n)) : '';
      items.push([`<span class="tk">${n === c.n ? ic('check', 12) : ''}</span>` + (swOn ? barSw(bar.color(n)) : '') + esc(n) + (tag ? ` <span class="mut">${esc(tag)}</span>` : '') + (k ? `<span class="ky">${k}</span>` : ''), () => barRename(bar, c.b, n)]); }); });
    const rest = all.filter((n) => !shown.has(n)).length;
    items.push(null, [`<span class="tk"></span>${rest ? 'More…' : 'Rename…'}<span class="ky">⌘R</span>`, () => barRenameBox(bar, c.b)]);
    if (bar.menuExtra) { const x = bar.menuExtra(list, i); if (x.length) items.push(null, ...x); }
    items.push(null); }
  else if (c) { bar.pick(c.b); items.push([`<b>A blank space</b> at ${fmtBeat(c.b)}`, () => {}], [`<span class="tk"></span>Name it…<span class="ky">⌘R</span>`, () => barRenameBox(bar, c.b)], null); }
  if (barAt(list, nb) < 0) { items.push([`Start a new ${bar.word} here (${fmtBeat(nb)})`, () => { const q = barBlockRect(bar, nb); barAdd(bar, nb, q.x, q.y); }]);
    if (c && !bar.pinned(c)) items.push([`Move the start here (${fmtBeat(nb)})`, () => { if (barMove(bar, c.b, nb)) { barPickAt(bar, nb); toast(`${cap(lab)} now starts at ${fmtBeat(nb)}`, 1200); } }]); }
  if (c && (c.n || !bar.pinned(c))) items.push([c.n ? `Remove ${esc(lab)}` : `Join to the ${bar.word} before`, () => { bar.pick(c.b); barRemove(bar); }]);
  if (bar.menuTail) { const t = bar.menuTail(list, i, e); if (t.length) items.push(null, ...t); }
  return items; }
// Andy 3:20 PM Dec 17: right-click and ⌘R are the SAME box: type to pick what kind of part (groove, chord, voice) it is.
// 3:21 PM: nothing else in it (no rename/chords/new/move/remove/note rows): Delete removes, double-click adds, drag moves.
// A highlight that isn't just the block itself (Andy 06:38 UTC Dec 29, bar 80 of a two-bar chord): the box names the highlight, as on the waveform.
function barSelOver(bar, at) { const sr = barSel(), list = bar.list(), i = list.reduce((acc, c, j) => (c.b <= at + 1e-6 ? j : acc), -1);
  const same = sr && i >= 0 && Math.abs(list[i].b - sr[0]) < BAR_SAME && Math.abs(barEndBeat(list, i) - sr[1]) < BAR_SAME; return sr && !same && at >= sr[0] && at <= sr[1] ? sr : null; }
function barMenu(bar, e) { const at = xToBeat(e.clientX, $('#partsband')), sr = barSelOver(bar, at);
  barTypeBox(bar, sr ? sr[0] : at, e, sr || undefined); draw(); updateHdr(); return true; }
// Check's right-click on a highlight: the names go on the highlight only (Andy 20:08 UTC Dec 29: it renamed the whole part under it)
function barSelItems(bar, sr, e) { const nm = (n) => { const k = PART_TYPE[n].key; return `<span class="tk"></span>${barSw(bar.color(n))}${esc(n)}<span class="ky">${k}</span>`; };
  return [[`${fmtBeat(sr[0])} to ${fmtBeat(sr[1])}`, null],
    ...(bar.k === 'ful' ? bar.names().map((n) => [nm(n), () => barSelTo(bar, sr[0], sr[1], n)]) : [[bar.hear ? 'Pick the chord… (⌘R)' : 'Name it… (⌘R)', () => barTypeBox(bar, sr[0], e, sr)]]),
    null, ['Split (⌘E)', () => barSplit(bar)]]; }
// ---- the type box: ⌘R on a picked block or a right-click (Andy 2:40 / 3:20 PM Dec 17) ----
// A box at the block: type to filter the suggestions (the bar's own order: Scan's guesses first where it has them,
// then its names), ↑ ↓ move, Enter takes the lit one, Esc cancels. Tonal also takes any chord you type.
// Under the block's own label strip (the parts band itself runs to the foot of the page, so its bottom is no use)
function barBlockRect(bar, b) { const r = $('#partsband').getBoundingClientRect(), x = r.left + Math.max(0, beatToX(b, r.width));
  const el = [...document.querySelectorAll('#partsband ' + bar.blockSel)].map((n) => n.getBoundingClientRect()).find((q) => q.width && q.left <= x + 2 && q.right > x + 1);
  return { x, y: el ? Math.min(el.bottom, r.top + 40) : r.top + 22 }; }
// a waveform selection becomes one block from its start to its end; the block after keeps the name it had there
function barSelTo(bar, a, b, n, l) { if (bar.k === 'ful') return selToPart(a, b, n) !== false;
  const list = bar.list(), atEnd = list.filter((c) => c.b <= b + BAR_SAME).pop(), out = list.filter((c) => c.b < a - BAR_SAME || c.b > b - BAR_SAME);  // the block that starts where the highlight ends stays (it was dropped until Dec 29: naming The Widow's bar 80 also took 81-82)
  out.push({ ...bar.fresh(list.filter((c) => c.b < a - BAR_SAME).pop()), n, b: a, by: 'andy', ...(l ? { l } : {}) });
  if (!list.some((c) => Math.abs(c.b - b) < BAR_SAME)) out.push(atEnd && atEnd.n ? { ...atEnd, b, by: 'andy' } : { b, n: '', by: 'andy' });
  barUndoMark(); if (!bar.put(barTidy(out))) return false; S.selRange = null; barPickAt(bar, a); draw(); updateHdr(); toast(`${n}: ${fmtBeat(a)} to ${fmtBeat(b)}`, 1200); return true; }
// Andy 22:16 Dec 17: "Fill" in the Drums type box adds a fill: the highlight if there is one, else one bar from the beat
// under the mouse, stopping where the next drum block starts. Fills then move and resize by half a beat (core.js onBandDown).
function barFillAt(at, sel) { if (barLocked()) return; const a = sel ? Math.round(sel[0] * 2) / 2 : Math.round(at), nx = barStem('drm').list().find((c) => c.b > a + 0.25);
  const z = sel ? Math.round(sel[1] * 2) / 2 : Math.min(a + barLen(), nx ? nx.b : Infinity); if (!(z > a)) return toast('No room for a fill here.', 1500);
  barUndoMark(); const id = setFill('new', a, z); S.sel = 'rg'; S.selRegion = id; draw(); updateHdr(); toast(`Fill at ${fmtBeat(a)}`, 1200); }
const BOX = { tok: 0 };
function barTypeBox(bar, at, e, sel) { if (barLocked()) return; let el = $('#renbox'); if (!el) { el = document.createElement('div'); el.id = 'renbox'; document.body.appendChild(el); }
  const list = bar.list(), i = list.reduce((acc, c, j) => (c.b <= at + 1e-6 ? j : acc), -1), c0 = i >= 0 ? list[i] : null;
  // right-click past the last block (or before the first) starts a new one at the nearest line; on a block it sets that block
  const nb = bar.menuSnap ? bar.menuSnap(at) : snapGrid(at), onEnd = !sel && (!c0 || (!c0.n && i === list.length - 1)), b = sel ? sel[0] : onEnd ? nb : c0.b;
  if (!onEnd && !sel) bar.pick(b);
  const cur = onEnd || (sel && barAt(list, sel[0]) < 0) ? '' : (list[barAt(list, b)] || c0 || {}).n || '', all = bar.names(b), free = bar.k === 'ton', swOn = new Set(all.map((n) => bar.color(n))).size > 1;
  let sug = barSuggest(bar, b).concat(bar.k === 'drm' ? ['Fill'] : []);
  const tags = new Map((bar.nameGroups ? bar.nameGroups(b).flat() : []).filter((x) => x.tag).map((x) => [x.n, x.tag]));
  let hearing = !!(sel && bar.hear), heard = [], hi = hearing ? -1 : Math.max(0, sug.indexOf(cur)), shown = sug, L = null;  // L: a letter typed after the name ("Funk B")
  el.innerHTML = `<input type="text" spellcheck="false" autocomplete="off" aria-label="Type a ${bar.word}" placeholder="Type a ${bar.word}…"><div class="rl" role="listbox"></div>`;
  const inp = el.querySelector('input'), rl = el.querySelector('.rl'), pos = e ? { x: e.clientX, y: e.clientY } : sel ? (() => { const r = $('#partsband').getBoundingClientRect(); return { x: r.left + Math.max(0, beatToX(sel[0], r.width)), y: r.top + 22 }; })() : barBlockRect(bar, b);
  // Tonal with a highlight: Scan listens to just that stretch and its chords go first (Andy 04:54 UTC Dec 29). Until then nothing
  // is lit, so an early Enter can't take a chord Scan didn't mean.
  const note = () => (inp.value.trim() || !(sel && bar.hear) || heard.length ? '' : `<div class="mut" role="status">${hearing ? 'Scan is listening…' : 'Scan hears no clear chord here'}</div>`);
  const paint = () => { rl.innerHTML = note() + shown.map((n, j) => { const k = bar.keyOf ? bar.keyOf(all.indexOf(n)) : '';
    return `<button data-i="${j}" role="option" aria-selected="${n === cur}" class="${j === hi ? 'hi' : ''}${n === cur ? ' on' : ''}"><span class="tk">${n === cur ? ic('check', 12) : ''}</span>${swOn ? barSw(bar.color(n)) : ''}${esc(L ? `${n} ${L}` : n)}${tags.has(n) ? ` <span class="tg">${esc(tags.get(n))}</span>` : ''}${k && all.indexOf(n) >= 0 ? `<span class="ky">${k}</span>` : ''}</button>`; }).join('')
      || `<div class="mut">${free ? 'Not a chord (e.g. Am7, F#, Bbmaj7)' : 'Nothing matches'}</div>`;
    const lit = rl.querySelector('.hi'); if (lit) lit.scrollIntoView({ block: 'nearest' }); };
  const filt = () => { let q = inp.value.trim().toLowerCase(); const sp = bar.letterOf && bar.letterOf(q); L = null;
    if (sp && sug.some((n) => n.toLowerCase().startsWith(sp[0]))) { q = sp[0]; L = sp[1]; } shown = !q ? sug : sug.filter((n) => n.toLowerCase().startsWith(q)).concat(sug.filter((n) => !n.toLowerCase().startsWith(q) && n.toLowerCase().split(/[\s-]+/).some((w) => w.startsWith(q)))); hi = q || !(sel && bar.hear) || heard.length ? 0 : -1;
    // Tonal: the chord he typed comes first (lit), so "A" takes A, not the Am7 it starts
    const t = q && bar.typed && bar.typed(inp.value); if (t) { shown = [t, ...shown.filter((n) => n !== t)]; } paint(); };
  // the chord under the mouse, or lit with the arrows, sounds once (Andy 04:56 UTC Dec 29); only a mouse that moves counts,
  // so the box opening under it stays silent
  let last = null, sayT = 0; const say = (n) => { if (!bar.play) return; clearTimeout(sayT); sayT = setTimeout(() => bar.play(n), 60); };
  el.onpointermove = (m) => { if (!m.movementX && !m.movementY) return; const bt = m.target.closest('button[data-i]'), n = bt ? shown[+bt.dataset.i] : null; if (n && n !== last) say(n); last = n; };
  const close = () => { clearTimeout(sayT); BOX.tok++; el.style.display = 'none'; document.removeEventListener('pointerdown', out, true); };
  const take = (n) => { close(); if (!n) return; if (bar.k === 'drm' && n === 'Fill') return barFillAt(at, sel); const l = L || undefined, nm = l ? `${n} ${l}` : n;
    if (sel) { barSelTo(bar, sel[0], sel[1], n, l); return; } if (n === cur && !l) return;
    if (onEnd) { barAdd(bar, b, 0, 0, n, l); toast(`${nm} starts at ${fmtBeat(b)}`, 1000); } else if (barRename(bar, b, n, l)) toast(`${nm} at ${fmtBeat(b)}`, 1000); };
  const out = (p) => { if (!el.contains(p.target)) close(); };
  inp.oninput = filt;
  inp.onkeydown = (k) => { k.stopPropagation();
    if (k.key === 'Escape') { k.preventDefault(); if (bar.play) pianoStop(); return close(); }
    if (k.key === 'ArrowDown' || k.key === 'ArrowUp') { k.preventDefault(); hi = Math.max(0, Math.min(shown.length - 1, hi + (k.key === 'ArrowDown' ? 1 : -1))); paint(); if (shown[hi]) say(shown[hi]); return; }
    if (k.key === 'Enter') { k.preventDefault(); if (hi < 0) return; return take(shown[hi] || null); } };
  el.onclick = (c) => { const bt = c.target.closest('button[data-i]'); if (bt) return take(shown[+bt.dataset.i]); };
  paint(); el.style.display = 'block'; const w = el.offsetWidth, h = el.offsetHeight;
  el.style.left = Math.max(8, Math.min(pos.x, innerWidth - w - 8)) + 'px'; el.style.top = Math.max(8, Math.min(pos.y + 4, innerHeight - h - 8)) + 'px';
  inp.focus(); setTimeout(() => document.addEventListener('pointerdown', out, true), 0);
  const tok = ++BOX.tok; if (hearing) bar.hear(sel[0], sel[1]).catch(() => []).then((g) => { if (tok !== BOX.tok) return;  // closed, or another box since
    hearing = false; heard = g; const lit = hi >= 0 ? shown[hi] : null; tags.clear(); g.forEach((n) => tags.set(n, 'Scan')); sug = [...new Set([...g, ...sug])];
    filt(); if (lit && shown.includes(lit)) { hi = shown.indexOf(lit); paint(); } }); }  // what he already lit stays lit
const barRenameBox = (bar, b) => barTypeBox(bar, b, null);  // ⌘R: the same box, at the picked block
// ⌘R only while a block is picked or bars are selected (otherwise the browser reloads the page as usual)
addEventListener('keydown', (e) => { if (!(e.metaKey || e.ctrlKey) || e.shiftKey || e.altKey || (e.key !== 'r' && e.key !== 'R') || !S.info || e.target.matches('input,select,textarea')) return;
  const bar = barNow(); if (!bar || !S.warp) return; const sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange.slice() : null, b = bar.picked();
  if (!sr && b == null) return; e.preventDefault(); e.stopImmediatePropagation();
  if (sr) barTypeBox(bar, sr[0], null, sr); else barRenameBox(bar, b); }, true);  // Andy 3:23 PM: a waveform selection + ⌘R = type what that stretch is
