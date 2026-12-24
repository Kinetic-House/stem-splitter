"""Andy's pipeline grill Dec 23: Problem marks only for must-fix (23:24); tempo changes and beats off the drums are
notes on the warp % line; his own "Flag as…" flags are lessons, and "Check later" goes on a list (23:46)."""
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_delete_song import _world  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_only_must_fix_flags_are_problem_marks():
    import engine as E
    probs, notes = E.split_flags(["key: Keysh unsure (0.41)", "tempo: tempo jump: the beat changes from 0.50 s to 0.45 s apart at 63 s",
                                  "beats off the drums by 24 ms", "drm low", "ton stem can't be read", "vox stem missing"])
    assert probs == ["key: Keysh unsure (0.41)", "ton stem can't be read", "vox stem missing"]
    assert len(notes) == 3
    assert E.note_at(notes[0]) == {"what": "Tempo change", "t": 63.0, "why": notes[0]}
    assert E.note_at(notes[1])["what"] == "Beats off drums 24 ms" and E.note_at(notes[1])["t"] is None
    assert E.note_at(notes[2])["what"] == "Drums quiet"


def test_old_rows_lose_their_non_must_fix_problem_marks(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    E._write(E.STATE / "tray.json", [
        {"rel": "a", "st": "done", "pile": "hard", "flags": ["beats off the drums by 22 ms"], "pile_why": ["beats off the drums by 22 ms"]},
        {"rel": "b", "st": "done", "pile": "hard", "flags": ["key: unsure", "tempo: tempo mismatch: 90 vs name 180"], "pile_why": ["key: unsure", "tempo: tempo mismatch: 90 vs name 180"]}])
    a, b = E.tray()
    assert a["pile"] == "easy" and a["flags"] == [] and a["notes"] == ["beats off the drums by 22 ms"]
    assert b["pile"] == "hard" and b["flags"] == ["key: unsure"] and b["pile_why"] == ["key: unsure"]


def test_flag_as_keeps_a_lesson_and_check_later_lists_the_song(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    import flags as F
    song = write(root / "Motown" / "A - Song - C.flac", song_audio(1))
    rel = E.path_to_rel(song)
    F.add(rel, 12.5, 4.0, "Long intro")
    F.add(rel, 30.0, 32.0, "Check later")
    got = E.mark_of(song)["andy_flags"]
    assert [(f["t0"], f["t1"], f["kind"]) for f in got] == [(4.0, 12.5, "Long intro"), (30.0, 32.0, "Check later")]
    assert [x["rel"] for x in F.check_later()] == [rel]
    F.remove(rel, 1)
    assert F.check_later() == [] and len(E.mark_of(song)["andy_flags"]) == 1
    lines = [json.loads(x) for x in (E.STATE / "lessons" / "flag-as.jsonl").read_text().splitlines()]
    assert [x["kind"] for x in lines] == ["Long intro", "Check later", "Check later"] and "removed" in lines[-1]
    assert E.song_info(rel)["andy_flags"][0]["kind"] == "Long intro"
