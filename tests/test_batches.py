"""Dec 24 overnight Scan: with one folder per song, every batch was one song (4 listeners, 1 song to hear)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_delete_song import _world  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_song_folders_batch_together_old_layout_by_folder(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    rels = []
    for i in range(5):
        f = write(root / "70's" / "R&B" / f"Art{i}" / "Singles" / f"S{i}" / f"Art{i} - S{i} (ful).flac", song_audio(i))
        rels.append(E.path_to_rel(f))
    dup = write(root / "70's" / "R&B" / "Other" / "Singles" / "S0" / "Art0 - S0 (ful).flac", song_audio(9))
    old = write(root / "Motown" / "A - One.flac", song_audio(7))
    rels += [E.path_to_rel(dup), E.path_to_rel(old)]
    monkeypatch.setattr(E, "BATCH_MAX", 4)
    got = [(E.path_to_rel(k), [s.name for s in songs]) for k, songs in E._batches(rels)]
    assert got[0] == ("70's/R&B", ["Art0 - S0 (ful).flac", "Art1 - S1 (ful).flac", "Art2 - S2 (ful).flac", "Art3 - S3 (ful).flac"])
    assert got[1] == ("70's/R&B", ["Art4 - S4 (ful).flac", "Art0 - S0 (ful).flac"])  # full batch, and the same name
    assert got[2] == ("Motown", ["A - One.flac"])


def test_fill_clips_are_not_songs(tmp_path, monkeypatch):
    _, E, *_ = _world(tmp_path, monkeypatch)
    from pathlib import Path as P
    assert not E.is_full_song(P("Love - Belong Together [A 42] (fill16).flac"))
    assert not E.is_full_song(P("A - B (fill2).flac")) and E.is_full_song(P("A - B (ful).flac"))
