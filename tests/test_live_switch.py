"""Live tempo is gone (Andy 2026-12-18 08:27 card "Drop Live tempo, Feel a tag"): warp markers already go wherever the
music drifts, timed from the drums. Old Live picks read as off; the feel stays (a tag)."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_live_tempo_is_gone_and_the_feel_stays(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    loose = {"bar_count": {"bpm": 100, "count": "fours", "swing": 0.0}, "count_health": {"steady": 0.5}}
    assert "live" not in E.FEELS
    assert not E.song_live(loose, {}) and not E.song_live({}, {"feel": "live"}) and not E.song_live({}, {"live": True})
    assert E.song_feel({}, {"feel": "slow128", "live": True}) == "slow128"
    assert E.song_feel({}, {"feel": "live"}) == "straight"  # an old Live pick reads as Straight
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    E.save_mark(s, feel="slow128", live=True)
    assert E.song_is_live(s) == ""
