"""Live sets follow songs the catalog move put somewhere new (Andy Dec 23)."""
import gzip
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))


def test_set_links_follow_the_move_and_undo(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_HOME", str(tmp_path / "Stem App"))
    import relink_sets as R
    old = tmp_path / "Music Stems" / "Old R&B" / "Al Green - Tired (ful).flac"
    new = tmp_path / "Music Stems" / "70's" / "R&B" / "Al Green - Gets Next to You (1971)" / "Tired" / "Al Green - Tired (ful).flac"
    proj = tmp_path / "Sets" / "Heartbeat Project"
    (proj / "Ableton Project Info").mkdir(parents=True)
    rel = os.path.relpath(old, proj)
    xml = (f'<FileRef><RelativePath Value="{rel.replace("&", "&amp;")}" /><Path Value="{str(old).replace("&", "&amp;")}" />'
           f'</FileRef><FileRef><Path Value="/elsewhere/x.wav" /></FileRef>')
    als = proj / "Heartbeat.als"
    als.write_bytes(gzip.compress(xml.encode()))
    os.utime(als, (1000, 1000))
    undo = tmp_path / "undo.json"
    undo.write_text(json.dumps({"moves": [[str(old), str(new)]]}))
    log = R.run([undo], [tmp_path / "Sets"])
    out = gzip.decompress(als.read_bytes()).decode()
    assert str(new).replace("&", "&amp;") in out and "/elsewhere/x.wav" in out
    assert os.path.relpath(new, proj).replace("&", "&amp;") in out and "Old R&amp;B" not in out
    assert als.stat().st_mtime == 1000
    R.undo(log)
    assert gzip.decompress(als.read_bytes()).decode() == xml
