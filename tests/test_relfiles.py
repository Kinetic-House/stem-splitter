"""What was heard about a song follows it when it is renamed (app/relfiles.py), and tools/reconnect_parts.py brings back
the files renames left behind before Dec 28 2026."""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_moves import _file_and_name, _world  # noqa: E402

SEGS = [[0.0, 1.0, "verse"], [1.0, 2.0, "chorus"]]


def _put(RF, folder, rel, **more):
    p = RF.path_for(folder, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"rel": rel, **more}))
    return p


def _heard(E, monkeypatch):
    import relfiles as RF
    import songformer as SF
    monkeypatch.setattr(SF, "DIR", E.STATE / "songformer")
    return RF, SF


def test_a_rename_and_its_undo_carry_the_parts_and_beats(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    RF, SF = _heard(E, monkeypatch)
    old = E.path_to_rel(named)
    SF.save(old, SEGS)
    _put(RF, "alt-grids", old, beatnet={"beats": [1, 2]})
    new = named.with_name("Al Green - Love and Happiness [G# 98] (ful).flac")
    assert moves.rename(named, new, kind="named", op="named:t")
    assert SF.load(E.path_to_rel(new)) == [tuple(s) for s in SEGS] and SF.load(old) is None
    assert json.loads(E.grids_file(E.path_to_rel(new)).read_text())["beatnet"] == {"beats": [1, 2]}
    moves.take_back("named:t")
    assert SF.load(old) == [tuple(s) for s in SEGS] and SF.load(E.path_to_rel(new)) is None


def test_file_saved_with_the_other_accent_spelling_is_found(tmp_path, monkeypatch):
    E, *_ = _world(tmp_path, monkeypatch)
    RF, SF = _heard(E, monkeypatch)
    SF.save(unicodedata.normalize("NFC", "a/Risqué.flac"), SEGS)
    RF.moved(unicodedata.normalize("NFD", "a/Risqué.flac"), "a/New.flac")
    assert SF.load("a/New.flac")


def test_the_moved_songs_own_file_replaces_a_leftover(tmp_path, monkeypatch):
    E, *_ = _world(tmp_path, monkeypatch)
    RF, SF = _heard(E, monkeypatch)
    SF.save("b.flac", [[0, 9, "intro"]])
    SF.save("a.flac", SEGS)
    RF.moved("a.flac", "b.flac")
    assert SF.load("b.flac") == [tuple(s) for s in SEGS]
    RF.moved("nothing.flac", "b.flac")  # a song with no file leaves things as they are
    assert SF.load("b.flac")


def _stranded(tmp_path, monkeypatch):
    """A song Scan renamed, with its parts still under the name before."""
    import soundfile as sf
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    RF, SF = _heard(E, monkeypatch)
    import reconnect_parts as R
    before = E.path_to_rel(Path(r["songs"][0]["new"]))
    end = sf.info(str(named)).duration
    f = _put(RF, "songformer", before, model="SongFormer", segments=[[0, end, "verse"]])
    return E, SF, R, before, named, f


def test_reconnect_moves_a_stranded_file_and_undo_puts_it_back(tmp_path, monkeypatch):
    E, SF, R, before, named, f = _stranded(tmp_path, monkeypatch)
    rows = R.plan(log=lambda *_: None)
    assert [(x["rel"], x["to"], x["why"]) for x in rows] == [(before, E.path_to_rel(named), None)]
    assert f.exists() and SF.load(E.path_to_rel(named)) is None  # a plan moves nothing
    was = f.read_text()
    back = R.write(rows)
    assert SF.load(E.path_to_rel(named)) and not f.exists()
    assert R.plan(log=lambda *_: None) == []  # nothing left to do
    assert R.undo(back) == 1 and f.read_text() == was and SF.load(E.path_to_rel(named)) is None


def test_reconnect_leaves_these_alone(tmp_path, monkeypatch):
    E, SF, R, before, named, f = _stranded(tmp_path, monkeypatch)
    why = lambda: R.plan(log=lambda *_: None)[0]["why"]  # noqa: E731
    d = json.loads(f.read_text())
    f.write_text(json.dumps({**d, "segments": [[0, d["segments"][0][1] + 60, "verse"]]}))
    assert why().startswith("length differs")  # another recording
    f.write_text(json.dumps(d))
    E.save_mark(named, parts=[{"b": 0, "name": "Verse", "by": "andy"}], parts_by_andy=True)
    assert why() == "Set, or has parts Andy set"
    SF.save(E.path_to_rel(named), SEGS)
    assert why() == "the song has its own already"


def test_a_dry_run_writes_only_its_list(tmp_path, monkeypatch, capsys):
    E, SF, R, before, named, f = _stranded(tmp_path, monkeypatch)
    nb = E._nb()
    monkeypatch.setattr(nb, "flush", nb.flush)  # main() switches it off: put back after
    look = lambda: {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file() and "reconnect-parts" not in str(p)}  # noqa: E731
    was = look()
    R.main([])
    assert look() == was and "dry run" in capsys.readouterr().out
    assert len(list((E.app_home() / "Logs" / "reconnect-parts").glob("plan-*.csv"))) == 1


def test_a_skipped_song_is_left(tmp_path, monkeypatch, capsys):
    E, SF, R, before, named, f = _stranded(tmp_path, monkeypatch)
    nb = E._nb()
    monkeypatch.setattr(nb, "flush", nb.flush)
    R.main(["--write", "--skip", E.path_to_rel(named)])
    assert f.exists() and SF.load(E.path_to_rel(named)) is None
    R.main(["--write"])
    assert not f.exists() and SF.load(E.path_to_rel(named))
