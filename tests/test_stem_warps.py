"""The full song's warp drives every stem, also after the song was filed into another folder (Speed of Life, Dec 29 2026).
Real files through the app's own step; only the Live file format is stood in for (tools/ui_smoke/fake_asdtool.py)."""
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tests"), str(R / "tools")]
import stem_warps as SW  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402
from test_silent_stems_deleted import _world  # noqa: E402

OLD = [[-4, 0.5], [0, 2.5], [40, 22.5]]
NEW = [[-4, 0.5], [0, 2.5], [16, 10.6], [40, 22.5]]


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_UNDO", str(tmp_path / "undo"))
    root, E, *_ = _world(tmp_path, monkeypatch)
    fp, aps = E._fp(), E._aps()
    monkeypatch.setattr(aps, "STATE", tmp_path / "undo")
    monkeypatch.setattr(aps, "_WRITTEN", {"of": None, "shas": set()})
    fake = tmp_path / "asdtool"
    fake.write_text(f"#!{sys.executable}\n" + (R / "tools/ui_smoke/fake_asdtool.py").read_text().split("\n", 1)[1])
    fake.chmod(0o755)
    monkeypatch.setattr(fp, "ASDTOOL", str(fake))
    monkeypatch.setattr(aps, "stem_first_sound", lambda *a, **k: 1.0)
    a = root / "Motown" / "Old place" / "A - Song.flac"
    write(a, song_audio(1))
    E.stems_dir(a).mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(("drm", "ton", "vox")):
        write(E.stems_dir(a) / f"{E.base_name(a)} ({t}).flac", song_audio(2 + i))
    full(E, a, OLD)
    E.clips(a, {})
    b = root / "Rock" / "New place"
    shutil.move(a.parent, b)  # filed: the ledger stays behind under the old folder
    song = b / a.name
    monkeypatch.setattr(aps, "_WRITTEN", {"of": None, "shas": set()})  # the app was restarted since
    E._save_tray([{"rel": E.path_to_rel(song), "name": song.name, "st": "done", "flags": [], "steps": {}}])
    return E, song


def full(E, song, mk):
    E._fp().write_one(song, mk, "ComplexPro", 0.0, mk[-1][0])
    old(E.read_asd, song)


def old(read, f):  # read_asd remembers a file by size and time
    os.utime(SW.asd(f), ns=(1, SW.asd(f).stat().st_mtime_ns + 10**7))


def warps(E, song):
    return {t: json.loads(SW.asd(f).read_text())["markers"] for t, f in SW.stems_of(E, song).items()}


def test_a_save_reaches_the_stems_of_a_filed_song(lib):
    E, song = lib
    assert set(warps(E, song)) == {"drm", "ton", "vox"}
    full(E, song, NEW)
    E.clips(song, {})
    assert all(m == NEW for m in warps(E, song).values())


def test_a_stem_saved_in_live_is_still_his(lib):
    E, song = lib
    f = SW.asd(SW.stems_of(E, song)["drm"])
    j = json.loads(f.read_text())
    f.write_text(json.dumps({**j, "mode": "Repitch"}))
    full(E, song, NEW)
    E.clips(song, {})
    w = warps(E, song)
    assert w["drm"] == OLD and w["ton"] == w["vox"] == NEW


def test_count_fix_undo(lib, tmp_path):
    E, song = lib
    rel = E.path_to_rel(song)
    assert [s["what"] for s in SW.count(E, [rel])[0]["stems"].values()] == ["same"] * 3
    full(E, song, NEW)
    rows = SW.count(E, [rel])
    assert [s["what"] for s in rows[0]["stems"].values()] == ["app"] * 3 and rows[0]["whose"] == "scan"
    assert SW.tell(rows)["stems behind, the app's own"] == {"all": 1, "set": 0, "his": 0, "scan": 1}
    before, mark = {t: SW.asd(f).read_bytes() for t, f in SW.stems_of(E, song).items()}, E.mark_of(song)
    assert SW.fix(E, rows, tmp_path / "u", False, False) == [rel] and set(map(str, warps(E, song).values())) == {str(OLD)}
    assert SW.fix(E, rows, tmp_path / "u", False, True) == [rel]
    assert all(m == NEW for m in warps(E, song).values()) and E.mark_of(song) == mark
    SW.undo(E, tmp_path / "u", True)
    assert {t: SW.asd(f).read_bytes() for t, f in SW.stems_of(E, song).items()} == before


def test_his_song_needs_his_yes(lib, tmp_path):
    E, song = lib
    E.save_mark(song, locked=True, confirmed=True)
    full(E, song, NEW)
    rows = SW.count(E, [E.path_to_rel(song)])
    assert rows[0]["whose"] == "set" and SW.fix(E, rows, tmp_path / "u", False, True) == []
    assert SW.fix(E, rows, tmp_path / "u", True, True) == [rows[0]["rel"]] and E.mark_of(song)["locked"]


def test_undo_leaves_a_stem_written_since(lib, tmp_path):
    E, song = lib
    full(E, song, NEW)
    SW.fix(E, SW.count(E, [E.path_to_rel(song)]), tmp_path / "u", False, True)
    f = SW.asd(SW.stems_of(E, song)["ton"])
    f.write_text(f.read_text() + " ")
    SW.undo(E, tmp_path / "u", True)
    w = warps(E, song)
    assert w["ton"] == NEW and w["drm"] == OLD
