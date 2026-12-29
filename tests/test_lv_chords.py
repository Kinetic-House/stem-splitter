"""lv-chordia chord labels -> the app's chord names (Andy 07:25 UTC Dec 22: a better chord model on the Tonal stem)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import chords as CH  # noqa: E402
import numpy as np  # noqa: E402


def test_harte_labels_become_app_names():
    assert CH.lv_label("A:min7") == "Am7"
    assert CH.lv_label("C:maj") == "C"
    assert CH.lv_label("C:maj/3") == "C"
    assert CH.lv_label("D:sus4(b7)") == "D7"
    assert CH.lv_label("Bb:maj9") == "Bbmaj7"
    assert CH.lv_label("F#:hdim7") == "Gbdim"
    assert CH.lv_label("N") == "N" and CH.lv_label("X") == "N"
    assert CH.triad(CH.lv_label("E:min9")) == (4, "min")


def test_segments_become_frames_like_the_essentia_reader():
    ch, t = CH.frames_from_segments([(0.0, 1.0, "N"), (1.0, 3.0, "A:min"), (3.0, 4.0, "F:maj")])
    assert abs((t[1] - t[0]) - 2048 / 44100) < 1e-9
    assert CH.chord_at(ch, t, 1.0, 3.0) == "Am" and CH.chord_at(ch, t, 3.0, 4.0) == "F"
    assert ch[0] == "N"


def test_falls_back_to_essentia_without_lv(monkeypatch):
    monkeypatch.setattr(CH, "lv_ready", lambda: False)
    called = {}
    monkeypatch.setattr(CH, "chroma", lambda p: called.setdefault("chroma", ([], [], [])))
    monkeypatch.setattr(CH, "decode", lambda b, tr: [])
    CH.read("x.flac")
    assert "chroma" in called


def test_set_songs_keep_their_old_reading(monkeypatch):
    import numpy as np
    import engine as E
    monkeypatch.setattr(E, "_song_of_ton", lambda ton: Path("/x/Song.flac"))
    monkeypatch.setattr(E, "path_to_rel", lambda p: "x/Song.flac")
    monkeypatch.setattr(E, "mark_of", lambda p: {"locked": True})
    monkeypatch.setattr(E, "tray_row", lambda rel, d=None: {})
    monkeypatch.setattr(E, "answer_key", lambda: {})
    monkeypatch.setattr(E, "_checked", lambda: {})
    monkeypatch.setattr(E, "_saved", lambda f, name: {"ch": np.array(["Am", "F"]), "t": np.array([0.0, 0.05])} if name == "chords3" else None)
    ch, t = E._kept_reading("/x/Song (ton).flac")
    assert ch == ["Am", "F"]
    monkeypatch.setattr(E, "mark_of", lambda p: {})
    assert E._kept_reading("/x/Song (ton).flac") is None


NAMES = ["N", "C:maj", "A:min", "F:maj", "G:maj"]


def _obs(plan, sure=4.0):
    """Log likelihoods that favour plan[i] at frame i by `sure`."""
    import numpy as np
    o = np.full((len(plan), len(NAMES)), -8.0)
    for i, c in enumerate(plan):
        o[i, NAMES.index(c)] = -8.0 + sure
    return o


def test_a_barely_heard_riff_still_gets_its_chord():
    import numpy as np
    o = _obs(["C:maj"] * 100 + ["N"] * 100 + ["C:maj"] * 100)
    o[100:200, NAMES.index("C:maj")] = o[100:200, 0] - 2.0  # "no chord" wins, but only just
    assert [s[2] for s in CH.lv_decode(NAMES, o, 0.05)] == ["C:maj"]


def test_real_silence_stays_no_chord():
    o = _obs(["C:maj"] * 100 + ["N"] * 100 + ["F:maj"] * 100, sure=7.0)
    assert [s[2] for s in CH.lv_decode(NAMES, o, 0.05)] == ["N" if i == 1 else c for i, c in enumerate(["C:maj", "", "F:maj"])]


def test_an_unclear_bar_is_named_like_the_bars_it_repeats():
    bar = ["C:maj"] * 24 + ["A:min"] * 24
    o = _obs(bar * 16, sure=4.0)
    a = 48 * 8 + 24  # bar 9's second half: G is heard a hair better than Am
    o[a:a + 24, NAMES.index("G:maj")] = o[a:a + 24, NAMES.index("A:min")] + 0.9
    downs = [i * 48 * 0.05 for i in range(17)]
    alone = {s[2] for s in CH.lv_decode(NAMES, o, 0.05)}
    together = {s[2] for s in CH.lv_decode(NAMES, o, 0.05, downs)}
    assert "G:maj" in alone and "G:maj" not in together


def test_opening_a_song_uses_its_older_reading_and_scan_listens_again(monkeypatch, tmp_path):
    import numpy as np
    import apart
    import engine as E
    ton = tmp_path / "Song (ton).flac"
    ton.write_bytes(b"x")
    heard = []
    monkeypatch.setattr(E, "chart_of", lambda s: "")
    monkeypatch.setattr(E, "_kept_reading", lambda ton, song=None: None)
    monkeypatch.setattr(E, "_cached_beats", lambda s: ([0.0], [0.0, 2.0], ""))
    monkeypatch.setattr(E, "_save_heard", lambda *a: None)
    monkeypatch.setattr(E, "_saved", lambda f, name: {"ch": np.array(["Am"]), "t": np.array([0.0])} if name == "chords4" else None)
    monkeypatch.setattr(apart, "call", lambda name, ton, downs: heard.append(downs) or (["C"], [0.0]))
    monkeypatch.setattr(E, "_CHORD_CACHE", {})
    assert E._chord_frames(ton, tmp_path / "Song.flac")[0] == ["Am"] and not heard
    monkeypatch.setattr(E, "_CHORD_CACHE", {})
    assert E._chord_frames(ton, tmp_path / "Song.flac", fresh=True)[0] == ["C"] and heard == [[0.0, 2.0]]


def test_a_record_off_concert_pitch_is_measured():
    import numpy as np
    import pytest
    pytest.importorskip("librosa")
    t = np.arange(22050 * 3) / 22050
    for off in (0.35, -0.3, 0.0):
        y = sum(np.sin(2 * np.pi * 440 * 2 ** ((n + off) / 12) * t) for n in (0, 4, 7)).astype(np.float32)
        assert abs(CH.lv_tuning(y, 22050) - off) < 0.05
    assert CH.lv_tuning(np.zeros(22050, np.float32), 22050) == 0.0


def test_a_highlighted_stretch_gets_its_likeliest_chords():
    """Andy 04:54 UTC Dec 29: highlight a stretch, get Scan's best chords for it. One chord must fit the whole stretch."""
    names = ["N", "Eb:maj", "Eb:maj/b7", "F:min7", "F:7", "C:maj"]
    obs = np.full((10, 6), -9.0)
    obs[:, 0] = -0.1          # "no chord" is never offered
    obs[:3, 1] = -0.5         # Eb only on the first frames
    obs[:, 3] = -2.0          # Fm7 fits all of it
    obs[:, 4] = -3.0
    obs[4, 3] = -np.inf       # one deaf frame counts as -60, not as impossible
    assert CH.span_rank(names, obs, 1) == ["F7"]
    obs[4, 3] = -4.0
    assert CH.span_rank(names, obs, 4) == ["Fm7", "F7", "D#", "C"]  # the app's spelling, a slash bass said once
