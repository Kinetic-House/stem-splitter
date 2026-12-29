'use strict';
// ---- a click on a Tonal chord plays it once on a soft piano (Andy 04:04 UTC Dec 29) ----
// Real piano notes, one every 3 semitones (piano-samples.js, fetched on the first click); the notes between are the nearest
// one sped up or slowed a little. It goes through the app's volume, and Play or Stop fades it out.
// The song bar's piano button (Andy 04:11 Dec 29, like the metronome's) turns it on or off and sets its level; both are kept.
S.chordSnd = localStorage.getItem('stemapp.chordSnd') !== '0'; S.chordVol = +(localStorage.getItem('stemapp.chordVol') || 80);
const PNO = { buf: null, busy: null, tok: 0, on: null };
// the chord as MIDI notes: its root (or the note after the slash) low in the left hand, the chord itself around middle C
function pianoVoicing(name) {
  const m = /^([A-G][#b]?)([^/]*)(?:\/([A-G][#b]?))?$/.exec(name || ''), iv = m && chordIv(m[2]); if (!iv || SL_PC[m[1]] == null) return null;
  const from = (lo, pc) => lo + (pc - lo % 12 + 12) % 12, low = m[3] && SL_PC[m[3]] != null ? SL_PC[m[3]] : SL_PC[m[1]], root = from(52, SL_PC[m[1]]);
  return [from(40, low), ...iv.map((i) => root + i).sort((a, b) => a - b)]; }
function pianoLoad() { if (!PNO.busy) PNO.busy = (async () => {
    if (!window.PIANO_NOTES) await new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'ui/piano-samples.js'; s.onload = ok; s.onerror = () => { s.remove(); no(new Error('piano notes missing')); }; document.head.appendChild(s); });
    const out = {}; await Promise.all(Object.entries(window.PIANO_NOTES).map(async ([n, b]) => { out[n] = await actx.decodeAudioData(Uint8Array.from(atob(b), (c) => c.charCodeAt(0)).buffer); }));
    PNO.buf = out; window.PIANO_NOTES = null; })().catch((e) => { PNO.busy = null; throw e; });
  return PNO.busy; }
function pianoStop() { PNO.tok++; const p = PNO.on; PNO.on = null; if (!p) return; const w = actx.currentTime;
  p.g.gain.setTargetAtTime(0, w, 0.04); p.src.forEach((s) => { try { s.stop(w + 0.3); } catch (x) {} }); }
const pianoGain = () => S.chordVol / 100 * 0.875;
function pianoLevel() { if (PNO.on) PNO.on.g.gain.setTargetAtTime(pianoGain(), actx.currentTime, 0.02); }  // the slider is heard on a chord still ringing
function chordSndToggle() { S.chordSnd = !S.chordSnd; localStorage.setItem('stemapp.chordSnd', S.chordSnd ? '1' : '0'); if (!S.chordSnd) pianoStop(); }
async function pianoChord(name) {
  if (!S.chordSnd) return;
  const notes = pianoVoicing(name); pianoStop(); if (!notes) return; const tok = PNO.tok;
  actx = actx || new AudioContext(); if (actx.state !== 'running') actx.resume();
  if (!PNO.buf) { try { await pianoLoad(); } catch (x) { return toast("The piano sound didn't load.", 2000); } }
  if (tok !== PNO.tok) return;  // another chord, Play or Stop came while the notes loaded
  const g = actx.createGain(), w = actx.currentTime + 0.01, have = Object.keys(PNO.buf).map(Number); g.gain.value = pianoGain(); g.connect(outNode());
  const src = notes.map((n, i) => { const k = have.reduce((a, b) => (Math.abs(b - n) < Math.abs(a - n) ? b : a)), s = actx.createBufferSource();
    s.buffer = PNO.buf[k]; s.playbackRate.value = Math.pow(2, (n - k) / 12); s.connect(g); s.start(w + i * 0.012); return s; });  // rolled very slightly, like a hand
  PNO.on = { g, src }; src[0].onended = () => { if (PNO.on && PNO.on.src === src) PNO.on = null; }; }

// ---- ⌥Space: the chord under the play line, playing or parked, whatever stem is open (Andy 04:13 Dec 29; "no command
// space" 04:14). The song keeps playing. ----
function playLineBeat() { if (S.playing && S.playBeat != null) return S.playBeat; const h = handBeat(); return h != null ? h : S.cursor != null ? S.cursor : selBeat(); }
async function pianoAtLine() {
  if (!S.chordSnd) return toast('Chord sound is off', 1500, 'The piano button by the metronome turns it on.');
  const rel = S.song, b = playLineBeat();  // the spot at the press, even if the chords still have to load
  if (!SB.ton || SB.ton.rel !== rel) { try { await stemBarLoad('ton', rel); } catch (x) { return toast("The chords didn't load.", 1500); } if (S.song !== rel) return; }
  const c = (stemBarData('ton') || []).find((x) => x.b0 - 1e-3 <= b && b < x.b1 - 1e-3); if (!c || !c.chord) return toast('No chord here.', 1000);
  return pianoChord(c.chord); }
addEventListener('keydown', (e) => { if (e.code !== 'Space' || !e.altKey || e.metaKey || e.ctrlKey || e.shiftKey || !S.info || S.infoRel !== S.song || !S.warp || e.target.matches('input:not([type=range]),select,textarea') || $('#overlay').style.display === 'flex') return;
  e.preventDefault(); e.stopImmediatePropagation(); if (!e.repeat) pianoAtLine(); }, true);
