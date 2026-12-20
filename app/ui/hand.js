'use strict';
// ---------- Warp by hand (Andy 21:58 Dec 20: "a test to have me manually set everything for a song, the tempo updates as
// beats are warped in"). The "By hand" button next to Warp clears Scan's warp markers and leaves only Bar 1, on a straight
// grid at the song's tempo. Andy then warps beats in himself (double-click a hit, drag it onto its beat), the way he
// warps a clip in Live:
// - the tempo shown is worked out from HIS markers (Bar 1 to the last one, the same most-used-tempo rule as the rest of
//   the app), with two decimals, and changes as he warps each beat in;
// - past his last marker the song carries on at that tempo, so the next bar lines move closer to their hits each time;
//   that carry-on is one hidden marker on the song's last sample (the "tail"), sent as the app's own, never as his;
// - nothing of Scan's comes back while he works: no drift markers, and dropping the 1 doesn't regrid (the grid is his);
// - Tap or a tempo pick with only Bar 1 down sets the tempo he starts from; with markers down it starts over at that tempo
//   (⌘Z brings his markers back).
// Set / Next saves his markers as his (they teach Scan as a Beats + Bar 1 answer). The button stays on for that song.
S.hand = null;
S.handSongs = new Set((() => { try { return JSON.parse(localStorage.getItem('stemapp.handSongs') || '[]'); } catch (x) { return []; } })());
const handKeep = () => localStorage.setItem('stemapp.handSongs', JSON.stringify([...S.handSongs].slice(-500)));
const handOn = () => !!(S.hand && S.hand.rel === S.song && S.warp && S.warp.length);
const handDur = () => (S.full && S.full.dur) || 0;
const handIsTail = (m) => { const d = handDur(); return !!d && Math.abs(m[1] - d) < 1e-3; };
const handMine = (w) => (w || []).filter((m) => !handIsTail(m));
// the tempo his markers give, from Bar 1 on (null while Bar 1 is the only one)
function handTempoOf(w) {
  const k = w.findIndex((m) => m[0] === 0), p = k >= 0 ? w.slice(k) : w; if (p.length < 2) return null;
  const a = p[0], z = p[p.length - 1]; return wpMainTempo(p) || 60 * (z[0] - a[0]) / ((z[1] - a[1]) || 1e-9);
}
function handBpm() { return (S.warp && handTempoOf(handMine(S.warp))) || (S.hand && S.hand.bpm) || 120; }
// puts the tail back where his markers say: on the last sample, at his tempo (called at the top of every draw and save)
function handFix() {
  if (!handOn()) return; const dur = handDur(); if (!dur) return;
  if (S.hand.bpm == null) { const p = S.warp, a = p[0], z = p[p.length - 1]; S.hand.bpm = p.length > 1 ? 60 * (z[0] - a[0]) / ((z[1] - a[1]) || 1e-9) : tempoNow(); }  // reopened: the tempo it was left at
  const w = handMine(S.warp); if (!w.length) return;
  const last = w[w.length - 1];
  if (last[1] < dur - 0.05) w.push([Math.round((last[0] + (dur - last[1]) * handBpm() / 60) * 1000) / 1000, +dur.toFixed(4)]);
  if (w.length !== S.warp.length || w.some((m, i) => m[0] !== S.warp[i][0] || m[1] !== S.warp[i][1])) S.warp = w;
}
// a fresh start: Bar 1 where it is now, a straight grid at bpm (default: the song's tempo now), every other marker gone
function handStart(bpm) {
  if (!S.song || !S.warp || isLocked()) return; if (!handDur()) return toast('The song is still loading.');
  const b1 = S.warp.find((m) => m[0] === 0); if (!b1) return toast('Set Bar 1 first.');
  const from = bpm || Math.round(tempoNow()); partUndo();
  S.hand = { rel: S.song, bpm: from }; S.handSongs.add(S.song); handKeep();
  S.warp = [[0, b1[1]]]; handFix(); S.wmulti = []; S.edit.markers = true; S.dirty = true; S.sel = 'w0';
  buildTrack(); draw(); updateHdr();
  if (!bpm) toast(`By hand: only Bar 1, at ${wpBpmTxt(from)} BPM`, 6000, 'Double-click a hit to make a warp marker, drag it onto its beat. The tempo follows your markers. Tap sets where you start.');
}
function handStop() {
  S.hand = null; S.handSongs.delete(S.song); handKeep(); buildTrack(); draw(); updateHdr();
  toast('By hand off: the grid stays as you warped it', 5000, 'Right-click the 1 > Regrid from this 1 for Scan\'s grid again.');
}
function handToggle() { if (handOn()) handStop(); else handStart(); }
// a tempo from Tap or the tempo list: the start tempo while only Bar 1 is down, else a fresh start at it
function handSetTempo(bpm) {
  if (!handOn() || !(bpm > 0)) return; const mine = handMine(S.warp);
  if (mine.length <= 1) { partUndo(); S.hand.bpm = bpm; S.edit.markers = true; S.dirty = true; S.warp = mine; handFix(); draw(); updateHdr(); return toast(`Starting from ${wpBpmTxt(bpm)} BPM`, 2500); }
  handStart(bpm); toast(`Started over at ${wpBpmTxt(bpm)} BPM from Bar 1`, 5000, '⌘Z brings your markers back.');
}
// opening a song he warps by hand: the button stays on, his map is read as it was saved
function handOpen() { S.hand = S.song && S.handSongs.has(S.song) && S.warp ? { rel: S.song, bpm: null } : null; }
// the save: his markers as they are, nothing rebuilt; the tail is the app's own
function handEdit(edit) {
  if (!handOn()) return edit; handFix();
  delete edit.regrid; delete edit.rebuild; delete edit.anchor; delete edit.tempo; delete edit.half; delete edit.double;
  edit.markers = S.warp; const t = S.warp.filter(handIsTail).map((m) => m[1]); if (t.length) edit.auto_mk = (edit.auto_mk || []).concat(t);
  return edit;
}
// the picked marker's own stretch: "137.42 BPM here" (from the marker before it)
function handSegTxt(k) {
  if (!handOn() || !S.warp[k] || k < 1 || handIsTail(S.warp[k])) return '';
  const a = S.warp[k - 1], b = S.warp[k], bpm = 60 * (b[0] - a[0]) / ((b[1] - a[1]) || 1e-9);
  return ` · ${wpBpmTxt(Math.round(bpm * 100) / 100)} BPM here`;
}
