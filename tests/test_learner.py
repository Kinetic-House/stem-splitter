"""One learner (ADR 0089): one store seeded from everything learned so far, verdicts from the scoreboard gate,
lessons redo only unconfirmed unlocked songs and can be undone, the padlock is Confirm, a song's history."""
import importlib
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_notebook import song_audio, write  # noqa: E402


def setup(tmp_path, monkeypatch):
    root = tmp_path / "Music Stems"
    (root / "Motown").mkdir(parents=True)
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setenv("STEMAPP_ROOT", str(root))
    monkeypatch.setenv("STEMAPP_STATE", str(state))
    monkeypatch.delenv("STEMAPP_NOTEBOOKS", raising=False)
    import notebook
    importlib.reload(notebook)
    import engine as E
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "STATE", state)
    import learner as L
    monkeypatch.setattr(L, "STORE", state / "learned.json")
    monkeypatch.setattr(L, "DIR", state / "learner")
    return root, notebook, E, L


DROP_A = {"kick_on": 0.4, "p_bass": 0.2}
DROP_Q = {"kick_on": 0.4, "p_bass": 0.4}


def test_seed_keeps_everything_learned_so_far(tmp_path, monkeypatch):
    root, nb, E, L = setup(tmp_path, monkeypatch)
    E._write(E.STATE / "settings.json", {
        "typeLearned": {"band": {"drop": DROP_A}},
        "tunings": {"Folder: Motown": {"settings": {"typeLearned": {"quiet": {"drop": DROP_Q}, "band": {"drop": {"kick_on": 9}}}}}},
        "tuning": {"section_w": {"on": 1, "w": {"singer": 2.0}}}})
    k = L.kinds()
    assert k["band"]["drop"] == DROP_A  # the app-wide lesson wins over a folder's different one
    assert k["quiet"]["drop"] == DROP_Q  # a folder's lesson now counts for the whole library
    assert L.extra()["section_w"]["w"]["singer"] == 2.0
    assert (L.DIR / "settings-before-one-learner.json").exists()  # the old settings kept as a backup
    # every folder reads the same: engine.learned_for and tuning.current go through the store
    s = write(root / "Motown" / "Al Green - Love and Happiness - G#m.flac", song_audio(1))
    assert E.learned_for(s)["quiet"]["drop"] == DROP_Q
    import tuning
    assert tuning.current(s)["section_w"]["w"]["singer"] == 2.0
    with L.trying({"quiet": {"drop": {"kick_on": 0.1}}}, {}):  # a lesson scores other numbers without saving them
        assert E.learned_for(s)["quiet"]["drop"] == {"kick_on": 0.1}
        assert "section_w" not in tuning.current(s)
    assert E.learned_for(s)["quiet"]["drop"] == DROP_Q


def test_verdicts_follow_the_gate():
    import learner as L
    g = {"ok": True, "down": [], "before": {"one": 23}, "after": {"one": 25}}
    assert L._verdict(g, "one") == "helping"
    assert L._verdict({"ok": False, "down": ["next"], "before": {"one": 23, "next": 19}, "after": {"one": 25, "next": 18}}, "one") == "worse"
    assert L._verdict({"ok": False, "down": [], "before": {"one": 23}, "after": {"one": 23}}, "one") == "neutral"
    assert L._verdict({"ok": False, "down": [], "before": {"one": 23}, "after": {"one": 22}}, "one") == "worse"


def test_padlock_is_confirm(tmp_path, monkeypatch):
    root, nb, E, L = setup(tmp_path, monkeypatch)
    s = write(root / "Motown" / "Al Green - Love and Happiness - G#m.flac", song_audio(1))
    rel = E.path_to_rel(s)
    E.save_mark(s, drop=1.0)
    E.set_lock(rel, True)
    m = E.mark_of(s)
    assert m["locked"] and m["confirmed"]
    assert rel in E.answer_key()  # a closed padlock is one of his answers
    E.set_lock(rel, False)
    m = E.mark_of(s)
    assert not m["locked"] and not m["confirmed"]  # open = not confirmed until Confirm again


def test_history_version_and_use_it(tmp_path, monkeypatch):
    root, nb, E, L = setup(tmp_path, monkeypatch)
    s = write(root / "Motown" / "Al Green - Love and Happiness - G#m.flac", song_audio(1))
    rel = E.path_to_rel(s)
    E.save_mark(s, drop=1.0)
    E.save_mark(s, section=[16, 9.0])
    E._WHO.v = "learner"
    E.save_mark(s, drop=2.0, relearned=1)
    E._WHO.v = "app"
    H = E.song_history(rel)
    assert H["rows"][0]["by"] == "learner" and "The One" in H["rows"][0]["what"]
    first = H["rows"][-1]["i"]
    V = E.song_version(rel, first)
    assert V["mark"]["drop"] == 1.0 and "section" not in V["mark"]
    assert E.mark_of(s)["drop"] == 2.0  # looking writes nothing
    E.song_use_version(rel, first)
    m = E.mark_of(s)
    assert m["drop"] == 1.0 and "section" not in m
    assert E.song_history(rel)["rows"][0]["i"] > H["now"]  # the later changes stay in the history


def test_undo_lesson_puts_songs_back_unless_he_touched_them(tmp_path, monkeypatch):
    root, nb, E, L = setup(tmp_path, monkeypatch)
    a = write(root / "Motown" / "A - One - C.flac", song_audio(1))
    b = write(root / "Motown" / "B - Two - C.flac", song_audio(2))
    for s in (a, b):
        E.save_mark(s, section=[16, 9.0])
    L.load()
    lesson = {"id": 1, "at": "x", "confirms": 0, "results": [], "use": ["next"], "applied": "x",
              "was": {"kinds": {}, "all": {}},
              "changes": [{"rel": E.path_to_rel(a), "marker": "next", "pos": nb.position(a)},
                          {"rel": E.path_to_rel(b), "marker": "next", "pos": nb.position(b)}]}
    L.set_extra("section_w", {"on": 1, "w": {"singer": 4.0}})
    for s in (a, b):  # what the lesson did
        E._WHO.v = "learner"
        E.save_mark(s, section=[24, 13.0], relearned=1)
    E._WHO.v = "andy"
    E.save_mark(b, section=[32, 17.0])  # he moved b's afterwards: it stays as he made it
    E._WHO.v = "app"
    L.DIR.mkdir(parents=True, exist_ok=True)
    (L.DIR / "lesson-1.json").write_text(json.dumps(lesson))
    r = L.undo(1)
    assert r == {"back": 1, "left": 1}
    assert E.mark_of(a)["section"] == [16, 9.0] and "relearned" not in E.mark_of(a)
    assert E.mark_of(b)["section"] == [32, 17.0]
    assert "section_w" not in L.extra()  # the learned numbers went back too
    assert L.lessons()[0]["undone"]


def test_old_folder_lessons_are_not_offered(tmp_path, monkeypatch):
    """A fill / The One lesson saved per folder before the one learner is never shown as Fix similar or used."""
    root, nb, E, L = setup(tmp_path, monkeypatch)
    import questions as Q
    monkeypatch.setattr(Q, "QFILE", E.STATE / "questions.json")
    old = {"status": "result", "result": {"changes": [{"rel": "Motown/a.flac", "old": None, "new": 3.0}]}}
    Q._save({"Motown": {Q.REGION_TK: dict(old, regions=5), "fill:drop": dict(old, answers={}),
                        "cold:tempo": dict(old, answers={})}})
    monkeypatch.setattr(E, "tray", lambda: [])
    st = Q.state("Motown")
    assert Q.REGION_TK not in st["types"]
    assert st["types"]["fill:drop"]["status"] == "asking" and st["types"]["fill:drop"]["result"] is None
    assert st["fix"] == "cold:tempo"  # tempo/meter/restart lessons still work per folder
    assert "error" in Q.use("Motown", Q.REGION_TK) and "error" in Q.use("Motown", "fill:drop")
