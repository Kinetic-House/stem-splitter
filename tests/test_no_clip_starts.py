"""No clip starts, ends or loops (Andy 06:26 + 06:51 UTC Dec 18): the full song and every stem clip run whole, from
Bar 1 to the last marker, and never loop; only the rack pads cut and loop sections. Old settings in a song's marks
(from/starts/ends/loop_on/drums_from/vt_from/start_db) are ignored."""
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "app"))
import app_steps as aps  # noqa: E402

MK = [[-4.0, 0.0], [0.0, 2.0], [64.0, 34.0]]
OLD = {"parts": [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Chorus"}], "from": {"vox": "part:Chorus 1"},
       "starts": {"vox": 16, "ful": 8}, "ends": {"vox": 40, "ful": 40}, "loop_on": True, "drums_from": "first", "vt_from": "first", "start_db": {"vox": -10}}


def test_stems_run_whole_from_bar_1(tmp_path, monkeypatch):
    folder = tmp_path / "Motown"
    (folder / "Stems").mkdir(parents=True)
    full = folder / "Song.flac"
    full.write_bytes(b"")
    (folder / "Song.flac.asd").write_bytes(b"")
    stems = {folder / "Stems" / f"Song ({t}).flac": (full, t) for t in ("drm", "vox")}
    for s in stems:
        s.write_bytes(b"")
    written = {}
    fake = types.SimpleNamespace(
        tool=lambda op, p: {"markers": MK},
        live_saved=lambda p: False,
        write_one=lambda p, mk, mode, start, end, clip=None, detect=None: written.__setitem__(Path(p).name, (start, end)),
    )
    monkeypatch.setitem(sys.modules, "format_proof", fake)
    monkeypatch.setattr(aps, "undo_dir", lambda f: tmp_path)
    monkeypatch.setattr(aps, "_sha", lambda p: "x")
    seen = {}
    monkeypatch.setattr(aps, "stem_first_sound", lambda stem, full, thr: seen.setdefault(Path(stem).name, thr) and 20.0)
    aps.warp_stems(folder, files=stems)
    assert written == {"Song (drm).flac": (0.0, 64.0), "Song (vox).flac": (0.0, 64.0)}
    # the first sound is still looked for (silent-stem check) at the stem type's own level, not an old song setting
    assert seen["Song (vox).flac"] == aps.START_DB["vox"]


def test_full_song_runs_whole_from_bar_1():
    import engine as E
    assert E.ful_range(Path("x.flac"), MK) == (0.0, 64.0)


def test_no_clip_loops_whatever_the_marks_say(tmp_path, monkeypatch):
    import engine as E
    (tmp_path / "Song.flac").write_bytes(b"")
    monkeypatch.setattr(E, "settings", lambda folder=None: {"loopOn": "On"})
    monkeypatch.setattr(E, "mark_of", lambda song: dict(OLD))
    for t in ("ful", "drm", "ton", "vox", "fill"):
        assert E.clip_settings(tmp_path, "Song", t)["loop_on"] is False
