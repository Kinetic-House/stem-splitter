'use strict';
// ---- every stem's bar works like Full's parts bar (Andy 07:15-07:23 UTC Dec 17, thread "Make the parts bar work the
// same for every stem"); since 19:43 Dec 17 it IS Full's editor (bars.js, thread "Share one editor for every parts bar") ----
// Drums, Tonal and Vocals each have their OWN starts: click a block to pick it (plays from its start with Space), drag
// its edge to move where it starts, double-click to start a new one, drag it onto another block to swap (⌥ copies),
// ← → nudges (⇧ = a beat), Delete leaves a blank (Delete again joins it), a number names it from that bar's own names
// (Andy 19:46), right-click renames. Moving a song part on Full never moves these (Andy 07:21). One colour per stem
// (Andy 07:23). Edits wait for Set like song parts and share one ⌘Z (Andy 19:43): they sit in S.edit.lane_cuts[stem]
// and /api/song/save writes them to marks "lane_cuts" (in Check, as a draft until the step is saved).

// the bar's starts while being edited (undefined = not touched, null = back to Scan's blocks)
function sbEditCuts(k) { const e = S.edit && S.edit.lane_cuts; return e && Object.prototype.hasOwnProperty.call(e, k) ? e[k] : undefined; }
function sbEdit(k, cuts) { S.edit.lane_cuts = { ...(S.edit.lane_cuts || {}), [k]: cuts }; S.dirty = true; draw(); updateHdr(); }
function sbBlocks(k) { return stemBarData(k) || []; }
function sbScan(k) { const d = SB[k]; return d && d.rel === S.song ? d.scan || d.v || [] : []; }
function sbLab(k, x) { return k === 'ton' ? x.chord : x.label; }
// a list of starts from a run of blocks: each block's start, and a blank where a gap (or the end) comes
function sbCutsOf(k, blocks) { const out = []; blocks.forEach((x, i, v) => { const n = k === 'drm' ? x.name : sbLab(k, x), c = { b: x.b0, n, by: x.by === 'andy' ? 'andy' : 'app' }; if (k === 'drm') c.l = x.letter || 'A';
    if (out.length && out[out.length - 1].b > x.b0 - 1e-6) out[out.length - 1] = c; else out.push(c);
    const nx = v[i + 1]; if (!nx || nx.b0 > x.b1 + 1e-6) out.push({ b: x.b1, n: '', by: 'andy' }); });
  return out; }
// his list of starts (the unsaved one first), or one made from what the bar shows now
function sbCuts(k) { const ec = sbEditCuts(k); if (ec) return ec.map((c) => ({ ...c })); if (ec === null) return sbCutsOf(k, sbScan(k));
  const d = SB[k]; if (d && d.rel === S.song && d.cuts) return d.cuts.map((c) => ({ ...c }));
  return sbCutsOf(k, sbBlocks(k)); }
function sbEnd(k) { const v = sbScan(k); return v.length ? v[v.length - 1].b1 : (soundBeats() || [0, 0, 0, 16])[3]; }
// blocks from a list of starts, each knowing what Scan said where it starts (same as lanes._apply_cuts)
function sbFromCuts(k, cuts) { const scan = sbScan(k), out = [];
  cuts.forEach((c, i) => { if (!c.n) return; const b1 = i + 1 < cuts.length ? cuts[i + 1].b : Math.max(sbEnd(k), c.b + 4); if (b1 <= c.b) return;
    const u = scan.find((x) => x.b0 - 1e-6 <= c.b && c.b < x.b1 - 1e-6) || {}, y = { b0: c.b, b1, by: c.by, app: u.app || (k === 'drm' ? (u.name ? `${u.name} ${u.letter || 'A'}` : '') : k === 'vox' ? u.label : u.chord) || '' };
    if (k === 'drm') Object.assign(y, { name: c.n, letter: c.l || 'A', label: `${c.n} ${c.l || 'A'}` }); else if (k === 'vox') y.label = c.n;
    else { const g = (u.guesses || []).slice(); if (!g.includes(c.n)) g.unshift(c.n); Object.assign(y, { chord: c.n, guesses: g.slice(0, 7) }); }
    out.push(y); });
  return out; }
// what the bar draws: the unsaved starts if any, else what the server sent
function sbView(k, d) { const ec = sbEditCuts(k); if (ec === undefined) return d.v; if (ec === null) return d.scan || d.v;
  if (d._ec !== ec) { d._ec = ec; d._ev = sbFromCuts(k, ec); } return d._ev; }
const sbPicked = () => { const k = stemBarKind(), b = k ? barStem(k).picked() : null; return b == null ? null : S.sbPick; };
function sbPick(k, b) { barPickAt(barStem(k), b, true); }
function sbSpan() { const p = sbPicked(); if (!p) return null; const x = sbBlocks(p.k).find((y) => Math.abs(y.b0 - p.b) < 1e-3); return x ? { a: x.b0, z: x.b1, lab: sbLab(p.k, x) } : null; }
function sbEdgeAt(e) { const el = e.target.closest('.sb'); if (!el) return null; const r = el.getBoundingClientRect(), x = sbBlocks(stemBarKind())[+el.dataset.i]; if (!x) return null;
  return e.clientX - r.left < 7 ? { b: x.b0 } : r.right - e.clientX < 7 ? { b: x.b1 } : null; }
// Drums: Scan's block under a beat says which beat it heard (twin: same pattern = same number) and its rhythm names
// closest first (guesses). The right-click menu lists every name in that order (Andy 19:56 Dec 17).
function sbScanAt(k, b) { return sbScan(k).find((x) => x.b0 - 1e-6 <= b && b < x.b1 - 1e-6); }
function sbTwin(k, b) { const u = sbScanAt(k, b); return u && u.twin !== undefined ? u.twin : undefined; }
// Order: Scan's three closest, then the sampling essentials (Andy 20:28 Dec 17: how a loop sits on a 4/4 grid), then the rest.
const SB_ESSENTIAL = ['Shuffle', 'Swing', 'Half-time', 'Half-time shuffle', 'Four on the floor', 'Two-step', 'Breakbeat', 'Funk', 'Hip-hop'];
function sbRanked(k, b) { const all = sbNames(k, b), u = sbScanAt(k, b), g = ((u && u.guesses) || []).filter((n) => all.includes(n)).slice(0, 3);
  const ess = SB_ESSENTIAL.filter((n) => all.includes(n) && !g.includes(n));
  return [...g, ...ess, ...all.filter((n) => !g.includes(n) && !ess.includes(n))]; }
function sbDrumGroups(b) { const r = sbRanked('drm', b), ng = Math.min(3, ((sbScanAt('drm', b) || {}).guesses || []).length);
  const ess = r.slice(ng).filter((n) => SB_ESSENTIAL.includes(n));
  return [r.slice(0, ng).map((n) => ({ n, tag: 'Scan' })), ess.map((n) => ({ n }))].filter((g) => g.length); }
function sbNames(k, b) { if (k === 'drm') return (SB.drm && SB.drm.names) || []; if (k === 'vox') return (SB.vox && SB.vox.names) || ['Male', 'Female', 'Stacked', 'Male + BGV', 'Female + BGV', 'Stacked + BGV'];
  const at = b != null ? b : S.sbPick && S.sbPick.b, x = sbBlocks('ton').find((y) => at != null && Math.abs(y.b0 - at) < 1e-3); return (x && x.guesses) || []; }

// ---- chords on the Tonal bar (Andy 23:25 UTC Dec 17: "give chord fixing a way back in, same as every other stem") ----
// Right-click or ⌘R on a Tonal block is the same type box as every bar: Scan's chords for that spot first, then the
// chords of the song's key, and any chord he types (Am7, Bb, F#m...) is offered first, spelled like the app (sharps).
// What he sets here is his chord for those bars: the parts' chords and the Live tags read it (engine.song_chords).
const TON_ROOTS = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const TON_PC = { C: 0, 'B#': 0, 'C#': 1, Db: 1, D: 2, 'D#': 3, Eb: 3, E: 4, Fb: 4, F: 5, 'E#': 5, 'F#': 6, Gb: 6, G: 7, 'G#': 8, Ab: 8, A: 9, 'A#': 10, Bb: 10, B: 11, Cb: 11 };
const TON_Q = { '': '', m: 'm', min: 'm', '-': 'm', 7: '7', maj7: 'maj7', M7: 'maj7', m7: 'm7', min7: 'm7', '-7': 'm7', 6: '6', m6: 'm6', dim: 'dim', o: 'dim', aug: 'aug', '+': 'aug' };
// "bbm7" -> "A#m7", "F#" -> "F#", junk -> null (the kinds app/chords.py knows)
function tonChord(q) { const m = /^([a-g])([#b]?)(.*)$/i.exec(String(q || '').trim()); if (!m) return null; const r = m[1].toUpperCase() + m[2];
  if (!(r in TON_PC)) return null; const t = m[3] in TON_Q ? TON_Q[m[3]] : TON_Q[m[3].toLowerCase()]; return t === undefined ? null : TON_ROOTS[TON_PC[r]] + t; }
// the chords that belong to the song's key, home chord first (major: I IV V vi ii iii; minor: i iv v VI III VII V)
function tonKeyChords() { const k = tonChord((S.chords && S.chords.rel === S.song && S.chords.key) || (S.info && S.info.key) || ''); if (!k) return [];
  const minor = k.endsWith('m') && !k.endsWith('dim'), pc = TON_PC[k.replace(/m$/, '')];
  const deg = minor ? [[0, 'm'], [5, 'm'], [7, 'm'], [8, ''], [3, ''], [10, ''], [7, '']] : [[0, ''], [5, ''], [7, ''], [9, 'm'], [2, 'm'], [4, 'm']];
  return deg.map(([d, q]) => TON_ROOTS[(pc + d) % 12] + q); }
// Scan's best chords for a highlighted stretch: it listens to just that (server: lanes.span_chords); nothing is saved
async function tonHear(a, b) { const r = await api('/api/song/chord-guess', { rel: S.song, b0: a, b1: b }, true); return (r && r.chords) || []; }
function tonSuggest(b) { return [...new Set([...sbNames('ton', b), ...tonKeyChords()])]; }

// ---- mouse ----
function sbHover(e) { if (e.buttons) return; const ed = !S.locked && sbEdgeAt(e), el = e.target.closest('.sb'); e.currentTarget.style.cursor = ed ? 'ew-resize' : el ? 'grab' : '';
  // the same white bar on the grabbed edge as Full's parts (one bar for every stem, Andy 22:57 Dec 17)
  document.querySelectorAll('#partsband .sb.edgeL,#partsband .sb.edgeR').forEach((x) => x.classList.remove('edgeL', 'edgeR'));
  if (ed && el) el.classList.add(e.clientX - el.getBoundingClientRect().left < 7 ? 'edgeL' : 'edgeR'); }
function sbDown(e) { const k = stemBarKind(); if (!k || e.button !== 0 || !S.warp) return; const ed = sbEdgeAt(e); if (!e.target.closest('.sb')) return;
  e.preventDefault(); e.stopPropagation(); if (S.locked) return; const bar = barStem(k);
  if (ed) return barEdgeDrag(e, bar, ed.b);
  barBodyDrag(e, bar, { click: (m, b) => { const lc = S.sbLastClick, now = Date.now(); S.sbLastClick = { t: now, x: m.clientX };  // count the double-click here
    if (lc && now - lc.t < 400 && Math.abs(m.clientX - lc.x) < 6) { S.sbLastClick = null; return sbDbl(m); }
    sbPick(k, b); if (k === 'ton') { const c = barStem(k).list().find((q) => Math.abs(q.b - b) < BAR_SAME); if (c && c.n) pianoChord(c.n); } } }); }  // a click picks it (and parks the play line on its start, like a part); a chord also sounds once (piano.js)
function sbDbl(e) { const k = stemBarKind(); if (!k || !S.warp) return false; e.preventDefault(); if (barLocked()) return true;
  const host = $('#partsband'), raw = xToBeat(e.clientX, host); barAdd(barStem(k), barBeat(raw), e.clientX, host.getBoundingClientRect().bottom); return true; }
function sbRename(k, b, n, l) { barRename(barStem(k), b, n, l); }

// ---- keys: ← → nudge, Delete, and the numbers name blocks from this bar's names (Andy 19:46 Dec 17) ----
addEventListener('keydown', (e) => { if (!S.info || e.target.matches('input,select,textarea')) return; const k = stemBarKind(); if (!k) return; const bar = barStem(k);
  if (/^[1-9]$/.test(e.key) && !e.metaKey && !e.ctrlKey && !e.altKey && !S.pv && !S.libActive && $('#overlay').style.display !== 'flex') { e.preventDefault(); e.stopImmediatePropagation(); return sbNumber(bar, +e.key - 1); }
  if (bar.picked() == null) return;
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); e.stopImmediatePropagation(); barNudge(bar, (e.key === 'ArrowLeft' ? -1 : 1) * (e.shiftKey ? 1 : barLen())); }
  else if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); e.stopImmediatePropagation(); barRemove(bar); }
}, true);
// a number works at the play line, as on Full: a block starting there is renamed, else a new one starts there
function sbNumber(bar, i) { if (barLocked()) return; const ts = tapSpot(); if (!ts) return toast('Set the play line first.');
  const b = S.playing && !ts.click ? Math.round(ts.b) : ts.click ? ts.b : snapGrid(ts.b), n = bar.names(b)[i]; if (!n) return toast(`No name on ${i + 1} here.`, 1200);
  let list = bar.list(); const j = barAt(list, b);
  if (j >= 0) { if (!barRename(bar, b, n)) return; list = bar.list(); toast(cap(bar.label(list, barAt(list, b))), 1000); return; }
  const prev = list.filter((c) => c.b < b).pop(), c = { ...bar.fresh(prev), n, b, by: 'andy' }; if (bar.k === 'drm' && !c.l) c.l = 'A';
  if (!list.some((q) => q.b > b) && (!prev || !prev.n)) list.push({ b: b + barLen() * 4, n: '', by: 'andy' });
  list.push(c); barUndoMark(); if (!bar.put(barTidy(list))) return; bar.pick(b); draw(); updateHdr(); toast(`${n} starts at ${fmtBeat(b)}`, 1200); }

// ---- right-click: the one bar menu (bars.js barMenuItems); what only a stem bar adds ----
function sbMenuExtra(k, list, i) { const c = list[i], out = [];
  if (k === 'drm') { const used = new Set(list.filter((q) => q.n === c.n).map((q) => q.l || 'A')), nx = 'ABCDEFGH'.split('').find((l) => !used.has(l));  // Andy 2:40 PM: one row, not four
    if (nx) out.push([`Different beat (${esc(c.n)} ${nx})`, () => sbRename(k, c.b, c.n, nx)]); }
  return out; }
function sbMenuTail(k, list, i) { const rel = S.song, c = i >= 0 ? list[i] : null, sec = c && c.n ? sbSection(k, c.b) : null, out = [];
  if (!laneDraft() && sec && !sbOk(k, sec.b0)) out.push([`✓ ${esc(sec.name || 'This section')} is right`, () => api('/api/song/lane-section', { rel, stem: k, b0: sec.b0, draft: false }).then((r) => sbPut(k, rel, r)).catch((er) => toast(er.message, 2000))]);
  const mine = sbEditCuts(k) !== undefined ? sbEditCuts(k) : SB[k] && SB[k].cuts;
  if (mine) out.push(["Back to Scan's blocks", () => { if (barLocked()) return; barUndoMark(); sbEdit(k, null); }]);
  return out; }
