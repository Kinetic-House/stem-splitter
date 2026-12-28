"""scan_score.py --listen: the beats of a checked song Scan never heard are kept in a side file, heard once."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "app")]
import scan_score as S  # noqa: E402


def test_heard_once_and_kept_in_the_side_file(tmp_path):
    n = []

    class E:
        @staticmethod
        def track_beats(song):
            n.append(song)
            return [0.5, 1.0, 1.5], [0.5], "120", "md_beat_this"
    side, kept = tmp_path / "beats.json", {}
    b, d, _, model = S.heard(E, "song", "a", side, kept)
    assert list(b) == [0.5, 1.0, 1.5] and list(d) == [0.5] and model == "md_beat_this"
    again = json.loads(side.read_text())
    S.heard(E, "song", "a", side, again)
    assert n == ["song"]
