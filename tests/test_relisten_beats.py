"""Songs with an old beat list are heard again (Andy "fix the beats", Dec 29 2026): only the beat list changes."""
import json

import numpy as np
import pytest
from test_stem_warps import lib  # noqa: F401  (puts app/ and tools/ on the path)
import relisten_beats as RB  # noqa: E402

OLD = [0.5 * i for i in range(80)]
NEW = [0.02 + 0.52 * i for i in range(77)]


@pytest.fixture
def heard(lib, tmp_path, monkeypatch):  # noqa: F811
    E, song = lib
    E.store_beats(song, OLD, OLD[::4], "tempo ok")
    E.store_beats(song, [x + 0.01 for x in OLD], OLD[::4], "re-tracked from your 1.1.1")
    E.save_mark(song, drop=2.6, section=[16, 10.5], locked=True, parts=[{"b": 0, "name": "Verse", "by": "andy"}], parts_by_andy=True)
    monkeypatch.setattr(E, "track_beats", lambda s: (np.array(NEW), np.array(NEW[::4]), "tempo ok (115)", "md_beat_this run1"))
    monkeypatch.setattr(E, "fill_half", lambda s, b, d, n: (b, d, n))
    monkeypatch.setattr(E, "heard", lambda rel: {"beats": list(E.beats_for(E.rel_to_path(rel))[0])})
    rel, out = E.path_to_rel(song), tmp_path / "out"
    before = E._nb()._doc_file(E._nb().id_of(song)).read_text()
    RB.hear_all(out, [rel], say=lambda s: None)
    r = json.loads(next(out.glob("*.json")).read_text())
    assert "new" in r, r
    assert E._nb()._doc_file(E._nb().id_of(song)).read_text() == before  # hearing writes nothing
    return E, song, rel, out, r


def test_both_lists_are_measured(heard):
    *_, r = heard
    assert r["info_old"]["beats"][1] == pytest.approx(0.51) and r["info_new"]["beats"][1] == pytest.approx(0.54)


def test_swap_changes_only_the_beats(heard):
    E, song, rel, out, _ = heard
    m, w = E.mark_of(song), E.read_asd(song)["markers"]
    assert RB.swap(out, [rel], False) == [rel] and E._nb().grid_model(song) is None  # dry
    assert RB.swap(out, [rel], True) == [rel]
    nb = E._nb()
    assert nb.grid(song)[0][3] == pytest.approx(NEW[3], abs=1e-4) and nb.grid_model(song) == "md_beat_this run1"
    assert nb.first_grid(song)[0][3] == pytest.approx(NEW[3], abs=1e-4)  # a regrid starts from the new list too
    n = E.mark_of(song)
    assert E.read_asd(song)["markers"] == w and n["parts"] == m["parts"] and n["locked"] and n["drop"] == m["drop"]
    assert n["section"][1] == m["section"][1]
    assert RB.undo(out, write=True) == [rel]
    assert nb.grid(song)[0][3] == pytest.approx(OLD[3] + 0.01) and E.mark_of(song)["section"] == m["section"]
    assert nb.first_grid(song)[0][3] == pytest.approx(OLD[3])


def test_a_song_he_changed_meanwhile_is_left_alone(heard):
    E, song, rel, out, _ = heard
    E.save_mark(song, drop=3.1)
    assert RB.swap(out, [rel], True) == [] and E._nb().grid_model(song) is None


def test_the_tempo_he_set_is_kept(heard):
    E, song, *_ = heard
    b, d, note = RB.his_tempo(song, "tempo x2 by Andy (230.77; was tempo ok)", NEW, NEW[::4], "tempo ok", 2.62)
    assert 60 / np.median(np.diff(b)) == pytest.approx(230.77, rel=0.01) and E.andy_tempo(note) == 230.77
