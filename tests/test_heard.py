"""Dec 22 architecture idea 5: what Scan heard reaches the page as one bundle (engine.heard, /api/song/heard).
The page adds every key, so a new heard fact (or an error) needs no change in app/ui/song.js."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import engine as E  # noqa: E402


def test_heard_errors_are_kept_not_dropped(monkeypatch):
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path("/x") / r)
    monkeypatch.setattr(E, "mark_of", lambda s: {})
    monkeypatch.setattr(E, "read_asd", lambda s: None)
    monkeypatch.setattr(E, "beats_for", lambda s: ([0.5 * k for k in range(40)], [2.0 * k for k in range(10)], "ok"))
    import hits as H
    monkeypatch.setattr(H, "song_hits", lambda s, b, d: {"ful": [1.0], "drm": [1.0], "ton": [], "vox": []})
    monkeypatch.setattr(H, "drum_kinds", lambda s: {"snare": [1.0]})
    monkeypatch.setattr(E, "stem_hits", lambda s, t: (_ for _ in ()).throw(RuntimeError("no drum stem")))
    import fills as FL
    monkeypatch.setattr(FL, "find", lambda *a, **k: [])
    monkeypatch.setattr(E, "scan_bar1", lambda *a, **k: 2.0)
    h = E.heard("A/song.flac")
    assert h["beats"][:2] == [0.0, 0.5] and h["tempo_note"] == "ok" and h["snares"] == [1.0]
    assert h["drm_all_error"] == "RuntimeError: no drum stem"  # the old page list dropped this
    assert h["suggested"]["t"] == 2.0


def test_page_takes_every_heard_key():
    src = (ROOT / "app/ui/song.js").read_text()
    assert "/api/song/heard?rel=" in src and "Object.assign(info, i2)" in src
    assert "'drum_hits_error', 'hits'" not in src  # the hand-kept list is gone
