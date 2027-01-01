"""One move diary + each song's own history (architecture review Dec 24, idea 5; Andy card 06:05: one timeline).
Filing, Scan's [Key BPM] rename and export's (ful) name are written in one diary, so a song can be followed through
its names and Undo takes its files back from wherever they are now."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_filing import _song  # noqa: E402


def _world(tmp_path, monkeypatch):
    import engine as E
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    dl = tmp_path / "dl" / "complete"
    s = {"downloads": str(dl), "downloadsIncomplete": str(tmp_path / "dl" / "incomplete")}
    good = dl / "Al Green" / "01 - Love and Happiness.flac"
    _song(good, artist="Al Green", title="Love and Happiness", album="I'm Still in Love with You", date="1972", genre="Soul")
    return E, root, s, good


def _file_and_name(tmp_path, monkeypatch):
    E, root, s, good = _world(tmp_path, monkeypatch)
    import filing as F
    import keyname as K
    r = F.file_songs([good], online=False, settings=s)
    new = Path(r["songs"][0]["new"])
    E.save_mark(new, key="G#m")
    E.store_beats(new, [i * 60 / 98 for i in range(40)], [i * 240 / 98 for i in range(10)], "test")
    named = K.after_scan(new)
    assert named and named.name == "Al Green - Love and Happiness [G#m 98] (ful).flac"
    return E, root, good, r, named


def test_filing_undo_follows_the_song_after_scan_renamed_it(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import filing as F
    assert F.undo(r["undo"])["back"] == 1  # this did nothing before the diary: the filed name was gone
    assert good.exists() and not named.exists() and not (root / "70's").exists()


def test_a_songs_timeline_reads_its_whole_life(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    t = moves.timeline(E.path_to_rel(named))
    words = [x["what"] for x in t["rows"]]
    assert any(w.startswith("Renamed to “Al Green - Love and Happiness [G#m 98] (ful)”") for w in words)
    assert any(w.startswith("Filed in 70's › R&B › Al Green › Singles") for w in words)
    assert any(w.startswith("Downloaded · ") for w in words)
    assert [x["at"] for x in t["rows"]] == sorted((x["at"] for x in t["rows"]), reverse=True)  # newest first
    assert all(x.get("undo") for x in t["rows"] if x.get("op"))  # both moves can be taken back


def test_undo_a_rename_then_the_filing_from_the_timeline(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    t = moves.timeline(E.path_to_rel(named))
    ren = next(x for x in t["rows"] if x["what"].startswith("Renamed"))
    back = moves.undo_song(E.path_to_rel(named), ren["op"])
    plain = named.with_name("Al Green - Love and Happiness (ful).flac")
    assert plain.exists() and not named.exists() and back["rel"] == E.path_to_rel(plain)
    assert E.mark_of(plain).get("key") == "G#m"  # the notebook followed it back
    t = moves.timeline(back["rel"])
    assert next(x for x in t["rows"] if x["what"].startswith("Renamed")).get("undone")
    filed = next(x for x in t["rows"] if x["what"].startswith("Filed"))
    out = moves.undo_song(back["rel"], filed["op"])
    assert good.exists() and not plain.exists() and out["rel"] is None  # back in the download folder
    import placement as P
    assert not (P.logs_dir() / "moves-undo.json").exists()  # idea 6: the diary is the only record of a put-back


def test_one_rename_needs_no_undo_file_and_lands_in_the_diary(tmp_path, monkeypatch):
    """Dec 24 architecture review idea 6: moves.rename is the one way a library song is renamed; the diary is its
    record, and an older step's own undo file is only written when that step asks for it."""
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    new = named.with_name("Al Green - Love and Happiness V9 (ful).flac")
    assert moves.rename(named, new, kind="named") == new and new.exists() and not named.exists()
    last = moves.lines()[-1]
    assert last["kind"] == "named" and last["a"] == str(named) and last["b"] == str(new)
    assert moves.where(named) == new
    assert E.mark_of(new).get("key") == "G#m"  # the notebook followed


def test_undo_filing_skips_past_a_later_rename(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    filed = next(x for x in moves.timeline(E.path_to_rel(named))["rows"] if x["what"].startswith("Filed"))
    moves.undo_song(E.path_to_rel(named), filed["op"])  # the rename is taken back first, then the filing
    assert good.exists() and not named.exists()


def test_a_split_song_cant_be_unfiled(tmp_path, monkeypatch):
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    import pytest
    stem = named.with_name("Al Green - Love and Happiness [G#m 98] (drm).flac")
    stem.write_bytes(named.read_bytes())
    t = moves.timeline(E.path_to_rel(named))
    filed = next(x for x in t["rows"] if x["what"].startswith("Filed"))
    assert not filed.get("undo") and "split" in filed["why"]
    assert any(x["what"].startswith("Split into drums") for x in t["rows"])
    with pytest.raises(ValueError, match="split already"):
        moves.undo_song(E.path_to_rel(named), filed["op"])
    assert named.exists()


def test_a_song_that_changes_folder_takes_its_warp_record_along(tmp_path, monkeypatch):
    """The Beach, Jan 1 2027: the record stayed behind in the old folder, so the app's own warps read as saved in Live."""
    E, root, good, r, named = _file_and_name(tmp_path, monkeypatch)
    import moves
    aps = E._aps()
    monkeypatch.setattr(aps, "undo_dir", lambda f: tmp_path / "undo" / Path(f).name)
    drm = named.name.replace("(ful)", "(drm)")
    lf, _ = aps._asd_ledger(named.parent)
    lf.parent.mkdir(parents=True, exist_ok=True)
    lf.write_text('{"%s": "a", "%s": "b", "Other Song (ful).flac": "c"}' % (named.name, drm))
    new = root / "70's" / "R&B" / "Green" / "New Home" / "Green - Love (ful).flac"
    new.parent.mkdir(parents=True)
    old_folder = named.parent
    assert moves.rename(named, new) == new
    assert aps._asd_ledger(new.parent)[1] == {"Green - Love (ful).flac": "a", "Green - Love (drm).flac": "b"}
    assert aps._asd_ledger(old_folder)[1] == {"Other Song (ful).flac": "c"}


def test_the_stems_warp_record_follows_a_new_name(tmp_path, monkeypatch):
    E, root, s, good = _world(tmp_path, monkeypatch)
    import moves
    aps = E._aps()
    monkeypatch.setattr(aps, "undo_dir", lambda f: tmp_path / "undo")
    (tmp_path / "undo").mkdir()
    d = root / "Song"
    aps._asd_ledger(d)[0].write_text('{"A (ful).flac": "a", "A (drm).flac": "b"}')
    moves.ledger_names(d, [(d / "A (drm).flac", d / "A [C 90] (drm).flac")])
    assert aps._asd_ledger(d)[1] == {"A (ful).flac": "a", "A [C 90] (drm).flac": "b"}
