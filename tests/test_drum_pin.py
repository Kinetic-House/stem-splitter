import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ("app", "tools")]
import drum_pin as DP
from warpmap import WarpMap


def drummer(n=240, beat=0.6, one=2.0, seed=1, drift=0.0006):
    """A drummer who slows down and wobbles 8 ms, hats on the ands."""
    r = np.random.default_rng(seed)
    k = np.arange(n)
    t = one + k * beat + drift * k ** 2 / 10 + np.where(k > 0, r.normal(0, 0.008, n), 0)
    return t, sorted([*t, *(t[:-1] + np.diff(t) / 2)])


def test_every_marker_is_a_drum_hit_and_every_beat_is_tight():
    t, hits = drummer()
    dur = t[-1] + 3
    ref = [[-2 / 0.6, 0.0], [0.0, 2.0], [(dur - 2) / 0.6, dur]]
    ref = [[0.0, 2.0]] + [[float(k), float(t[k] + 0.02)] for k in range(16, 240, 16)]  # an averaged warp, 20 ms late
    mk = DP.warp(ref, ref, hits, dur, t)
    inner = [m for m in mk if m[0] >= 0][:-1]
    assert all(min(abs(m[1] - h) for h in hits) < 1e-3 for m in inner)
    W = WarpMap(mk)
    off = np.abs(W.time(np.arange(1, 239.0)) - t[1:239])
    assert np.mean(off <= DP.LOOSE + 1e-3) > 0.98 and off.max() < DP.LONE + 0.005  # only a lone hit past LONE is let off
    assert abs(W.beat(t[230]) - 230) < 0.02  # the count holds


def test_no_drums_keeps_the_starting_warp():
    t, _ = drummer(drift=0)
    out = [x for k, x in enumerate(t) if not 80 <= k < 120]
    ref = [[float(k), float(2 + k * 0.6)] for k in range(0, 240, 10)]
    mk = DP.warp(ref, ref, out, t[-1] + 1, out)
    assert {90.0, 100.0, 110.0} <= {m[0] for m in mk}


def test_tambourine_alone_carries_the_beat_and_his_pickup_stays():
    t, _ = drummer()
    ref = [[float(k), float(t[k])] for k in range(0, 240, 8)]
    saved = [[-1.5, 1.0]] + ref
    mk = DP.warp(ref, saved, t, t[-1] + 1, main=())
    assert mk[0] == [-1.5, 1.0] and len(mk) > 20


def test_attack_is_where_the_sound_starts():
    sr = 44100
    x = np.random.default_rng(0).normal(0, 0.001, sr).astype("float32")
    n = int(0.05 * sr)
    x[22050:22050 + n] += np.exp(-np.arange(n) / 600) * np.sin(np.arange(n) * 0.4)
    assert abs(DP.attack(x, sr, 0.52) - 0.5) < 0.002


def test_a_lone_pushed_hit_does_not_jerk_the_playback():
    t, _ = drummer()
    ref = [[float(k), float(t[k])] for k in range(0, 240, 16)]
    push = t.copy()
    push[[50, 90, 130]] -= 0.045
    mk = DP.warp(ref, ref, push, t[-1] + 1, push)
    assert not {50.0, 90.0, 130.0} & {m[0] for m in mk}
    assert DP.jumps(mk)["max"] < 0.10
    both = sorted([*push, t[90]])  # a tambourine on the beat beside the pushed kick
    W = WarpMap(DP.warp(ref, ref, both, t[-1] + 1, push))
    assert abs(W.time(90.0) - t[90]) < DP.LOOSE + 1e-3


def test_the_music_before_bar_1_stays():
    t, hits = drummer()
    ref = [[float(k), float(t[k])] for k in range(0, 240, 16)]
    mk = DP.warp(ref, ref, hits, t[-1] + 1, t)
    assert abs(WarpMap(mk).time(-2.0) - WarpMap(ref).time(-2.0)) < 0.002


def test_a_slow_ending_he_warped_keeps_its_count():
    t, _ = drummer(drift=0)
    ref = [[float(k), float(2 + k * 0.6)] for k in range(0, 200, 8)] + [[208.0, 2 + 200 * 0.6 + 7.5], [216.0, 2 + 200 * 0.6 + 15.5]]
    S = WarpMap(ref)
    W = WarpMap(DP.warp(ref, ref, t[:190], S.time(218.0), t[:190]))
    assert abs(W.beat(S.time(214.0)) - 214) < 0.1


def test_bar_1_is_his_to_the_digit():
    t, _ = drummer()
    ref = [[float(k), float(t[k])] for k in range(0, 240, 8)]
    assert [0.0, 1.997] in DP.warp(ref, ref, t, t[-1] + 1, t, one=1.997)
