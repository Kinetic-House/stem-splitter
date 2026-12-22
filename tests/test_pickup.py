"""One pickup rule (Dec 22 architecture review idea 4, app/pickup.py)."""
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import pickup  # noqa: E402
import songformer as SF  # noqa: E402


def test_two_bars_and_half_a_beat():
    assert pickup.is_pickup(8) and pickup.is_pickup(8.5) and not pickup.is_pickup(8.75) and not pickup.is_pickup(0)


def test_parts_guess_uses_it():
    beat_of = lambda t: t - 10.0  # 1 s a beat, Bar 1 at 10 s  # noqa: E731
    # a 2-bar pickup starting on the "and" before (8.5 beats): no part before Bar 1
    ps = SF.to_parts([(1.5, 20, "verse"), (20, 40, "chorus")], beat_of)
    assert ps[0]["b"] == 0 and ps[0]["name"] == "Verse"
    # longer: an Intro counted back
    ps = SF.to_parts([(0.5, 20, "verse"), (20, 40, "chorus")], beat_of)
    assert ps[0]["name"] == "Intro" and ps[0]["b"] < 0


def test_page_gets_the_same_numbers():
    assert pickup.for_page() == {"bars": 2, "slack": 0.5, "stems": ["drm", "ton", "vox"], "minHits": 3}


def test_counted_in_its_own_beats():
    """Andy Dec 22: music before Bar 1 can be slower or faster than the song."""
    song = [20.0 + 0.5 * k for k in range(40)]  # 120 BPM from Bar 1 at 20 s
    slow = [20.0 - 0.75 * k for k in range(1, 9)]  # 8 beats at 80 BPM before it: 6 s
    assert abs(pickup.lead_beats(14.0, 20.0, slow + song) - 8) < 1e-6  # 2 bars of its own beats: a pickup
    assert abs(pickup.lead_beats(14.0, 20.0, song) - 12) < 1e-6  # no heard beats there: at the song's tempo, 3 bars
    fast = [20.0 - 0.4 * k for k in range(1, 11)]  # 10 beats at 150 BPM: 4 s, 2.5 bars, an Intro
    assert not pickup.is_pickup(pickup.lead_beats(16.0, 20.0, fast + song))


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_counts_the_same():
    random.seed(3)
    cases = []
    for _ in range(60):
        spb, b1 = random.uniform(0.35, 0.8), random.uniform(8, 20)
        pre_spb = spb * random.uniform(0.7, 1.4)
        n = random.randint(0, 12)
        beats = sorted([b1 - pre_spb * k for k in range(1, n + 1)] + [b1 + spb * k for k in range(30)])
        f = b1 - pre_spb * random.uniform(0.5, n + 0.7)
        cases.append([round(f, 4), round(b1, 4), [round(t, 4) for t in beats], round(spb, 4)])
    src = (ROOT / "app/ui/hand.js").read_text()
    code = src[src.index("function pickupBeats("):src.index("function handPickupMarks(")]
    js = code + f"\nconsole.log(JSON.stringify({json.dumps(cases)}.map((c) => pickupBeats(...c))));"
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    want = [pickup.lead_beats(*c) for c in cases]
    assert all(abs(a - b) < 1e-9 for a, b in zip(out, want))
