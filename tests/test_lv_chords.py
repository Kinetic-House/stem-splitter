"""lv-chordia chord labels -> the app's chord names (Andy 07:25 UTC Dec 22: a better chord model on the Tonal stem)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import chords as CH  # noqa: E402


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
