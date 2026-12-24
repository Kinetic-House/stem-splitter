"""Build order step 4 (Andy's grill Q9): All-In-One's segments go through the same part rules as SongFormer's."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import songformer as SF  # noqa: E402


def test_allin1_labels_become_parts():
    segs = [(0.0, 2.0, "start"), (2.0, 18.0, "intro"), (18.0, 50.0, "verse"), (50.0, 82.0, "chorus"),
            (82.0, 98.0, "solo"), (98.0, 100.0, "end")]
    parts = SF.to_parts(segs, lambda t: (t - 2.0) * 2, 4)  # 120 BPM, Bar 1 at 2 s
    assert [(p["b"], p["name"]) for p in parts] == [(0.0, "Intro"), (32.0, "Verse"), (96.0, "Chorus"), (160.0, "Instrumental")]
