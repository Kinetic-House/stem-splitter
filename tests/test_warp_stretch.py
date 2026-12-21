"""Warped playback's time-stretch (app/ui/warp.js wpStretch), run in node.

Andy 04:44 Dec 18 "why does the full stem sound all crushed?": the stretch is checked for staying on the grid
(hits land within a few ms of where the warp map puts them) and for a straight map giving back the audio unchanged.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

WARP_JS = Path(__file__).resolve().parents[1] / "app" / "ui" / "warp.js"

SCRIPT = r"""
const W = require(process.argv[1]);
const sr = 48000, n = sr * 30, L = new Float32Array(n), R = new Float32Array(n);
for (let i = 0; i < n; i++) { const t = i / sr; L[i] = R[i] = 0.1 * Math.sin(2 * Math.PI * 220 * t) + 0.05 * Math.sin(2 * Math.PI * 331 * t); }
// a played (wobbly) tempo: beats every 0.46 s give or take 4%, a click on each
const m = []; let s = 0.5; for (let b = 0; s < 29; b++) { m.push([b, s]); s += 0.46 * (1 + 0.04 * Math.sin(b * 1.7)); }
for (const [, t] of m) { const i = Math.round(t * sr); for (let k = 0; k < 48; k++) { L[i + k] += 0.8 * Math.exp(-k / 8); R[i + k] = L[i + k]; } }
const tl = W.wpTimeline(m, n / sr), out = W.wpStretch([L, R], sr, tl)[0];
const off = m.slice(1, -1).map(([b]) => { const j = Math.round(tl.uOfBeat(b) * sr); let best = 0, at = 0;
  for (let d = -1200; d < 1200; d++) { const v = Math.abs(out[j + d] - out[j + d - 1]); if (v > best) { best = v; at = d; } } return Math.abs(at) / sr * 1000; });
let peak = 0; for (const v of out) peak = Math.max(peak, Math.abs(v));
// a straight map at a whole-number tempo (120) needs no stretch, so it copies the audio exactly
const st = W.wpTimeline([[0, 0.5], [40, 0.5 + 40 * 0.5]], n / sr), same = W.wpStretch([L, R], sr, st)[0];
let diff = 0; for (let i = 480; i < Math.min(same.length, n); i++) diff = Math.max(diff, Math.abs(same[i] - L[i]));
const odd = W.wpTimeline([[0, 0.5], [40, 0.5 + 40 * 0.46]], n / sr).bpm;  // 130.43 played -> stretched to 130
console.log(JSON.stringify({ off, peak, len: out.length / sr, want: tl.len, diff, odd }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_stretch_stays_on_grid_and_clean():
    r = json.loads(subprocess.run(["node", "-e", SCRIPT, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    assert max(r["off"]) < 8, r["off"]  # every hit within 8 ms of its grid spot
    assert r["peak"] < 1.0  # the overlap never pushes the level up
    assert abs(r["len"] - r["want"]) < 0.01
    assert r["odd"] == 130  # Andy 06:48 Dec 18: songs are stretched to a whole-number tempo
    assert r["diff"] < 1e-5  # no stretch needed = the original, sample for sample (past the first 10 ms fade-in)


# Andy 05:52 Dec 18 "why after i set a warp marker it takes a moment to playback?": a moved marker re-stretches only the
# frames around it and joins back onto the old copy, so playback is ready in a fraction of the time.
PART = r"""
const W = require(process.argv[1]);
const sr = 48000, n = sr * 60, L = new Float32Array(n), R = new Float32Array(n);
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
for (let i = 0; i < n; i++) { const t = i / sr; L[i] = R[i] = 0.1 * Math.sin(2 * Math.PI * 220 * t) + 0.03 * (rnd() - 0.5); }
const m = []; let s = 0.5; for (let b = 0; s < 59; b++) { m.push([b, s]); s += 0.46 * (1 + 0.04 * Math.sin(b * 1.7)); }
for (const [, t] of m) { const i = Math.round(t * sr); for (let k = 0; k < 300; k++) { const z = 0.8 * (rnd() - 0.5) * Math.exp(-k / 40); L[i + k] += z; R[i + k] += z; } }
const m2 = m.map((p) => p.slice()); m2[60][1] += 0.05;  // one marker in the middle moved 50 ms
const tl = W.wpTimeline(m, n / sr), tl2 = W.wpTimeline(m2, n / sr), res = {};
for (const [name, full, part, key] of [["tones", W.wpStretch, W.wpStretchPart, "pos"], ["beats", W.wpBeats, W.wpBeatsPart, "cuts"]]) {
  const old = full([L, R], sr, tl), p = part([L, R], sr, tl2, tl, old[key]), out = old[0].slice(); out.set(p.out[0], p.r0);
  const ref = full([L, R], sr, tl2)[0];
  // before the redone part: exactly the full re-stretch (after it, the old copy it rejoins)
  let same = 0; for (let i = 0; i < p.r0; i++) same = Math.max(same, Math.abs(out[i] - ref[i]));
  const offs = (y) => m2.slice(1, -1).map(([b]) => { const j = Math.round(tl2.uOfBeat(b) * sr); let best = 0, at = 0;
    for (let d = -1200; d < 1200; d++) { const v = Math.abs(y[j + d] - y[j + d - 1]); if (v > best) { best = v; at = d; } } return Math.abs(at) / sr * 1000; });
  const off = offs(out), offRef = offs(ref);
  let peak = 0; for (const v of out) peak = Math.max(peak, Math.abs(v));
  res[name] = { same, off: Math.max(...off), offRef: Math.max(...offRef), peak, region: p.out[0].length / sr, r0: p.r0 / sr, moved: tl2.uOfBeat(60) };
}
console.log(JSON.stringify(res));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_moved_marker_redoes_only_its_part():
    r = json.loads(subprocess.run(["node", "-e", PART, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    for name in ("tones", "beats"):
        x = r[name]
        assert x["same"] < 1e-6, (name, x)  # up to the redone part it is the same as stretching the whole song
        assert x["off"] <= max(x["offRef"], 8) + 1, (name, x)  # hits as close to the grid as a whole-song stretch puts them
        assert x["peak"] < 1.5, (name, x)
        assert x["region"] < 5, (name, x)  # only the two stretches beside the marker (plus the rejoin), not the whole song
        assert x["r0"] < x["moved"] < x["r0"] + x["region"], (name, x)


# Andy 15:45 Dec 18 "prioritize what's around the beat 1 first": the part made first lands on the grid like the whole song.
NEAR = r"""
const W = require(process.argv[1]);
const sr = 48000, n = sr * 60, L = new Float32Array(n);
const m = []; let s = 0.5; for (let b = 0; s < 59; b++) { m.push([b, s]); s += 0.46 * (1 + 0.04 * Math.sin(b * 1.7)); }
for (const [, t] of m) { const i = Math.round(t * sr); for (let k = 0; k < 48; k++) L[i + k] += 0.8 * Math.exp(-k / 8); }
const tl = W.wpTimeline(m, n / sr), res = {};
for (const beats of [false, true]) {
  const p = W.wpNear([L], sr, tl, tl.uOfBeat(20), tl.uOfBeat(60), beats), y = p.out[0];
  const off = []; for (let b = 21; b < 59; b++) { const j = Math.round(tl.uOfBeat(b) * sr) - p.r0; let best = 0, at = 0;
    for (let d = -1200; d < 1200; d++) { const v = Math.abs((y[j + d] || 0) - (y[j + d - 1] || 0)); if (v > best) { best = v; at = d; } } off.push(Math.abs(at) / sr * 1000); }
  res[beats ? 'beats' : 'tones'] = { off: Math.max(...off), from: p.r0 / sr - tl.uOfBeat(20), to: (p.r0 + y.length) / sr - tl.uOfBeat(60) };
}
console.log(JSON.stringify(res));
"""

# Andy 22:02 Dec 18 "the drums stutter when it crosses a warp marker": a slowed drum piece used to repeat its second half (a jump
# back of 100 ms or more). The tail loop is now only the last 25-90 ms, at the spot where it matches the end of the piece.
TAIL = r"""
const W = require(process.argv[1]);
const sr = 48000, n = sr, c = new Float32Array(n);
for (let i = 0; i < n; i++) c[i] = Math.sin(2 * Math.PI * 200 * i / sr) * Math.exp(-i / 20000);  // a ringing tail
const a = 0, b = Math.round(0.6 * sr), XF = Math.round(sr * 0.004), L0 = W.wpTailLoop(c, a, b, XF, sr);
console.log(JSON.stringify({ back: (b - L0) / sr * 1000, half: (b - a) / 2 / sr * 1000 }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_near_part_lands_on_grid():
    r = json.loads(subprocess.run(["node", "-e", NEAR, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    for x in r.values():
        assert x["off"] < 8 and x["from"] < 0.1 and x["to"] > -0.01, r



@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_tail_loop_jumps_back_a_little_not_half_the_piece():
    r = json.loads(subprocess.run(["node", "-e", TAIL, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    assert 25 <= r["back"] <= 90, r  # was half the piece (300 ms here)


JOBS = r"""
const W = require(process.argv[1]);
const sr = 22050, n = sr * 40, L = new Float32Array(n), R = new Float32Array(n);
for (let i = 0; i < n; i++) { const t = i / sr; L[i] = R[i] = 0.1 * Math.sin(2 * Math.PI * 220 * t) + 0.05 * Math.sin(2 * Math.PI * 331 * t) + 0.3 * ((i % 11025) < 200 ? 1 : 0); }
const m = []; let s = 0.5; for (let b = 0; s < 39; b++) { m.push([b, s]); s += 0.5 * (1 + 0.03 * Math.sin(b * 1.3)); }
const msgs = []; const run = W.wpJobs((x) => msgs.push(x)), dur = n / sr, tl = W.wpTimeline(m, dur);
const job = (o) => { msgs.length = 0; run(Object.assign({ aid: 1, dur, sr, mode: 'tones', bpm: tl.bpm }, o)); return msgs.slice(); };
const r = {};
r.need = job({ id: 1, pts: m })[0].need === true;                              // a worker without the samples asks for them
const full = job({ id: 2, pts: m, chans: [L.slice(), R.slice()], near: [2, 8] });  // the part near the play line first, then all
r.order = full.map((x) => (x.near ? 'near' : 'all'));
const want = W.wpStretch([L, R], sr, tl);
let d = 0; const a = full[1].out[0]; for (let i = 0; i < a.length; i++) d = Math.max(d, Math.abs(a[i] - want[0][i])); r.same = d;
const nr = full[0]; r.nearCovers = nr.r0 <= 2 * sr && nr.r0 + nr.out[0].length >= 8 * sr && nr.out[0].every(Number.isFinite);
r.kept = !job({ id: 3, pts: m })[0].need;                                       // the samples stay for the next job
const m2 = m.map((x, i) => (i === 20 ? [x[0], x[1] + 0.03] : x));                   // one marker moved: only that part again
const p = job({ id: 4, pts: m2, oldPts: m, oldBpm: tl.bpm, st: full[1].st, near: [2, 8] });
r.part = p.length === 1 && p[0].part && p[0].out[0].length < n / 4;
const q = m.map((x, i) => [x[0], x[1] + (i % 2 ? 0.006 : -0.006)]);                 // Q moved every marker: whole song, near first
const pq = job({ id: 5, pts: q, oldPts: m, oldBpm: tl.bpm, st: full[1].st, near: [2, 8] });
r.qOrder = pq.map((x) => (x.near ? 'near' : x.part ? 'part' : 'all'));
console.log(JSON.stringify(r));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_worker_keeps_samples_and_plays_near_first():
    # Andy 04:45 Dec 21 "why when I warp and play back it's very sluggish": the files stay in the warp workers, so an edit sends
    # only the warp map; the part around the play line comes first; a whole-song change (Q) is not redone frame by frame twice
    r = json.loads(subprocess.run(["node", "-e", JOBS, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    assert r["need"] and r["kept"], r
    assert r["order"] == ["near", "all"], r
    assert r["same"] < 1e-6 and r["nearCovers"], r
    assert r["part"], r
    assert r["qOrder"] == ["near", "all"], r


SS_JS = WARP_JS.parent / "signalsmith-stretch.js"
COMPLEX = r"""
const W = require(process.argv[1]), SS = require(process.argv[2]);
const sr = 44100, n = sr * 30, L = new Float32Array(n), R = new Float32Array(n);
for (let i = 0; i < n; i++) { const t = i / sr; L[i] = R[i] = 0.1 * Math.sin(2 * Math.PI * 220 * t) + 0.05 * Math.sin(2 * Math.PI * 331 * t); }
const m = []; let s = 0.5; for (let b = 0; s < 29; b++) { m.push([b, s]); s += 0.46 * (1 + 0.04 * Math.sin(b * 1.7)); }
for (const [, t] of m) { const i = Math.round(t * sr); for (let k = 0; k < 48; k++) { L[i + k] += 0.8 * Math.exp(-k / 8); R[i + k] = L[i + k]; } }
SS().then((mod) => {
  const tl = W.wpTimeline(m, n / sr), nOut = Math.ceil(tl.len * sr), out = W.wpSSRender(mod, [L, R], sr, tl, 0, nOut);
  const off = m.slice(1, -1).map(([b]) => { const j = Math.round(tl.uOfBeat(b) * sr); let best = 0, at = 0;
    for (let d = -1200; d < 1200; d++) { const v = Math.abs(out[0][j + d] - out[0][j + d - 1]); if (v > best) { best = v; at = d; } } return Math.abs(at) / sr * 1000; });
  let peak = 0; for (const v of out[0]) peak = Math.max(peak, Math.abs(v));
  // one marker moved: only a short stretch is made again, and it matches a whole new render away from its crossfaded ends
  const m2 = m.map((x, i) => (i === 25 ? [x[0], x[1] + 0.03] : x)), tl2 = W.wpTimeline(m2, n / sr, tl.bpm), whole = W.wpSSRender(mod, [L, R], sr, tl2, 0, nOut);
  // (the same sound, not the same wave: a frequency-domain stretch's phases depend on where it starts, so levels are compared)
  const p = W.wpSSPart(mod, [L, R], sr, tl2, tl), lev = (x, a, k) => { let e = 0; for (let i = a; i < a + k; i++) e += x[i] * x[i]; return 10 * Math.log10(e / k + 1e-12); };
  let diff = 0; const win = Math.round(sr * 0.05); for (let i = 0; i + win <= p.out[0].length; i += win) diff = Math.max(diff, Math.abs(lev(p.out[0], i, win) - lev(whole[0], p.r0 + i, win)));
  // the worker's job: Complex when the module is there, near part first, then all
  const msgs = []; const run = W.wpJobs((x) => msgs.push(x), () => mod); run({ id: 1, aid: 1, chans: [L, R], pts: m, dur: n / sr, sr, mode: 'tones', bpm: tl.bpm, near: [2, 8] });
  console.log(JSON.stringify({ off, peak, partLen: p.out[0].length / sr, diff, jobs: msgs.map((x) => (x.near ? 'near' : x.st)) }));
});
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_complex_stretch_stays_on_grid():
    # Andy 04:45 Dec 21 "a cleaner warping algo like Complex Pro": Signalsmith Stretch, fed from the warp map sample by sample
    r = json.loads(subprocess.run(["node", "-e", COMPLEX, str(WARP_JS), str(SS_JS)], capture_output=True, text=True, check=True).stdout)
    assert max(r["off"]) < 2, r["off"]  # every hit within 2 ms of its grid spot (WSOLA: 8)
    assert r["peak"] < 1.15  # the clicks peak at 0.95 going in; within 1.5 dB coming out
    assert r["partLen"] < 5, r  # a moved marker redoes a few seconds, not the song
    assert r["diff"] < 1.5, r  # dB, per 50 ms
    assert r["jobs"] == ["near", "ss"], r


CUTS = r"""
const W = require(process.argv[1]);
const sr = 48000, n = sr * 12, x = new Float32Array(n);
// a loud hit at 1 s and 8 s; in between, a soft sound with a slow fade-in (no attack the onset finder sees) starting at 3 s
for (let k = 0; k < 480; k++) { x[sr + k] = Math.exp(-k / 40); x[8 * sr + k] = Math.exp(-k / 40); }
for (let i = 3 * sr; i < 3.5 * sr; i++) x[i] += 0.3 * Math.sin(2 * Math.PI * 200 * i / sr) * Math.min(1, (i / sr - 3) / 0.08);
const pts = [[0, 0], [2, 1.0], [4, 3.0], [8, 8.0]];  // a marker at 3.0 s: 1-3 s squeezed into 2 beats
const tl = W.wpTimeline(pts, n / sr, 60), cuts = W.wpCuts([x], sr), cm = W.wpCutsAt(cuts, sr, tl);
const out = W.wpBeats([x], sr, tl)[0], want = tl.u(3.0);
let at = -1; for (let i = Math.round((tl.u(1.0) + 0.2) * sr); i < out.length; i++) if (Math.abs(out[i]) > 0.05) { at = i / sr; break; }
console.log(JSON.stringify({ hasMarker: cm.includes(3 * sr), inBase: cuts.includes(3 * sr), off: Math.abs(at - want) * 1000 }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_drum_pieces_are_cut_at_warp_markers():
    """Andy 19:55 Dec 21 (Heartbreaker): a drum piece spanning a warp marker can't follow the squeeze there."""
    r = json.loads(subprocess.run(["node", "-e", CUTS, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    assert r["hasMarker"] and not r["inBase"], r
    assert r["off"] < 60, r  # the sound after the marker starts where the map puts the marker
