"""tools/parts_teach/library_night.py: which songs the overnight sections run takes, what it writes, and its undo."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools" / "parts_teach")]
import library_night as N  # noqa: E402
import partsai as P  # noqa: E402

SONGS = {"ok.flac": {}, "warp.flac": {"scan_warp": {"trust": 1}}, "set.flac": {"locked": True}, "checked.flac": {"confirmed": True},
         "parts.flac": {"parts_by_andy": True}, "round.flac": {}, "unsung.flac": {}, "heard.flac": {}, "gone.flac": {}, "long.flac": {}, "nobook.flac": None}


@pytest.fixture
def mac(tmp_path):
    st, nb, mu = tmp_path / "state", tmp_path / "nb", tmp_path / "music"
    for d in (st / "songformer", st / "partsai", st / "nosing", nb / "songs" / "sa", mu):
        d.mkdir(parents=True)
    idx = {}
    for i, (rel, m) in enumerate(SONGS.items()):
        f = N.sha(rel)[:20] + ".json"
        (st / "songformer" / f).write_text(json.dumps({"rel": rel, "segments": [[0, 900 if rel == "long.flac" else 200, "verse"]]}))
        if rel != "gone.flac":
            (mu / rel).write_text("x")
        if m is not None:
            idx["Music Stems/" + rel] = [1, 1, f"sa{i}", 1]
            (nb / "songs" / "sa" / f"sa{i}.json").write_text(json.dumps({"marks": m}))
    (nb / "index.json").write_text(json.dumps({"paths": idx}))
    (st / "nosing" / (N.sha("unsung.flac")[:20] + ".json")).write_text("{}")
    (st / "partsai" / (N.sha("heard.flac")[:20] + ".json")).write_text("{}")
    (st / "test-runs.json").write_text(json.dumps({"runs": [{"rels": ["round.flac"]}]}))
    return st, nb, mu


def answer(n=50):
    x = np.full((n, 9), -6.0)
    x[:, 1] = 0
    return {"v": "1", "fps": 8.333, "names": P.pack(x), "starts": P.pack(np.zeros(n))}


def test_only_untouched_songs_and_warped_ones_first(mac):
    st, nb, mu = mac
    got, why = N.queue(st, N.Books(nb), mu)
    assert [s["rel"] for s in got] == ["warp.flac", "ok.flac"]
    assert sum(why.values()) == len(SONGS) - 2


def test_saves_and_undoes_only_its_own(mac, tmp_path):
    st, nb, _ = mac
    b = N.Books(nb)
    assert N.save(st, b, "set.flac", answer()) is None and N.save(st, b, "heard.flac", answer()) is None
    with pytest.raises(ValueError):
        N.save(st, b, "ok.flac", {**answer(), "starts": P.pack(np.zeros(3))})
    rows = [{"rel": r, **N.save(st, b, r, answer())} for r in ("ok.flac", "warp.flac")]
    assert rows[0]["sure"] >= 90 and '"sure": ' in Path(rows[0]["file"]).read_text()[:200]
    (tmp_path / "written.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    Path(rows[1]["file"]).write_text("changed since")
    assert N.undo(tmp_path, False)["taken back"] == 1 and Path(rows[0]["file"]).exists()
    N.undo(tmp_path, True)
    assert not Path(rows[0]["file"]).exists() and Path(rows[1]["file"]).exists() and len(list((st / "partsai").iterdir())) == 2


@pytest.mark.parametrize("fail, until, saved", [(0, 60, 2), (1, 60, 2), (0, -1, 0)])
def test_a_night_from_start_to_end(mac, tmp_path, monkeypatch, fail, until, saved):
    st, nb, mu = mac
    here = tmp_path / "tools"
    here.mkdir()
    (here / "listen.py").write_text(f"""
import json, sys, pathlib
a = dict(zip(sys.argv[1::2], sys.argv[2::2])); o = pathlib.Path(a['--out']); o.mkdir(exist_ok=True)
once = o.parent / 'tried'
if {fail} and not once.exists(): once.write_text(''); sys.exit(1)
for s in json.load(open(a['--songs'])): (o / (s['key'] + '.npz')).write_text('')
""")
    (here / "guess.py").write_text(f"""
import json, sys, pathlib
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
json.dump({{f.stem: {json.dumps(answer())} for f in pathlib.Path(a['--heard']).glob('*.npz')}}, open(a['--out'], 'w'))
""")
    monkeypatch.setattr(N, "HERE", here)
    monkeypatch.setattr(N, "DISK_GB", 0)
    for k, v in (("not_now", ""), ("swap", 0), ("free", 90), ("app_works", False), ("battery", 100)):
        monkeypatch.setattr(N, k, lambda v=v: v)
    nap = time.sleep
    monkeypatch.setattr(N.time, "sleep", lambda s: nap(0.05))
    a = type("A", (), dict(out=str(tmp_path / "out"), state=str(st), notebooks=str(nb), music=str(mu), model="m", taught="t", chunk=1, limit=0, plan=False,
                           until=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + until))))
    (tmp_path / "out").mkdir()
    N.Night(a).run()
    s = json.loads((tmp_path / "out" / "status.json").read_text())
    assert s["saved"] == saved and s["stops"] == 2 * fail and s["ended"] == ("all done" if saved else "it is time")
    assert len(list((st / "partsai").iterdir())) == 1 + saved


def test_hash_is_the_apps_file_name():
    assert N.sha("a")[:20] == hashlib.sha1(b"a").hexdigest()[:20]
