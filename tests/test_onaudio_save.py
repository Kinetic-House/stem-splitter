"""Through a real save: dragging Bar 1 keeps his typed part chords and stem bar starts on their audio (Dec 22)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def _fake_warp(E, monkeypatch, s, markers):
    """The .asd writer is a Mac tool: keep the warp markers in memory instead."""
    store = {"mk": markers}
    s.with_name(s.name + ".asd").write_bytes(b"x")
    monkeypatch.setattr(E, "read_asd", lambda a: {"markers": [list(m) for m in store["mk"]]} if a == s else None)

    class FP:
        @staticmethod
        def write_one(song, mk, *a, **k):
            store["mk"] = sorted([list(m) for m in mk])
    monkeypatch.setattr(E, "_fp", lambda: FP)
    for name in ("clips", "find_after_confirm", "_ledger_mark", "pin_marks"):
        monkeypatch.setattr(E, name, lambda *a, **k: None)
    monkeypatch.setattr(E, "ful_range", lambda song, mk: (0.0, 60.0))
    monkeypatch.setattr(E, "clip_settings", lambda *a, **k: {})
    import bar1
    monkeypatch.setattr(bar1, "place", lambda mk, files, by_hand=False: mk)
    monkeypatch.setattr(bar1, "files", lambda song: [])
    return store


def test_bar1_drag_keeps_chords_and_stem_bar_starts(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    rel = "Motown/Am - 100 - Artist - Song.flac"
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    store = _fake_warp(E, monkeypatch, s, [[-4, 0.4], [0, 2.4], [32, 21.6]])  # 0.6 s a beat, Bar 1 at 2.4 s
    E.save_mark(s, drop=2.4, parts=[{"b": 0, "name": "Verse", "by": "andy"}, {"b": 8, "name": "Chorus", "by": "andy"}],
                parts_by_andy=True, part_chords={"8": "F G C"}, lane_cuts={"drm": [{"b": 8, "n": "Funk A", "by": "andy"}]})
    # the page drags Bar 1 one bar later (4.8 s): the markers count from there, the parts go by their time
    E.save_song(rel, {"drop": 4.8, "markers": [[b - 4, t] for b, t in store["mk"]],
                      "parts": [{"b": -4, "name": "Verse", "by": "andy", "t": 2.4}, {"b": 4, "name": "Chorus", "by": "andy", "t": 7.2}]})
    m = E.mark_of(s)
    assert [(p["name"], p["b"]) for p in m["parts"]] == [("Verse", -4), ("Chorus", 4)]
    assert m["part_chords"] == {"4": "F G C"}
    assert m["lane_cuts"]["drm"][0]["b"] == 4
