import sys
from pathlib import Path

import pytest

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tests"), str(R / "tools")]
import move_parts as M  # noqa: E402
from test_put_warp import OLD, song  # noqa: E402


@pytest.mark.parametrize("his", [False, True])
def test_only_the_part_lines_move(tmp_path, monkeypatch, his):
    E, rel, s, store = song(tmp_path, monkeypatch)
    parts = [{"b": 0, "name": "Verse", "src": "bar1"}, {"b": 15, "name": "Chorus", "src": "parts", **({"by": "andy"} if his else {})}]
    E.save_mark(s, parts=parts, parts_by_andy=his, locked=True, confirmed=True, train=True)
    warp = [list(m) for m in store["mk"]]
    assert M.move(E, rel, {15.0: 16.0}, E.save_song, tmp_path / "b") == []
    m = E.mark_of(s)
    assert [(p["b"], p["name"], p.get("by")) for p in m["parts"]] == [(0, "Verse", None), (16, "Chorus", "andy" if his else None)]
    assert m["parts_by_andy"] is his and m["locked"] and store["mk"] == warp == OLD


def test_refuses_what_is_not_there(tmp_path, monkeypatch):
    with pytest.raises(SystemExit):
        M.moved([{"b": 0}, {"b": 16}], {12.0: 16.0})
    with pytest.raises(SystemExit):
        M.moved([{"b": 0}, {"b": 16}, {"b": 32}], {16.0: 32.0})
