"""Andy Dec 19, thread "Simplify the Beats and Bar 1 check": every check and every fix gives Scan data to learn from.
- Scan keeps its tempo / feel / warp-marker guesses; Beats is right only if none needed a fix (half/double = wrong).
- A fix made anywhere counts for the step it changed; No beat counts too.
- Teach Scan never redoes a song whose Beats or Bar 1 he checked or fixed (set or not).
- Bar 1 lessons judge the groove finder on his bar lines (Bar 1 = the first music bar, counted back in whole bars)."""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

os.environ.setdefault("STEMAPP_STATE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import bakeoff as B  # noqa: E402
import earn  # noqa: E402
import engine as E  # noqa: E402
import learner as L  # noqa: E402
import train as T  # noqa: E402


def test_beats_right_rules():
    g = {"tempo": 98.0, "feel": "straight"}
    assert earn.beats_right(g, {}, {"tempo": 98.0, "feel": "straight"}) is True
    assert earn.beats_right(g, {}, {"tempo": 49.0, "feel": "straight"}) is False  # half = wrong (card 23:54)
    assert earn.beats_right(g, {}, {"tempo": 98.0, "feel": "swung"}) is False
    assert earn.beats_right(g, {}, {"tempo": 96.0, "feel": "straight"}) is True  # within 3% (Dec 21 09:3x)
    assert earn.beats_right(g, {}, {"tempo": 94.0, "feel": "straight"}) is False
    assert earn.beats_right(g, {"my_markers": [12.3]}, {"tempo": 98.0, "feel": "straight"}) is True  # Dec 21: his hand markers no longer count against Scan
    assert earn.beats_right({"feel": "nobeat"}, {}, {"feel": "nobeat"}) is True
    assert earn.beats_right({"drop": 1.0}, {}, {"tempo": 98.0}) is None  # scanned before guesses were kept: not scored


def _store(monkeypatch):
    d = {"songs": {}}
    monkeypatch.setattr(T, "_read", lambda: d)
    monkeypatch.setattr(T, "_write", lambda x: None)
    return d


def test_fix_anywhere_counts_for_its_step(monkeypatch):
    _store(monkeypatch)
    marks = {"a": {"drop": 1.0, "my_markers": []}}
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path(r))
    monkeypatch.setattr(E, "mark_of", lambda p: dict(marks[str(p)]))
    m0 = dict(marks["a"])
    E._fixed_steps("a", {"tempo": 65}, m0)
    assert T.checked_steps() == {"a": {0}}  # a tempo is a Beats answer only
    marks["a"] = {"drop": 2.5, "my_markers": []}
    E._fixed_steps("a", {"drop": 2.5, "regrid": True}, m0)
    assert T.checked_steps()["a"] == {0, 7}
    _store(monkeypatch)
    marks["a"] = {"drop": 1.0, "my_markers": [30.1]}
    E._fixed_steps("a", {"markers": [[0, 1.0], [40, 30.1]]}, {"drop": 1.0, "my_markers": []})
    assert T.checked_steps() == {"a": {0}}  # a hint marker = Beats; Bar 1 didn't move, so it teaches nothing about Bar 1
    _store(monkeypatch)
    marks["a"] = {"drop": 1.0, "my_markers": []}
    E._fixed_steps("a", {"drop": 1.0, "parts": []}, {"drop": 1.0, "my_markers": []})  # a save that changed neither
    assert T.checked_steps() == {}


def test_score_counts_beats_on_checked_unset_songs(monkeypatch):
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path(r))
    monkeypatch.setattr(E, "mark_of", lambda p: {"drop": 1.0, "app_guess": {"drop": 1.0, "tempo": 98.0, "feel": "straight"}})
    monkeypatch.setattr(earn, "beats_now", lambda s, m=None: {"tempo": 98.0, "feel": "straight"})
    sc = T.score({"a": {"done": [True] + [False] * 7, "checked": [0]}})
    assert sc["beats"] == [1, 1] and sc["one"] == [0, 0]  # only Beats was checked: Bar 1 not scored
    monkeypatch.setattr(earn, "beats_now", lambda s, m=None: {"tempo": 65.0, "feel": "straight"})
    sc = T.score({"a": {"done": [True] + [False] * 6 + [True], "checked": [0, 7]}})
    assert sc["beats"] == [0, 1] and sc["one"] == [1, 1]


def test_teach_never_redoes_checked_songs(monkeypatch):
    monkeypatch.setattr(E, "mark_of", lambda p: {"drop": 1.0})
    s = Path(__file__)  # any file that exists
    ck = {"a": {0, 7}, "b": {0}, "c": {2}}
    assert not L._free(s, "a", 7, ck)
    assert not L._free(s, "b", 7, ck)  # a regridded song keeps its Bar 1
    assert L._free(s, "c", 7, ck)  # only Parts checked: Bar 1 may still be redone
    assert not L._free(s, "c", 2, ck)
    assert L._free(s, "d", 7, ck)
    monkeypatch.setattr(E, "rel_to_path", lambda r: s)
    monkeypatch.setattr(T, "checked_steps", lambda: ck)
    monkeypatch.setattr(B, "song_data", lambda r: (_ for _ in ()).throw(AssertionError("must not re-decide")))
    assert B.redecide("a") is False


def test_bar1_lesson_judges_bar_lines():
    b = np.arange(0, 60, 0.5)  # 120 BPM, 2 s bars
    x = {"b": b, "n": 4}
    assert abs(B._bar_off(x, 9.0, 1.0)) < 1e-9  # the groove 4 bars after his Bar 1: right
    assert abs(B._bar_off(x, 9.5, 1.0) - 0.5) < 1e-9  # a beat off: wrong
    assert abs(B._bar_off(x, -1.0, 1.0) + 2.0) < 1e-9  # before his Bar 1: still wrong


def test_nobeat_candidate_learns_from_his_answers(monkeypatch):
    songs = {f"y{i}": ("nobeat", 0.55) for i in range(3)} | {f"n{i}": ("straight", 0.7 + i * 0.01) for i in range(3)}
    songs |= {f"k{i}": ("straight", 0.9) for i in range(3)}
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path(r))
    monkeypatch.setattr(E, "mark_of", lambda p: {"feel": songs[str(p)][0]})
    monkeypatch.setattr(E, "beats_for", lambda s: (np.arange(0, 200, 0.5), None, None))
    monkeypatch.setattr(E, "tray_row", lambda r, d=None: {"count_health": {"steady": songs[r][1]}})
    monkeypatch.setattr(E, "stem_path", lambda s, k: None)  # no drum stems
    monkeypatch.setattr(L, "extra", lambda: {})
    r = L._nobeat_candidate({k: {0} for k in songs}, progress=lambda *a: None)
    assert r and r["verdict"] == "helping" and r["fit"][1] == len(songs)
    assert 0.55 < r["all"]["nobeat"]["steady"] <= 0.7


def test_teach_scan_counts_new_checks(monkeypatch):
    """Andy 02:14 Dec 20: Teach Scan was grey after 24 checks (old confirm count 142 > 47 checked songs)."""
    d = _store(monkeypatch)
    d["songs"] = {"a": {"checked": [0, 7], "at": 2000.0}, "b": {"checked": [0, 7], "at": 500.0}, "c": {"done": [True], "at": 3000.0}}
    monkeypatch.setattr(L, "lessons", lambda: [{"at": "1970-01-01 00:16:40"}])  # ~1000 s (local time)
    monkeypatch.setattr(L.time, "mktime", lambda t: 1000.0)
    assert L.due() == 1
    monkeypatch.setattr(L, "lessons", lambda: [])
    assert L.due() == 2


def test_held_songs_teach_nothing_but_stay_protected(monkeypatch):
    """Andy 02:20 Dec 20: leave out the songs that gave him trouble; Teach Scan must still never redo them."""
    d = _store(monkeypatch)
    d["songs"] = {"a": {"checked": [0, 7], "at": 2000.0}, "b": {"checked": [0, 7], "at": 2000.0, "no_teach": True}}
    monkeypatch.setattr(L, "lessons", lambda: [])
    assert L._held() == {"b"}
    assert L.due() == 1
    assert set(L._checked()) == {"a", "b"}  # still checked: _free keeps Teach Scan's redo off it
