"""Whose part is it, from each part alone (Dec 22 architecture review idea 2, app/partowner.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import partowner as PO  # noqa: E402
from test_onaudio_save import _fake_warp  # noqa: E402
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_old_answers_without_by_are_all_his():
    m = {"parts_by_andy": True, "parts": [{"b": 0, "name": "Verse"}, {"b": 16, "name": "Chorus"}]}
    assert [p["by"] for p in PO.stamped(m)["parts"]] == ["andy", "andy"]
    assert PO.stamped({"parts": [{"b": 0, "name": "Verse"}]}) == {"parts": [{"b": 0, "name": "Verse"}]}  # Scan's
    mixed = {"parts_by_andy": True, "parts": [{"b": 0, "name": "Verse", "by": "andy"}, {"b": 16, "name": "Chorus"}]}
    assert PO.stamped(mixed) is mixed  # parts that say whose they are are left as they are


def test_song_flag_is_made_from_the_parts():
    scan = [{"b": 0, "name": "Verse", "src": "songformer"}]
    assert PO.save_fields(scan, {})["parts_by_andy"] is False  # Scan's parts that only moved stay Scan's
    assert PO.save_fields(scan + [{"b": 16, "name": "Chorus", "by": "andy"}], {})["parts_by_andy"] is True
    assert PO.save_fields(scan, {}, mine=True)["parts_by_andy"] is True  # he only removed a part
    assert PO.save_fields(scan, {"parts_by_andy": True, "parts": scan})["parts_by_andy"] is True  # stays his song


def test_part_he_named_then_moved_with_bar1_is_saved_as_his(tmp_path, monkeypatch):
    """The bug: the page sent "parts_follow" on a Bar 1 drag because the SONG had no parts of his yet, so the part he
    had just named (unsaved) was saved as Scan's guess."""
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    rel = "Motown/Am - 100 - Artist - Song.flac"
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    store = _fake_warp(E, monkeypatch, s, [[-4, 0.4], [0, 2.4], [32, 21.6]])
    E.save_mark(s, drop=2.4, parts=[{"b": 0, "name": "Verse", "src": "songformer"}, {"b": 8, "name": "Chorus", "src": "songformer"}],
                parts_by_andy=False, parts_kept=True)
    E.save_song(rel, {"drop": 4.8, "markers": [[b - 4, t] for b, t in store["mk"]],
                      "parts": [{"b": -4, "name": "Verse", "src": "songformer", "t": 2.4},
                                {"b": 4, "name": "Bridge", "by": "andy", "t": 7.2}]})
    assert E.song_parts(rel)["by"] == "andy"
    assert [p.get("by") for p in E.mark_of(s)["parts"]] == [None, "andy"]


def test_a_set_song_keeps_the_parts_it_was_set_with(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    import songformer as SF
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    monkeypatch.setattr(SF, "parts_for", lambda *a, **k: [{"b": 0, "name": "Chorus", "src": "songformer"}])
    rel = "Motown/Am - 100 - Artist - Song.flac"
    E.save_mark(s, drop=1.0, parts=[{"b": 0, "name": "Verse"}, {"b": 32, "name": "Verse"}], parts_by_andy=False)
    assert [p["name"] for p in E.song_parts(rel)["parts"]] == ["Chorus"]  # not set: Scan's newest guess
    E.save_mark(s, confirmed=True)
    assert [p["name"] for p in E.song_parts(rel)["parts"]] == ["Verse", "Verse"]
