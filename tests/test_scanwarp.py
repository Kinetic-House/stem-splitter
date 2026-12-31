"""Scan's own warp markers (app/scanwarp.py)."""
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
import scanwarp as W  # noqa: E402
from warpmap import WarpMap  # noqa: E402


def song(drift=0.0, wobble=0.0, bar1=2.0, bpm=100.0, n=240, lead=0, seed=1):
    """Beats of a band playing at bpm, swinging `drift` s around it over 60 beats, each hit up to `wobble` s off."""
    import math
    rnd = random.Random(seed)
    at = lambda k: bar1 + k * 60 / bpm + drift * math.sin(k / 9.5)
    beats = [at(k) for k in range(-lead, n)]
    hits = sorted(round(t + rnd.uniform(-wobble, wobble), 4) for t in beats)
    return {"beats": beats, "hits": {"ful": hits, "drm": hits}, "bar1": at(0), "dur": at(n - 1) + 3.0, "bpm": bpm}


def off(mk, s):
    i = min(range(len(s["beats"])), key=lambda k: abs(s["beats"][k] - s["bar1"]))
    m = WarpMap(mk)
    return max(abs(m.time(float(k - i)) - t) for k, t in enumerate(s["beats"]) if k >= i)


def test_steady_song_needs_few_markers_and_keeps_its_tempo():
    s = song()
    mk = W.markers(**s)
    assert [0.0, 2.0] in mk and off(mk, s) < 0.002
    assert len(mk) <= 240 / 16 + 4
    assert mk[0][1] == 0.0 and mk[-1][1] == pytest.approx(s["dur"], abs=1e-3)  # held to the tempo at both ends
    assert W.tempo(s["beats"], 2.0) == 100


def test_drifting_band_is_followed():
    s = song(drift=0.06)
    assert off(W.markers(**s), s) < 0.03
    assert off([[0.0, 2.0], [100.0, 62.0]], s) > 0.05  # what a straight grid does


def test_a_stop_gets_no_marker_of_its_own():
    """Ballroom Blitz 1:29 (Andy's rebuild, Dec 30 2026): the band stops for 9 beats and the 1 of bar 41 falls in it; the listener's
    guess there was pinned as if it were a hit, and the tempo jerked by 14 BPM."""
    s = song()
    s["beats"][160] -= 0.05
    s["hits"] = {k: [t for i, t in enumerate(v) if not 155 <= i <= 163] for k, v in s["hits"].items()}
    m = WarpMap(W.markers(**s))
    assert all(abs(m.time(float(k)) - (2 + 0.6 * k)) < 0.012 for k in range(150, 170))
    assert not any(154 < b < 164 for b in m.b)


def test_a_missed_or_extra_beat_does_not_shift_the_bars():
    s = song()
    s["beats"] = [t for k, t in enumerate(s["beats"]) if k not in (40, 90, 91)] + [s["beats"][120] + 0.1]
    m = WarpMap(W.markers(**s))
    assert m.beat(2.0 + 200 * 0.6) == pytest.approx(200, abs=0.05)


def test_offbeat_hits_do_not_pull_the_count():
    s = song()
    s["hits"]["ful"] = sorted(s["hits"]["ful"][:60] + [t + 0.3 for t in s["beats"][60:]])  # only the "and"s from beat 60
    assert off(W.markers(**s), s) < 0.005


def test_fill_plays_as_recorded_and_loose_song_gets_bars():
    s = song(wobble=0.01)
    a, z = s["beats"][50], s["beats"][54]
    assert not [m for m in W.markers(**s, fills=[(a, z)]) if a + 0.03 < m[1] < z - 0.03]
    mk = W.markers(**s, loose=True)
    assert all(m[0] % 4 == 0 for m in mk[1:-1]) and len(mk) >= 59


def test_every_marker_is_a_hit_and_every_hit_is_on_its_beat():
    """Andy Dec 31 2026: "Still Believe its still off use the drums stem hits to warp in"."""
    s = song(drift=0.05, wobble=0.012)
    hits, mk = s["hits"]["ful"], W.markers(**s)
    assert all(min(abs(m[1] - h) for h in hits) < 0.001 for m in mk[1:-1] if m[0])
    m = WarpMap(mk)
    e = [abs(m.time(float(k)) - h) for k, h in enumerate(hits)]
    assert max(e[1:]) <= W.LOOSE + 0.001 and sum(x <= 0.01 for x in e) > 0.95 * len(e)
    old = WarpMap(W.markers(**s, average=True))
    assert sum(abs(old.time(float(k)) - h) <= 0.01 for k, h in enumerate(hits)) < 0.9 * len(hits)


def test_a_pushed_kick_gives_way_to_the_tambourine_on_the_beat():
    s = song(wobble=0.004)
    for k in (50, 90, 130):
        s["hits"]["ful"][k] = round(s["beats"][k] - 0.039, 4)
        s["beats"][k] -= 0.01
    s["hits"]["ful"][90] = round(2 + 90 * 0.6 - 0.049, 4)
    m = WarpMap(W.markers(**s, drm_all=[2 + 0.6 * k for k in range(240)]))
    assert abs(m.time(90.0) - (2 + 90 * 0.6)) < 0.012


def test_a_band_that_goes_to_another_speed_keeps_its_corner():
    t, beats = 1.0, []
    for n, bpm in ((100, 88), (80, 118), (60, 88)):
        for _ in range(n):
            beats.append(round(t, 4))
            t += 60 / bpm
    m = WarpMap(W.markers(beats, {"ful": beats, "drm": beats}, 1.0, t, 88))
    assert max(abs(m.time(float(k)) - x) for k, x in enumerate(beats)) <= W.LOOSE + 0.001


def test_one_pushed_hit_does_not_jerk_the_playback():
    s = song()
    for k in (60, 61, 120):
        s["hits"]["ful"][k] = round(s["beats"][k] + (0.039 if k != 61 else 0), 4)
        s["beats"][k] += 0.02 if k != 61 else 0
    mk = W.markers(**s)
    v = [(z[1] - y[1]) / (z[0] - y[0]) for y, z in zip(mk, mk[1:])]
    assert max(abs(q / p - 1) for p, q in zip(v, v[1:])) <= W.STEEP


def test_a_late_beat_in_a_slow_opening_is_one_beat():
    """Neighborhood #1: the band opens at 112 and the song is set to 130; two late beats were counted as two each."""
    b = [26.1 + 0.54 * k for k in range(8)]
    b += [b[-1] + 0.71 + 0.54 * k for k in range(8)]
    b += [b[-1] + 0.46 * (k + 1) for k in range(200)]
    got = W._count(b, b, b[0], 60 / 130, [])
    assert [m[0] for m in got] == [float(k) for k in range(1, len(b))]


def test_doubt_when_beats_have_no_hits():
    s = song(wobble=0.01)
    assert W.on_hits(s["beats"], s["hits"], s["bar1"]) == 1.0
    assert W.on_hits(s["beats"], {"ful": s["hits"]["ful"][::2]}, s["bar1"]) == pytest.approx(0.5)
    assert W.on_hits(s["beats"], {"ful": []}, s["bar1"]) == 0.0


def test_markers_always_run_forwards():
    for seed in range(20):
        s = song(drift=0.05, wobble=0.04, lead=seed % 9, bar1=6.0, seed=seed)
        mk = W.markers(**s)
        assert all(q[0] > p[0] and q[1] > p[1] for p, q in zip(mk, mk[1:])), seed


def test_no_beat_no_markers():
    assert W.markers([], {}, 1.0, 100.0) == []
    assert W.markers([1.0, 2.0], {"ful": []}, 1.0, 100.0) == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_same_rules_as_the_page():
    """Which markers are kept, and the music before Bar 1: hand.js and scanwarp.py agree on 40 made-up songs."""
    songs = []
    for seed in range(40):
        s = song(drift=0.03 * (seed % 4), wobble=0.004 * (seed % 6), bar1=1.3 + seed % 7, lead=seed % 11 if seed % 7 > 5 else 0, seed=seed)
        rnd = random.Random(seed)
        lead = sorted(round(rnd.uniform(0.05, s["bar1"] - 0.1), 3) for _ in range(seed % 6))
        s["hits"] = {"ful": s["hits"]["ful"], "drm": sorted(lead + s["hits"]["drm"]), "ton": [], "vox": []}
        s["dense"] = [[0.0, W._r3(s["bar1"])]] + W._count(sorted(s["beats"]), s["hits"]["ful"], s["bar1"], 60 / s["bpm"], [])
        s["soft"] = [m[0] for m in s["dense"][1:] if (seed + m[0]) % 3 == 0]
        s["alt"] = sorted(t + rnd.uniform(-0.03, 0.03) for t in s["beats"])
        if seed % 3 == 0:  # a loose drummer: jerks to ease
            for m in s["dense"][1:-1]:
                m[1] = W._r3(m[1] + rnd.uniform(-0.018, 0.018))
        if seed % 2:  # pushed hits, and 40 beats nobody plays on
            for m in s["dense"][20:200:23]:
                m[1] = W._r3(m[1] - 0.055)
            s["soft"] = sorted({*s["soft"], *range(100, 140)})
        songs.append(s)
    r = subprocess.run(["node", str(ROOT / "tests/scanwarp_page.js")], input=json.dumps({"songs": songs, "pickup": pickup.for_page()}),
                       capture_output=True, text=True, check=True)
    for s, page in zip(songs, json.loads(r.stdout)):
        for mine, theirs in ((W._thin(s["dense"], set(s["soft"])), page["thin"]),
                             (W._lock(s["dense"], set(s["soft"]), s["alt"]), page["lock"]),
                             (W._before(sorted(s["beats"]), s["hits"], None, W._r3(s["bar1"]), 60 / s["bpm"]), page["before"])):
            assert len(mine) == len(theirs)
            for m, t in zip(mine, theirs):
                assert m == pytest.approx(t, abs=1.5e-3)


def test_a_steady_song_gets_its_exact_tempo_and_no_markers():
    """Andy's "Work on the grid" Dec 28: the listener slipped half a beat on Obsession; the notes never left 125.99."""
    beat = 60 / 125.99
    rnd = random.Random(3)
    notes = sorted([2.22 + i * beat / 2 + rnd.gauss(0, 0.006) for i in range(800)] + [rnd.uniform(3, 190) for _ in range(200)])
    beats = [2.22 + i * beat for i in range(160)] + [2.22 + (i + 0.5) * beat for i in range(160, 400)]  # half a beat lost
    mk = W.markers(beats, {"ful": []}, 2.22, 200.0, bpm=125.0, notes=notes)
    assert len(mk) == 3 and mk[1] == [0.0, 2.22]
    assert (mk[2][0] - mk[1][0]) * 60 / (mk[2][1] - mk[1][1]) == pytest.approx(125.99, abs=0.03)


def test_a_song_that_moves_keeps_its_markers():
    s = song(drift=0.05, bar1=2.0)
    loose = sorted(t + d for t in s["beats"] for d in (0, 0.21))
    assert W.markers(**s, notes=loose) == W.markers(**s)
