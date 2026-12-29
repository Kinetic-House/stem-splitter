"""tools/parts_facts.py: small per-song facts for the songs whose parts Andy set, written only to its own folder."""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

for d in ("app", "tools", "tests"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / d))
from test_moves import _file_and_name  # noqa: E402


def test_only_his_songs_and_only_its_own_folder(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import parts_facts as F
    nb = E._nb()
    monkeypatch.setattr(nb, "flush", nb.flush)
    sr = 44100
    y = np.concatenate([np.zeros(sr * 2), 0.3 * np.sin(2 * np.pi * 440 * np.arange(sr * 2) / sr)])
    sf.write(str(named.with_name(named.name.replace("(ful)", "(vox)"))), y, sr)
    rel = E.path_to_rel(named)
    E._save_tray([{"rel": rel, "name": named.name, "st": "done"}])
    out = tmp_path / "facts"
    F.main(["--out", str(out)])
    assert list(out.glob("*.npz")) == []  # no parts of his yet
    E.save_mark(named, parts=[{"b": 0, "name": "Verse", "by": "andy"}], parts_by_andy=True)
    was = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    F.main(["--out", str(out)])
    (f,) = out.glob("*.npz")
    d = np.load(f)
    assert json.loads(str(d["about"]))["rel"] == rel
    v = d["vox_db"]
    assert len(v) in (16, 17) and v[2] < -60 < -20 < v[12]  # silent, then singing
    assert int(np.argmax(d["vox_chroma"][:, 12])) == 9  # A
    assert {p: p.read_bytes() for p in was} == was
    F.main(["--out", str(out), "--about"])
    (a,) = json.loads((out / "about.json").read_text())
    assert a["rel"] == rel and {"bar", "segments", "scan", "markers", "part_times"} <= set(a)
