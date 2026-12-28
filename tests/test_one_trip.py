"""Andy 23:29 UTC Dec 23 (pipeline grill Q8): one Modal trip. What the Listener and SongFormer heard on the split's
upload is kept for the song the split made (beats for the full song, chords for its new Tonal stem, parts)."""
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import cloud  # noqa: E402
import chords  # noqa: E402
import engine as E  # noqa: E402
import songformer as SF  # noqa: E402


@pytest.fixture
def trip(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_CLOUD_DIR", str(tmp_path / "cloud"))
    monkeypatch.setattr(SF, "DIR", tmp_path / "sf")
    folder = tmp_path / "Song"
    folder.mkdir()
    full = folder / "Artist - Song (ful).flac"
    full.write_bytes(b"x" * 100)
    os.utime(full, (1_700_000_000, 1_700_000_000))
    link = tmp_path / "run"
    (link / ".listen").mkdir(parents=True)
    (link / full.name).symlink_to(full)
    row = {"full": str(link / full.name), "sig": cloud.sig(full),
           "md_beats": {"beats": [0.5, 1.0], "downs": [0.5], "model": "md_beat_this cuda"},
           "lv_segs": {"v": chords.VERSION, "segs": [[0.0, 2.0, "A:min"]]}, "songformer": [[0.0, 10.0, "intro"]], "errors": [],
           "voices": {"hop": 0.05, "lead_db": [-10.0], "back_db": [-80.0], "f0": [220.0], "poly": [1]}}
    (link / ".listen" / f"{full.name}.json").write_text(json.dumps(row))
    monkeypatch.setattr(E, "path_to_rel", lambda p: p.name)
    return link, full, folder


def test_waits_for_the_tonal_stem(trip, monkeypatch):
    link, full, _ = trip
    monkeypatch.setattr(E, "stem_path", lambda song, typ: None)
    assert cloud.take_split(link) == 0
    assert (link / ".listen" / f"{full.name}.json").exists()


def test_keeps_beats_chords_and_parts(trip, monkeypatch):
    link, full, folder = trip
    ton = folder / "Artist - Song (ton).flac"
    ton.write_bytes(b"t" * 50)
    vox = folder / "Artist - Song (vox).flac"
    vox.write_bytes(b"v" * 60)
    monkeypatch.setattr(E, "stem_path", lambda song, typ: {"ton": ton, "vox": vox}.get(typ))
    assert cloud.take_split(link) == 1
    assert cloud.get(vox, "voices")["f0"] == [220.0]
    assert cloud.beats(full) == ([0.5, 1.0], [0.5], "md_beat_this cuda")
    assert cloud.segs(ton) == [(0.0, 2.0, "A:min")]
    assert SF.load(full.name) and not list((link / ".listen").glob("*.json"))
