"""The next test's picker (Andy 04:11 Dec 18, "Spread across your folders"): ~50 songs with stems, none of his set
songs, shared out evenly across the genre folders, with a mix of openings, feels and tempos inside each folder."""
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

os.environ.setdefault("STEMAPP_STATE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import testruns  # noqa: E402
import train  # noqa: E402


def _tray():
    rows = []
    sizes = {"Motown": 120, "Soul": 40, "Garage": 6, "Rock": 20, "Hip Hop": 15}
    for f, n in sizes.items():
        for i in range(n):
            rows.append({"rel": f"{f}/Album/{90 + i % 50}_Am Artist - Song {i}.flac", "st": "done", "pile": "easy", "beats_by": "md_beat_this",
                         "opening": ["full", "drums", "band"][i % 3], "feel": ["straight", "swung"][i % 2]})
    rows.append({"rel": "Motown/Album/100_Am Set - Song.flac", "st": "done", "reviewed": True})
    rows.append({"rel": "Motown/Album/100_Am Answered - Song.flac", "st": "done"})
    rows.append({"rel": "Soul/Album/100_Am No Stems - Song.flac", "st": "done"})
    rows.append({"rel": "Soul/Album/100_Am No Beat - Song.flac", "st": "done", "pile": "nobeat"})
    return rows


def _patch(monkeypatch):
    monkeypatch.setattr(E, "tray", _tray)
    monkeypatch.setattr(E, "answer_key", lambda *a, **k: {"Motown/Album/100_Am Answered - Song.flac": {}})
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path("/x") / r)
    monkeypatch.setattr(E, "song_status", lambda p: "" if "No Stems" in str(p) else "stems ready")
    monkeypatch.setattr(train, "_read", lambda: {"songs": {}})
    monkeypatch.setattr(testruns, "_read", lambda: {"runs": [{"id": 1, "rels": ["Rock/Album/90_Am Artist - Song 0.flac"]}]})


def test_fifty_spread_across_folders(monkeypatch):
    _patch(monkeypatch)
    got = testruns.pick()
    assert len(got) == 50 == testruns.RUN_SIZE
    by = Counter(testruns.folder_of(r) for r in got)
    assert by["Garage"] == 6  # a small folder gives all it has
    assert max(by.values()) - min(v for f, v in by.items() if f != "Garage") <= 1  # the rest share evenly
    assert len(set(got)) == 50


def test_never_set_answered_stemless_nobeat_or_taken(monkeypatch):
    _patch(monkeypatch)
    got = set(testruns.pick(500))
    for bad in ("Set - Song", "Answered - Song", "No Stems", "No Beat", "Rock/Album/90_Am Artist - Song 0.flac"):
        assert not any(bad in r for r in got), bad


def test_mix_inside_a_folder(monkeypatch):
    _patch(monkeypatch)
    got = [r for r in testruns.pick() if r.startswith("Motown/")]
    rows = {x["rel"]: x for x in _tray()}
    kinds = {(rows[r]["opening"], rows[r]["feel"]) for r in got}
    assert len(kinds) >= 4  # openings x feels are mixed, not one kind


def test_old_runs_get_names_and_rename(monkeypatch, tmp_path):
    """Andy 04:28-04:30 Dec 18: each test is named after what it is for, with a one-line overview, and can be renamed."""
    monkeypatch.setattr(testruns, "FILE", tmp_path / "test-runs.json")
    testruns._write({"runs": [{"id": 1, "name": "Test Mixed 4", "rels": []}, {"id": 2, "name": "Test run 2", "rels": []}]})
    d = testruns._read()
    assert testruns._name_old(d)
    assert d["runs"][0]["name"] == "Test Mixed 4" and d["runs"][0]["for"] == testruns.SEED_FOR
    assert d["runs"][1]["name"] == testruns.AI_NAME and d["runs"][1]["for"] == testruns.AI_FOR
    assert not testruns._name_old(d)  # once only
    assert testruns._free_name(d, testruns.AI_NAME) == testruns.AI_NAME + " 2"
    testruns._write(d)
    monkeypatch.setattr(testruns, "view", lambda: testruns._read())
    out = testruns.rename_run(2, "  Bar 1 +   parts ")
    assert out["runs"][1]["name"] == "Bar 1 + parts" and out["runs"][1]["for"] == testruns.AI_FOR


def test_checked_songs_left_out_and_new_test_scans(monkeypatch):
    """Andy 03:03 Dec 20 "New test": 25 fresh songs, none he checked, rescanned at once so Scan keeps its beat guesses."""
    _patch(monkeypatch)
    chk = "Motown/Album/90_Am Artist - Song 0.flac"
    monkeypatch.setattr(train, "_read", lambda: {"songs": {chk: {"checked": [0, 7]}}})
    assert chk not in testruns.pick(200)
    store = {"runs": []}
    monkeypatch.setattr(testruns, "_read", lambda: store)
    monkeypatch.setattr(testruns, "_write", lambda d: None)
    monkeypatch.setattr(testruns, "_tag", lambda rels, rid: None)
    monkeypatch.setattr(testruns, "view", lambda: {"ok": 1})
    got = {}
    monkeypatch.setattr(E, "start_batch", lambda a, only, rescan: got.update(only=only, rescan=rescan))
    testruns.next_run(25, testruns.BEATS_NAME, testruns.BEATS_FOR, scan=True)
    run = store["runs"][-1]
    assert run["name"] == "Beats + Bar 1 test" and len(run["rels"]) == 25
    assert got == {"only": run["rels"], "rescan": True}


def test_songs_whose_grid_cant_line_up_are_skipped(monkeypatch):
    """Andy 17:59 Dec 20: "skip songs that grids dont line up" (stems shorter than the song)."""
    _patch(monkeypatch)
    bad = "Soul/Album/90_Am Artist - Song 0.flac"
    rows = _tray()
    for x in rows:
        if x["rel"] == bad:
            x["flags"] = ["drm stem is 3.20 s shorter than the song (trimmed?): its grid won't line up"]
    monkeypatch.setattr(E, "tray", lambda: rows)
    assert bad not in testruns.pick(200)
    store = {"runs": [{"id": 3, "rels": [bad, "Soul/Album/91_Am Artist - Song 1.flac"]}]}
    monkeypatch.setattr(testruns, "_read", lambda: store)
    monkeypatch.setattr(testruns, "_write", lambda d: None)
    t = {"songs": {bad: {"test": 3}}}
    monkeypatch.setattr(train, "_read", lambda: t)
    monkeypatch.setattr(train, "_write", lambda d: None)
    assert testruns.drop_misfits() == [bad]
    assert store["runs"][0]["rels"] == ["Soul/Album/91_Am Artist - Song 1.flac"] and "test" not in t["songs"][bad]


def test_a_rescanned_test_takes_songs_not_yet_heard_by_md(monkeypatch):
    """Andy 09:23 Dec 21 ("should we add some more to the check?"): only the test songs were md-tracked, so a new test
    that is rescanned straight away (md_beat_this re-tracks it) picks from every unset song."""
    _patch(monkeypatch)
    rows = [{**x, "beats_by": "beat_this"} for x in _tray()]
    monkeypatch.setattr(E, "tray", lambda: rows)
    store = {"runs": []}
    monkeypatch.setattr(testruns, "_read", lambda: store)
    monkeypatch.setattr(testruns, "_write", lambda d: None)
    monkeypatch.setattr(testruns, "_tag", lambda rels, rid: None)
    monkeypatch.setattr(testruns, "view", lambda: {"ok": 1})
    monkeypatch.setattr(E, "start_batch", lambda a, only, rescan: None)
    assert testruns.pick(25) == []
    testruns.next_run(25, "Next", "x", scan=True)
    assert len(store["runs"][-1]["rels"]) == 25


def test_intro_pick_only_songs_with_an_intro_before_scans_bar1(monkeypatch):
    """Andy 00:51 UTC Dec 27: "a check test for songs the scan thinks are intros": more than 4 beats (a pickup) of music
    before Scan's Bar 1, still spread across the folders."""
    _patch(monkeypatch)
    lead = lambda x, logs=None: 12.0 if int(x["rel"].rsplit(" ", 1)[1].split(".")[0]) % 3 == 0 else 3.0  # noqa: E731
    monkeypatch.setattr(testruns, "intro_lead", lead)
    got = testruns.pick(kind="intro")
    assert got and all(int(r.rsplit(" ", 1)[1].split(".")[0]) % 3 == 0 for r in got)
    assert len({testruns.folder_of(r) for r in got}) == 5
    assert len(testruns.pick()) == 50  # the plain add is unchanged


def test_intro_lead_from_scans_guess(monkeypatch, tmp_path):
    import numpy as np
    song = tmp_path / "F" / "a.flac"
    monkeypatch.setattr(E, "rel_to_path", lambda r: song)
    monkeypatch.setattr(E, "mark_of", lambda p: {"drop": 10.0})
    monkeypatch.setattr(E, "stem_path", lambda p, t: tmp_path / f"a ({t}).flac" if t != "vox" else None)
    monkeypatch.setattr(E, "_read", lambda f, d: [{"stem": "a (ton).flac", "first_sound": 2.0}, {"stem": "a (drm).flac", "first_sound": 10.0}])

    class NB:
        @staticmethod
        def grid(p):
            return np.arange(0, 60) * 0.5, np.arange(0, 60, 4) * 0.5, ""
    monkeypatch.setattr(E, "_nb", lambda: NB)
    monkeypatch.setattr(E, "_aps", lambda: type("A", (), {"undo_dir": staticmethod(lambda d: tmp_path)}))
    assert testruns.intro_lead({"rel": "F/a.flac"}) == 16.0  # 8 s at 0.5 s a beat: 4 bars of Tonal before Bar 1
    monkeypatch.setattr(E, "mark_of", lambda p: {"drop": 10.0, "confirmed": True})
    assert testruns.intro_lead({"rel": "F/a.flac"}) is None  # set songs: his, not Scan's
