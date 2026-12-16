"""Live tempo is its own switch on top of the feel (Andy 2026-12-16 05:41): a song can be Triplet AND Live."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_live_is_a_switch_beside_the_feel(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    loose = {"bar_count": {"bpm": 100, "count": "fours", "swing": 0.0}, "count_health": {"steady": 0.5}}
    assert "live" not in E.FEELS
    assert E.song_feel(loose, {}) == "straight" and E.song_live(loose, {})  # a loose count: Straight + Live (was feel "live")
    assert E.song_feel({}, {"feel": "live"}) == "straight" and E.song_live({}, {"feel": "live"})  # old pick still reads
    assert E.song_feel({}, {"feel": "slow128", "live": True}) == "slow128" and E.song_live({}, {"feel": "slow128", "live": True})
    assert not E.song_live(loose, {"feel": "swung"}) and not E.song_live(loose, {"live": False})
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    E.save_mark(s, feel="slow128", live=True)
    assert E.song_is_live(s) == "pick"
    E.save_mark(s, live=False)
    assert E.song_is_live(s) == ""
    E.save_mark(s, live=None, feel="live")  # an old Live tempo pick
    assert E.song_is_live(s) == "pick"
