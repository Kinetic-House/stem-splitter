"""tools/parts_teach: the parts AI is tested on songs it never heard, and the bar-by-bar way finds plain parts."""
import sys
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / p) for p in ("tools/parts_teach", "tools", "app")]
import teach as T  # noqa: E402

PLAN = [("Intro", 4), ("Verse", 8), ("Pre", 4), ("Chorus", 8), ("Post", 4), ("Verse", 8), ("Chorus", 8)]


def song(tmp_path, k, title):
    b, ps = 0, []
    for n, m in PLAN:
        ps.append({"b": b * 4, "name": n})
        b += m
    dur = 0.5 + b * 2
    np.savez(tmp_path / f"s{k}.npz", x=np.zeros((int(dur * T.FPS), 1024), "float16"), dur=dur)
    return T.Song({"key": f"s{k}", "title": title, "dur": dur, "markers": [[0, 0.5], [b * 4, dur]], "beats": [], "parts": ps}, tmp_path)


def test_copies_stay_in_one_group_and_every_song_is_tested_once(tmp_path):
    songs = [song(tmp_path, k, t) for k, t in enumerate(["a", "b", "a", "c", "d", "e"])]
    g = T.folds(songs, 3)
    assert sorted(i for x in g for i in x) == list(range(6))
    assert any({0, 2} <= set(x) for x in g)


def test_bar_by_bar_finds_the_parts_it_clearly_hears(tmp_path):
    s = song(tmp_path, 0, "a")
    nl = torch.zeros(len(s.x), 128)
    nl[torch.arange(len(s.x)), s.y.clamp(min=0)] = 4.0
    assert T.bars(T.nine(nl), (s.edge * 6 - 3).numpy(), s, T.habits([s]), (1.0, 0.5, 0.5)) == s.his
