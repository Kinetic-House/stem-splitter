"""The scoreboard (ADR 0087): finders scored on Andy's answers, nothing written to songs, the up-nothing-down gate."""
import importlib
import json
import sys
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_notebook import song_audio, write  # noqa: E402


def setup(tmp_path, monkeypatch):
    root = tmp_path / "Music Stems"
    (root / "Motown").mkdir(parents=True)
    monkeypatch.setenv("STEMAPP_ROOT", str(root))
    monkeypatch.setenv("STEMAPP_STATE", str(tmp_path / "state"))
    monkeypatch.delenv("STEMAPP_NOTEBOOKS", raising=False)
    import notebook
    importlib.reload(notebook)
    import engine as E
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    import scoreboard as S
    monkeypatch.setattr(S, "DIR", tmp_path / "state" / "scoreboard")
    return root, notebook, E, S


B = np.arange(0, 120, 0.5)  # 120 BPM, 240 beats


def test_same_beat_and_within_a_bar():
    import scoreboard as S
    assert S.score_song("one", {"one": 10.0}, 10.05, B, 4) == (1, 1, 1, 0)
    assert S.score_song("one", {"one": 10.0}, 11.5, B, 4) == (1, 0, 1, 0)  # 3 beats off: within a bar only
    assert S.score_song("one", {"one": 10.0}, 14.0, B, 4) == (1, 0, 0, 0)
    assert S.score_song("intro", {"intro": None}, 3.0, B, 4) == (0, 0, 0, 1)  # added where he has none
    assert S.score_song("intro", {"intro": None}, None, B, 4) == (0, 0, 0, 0)
    assert S.score_song("tempo", {"bpm": 120.0}, 60.0, B, 4)[1] == 0  # half time is wrong
    assert S.score_song("tempo", {"bpm": 120.0}, 120.5, B, 4)[1] == 1


def test_parts_need_the_name_and_loops_the_same_bars():
    import scoreboard as S
    his = {"parts": [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Chorus"}]}
    assert S.score_song("parts", his, [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Bridge"}], B, 4) == (2, 1, 1, 1)
    assert S.score_song("loops", {"loops": [16.0, 96.0]}, [96.0, 16.0], B, 4) == (2, 2, 2, 0)  # no order
    assert S.score_song("loops", {"loops": [16.0]}, [20.0], B, 4) == (1, 0, 1, 0)  # a bar late: near only
    assert S.score_song("loops", {"loops": [16.0]}, [48.0], B, 4) == (1, 0, 0, 0)


def test_dry_writes_nothing(tmp_path, monkeypatch):
    root, nb, E, S = setup(tmp_path, monkeypatch)
    s = write(root / "Motown" / "Al Green - Love and Happiness - G#m.flac", song_audio(3))
    E.save_mark(s, drop=35.16, confirmed=True)
    before = json.dumps(nb.doc(s), sort_keys=True)
    with S.dry():
        E.save_mark(s, drop=1.0, pickup_time=0.5)
        assert E.mark_of(s)["drop"] == 1.0  # the scratch copy is read back inside
        E.store_beats(s, [0, 1], [0], "x")
    assert E.mark_of(s)["drop"] == 35.16
    assert json.dumps(nb.doc(s), sort_keys=True) == before


def test_gate_up_with_nothing_down():
    import scoreboard as S

    def board(one, nxt, broke=()):
        mk = lambda r, songs: {"name": "x", "finders": {"today": {"of": 10, "right": r, "bar": r, "extra": 0, "songs": songs}}}  # noqa: E731
        songs = {f"s{i}": {"r": 1, "of": 1, "x": 0} for i in range(3)}
        for b in broke:
            songs[b] = {"r": 0, "of": 1, "x": 0}
        return {"markers": {"one": mk(one, songs), "next": mk(nxt, {})}}
    a = board(5, 5)
    assert S.gate(a, board(6, 5), "one")["ok"]
    g = S.gate(a, board(7, 4, broke=("s1",)), "one")
    assert not g["ok"] and g["down"] == ["next"] and g["broken"] == {"one": ["s1"]}
    assert not S.gate(a, board(5, 5), "one")["ok"]  # no better: stays out


def test_truths_from_answer_key_and_notebook_flags(tmp_path, monkeypatch):
    root, nb, E, S = setup(tmp_path, monkeypatch)
    a = write(root / "Motown" / "A - One - C.flac", song_audio(1))
    b = write(root / "Motown" / "B - Two - D.flac", song_audio(2))
    write(root / "Motown" / "C - Three - E.flac", song_audio(4))
    E.save_mark(a, drop=4.0, section=[32.0, 20.0], intro="none")
    nb.set_answer(a, {"drop": 4.0, "section": 20.0, "intro": "none", "intro_time": None, "pickup": None, "bpm": 120.0, "source": "touched"})
    E.save_mark(b, drop=2.0, parts=[{"b": 0.0, "name": "Verse"}], parts_by_andy=True)
    T = {t["rel"].split("/")[-1][:1]: t for t in S.truths()}
    assert set(T) == {"A", "B"}  # C: nothing set by hand
    assert T["A"]["next"] == 20.0 and S.wants(T["A"], "intro") and S.wants(T["A"], "tempo")
    assert S.wants(T["B"], "parts") and not S.wants(T["B"], "one")  # parts only: his One wasn't an answer
