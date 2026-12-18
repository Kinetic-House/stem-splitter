"""Songs with tempo changes (Andy 05:56 Dec 18): the grid follows each section's beats, and the song is named,
tagged and played at the tempo most of it is played at."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "app"))

import format_proof as fp  # noqa: E402
from warpmap import main_tempo, song_tempo, tempo_sections  # noqa: E402


def _song(*parts, noise=0.006, seed=0):
    """Beat This-like beats for sections [(bpm, beats), ...] with a little jitter."""
    t, out = 0.0, []
    for bpm, n in parts:
        for _ in range(n):
            out.append(t)
            t += 60 / bpm
    return np.asarray(out) + np.random.default_rng(seed).normal(0, noise, len(out))


@pytest.mark.parametrize("a,b", [(96, 120), (120, 96), (90, 140), (100, 108), (100, 90)])
@pytest.mark.parametrize("drop", [8, 100])
def test_walk_follows_a_tempo_change(a, b, drop):
    beats = _song((a, 64), (b, 96))
    rb, _ = fp.regular_beats(beats, beats[drop])
    miss = [min(abs(beats - x)) for x in rb]
    assert max(miss) < 0.03  # every walked beat is a real beat, on both sides of the change
    assert len(rb) >= len(beats) - 1


def test_walk_still_fixes_a_half_speed_intro():
    """An intro Beat This tracked at half speed (Get Down) is a tracker slip, not a tempo change."""
    beats = np.r_[np.arange(16) * 1.0, 16 + np.arange(96) * 0.5]
    rb, kd = fp.regular_beats(beats, beats[20])
    assert np.allclose(np.diff(rb), 0.5, atol=0.02)


def test_walk_ignores_a_triplet_slip():
    """Beat This hopping onto a shuffle's triplet pulse (3:2) for a while is not a tempo change (Sam Cooke, Summertime)."""
    beats = _song((80, 32), (120, 24), (80, 64), noise=0.004)
    rb, _ = fp.regular_beats(beats, beats[4])
    assert np.allclose(np.diff(rb), 0.75, atol=0.05)


def _markers(beats, every=8):
    return [[float(i), float(t)] for i, t in enumerate(beats) if i % every == 0]


def test_most_used_tempo_wins():
    mk = _markers(_song((96, 128), (120, 64), (96, 64), noise=0))
    assert main_tempo(mk) == pytest.approx(96, abs=0.05)
    assert song_tempo(mk) == pytest.approx(96, abs=0.05)
    secs = [s for s in tempo_sections(mk) if s["beats"] >= 16]
    assert [round(s["bpm"]) for s in secs] == [96, 120, 96]


def test_steady_song_keeps_first_to_last_tempo():
    mk = _markers(_song((100, 200), noise=0.004))
    assert main_tempo(mk) is None
    avg = 60 * (mk[-1][0] - mk[0][0]) / (mk[-1][1] - mk[0][1])
    assert song_tempo(mk) == round(avg)  # Andy 06:48 Dec 18: a whole-number tempo


def test_song_tempo_is_a_whole_number():
    mk = [[0.0, 0.0], [32.0, 32 * 60 / 117.86]]
    assert song_tempo(mk) == 118.0


def test_short_wobble_is_not_a_tempo_change():
    """A free 2-bar lead-in or one bad stretch doesn't make a song 'change tempo'."""
    mk = _markers(_song((70, 8), (100, 200), noise=0))
    assert main_tempo(mk) is None


def test_live_drummer_drift_is_not_a_tempo_change():
    beats = np.cumsum(60 / np.linspace(100, 105, 300))
    assert main_tempo(_markers(beats)) is None


def test_nonmusical_intro_plays_at_the_groove_tempo():
    """Andy 06:06 Dec 18: a free-time intro gets no warp markers before Bar 1; a steady intro keeps them."""
    import app_steps as A
    rng = np.random.default_rng(1)
    free = np.cumsum(rng.uniform(0.45, 0.85, 16))  # rubato: beats all over the place
    groove = free[-1] + 0.6 + np.arange(128) * 0.6
    beats = np.r_[free, groove]
    assert A.nonmusical_intro(beats, groove[0])
    steady = _song((100, 16), (100, 128), noise=0.004)
    assert not A.nonmusical_intro(steady, steady[16])
    other = _song((80, 16), (100, 128), noise=0.004)  # a steady intro at another tempo keeps following its beats
    assert not A.nonmusical_intro(other, other[16])


def _stem(path, sr, parts):
    """A stem made of (seconds, level) pieces of noise."""
    import soundfile as sf
    rng = np.random.default_rng(2)
    y = np.concatenate([rng.normal(0, lvl, int(sec * sr)) for sec, lvl in parts]).astype("float32")
    sf.write(str(path), y, sr)
    return path


def test_intro_has_music(tmp_path, monkeypatch):
    """Andy 06:30 + 06:38 Dec 18: a non-musical intro has no music and no pattern. Drums or Tonal in the intro = music; talking only = non-musical."""
    import engine as E
    sr = 8000
    quiet = {"drm": _stem(tmp_path / "d1.wav", sr, [(8, 0.0001), (25, 0.2)]),
             "ton": _stem(tmp_path / "t1.wav", sr, [(8, 0.0001), (25, 0.2)])}
    keys = {"drm": _stem(tmp_path / "d2.wav", sr, [(8, 0.0001), (25, 0.2)]),
            "ton": _stem(tmp_path / "t2.wav", sr, [(8, 0.05), (25, 0.2)])}
    for stems, want in ((quiet, False), (keys, True), ({}, None)):
        monkeypatch.setattr(E, "stem_path", lambda song, typ, st=stems: st.get(typ))
        assert E.intro_has_music(tmp_path / "song.flac", 8.0) is want


def test_rack_simpler_named_by_section_tempo():
    """Andy 06:47 Dec 18: a section more than 10 BPM off the song's tempo names its Simplers e.g. "110"."""
    import rack
    mk = _markers(_song((96, 128), (110, 64), (96, 64), (100, 64), noise=0))
    assert rack.section_bpm_name(mk, 10) == ""        # the song's own tempo (96)
    assert rack.section_bpm_name(mk, 140) == "110"    # 14 BPM faster
    assert rack.section_bpm_name(mk, 270) == ""       # 100 is within 10 of 96


def test_bar1_goes_on_first_bar_line_of_music(monkeypatch):
    """Andy 06:54 Dec 18: Bar 1 = the first bar line where the Drums or Tonal stem plays, counted back from the
    groove in whole bars; an upbeat start gets the next downbeat; a non-musical intro keeps Bar 1 at the groove."""
    import engine as E
    beats = [0.5 * i for i in range(200)]  # 120 BPM, groove at beat 32 (16 s)
    for first, want in ((0.0, 0.0), (2.0, 2.0), (2.75, 4.0), (8.3, 10.0), (None, 16.0), (15.9, 16.0)):
        monkeypatch.setattr(E, "first_instrument", lambda s, t, f=first: f)
        assert E.music_bar1(None, beats, 16.0) == want, first


def test_set_song_marks_follow_an_earlier_bar1():
    """tools/bar1_music_move: a Bar 1 8 beats earlier renumbers everything in beats; seconds stay."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import bar1_music_move as B
    m = {"drop": 16.0, "intro_beat": -8, "pickup_beat": None, "secA": [96, 128], "section": [16, 24.0],
         "parts": [{"b": -8, "name": "Intro"}, {"b": 0, "name": "Verse"}], "note_tags": {"w:-4": ["Drum fill"], "p:3": ["x"]}}
    s = B.shift_marks(m, 8.0)
    assert s["intro_beat"] == 0 and "pickup_beat" not in s
    assert s["secA"] == [104, 136] and s["section"] == [24, 24.0]
    assert [q["b"] for q in s["parts"]] == [0, 8]
    assert s["note_tags"] == {"w:4": ["Drum fill"], "p:3": ["x"]}


def test_set_song_bar1_counts_on_its_warp_map(monkeypatch, tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import bar1_music_move as B
    import engine as E
    mk = [[float(b), 20.0 + 0.5 * b] for b in range(-40, 200, 8)]  # 120 BPM map, Bar 1 at 20 s, reaches back to 0 s
    monkeypatch.setattr(E, "read_asd", lambda s: {"markers": mk})
    monkeypatch.setattr(E, "first_instrument", lambda s, t: 5.3)
    bars, t1, new = B.plan(tmp_path / "x.flac", {"drop": 20.0})
    assert (bars, t1) == (7, 6.0)  # bar lines every 2 s back from 20: 6.0 is the first at/after 5.3
    assert [0.0, 6.0] in new and [28.0, 20.0] in new
    # the map starts at 10 s: the count goes on along Beat This's beats
    monkeypatch.setattr(E, "read_asd", lambda s: {"markers": [q for q in mk if q[1] >= 10]})
    monkeypatch.setattr(E, "beats_for", lambda s: ([0.5 * i for i in range(400)], None, ""))
    bars, t1, new = B.plan(tmp_path / "x.flac", {"drop": 20.0})
    assert (bars, t1) == (7, 6.0) and new[0] == [0.0, 6.0]
