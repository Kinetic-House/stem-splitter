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
// a straight map (no stretch anywhere) copies the audio exactly
const st = W.wpTimeline([[0, 0.5], [40, 0.5 + 40 * 0.46]], n / sr), same = W.wpStretch([L, R], sr, st)[0];
let diff = 0; for (let i = 480; i < Math.min(same.length, n); i++) diff = Math.max(diff, Math.abs(same[i] - L[i]));
console.log(JSON.stringify({ off, peak, len: out.length / sr, want: tl.len, diff }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_stretch_stays_on_grid_and_clean():
    r = json.loads(subprocess.run(["node", "-e", SCRIPT, str(WARP_JS)], capture_output=True, text=True, check=True).stdout)
    assert max(r["off"]) < 8, r["off"]  # every hit within 8 ms of its grid spot
    assert r["peak"] < 1.0  # the overlap never pushes the level up
    assert abs(r["len"] - r["want"]) < 0.01
    assert r["diff"] < 1e-5  # no stretch needed = the original, sample for sample (past the first 10 ms fade-in)
