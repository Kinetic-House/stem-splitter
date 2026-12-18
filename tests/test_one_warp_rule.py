"""Dec 18 architecture idea 3: the warp's tempo and its drift markers are decided once.
Drift markers on open come from the server (warpmap.drift_bars); the page's tempo rule (app/ui/warp.js) must give the
same tempo as warpmap.song_tempo, the one files are named, tagged and exported at."""
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import warpmap as WM  # noqa: E402


def test_drift_bars_marks_the_bars_where_the_drums_run_ahead():
    """Brain Damage: the last bars ran ~40 ms ahead with no marker; each drifted bar's 1 gets a marker on the drums."""
    mk = [[0.0, 1.0], [64.0, 33.0]]  # 0.5 s a beat, 16 bars
    hits = [1.0 + 0.5 * k + (0.04 if k >= 48 else 0.0) for k in range(64)]
    add = WM.drift_bars(mk, hits, 0.03, 4)
    assert add[0] == [48.0, 25.04]  # bar 13's 1, on the early hit
    assert all(abs(t - (1.0 + 0.5 * b + 0.04)) < 1e-6 for b, t in add)
    assert WM.drift_bars(mk, [1.0 + 0.5 * k + 0.02 for k in range(64)], 0.03, 4) == []  # within the 30 ms setting
    assert WM.drift_bars(mk, hits[:5], 0.03, 4) == []  # too few hits to tell


def _maps(n=200):
    random.seed(7)
    out = []
    for _ in range(n):
        spb, b, t, mk = random.uniform(0.3, 0.9), 0, 1.0, [[0.0, 1.0]]
        while b < random.randint(64, 480):
            step = random.choice([4, 8, 16])
            b += step
            t += step * spb * random.uniform(0.98, 1.02)
            if random.random() < 0.1:
                spb *= random.uniform(0.8, 1.25)  # a tempo change
            mk.append([float(b), round(t, 4)])
        out.append(mk)
    out.append([[0.0, 0.0], [4.0, 1.6597510373443984]])  # exactly 144.6... and a .5 case below
    out.append([[0.0, 0.0], [281.0, 120.0]])  # 140.5 BPM: both round half up to 141
    return out


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_plays_at_the_tempo_the_files_are_named_at():
    maps = _maps()
    src = (ROOT / "app/ui/warp.js").read_text()
    code = src[src.index("function wpInterp("):src.index("function wpBpmTxt(")]
    js = code + f"\nconsole.log(JSON.stringify({json.dumps(maps)}.map(wpSongTempo)));"
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out == [WM.song_tempo(m) for m in maps]
