"""Downloads are renamed and filed by themselves (Andy Dec 23 2026), with an undo."""
import os
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))


def _song(p: Path, **tags):
    import filing
    filing._KEPT.clear()
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), np.zeros((44100, 2), "float32"), 44100, format="FLAC")
    from mutagen.flac import FLAC
    f = FLAC(str(p))
    for k, v in tags.items():
        f[k] = v
    f.save()
    old = time.time() - 120
    os.utime(p, (old, old))


def test_file_and_undo(tmp_path, monkeypatch):
    import engine as E
    import filing as F
    import catalog_move as M
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    dl = tmp_path / "dl" / "complete"
    s = {"downloads": str(dl), "downloadsIncomplete": str(tmp_path / "dl" / "incomplete")}
    good = dl / "Al Green" / "01 - Love and Happiness.flac"
    _song(good, artist="Al Green", title="Love and Happiness", album="I'm Still in Love with You",
          date="1972", genre="Soul")
    nogenre = dl / "x" / "02 - Thing.flac"
    _song(nogenre, artist="Somebody", title="Thing", date="1999")
    part = tmp_path / "dl" / "incomplete" / "Song.flac"
    _song(part, artist="A", title="B", genre="Soul")
    txt = dl / "cover.jpg"
    txt.write_bytes(b"x")
    r = F.file_songs([good, nogenre, part, txt], online=False, settings=s)
    by = {Path(x["old"]).name: x for x in r["songs"]}
    assert by["02 - Thing.flac"]["skipped"] == "no genre"
    assert by["Song.flac"]["skipped"] == "still downloading"
    assert by["cover.jpg"]["skipped"] == "not audio"
    new = Path(by["01 - Love and Happiness.flac"]["new"])
    # one song of its album: Singles (Andy Dec 23 23:04, an album folder only for 4+ of its songs)
    assert new == root / "70's" / "R&B" / "Al Green" / "Singles" / "Love and Happiness" / \
        "Al Green - Love and Happiness (ful).flac"
    assert new.exists() and not good.exists()
    from mutagen.flac import FLAC
    assert FLAC(str(new))["GENRE"] == ["R&B"] and FLAC(str(new))["ORIGINALYEAR"] == ["1972"]
    assert F.undo(r["undo"])["back"] == 1
    assert good.exists() and not new.exists() and not (root / "70's").exists()
    assert M.logs_dir().is_relative_to(home)


def test_genre_words():
    import catalog as C
    assert C.genre_from_tag("Neo-Soul")["genre"] == "R&B"
    assert C.genre_from_tag("Drum & Bass") == {"genre": "Electronic", "styles": ["Jungle"]}
    assert C.genre_from_tag("Hip-Hop")["genre"] == "Hip Hop"
    assert C.genre_from_tag("Jazz")["genre"] == "R&B"  # Andy Dec 23 19:13: jazz in R&B, reggae and Latin in World
    assert C.genre_from_tag("Roots Reggae")["genre"] == "World" and C.genre_from_tag("Salsa")["genre"] == "World"
    assert C.genre_from_tag("Dubstep")["genre"] == "Electronic" and "World" in C.GENRES
    assert C.genre_from_tag("Classical")["genre"] is None


def test_mp3_gets_flac_copy_and_original_kept(tmp_path, monkeypatch):
    import shutil
    import subprocess
    import pytest
    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    import engine as E
    import filing as F
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    dl = tmp_path / "dl"
    dl.mkdir()
    mp3 = dl / "track.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", "-metadata", "artist=Dilla",
                    "-metadata", "title=Fall in Love", "-metadata", "genre=Hip-Hop", "-metadata", "date=2001",
                    str(mp3)], check=True)
    old = time.time() - 120
    os.utime(mp3, (old, old))
    r = F.file_songs([mp3], online=False, settings={"downloads": str(dl)})
    row = r["songs"][0]
    assert row["step"] == "filed", row
    new = Path(row["new"])
    assert new.suffix == ".flac" and new.exists() and new.parent.parent.name == "Singles" and new.parent.parent.parent.name == "Dilla"
    assert "2000's" in new.parts and "Hip Hop" in new.parts
    kept = list((home / "Originals").rglob("track.mp3"))
    assert len(kept) == 1 and not mp3.exists()
    F.undo(r["undo"])
    assert mp3.exists() and not new.exists() and not kept[0].exists()


def test_no_genre_tag_uses_artist_in_library_or_your_pick(tmp_path, monkeypatch):
    import engine as E
    import filing as F
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    (root / "70's" / "R&B" / "Al Green - Singles" / "Tired").mkdir(parents=True)
    _song(root / "Motown" / "Marvin Gaye - Mercy Mercy Me (ful).flac", artist="Marvin Gaye")
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    dl = tmp_path / "dl"
    a = dl / "a.flac"
    _song(a, artist="Al Green", title="Belle", date="1977")
    b = dl / "b.flac"
    _song(b, artist="Marvin Gaye", title="Sexual Healing", date="1982")
    c = dl / "c.flac"
    _song(c, artist="Nobody Known", title="Song", date="1990")
    d = dl / "d.flac"
    _song(d, artist="Nobody Else", title="Tune", date="1995")
    r = F.file_songs([a, b, c, d], online=False, settings={"downloads": str(dl)}, genres={str(d): "Rock"})
    by = {Path(x["old"]).name: x for x in r["songs"]}
    assert by["a.flac"]["genre"] == "R&B" and by["a.flac"]["genre_from"] == "artist in the library"
    assert by["b.flac"]["genre"] == "R&B"  # Motown folder -> R&B
    assert by["c.flac"]["skipped"] == "no genre"
    assert by["d.flac"]["genre"] == "Rock" and by["d.flac"]["genre_from"] == "you"


def test_song_already_in_library_is_skipped(tmp_path, monkeypatch):
    import engine as E
    import filing as F
    root = tmp_path / "Music Stems"
    _song(root / "Motown" / "Al Green - Belle (ful).flac", artist="Al Green")
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: tmp_path / "Stem App")
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    a = tmp_path / "dl" / "03 Belle.flac"
    _song(a, artist="Al Green", title="Belle", genre="Soul", date="1977")
    r = F.file_songs([a], online=False, settings={"downloads": str(tmp_path / "dl")})
    row = r["songs"][0]
    assert row["skipped"] == "already in the library" and not a.exists()
    assert Path(row["moved_to"]).parent.parent.name == "Music Stems (set aside)"  # beside the kept song (Andy Dec 23 20:36)
    F.undo(r["undo"])
    assert a.exists() and not Path(row["moved_to"]).exists()


def test_settings_renaming_genres_and_lookups(tmp_path, monkeypatch):
    """Settings > Downloads (Andy's grill Dec 23): file name and folder blocks, duplicates word, the genre list and the
    Discogs/Deezer switches apply to new downloads."""
    import engine as E
    import filing as F
    import catalog as C
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    E.save_settings({"fBlocks": ["Year", "Artist", "Song"], "fFolders": ["Genre", "Era", "Artist"], "fClash": "Alt 2",
                     "genres": ["R&B", "Pop", "Mbalax"], "lookDeezer": "Off"})
    dl = tmp_path / "dl" / "complete"
    s = {"downloads": str(dl)}
    a = dl / "a.flac"
    _song(a, artist="Al Green", title="Love and Happiness", album="I'm Still in Love with You", date="1972", genre="Soul")
    b = dl / "b.flac"
    _song(b, artist="Youssou N'Dour", title="Set", date="1990", genre="Mbalax")
    c = dl / "c.flac"
    _song(c, artist="Metallica", title="One", date="1988", genre="Rock")  # Rock is off the list: he picks
    r = F.file_songs([a, b, c], online=False, settings=s)
    by = {Path(x["old"]).name: x for x in r["songs"]}
    assert Path(by["a.flac"]["new"]) == root / "R&B" / "70's" / "Al Green" / "Love and Happiness" / \
        "1972 - Al Green - Love and Happiness (ful).flac"
    assert Path(by["b.flac"]["new"]).relative_to(root).parts[:2] == ("Mbalax", "90's")
    assert by["c.flac"]["skipped"] == "no genre"
    import placement as P
    names = [n for n, _, _ in P.year_sources(E.settings())]  # Deezer switched off: it's off the year list
    assert names == ["saved answers", "AcoustID", "Discogs", "MusicBrainz"] and not C.LOOKUP_OFF
    # a second copy gets "Alt 2"
    a2 = dl / "a2.flac"
    _song(a2, artist="Al Green", title="Love and Happiness", album="I'm Still in Love with You", date="1972", genre="Soul")
    import catalog_move as M
    f = {"artist": "Al Green", "title": "Love and Happiness", "album": "Singles", "year": 1972, "album_year": None, "genre": "R&B"}
    taken = {str(root / "R&B" / "70's" / "Al Green" / "Love and Happiness")}
    dest, moves = M._dest(a2, f, taken, files=[a2], naming=F.naming_of(E.settings()))
    assert dest.name == "Love and Happiness Alt 2"
    assert Path(moves[0][1]).name == "1972 - Al Green - Love and Happiness Alt 2 (ful).flac"
    C.LOOKUP_OFF.clear()


def test_a_remix_is_filed_under_the_remixer_in_its_own_year(tmp_path, monkeypatch):
    """Andy's grill Dec 23: "Disclosure - Latch (Kaytranada Remix)" -> 2010's/Electronic/Kaytranada/Singles/Latch."""
    import engine as E
    import filing as F
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    dl = tmp_path / "dl" / "complete"
    s = {"downloads": str(dl), "downloadsIncomplete": str(tmp_path / "dl" / "incomplete")}
    rx = dl / "Disclosure" / "Latch (Kaytranada Remix).flac"
    _song(rx, artist="Disclosure", title="Latch (Kaytranada Remix)", album="Latch (Remixes)", date="2013", genre="House")
    r = F.file_songs([rx], online=False, settings=s)
    new = Path(r["songs"][0]["new"])
    assert new == root / "2010's" / "Electronic" / "Kaytranada" / "Singles" / "Latch" / "Kaytranada - Latch (ful).flac", new


def _hi(p: Path, seconds=1, **tags):
    """A 24-bit FLAC (a better copy than _song's 16-bit one)."""
    import filing
    filing._KEPT.clear()
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), np.zeros((44100 * seconds, 2), "float32"), 44100, format="FLAC", subtype="PCM_24")
    from mutagen.flac import FLAC
    f = FLAC(str(p))
    for k, v in tags.items():
        f[k] = v
    f.save()
    old = time.time() - 120
    os.utime(p, (old, old))
    return p


def _lib(tmp_path, monkeypatch):
    import engine as E
    root = tmp_path / "Music Stems"
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: tmp_path / "Stem App")
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    return root, {"downloads": str(tmp_path / "dl")}


def test_instrumental_set_aside_when_full_version_is_there(tmp_path, monkeypatch):
    """Andy Dec 24 04:58 UTC: an Instrumental isn't needed when the full version is in the library."""
    import filing as F
    root, st = _lib(tmp_path, monkeypatch)
    _song(root / "Motown" / "Al Green - Belle (ful).flac", artist="Al Green")
    a = tmp_path / "dl" / "Belle (Instrumental).flac"
    _song(a, artist="Al Green", title="Belle (Instrumental)", genre="Soul", date="1977")
    row = F.file_songs([a], online=False, settings=st)["songs"][0]
    assert row["skipped"] == "already in the library" and not a.exists()


def test_remix_download_is_its_own_song(tmp_path, monkeypatch):
    """Andy Dec 24 04:58 UTC: remixes are their own song, even with the original in the library."""
    import filing as F
    root, st = _lib(tmp_path, monkeypatch)
    _song(root / "Motown" / "Al Green - Belle (ful).flac", artist="Al Green")
    a = tmp_path / "dl" / "Belle (Remix).flac"
    _song(a, artist="Al Green", title="Belle (Remix)", genre="Soul", date="1977")
    row = F.file_songs([a], online=False, settings=st)["songs"][0]
    assert row["step"] == "filed", row


def test_better_download_replaces_a_bare_library_copy(tmp_path, monkeypatch):
    """The overnight job's rule: the better copy stays. A library copy nobody has worked on (no stems, no Scan) is
    set aside for a better download; undo puts both back."""
    import filing as F
    root, st = _lib(tmp_path, monkeypatch)
    old = root / "Motown" / "Al Green - Belle (ful).flac"
    _song(old, artist="Al Green")
    a = _hi(tmp_path / "dl" / "Belle.flac", artist="Al Green", title="Belle", genre="Soul", date="1977")
    r = F.file_songs([a], online=False, settings=st)
    row = r["songs"][0]
    assert row["step"] == "filed" and row["replaced"] == ["Motown/Al Green - Belle (ful).flac"]
    import engine as E
    assert not old.exists() and (E.set_aside_dir() / "Motown" / old.name).exists()
    F.undo(r["undo"])
    assert old.exists() and a.exists()


def test_library_copy_with_stems_always_stays(tmp_path, monkeypatch):
    import filing as F
    root, st = _lib(tmp_path, monkeypatch)
    old = root / "Motown" / "Al Green - Belle (ful).flac"
    _song(old, artist="Al Green")
    _song(root / "Motown" / "Al Green - Belle (drm).flac")
    a = _hi(tmp_path / "dl" / "Belle.flac", artist="Al Green", title="Belle", genre="Soul", date="1977")
    row = F.file_songs([a], online=False, settings=st)["songs"][0]
    assert row["skipped"] == "already in the library" and old.exists()


def test_filing_has_no_copy_of_the_rules():
    """Downloads filing asks app/placement.py and app/samesong.py, and no longer reaches into the overnight tool."""
    src = (Path(__file__).resolve().parent.parent / "app" / "filing.py").read_text()
    assert "catalog_move" not in src and "M._" not in src


def test_album_folder_only_for_four_or_more_of_its_songs(tmp_path, monkeypatch):
    """Andy Dec 23 23:04: "Album (year)" only when more than 3 of the album's songs are in the library, else Singles.
    A whole album downloaded at once gets its folder from the first song; a 4th song joins an album of 3."""
    import engine as E
    import filing as F
    import placement as P
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    P.KNOWN.clear()
    dl = tmp_path / "dl" / "complete"
    s = {"downloads": str(dl)}
    alb = dict(artist="Bilal", album="Love for Sale", date="2006", genre="Soul")
    four = [dl / "Love for Sale" / f"0{i} - Song {i}.flac" for i in range(1, 5)]
    for i, q in enumerate(four, 1):
        _song(q, title=f"Song {i}", **alb)
    two = [dl / "Other" / f"0{i} - Tune {i}.flac" for i in range(1, 3)]
    for i, q in enumerate(two, 1):
        _song(q, artist="Bilal", title=f"Tune {i}", album="1st Born Second", date="2001", genre="Soul")
    r = F.file_songs(four + two, online=False, settings=s)
    parts = {Path(x["old"]).name: Path(x["new"]).relative_to(root).parts for x in r["songs"]}
    assert all(parts[q.name][3] == "Love for Sale (2006)" for q in four), parts
    assert all(parts[q.name][3] == "Singles" for q in two), parts
    # 3 songs of an album already in its folder: a 4th downloaded later joins it
    for i in range(1, 4):
        d = root / "70's" / "R&B" / "Al Green" / "Call Me (1973)" / f"Song {i}"
        d.mkdir(parents=True)
        (d / f"Al Green - Song {i} (ful).flac").write_bytes(b"x")
    P.KNOWN.clear()
    late = dl / "late" / "04 - Have You Been Making Out OK.flac"
    _song(late, artist="Al Green", title="Have You Been Making Out OK", album="Call Me", date="1973", genre="Soul")
    r = F.file_songs([late], online=False, settings=s)
    assert Path(r["songs"][0]["new"]).relative_to(root).parts[3] == "Call Me (1973)"


def test_year_sources_are_one_list_walked_in_order(tmp_path):
    """Architecture review idea 6 (Andy "build 6"): the online year lookups are one ordered list; a test (or a new
    source) passes its own. The first real answer stops the ones after it."""
    import placement as P
    p = tmp_path / "Somebody - Thing.flac"
    _song(p, artist="Somebody", title="Thing")
    seen = []

    def first(c):
        seen.append("first")
        c["mb"], c["years"]["Fake"] = {"year": 1971, "album": "Fake LP"}, 1971

    def second(c):
        seen.append("second" if not c["mb"] else "second skipped")
    f = P.facts(p, True, {}, folder={"genre": "R&B", "styles": [], "decade": None}, prefer_tags=True,
                sources=[("fake", None, first), ("fake2", None, second)])
    assert f["year"] == 1971 and f["year_from"] == "Fake" and f["album"] == "Fake LP"
    assert seen == ["first", "second skipped"]
    assert [n for n, _, _ in P.year_sources({"lookDiscogs": "Off"})] == ["saved answers", "AcoustID", "Deezer", "MusicBrainz"]
