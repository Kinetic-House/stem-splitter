"""The app's own guesses are kept at scan, also on songs with a fill (fills are saved as "t": [start, end])."""
import importlib
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_guess_kept_on_a_song_with_a_fill(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    import earn
    importlib.reload(earn)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    E.save_mark(s, drop=9.6, section=[32.0, 28.8], pickup_time=None,
                fills=[{"t": [46.95, 48.0], "by": "app"}, {"t": [10.0, 11.0], "by": "andy"}, {"t": 20.5, "by": "app"}])
    earn.keep_guess(s)
    g = E.mark_of(s)["app_guess"]
    assert g["drop"] == 9.6 and g["section"] == 28.8
    assert g["fills"] == [46.95, 20.5]  # his own fill is not the app's guess; an old single-time fill still reads
