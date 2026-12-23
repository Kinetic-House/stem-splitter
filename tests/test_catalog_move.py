"""Andy's catalog (Dec 23): a folder moves into Era / Genre / Artist / Album (year) / Song /, names lose tempo and key
(they go in the file info), and the app keeps every record of the song; undo puts it all back."""
import json
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def _flac(p, seed, **tags):
    write(p, song_audio(seed, secs=8))
    from mutagen.flac import FLAC
    f = FLAC(str(p))
    if f.tags is None:
        f.add_tags()
    for k, v in tags.items():
        f[k] = v
    f.save(padding=lambda i: 4096)
    return p


def _world(tmp_path, monkeypatch):
    root, nb, E, L = setup(tmp_path, monkeypatch)
    monkeypatch.setenv("STEMAPP_HOME", str(tmp_path / "Stem App"))
    E._nb()
    import catalog_move as M
    return root, E, M


def test_motown_song_moves_with_its_stems_and_records(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    song = _flac(root / "Motown" / "Al Green - Love and Happiness - G#m.flac", 1,
                 album="Greatest Hits", date="2001", originaldate="1972-10-01")
    stem = _flac(root / "Motown" / "Al Green - Love and Happiness - G#m (drm).flac", 2)
    (root / "Motown" / (stem.name + ".asd")).write_bytes(b"asd")
    fill = _flac(root / "Motown" / "Stems" / "Al Green - Love and Happiness - G#m (fill16).flac", 3)
    rel = E.path_to_rel(song)
    E.save_mark(song, drop=1.0)
    before = E.mark_of(song)
    E._write(E.STATE / "tray.json", [{"rel": rel, "st": "waiting"}])
    E._write(E.STATE / "test-runs.json", {"runs": [{"id": 1, "rels": [rel]}]})
    st = stem.stat()

    plan = M.plan("Motown", online=False)
    P = json.loads(plan.read_text())
    r = P["rows"][0]
    # compilation album: no original album known offline -> Singles; first year from the original-date tag
    assert r["era"] == "70's" and r["genre"] == "R&B" and r["album"] == "Singles"
    assert r["to"].endswith("70's/R&B/Al Green/Singles/Love and Happiness")
    assert song.exists()  # a plan moves nothing

    undo = M.apply(plan)
    dest = root / "70's" / "R&B" / "Al Green" / "Singles" / "Love and Happiness"
    nsong = dest / "Al Green - Love and Happiness (ful).flac"
    nstem = dest / "Al Green - Love and Happiness (drm).flac"
    assert nsong.exists() and nstem.exists() and (dest / (nstem.name + ".asd")).exists()
    assert (dest / "Al Green - Love and Happiness (fill16).flac").exists()
    assert not song.exists()
    # tempo/key in the file info, size and date untouched
    import catalog as C
    assert C.key_tag(nstem) == "G#m" and nstem.stat().st_size == st.st_size and nstem.stat().st_mtime_ns == st.st_mtime_ns
    assert E.song_key(nsong) == "G#m"
    # the app still knows the song
    nrel = E.path_to_rel(nsong)
    assert E.mark_of(nsong).get("drop") == before.get("drop")
    assert E._read(E.STATE / "tray.json", [])[0]["rel"] == nrel
    assert E._read(E.STATE / "test-runs.json", {})["runs"][0]["rels"] == [nrel]
    assert E.stem_path(nsong, "drm") == nstem

    M.undo(undo)
    assert song.exists() and stem.exists() and fill.exists() and not dest.exists()
    assert E._read(E.STATE / "tray.json", [])[0]["rel"] == rel
    assert E.mark_of(song).get("drop") == before.get("drop")


def test_era_and_genre_words():
    import catalog as C
    assert C.era_of(1969) == "60's" and C.era_of(2011) == "2010's"
    g = C.genre_of("Classic Rock & Pop/80's/Hard Rock")
    assert g == {"genre": "Rock", "styles": ["Hard Rock"], "decade": 1980}
    assert C.genre_of("R&B/New R&B/Janet Jackson Songs")["genre"] == "R&B"
    assert C.genre_of("Test Mixed 4")["genre"] is None


def test_clashing_titles_get_v2(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    _flac(root / "Motown" / "A - Song - C.flac", 1, album="LP", originaldate="1965")
    _flac(root / "Motown" / "A - Song - D.flac", 2, album="LP", originaldate="1965")
    P = json.loads(M.plan("Motown", online=False).read_text())
    tos = sorted(Path(r["to"]).name for r in P["rows"])
    assert tos == ["Music Stems (set aside)", "Song"]  # same artist, title and length: one copy (Andy Dec 23)
    assert all("/60's/R&B/A/LP (1965)/" in r["to"] for r in P["rows"] if not r.get("duplicate_of"))


def test_earliest_year_wins_and_album_names_are_cleaned(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    _flac(root / "Motown" / "Barry White - Let the Music Play - C.flac", 1,
          album="Let the Music Play (2015 Remaster)", date="1976", originaldate="2015")
    r = json.loads(M.plan("Motown", online=False).read_text())["rows"][0]
    assert r["era"] == "70's" and r["year_from"] == "file date"
    assert r["to"].endswith("/70's/R&B/Barry White/Let the Music Play (1976)/Let the Music Play")


def test_musicbrainz_pick_skips_compilations():
    import catalog as C
    rg = lambda t, typ, sec=(): {"title": t, "primary-type": typ, "secondary-types": list(sec)}  # noqa: E731
    recs = [
        {"title": "Car Wash", "first-release-date": "1989", "artist-credit": [{"name": "Rose Royce"}],
         "releases": [{"date": "1989", "release-group": rg("Hits", "Album", ["Compilation"])}]},
        {"title": "Car Wash", "first-release-date": "1976-09", "artist-credit": [{"name": "Rose Royce"}],
         "releases": [{"date": "1976-09", "release-group": rg("Car Wash", "Single")},
                      {"date": "1976-09", "release-group": rg("Car Wash: The Original Soundtrack", "Album", ["Soundtrack"])}]},
        {"title": "Car Wash", "first-release-date": "1970", "artist-credit": [{"name": "Someone Else"}], "releases": []},
    ]
    assert C._pick(recs, "Rose Royce", "Car Wash") == {"year": 1976, "album": "Car Wash: The Original Soundtrack"}
    assert C.lookup_title("Let The Music Play Alt 2") == "Let The Music Play"
    assert C.clean_album("Fulfillingness' First Finale (1991 CD)") == "Fulfillingness' First Finale"


def test_genre_from_any_layout():
    import catalog as C
    assert C.genre_of("2020's/Electronic/Kaytranada/Singles/Song")["genre"] == "Electronic"
    assert C.genre_of("Soul/70's") == {"genre": "R&B", "styles": ["Soul"], "decade": 1970}
    assert C.genre_of("Funk")["genre"] == "R&B"
    assert C.genre_of("Misc/Popcaan")["genre"] is None
    assert C.genre_of("Motown")["genre"] == "R&B"


def test_song_already_in_place_stays(tmp_path, monkeypatch):
    import catalog_move as M
    import engine as E
    monkeypatch.setattr(E, "ROOT", tmp_path)
    d = tmp_path / "70's" / "R&B" / "Al Green" / "Singles" / "Belle"
    d.mkdir(parents=True)
    song = d / "Al Green - Belle (ful).flac"
    song.write_bytes(b"x")
    f = {"artist": "Al Green", "title": "Belle", "year": 1977, "album": "Singles", "album_year": None, "genre": "R&B"}
    dest, moves = M._dest(song, f, set(), files=[song])
    assert dest == d and moves == [[str(song), str(song)]]


def test_review_flags_unsure_rows():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import catalog_review as R
    ok = {"artist": "Al Green", "title": "Belle", "year_from": "MusicBrainz", "years": {"MusicBrainz": 1977,
          "file info": 1977}, "stems": "ok", "to": "/x/Belle"}
    assert R.reasons(ok) == []
    assert R.reasons({**ok, "year_from": "today's folder"})
    assert R.reasons({**ok, "years": {"MusicBrainz": 1977, "file date": 2003}})
    assert R.reasons({**ok, "title": "03 - Belle [WEB-FLAC]"})
    assert R.reasons({**ok, "to": "/x/Belle V2"})


def test_file_info_beats_a_garbled_name(tmp_path, monkeypatch):
    import catalog_move as M
    import engine as E
    import numpy as np
    import soundfile as sf
    from mutagen.flac import FLAC
    monkeypatch.setattr(E, "ROOT", tmp_path)
    p = tmp_path / "Hip Hop" / "2000's" / "Shady - My Ne Is (ful).flac"
    p.parent.mkdir(parents=True)
    sf.write(str(p), np.zeros((4410, 2), "float32"), 44100, format="FLAC")
    f = FLAC(str(p)); f["artist"] = "Eminem"; f["title"] = "My Name Is"; f["date"] = "1999"; f.save()
    r = M._facts(p, False, {})
    assert (r["artist"], r["title"], r["name_from"]) == ("Eminem", "My Name Is", "file info")
    assert r["name_was"] == "Shady - My Ne Is"
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import catalog_review as R
    assert any("disagree" in x for x in R.reasons({**r, "stems": "ok", "to": "/x"}))


def test_sound_lookup_fixes_an_untagged_garbled_name(tmp_path, monkeypatch):
    import catalog as C
    import catalog_move as M
    import engine as E
    monkeypatch.setattr(E, "ROOT", tmp_path)
    p = tmp_path / "Hip Hop" / "2000's" / "Shady - My Ne Is (ful).wav"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"RIFF")
    monkeypatch.setattr(C, "lookup", lambda a, t, mbid="", cache=None: {"year": 1999, "album": "The Slim Shady LP"} if mbid else None)
    monkeypatch.setattr(C, "fingerprint", lambda p, cache=None: {"artist": "Eminem", "title": "My Name Is", "mbid": "x", "score": .95, "year": 1999, "album": "The Slim Shady LP", "album_year": 1999, "single": False})
    r = M._facts(p, True, {})
    assert (r["artist"], r["title"], r["name_from"], r["year"]) == ("Eminem", "My Name Is", "sound (AcoustID)", 1999)
    assert r["name_was"] == "Shady - My Ne Is" and r["album"] == "The Slim Shady LP"


def test_review_finds_duplicates_and_split_artists():
    import catalog_review as R
    rows = [{"song": "a", "artist": "Prince", "title": "Kiss", "genre": "Pop"},
            {"song": "b", "artist": "Prince", "title": "Kiss", "genre": "R&B"},
            {"song": "c", "artist": "Al Green", "title": "Belle", "genre": "R&B"}]
    lib = R.library_reasons(rows)
    assert any("duplicate" in x for x in lib["a"]) and any("split" in x for x in lib["b"]) and "c" not in lib
    assert R.kind("years found disagree: x") == "year" and R.kind("duplicate: 2") == "duplicates"


def test_duplicate_keeps_the_copy_with_stems(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    a = _flac(root / "Motown" / "Al Green - Belle.flac", 1, originaldate="1977")
    _flac(root / "Motown" / "Al Green - Belle (drm).flac", 2)
    b = _flac(root / "R&B" / "Old R&B" / "Al Green - Belle.flac", 3, originaldate="1977")
    plan = M.plan("", online=False)
    P = json.loads(plan.read_text())
    dup = [r for r in P["rows"] if r.get("duplicate_of")]
    assert len(dup) == 1 and dup[0]["song"] == str(b) and dup[0]["duplicate_of"] == str(a)
    undo = M.apply(plan)
    gone = root / "Music Stems (set aside)" / "R&B" / "Old R&B" / "Al Green - Belle.flac"  # Andy Dec 23 20:36
    assert gone.exists() and not b.exists()
    assert (root / "70's" / "R&B" / "Al Green" / "Singles" / "Belle" / "Al Green - Belle (ful).flac").exists()
    M.undo(undo)
    assert a.exists() and b.exists() and not gone.exists()


def test_stems_with_no_full_song_go_to_removed(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    _flac(root / "Hip Hop" / "2000's" / "Jay-Z - Song.flac", 1, originaldate="2001")
    lone = _flac(root / "Hip Hop" / "2000's" / "Stems" / "UGK - Int'l Players (drm).flac", 2)
    (lone.parent / (lone.name + ".asd")).write_bytes(b"asd")
    plan = M.plan("", online=False)
    P = json.loads(plan.read_text())
    orph = sorted(Path(r["song"]).name for r in P["rows"] if r.get("orphan"))
    assert orph == ["UGK - Int'l Players (drm).flac", "UGK - Int'l Players (drm).flac.asd"]
    undo = M.apply(plan)
    gone = root / "Music Stems (set aside)" / "Hip Hop" / "2000's" / "Stems" / lone.name  # Andy Dec 23 20:40
    assert gone.exists() and not lone.exists()
    M.undo(undo)
    assert lone.exists()


def test_apply_one_genre_at_a_time():
    import catalog_move as M
    rows = [{"song": "a", "genre": "R&B"}, {"song": "b", "genre": "Pop"}, {"song": "c", "duplicate_of": "a"},
            {"song": "d", "orphan": True}]
    assert [r["song"] for r in M._genre_rows(rows, "R&B")] == ["a", "c"]
    assert [r["song"] for r in M._genre_rows(rows, "Removed")] == ["d"]
    assert len(M._genre_rows(rows, None)) == 4


def test_album_keeps_one_era(tmp_path, monkeypatch):
    """Andy Dec 23: an album's songs share the album's era (a 2018 lead single stays with its 2020 album)."""
    root, E, M = _world(tmp_path, monkeypatch)
    base = {"artist": "Thundercat", "album": "It Is What It Is", "genre": "Electronic", "styles": []}
    a = {**base, "title": "King of the Hill", "year": 2018, "album_year": 2018, "album_year_from": "song"}
    b = {**base, "title": "Black Qualls", "year": 2020, "album_year": 2020, "album_year_from": "song"}
    M._same_album([a, b])
    taken = set()
    da, _ = M._dest(root / "x" / "a.flac", a, taken, files=[])
    db, _ = M._dest(root / "x" / "b.flac", b, taken, files=[])
    assert da.parent == db.parent and da.parent.relative_to(root).parts[0] == "2020's"
    assert da.parent.name == "It Is What It Is (2020)" and da.parent.parent.name == "Thundercat"
    single = {**base, "album": "Singles", "title": "Them Changes", "year": 2015, "album_year": None}
    ds, _ = M._dest(root / "x" / "c.flac", single, taken, files=[])
    assert ds.relative_to(root).parts[0] == "2010's"
    # a new download joins the album folder that's already there
    home = root / "2020's" / "Electronic" / "Thundercat" / "It Is What It Is (2020)"
    home.mkdir(parents=True)
    late = {**base, "title": "Dragonball Durag", "year": 2019, "album_year": 2019, "album_year_from": "song"}
    dl, _ = M._dest(root / "x" / "d.flac", late, set(), files=[], join=True)
    assert dl.parent == home


def test_deezer_only_when_musicbrainz_knows_nothing(monkeypatch):
    import catalog as C
    calls = []

    def fake(url):
        calls.append(url)
        if "/search" in url:
            return {"data": [{"title": "Sincere (Re-Cue'D)", "title_short": "Sincere", "duration": 337,
                              "artist": {"name": "MJ Cole"}, "album": {"id": 7}},
                             {"title_short": "Sincere", "duration": 200, "artist": {"name": "Someone Else"}, "album": {"id": 8}}]}
        return {"release_date": "1998-05-01", "title": "Sincere (Remastered)", "record_type": "single"}
    monkeypatch.setattr(C, "_dz", fake)
    cache = {}
    got = C.deezer_lookup("MJ Cole", "Sincere", 336, cache)
    assert got == {"year": 1998, "album": "Sincere", "single": True}
    n = len(calls)
    assert C.deezer_lookup("MJ Cole", "Sincere", 336, cache) == got and len(calls) == n  # kept
    assert C.deezer_lookup("MJ Cole", "Sincere", 100, {}) is None  # wrong length: not this recording


def test_electronic_songs_nothing_can_place_go_in_2020s(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    assert M._in_electronic(root / "Electronic" / "UKG" / "x.flac")
    assert not M._in_electronic(root / "Old R&B" / "x.flac")


def test_sure_only_holds_unsure_songs_and_their_duplicates():
    import catalog_move as M
    ok = {"song": "a", "artist": "Al Green", "title": "Tired", "year": 1972, "year_from": "MusicBrainz",
          "years": {"MusicBrainz": 1972}, "genre": "R&B", "to": "/x/Tired", "name_from": "file info", "stems": "ok"}
    folder = {**ok, "song": "b", "title": "Belle", "year_from": "today's folder", "years": {}}
    unsure = {**ok, "song": "c", "title": "Simply Beautiful", "year_from": "none", "year": None, "years": {}}
    dup = {"song": "d", "duplicate_of": "c"}
    sure, held = M._sure_rows([ok, folder, unsure, dup])
    assert [r["song"] for r in sure] == ["a", "b"] and [r["song"] for r in held] == ["c", "d"]


def test_new_layout_stems_go_beside_the_song(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    song = root / "70's" / "R&B" / "Al Green" / "Call Me (1973)" / "Tired" / "Al Green - Tired (ful).flac"
    old = root / "Old R&B" / "Al Green - Tired.flac"
    assert E.stems_dir(song) == song.parent and E.stems_dir(old) == old.parent / "Stems"
    link = tmp_path / "link"
    (link / "x").mkdir(parents=True)
    (link / "x" / "Al Green - Tired (drm).flac").write_bytes(b"1")
    (link / ".stemsplit-state.json").write_text(json.dumps({"done": {"a": {"files": ["x/Al Green - Tired (drm).flac"]}}}))
    song.parent.mkdir(parents=True)
    assert E._move_stems(link, tmp_path / "wrong", {"Al Green - Tired": song.parent}) == 1
    assert (song.parent / "Al Green - Tired (drm).flac").exists()


def test_split_library_finds_filed_songs_without_stems(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import split_library as S
    d = root / "70's" / "R&B" / "Al Green" / "Call Me (1973)" / "Tired"
    song = _flac(d / "Al Green - Tired (ful).flac", 1)
    _flac(root / "Old R&B" / "Al Green - Other.flac", 2)
    got = S.needs("R&B")
    assert [(s, st) for s, st in got] == [(song, "no stems")]
    called = []
    monkeypatch.setattr(E, "_split", lambda folder, songs: called.append(songs))
    S.run("R&B")
    assert called == [[song]]


def test_cache_writes_merge(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    a, b = {"x": 1}, {"y": 2}
    M.save_cache(a)
    M.save_cache(b)  # b never saw x: it must not erase it
    assert E._read(M._mb_cache_file(), {}) == {"x": 1, "y": 2} and b == {"x": 1, "y": 2}


def test_original_year_tag_skips_the_slow_lookups(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import catalog as C
    song = _flac(root / "Motown" / "Al Green - Tired.flac", 1, artist="Al Green", title="Tired", album="Call Me",
                 originaldate="1973")
    monkeypatch.setattr(C, "lookup", lambda *a, **k: (_ for _ in ()).throw(AssertionError("looked up")))
    f = M._facts(song, True, {})
    assert f["year"] == 1973 and f["album"] == "Call Me"


def test_acoustid_answer_gives_year_and_original_album():
    import catalog as C
    r = {"results": [{"score": 0.95, "recordings": [{"id": "r1", "title": "Tired of Being Alone",
          "artists": [{"name": "Al Green"}], "releasegroups": [
              {"title": "Greatest Hits", "type": "Album", "secondarytypes": ["Compilation"], "releases": [{"date": {"year": 1975}}]},
              {"title": "Al Green Gets Next to You", "type": "Album", "releases": [{"date": {"year": 1971}}, {"date": {"year": 2003}}]},
              {"title": "Tired of Being Alone", "type": "Single", "releases": [{"date": {"year": 1971}}]}]}]}]}
    b = C.acoustid_best(r)
    assert b["year"] == 1971 and b["album"] == "Al Green Gets Next to You" and b["album_year"] == 1971 and not b["single"]
    assert C.acoustid_best({"results": [{"score": 0.5, "recordings": []}]}) is None


def test_lookup_order_sound_then_deezer_then_musicbrainz(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import catalog as C
    song = _flac(root / "Electronic" / "MJ Cole - Sincere.flac", 1)
    calls = []
    monkeypatch.setattr(C, "fingerprint", lambda p, c: calls.append("fp") or None)
    monkeypatch.setattr(C, "deezer_lookup", lambda *a: calls.append("dz") or {"year": 2018, "album": "Sincere", "single": True})
    monkeypatch.setattr(C, "lookup", lambda *a: calls.append("mb") or None)
    f = M._facts(song, True, {})
    assert calls == ["fp", "dz", "mb"] and f["year"] == 2018 and f["year_from"] == "Deezer" and f["album"] == "Singles"


def test_discogs_takes_the_original_pressing():
    import catalog as C
    res = [{"title": "MJ Cole - Sincere", "year": "1998", "format": ["Vinyl", '12"', "White Label"]},
           {"title": "MJ Cole - Sincere", "year": "2000", "format": ["CD", "Album"]},
           {"title": "Various - Ministry Of Sound", "year": "1999", "format": ["CD", "Compilation"]},
           {"title": "MJ Cole - Sincere (Remastered)", "year": "2010", "format": ["File", "Album"]}]
    b = C.discogs_best(res, "MJ Cole")
    assert b["year"] == 1998 and b["single"] and b["album"] is None
    assert C.discogs_best([], "x") is None


def test_album_mates_reuse_the_album_answer(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import catalog as C
    a = _flac(root / "Motown" / "B.B. King - Three.flac", 1, artist="B.B. King", title="Three", album="Singin' the Blues")
    b = _flac(root / "Motown" / "B.B. King - Bad Luck.flac", 2, artist="B.B. King", title="Bad Luck", album="Singin' the Blues")
    calls = []
    monkeypatch.setattr(C, "fingerprint", lambda p, c: calls.append(p) or {"artist": "B.B. King", "title": "Three",
                        "mbid": "", "score": .98, "year": 1951, "album": "Singin' the Blues", "album_year": 1957, "single": False})
    cache = {}
    fa = M._facts(a, True, cache)
    fb = M._facts(b, True, cache)
    assert len(calls) == 1 and fb["album_year"] == 1957 and fa["year"] == 1951


def test_reissue_years_are_not_a_doubt_when_the_earliest_is_firm():
    import catalog_move as M
    base = {"artist": "Al Green", "title": "Tired", "genre": "R&B", "to": "/x/Tired", "name_from": "file info", "stems": "ok"}
    firm = {**base, "song": "a", "year": 1971, "year_from": "Discogs", "years": {"Discogs": 1971, "file date": 2003}}
    loose = {**base, "song": "b", "title": "Belle", "year": 1977, "year_from": "file date", "years": {"file date": 1977, "Deezer": 2010}}
    sure, held = M._sure_rows([firm, loose])
    assert [r["song"] for r in sure] == ["a"] and [r["song"] for r in held] == ["b"]


def test_web_answers_settle_unsure_songs(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    song = _flac(root / "Motown" / "The Falcons - You're So Fine.flac", 1)
    row = {"song": str(song), "artist": "The Falcons", "title": "You're So Fine", "album": "Singles", "album_year": None,
           "genre": "R&B", "styles": [], "key": "", "bpm": None, "year": None, "year_from": "none", "years": {},
           "to": str(root / "Unknown era" / "x"), "name_from": "file name", "stems": "ok"}
    assert M._sure_rows([dict(row)])[0] == []
    rows = [row]
    assert M._use_answers(rows, {str(song): {"year": 1959, "album": "Singles", "source": "https://example.org"}}) == 1
    assert rows[0]["era"] == "50's" and "50's/R&B/The Falcons/Singles/You're So Fine" in rows[0]["to"]
    sure, held = M._sure_rows(rows)
    assert len(sure) == 1 and not held


def test_songs_in_2010s_and_2020s_keep_that_era(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    f = {"artist": "Art of Noise", "title": "Moments in Love", "album": "Who's Afraid of the Art of Noise",
         "album_year": 1984, "year": 1983, "genre": "Pop", "styles": []}
    d, _ = M._dest(root / "2010's" / "Pop" / "x" / "Moments in Love" / "a.flac", dict(f), set(), files=[])
    assert d.relative_to(root).parts[0] == "2010's"
    d2, _ = M._dest(root / "Classic Rock & Pop" / "a.flac", dict(f), set(), files=[])
    assert d2.relative_to(root).parts[0] == "80's"


def test_compilations_never_become_album_folders(tmp_path, monkeypatch):
    """Andy Dec 23 17:20: J.J. Barnes went to 2010's/"The Complete Stax-Volt Soul Singles, Vol. 2 (2018)"."""
    root, E, M = _world(tmp_path, monkeypatch)
    import catalog as C

    def fake(url):
        if "/search" in url:
            return {"data": [{"title_short": "Baby Please Come Back Home", "duration": 150,
                              "artist": {"name": "J.J. Barnes"}, "album": {"id": 1}},
                             {"title_short": "Baby Please Come Back Home", "duration": 150,
                              "artist": {"name": "J.J. Barnes"}, "album": {"id": 2}}]}
        if url.endswith("/1"):
            return {"release_date": "2018-01-01", "title": "The Complete Stax - Volt Soul Singles, Vol. 2",
                    "record_type": "compile", "artist": {"name": "Various Artists"}}
        return {"release_date": "1967-06-01", "title": "Baby Please Come Back Home", "record_type": "single",
                "artist": {"name": "J.J. Barnes"}}
    monkeypatch.setattr(C, "_dz", fake)
    got = C.deezer_lookup("J.J. Barnes", "Baby Please Come Back Home", 150, {})
    assert got == {"year": 1967, "album": "Baby Please Come Back Home", "single": True}
    assert C.compilation_album("The Complete Stax - Volt Soul Singles, Vol. 3- 1972-1975")
    assert not C.compilation_album("Singles") and not C.compilation_album("Curtis")
    song = _flac(root / "Motown" / "J.J. Barnes - Sweet Sherry.flac", 1)
    monkeypatch.setattr(C, "fingerprint", lambda p, c: None)
    monkeypatch.setattr(C, "discogs_lookup", lambda *a: {"year": 1967, "album": "The Complete Stax Singles", "single": False})
    f = M._facts(song, True, {})
    assert f["album"] == "The Complete Stax Singles" and f["comp_album"] and f["year"] == 1967
    assert C.range_start("The Complete Stax - Volt Soul Singles, Vol. 2- 1968-1971") == 1968
    box = {"artist": "J.J. Barnes", "album": "The Complete Stax - Volt Soul Singles, Vol. 2- 1968-1971", "year": 1969,
           "album_year": 1968, "album_year_from": "album", "comp_album": True}
    late = dict(box, year=1970, album_year=None, album_year_from="song")
    M._same_album([box, late])
    assert late["album_year"] == 1968
    hits = [{"artist": "Little Milton", "album": "30 Beats", "year": y, "album_year": None, "album_year_from": "song",
             "comp_album": True} for y in (1965, 1971)]
    M._same_album(hits)
    assert {h["album_year"] for h in hits} == {1965}


def test_duets_and_features_file_under_the_main_artist(tmp_path, monkeypatch):
    """Andy Dec 23 17:36: "For any duets or features file under the main artist"."""
    root, E, M = _world(tmp_path, monkeypatch)
    import catalog as C
    known = frozenset({"johnnie taylor", "isaac hayes", "janet jackson"})
    assert C.main_artist("Johnnie Taylor & Carla Thomas", known) == "Johnnie Taylor"
    assert C.main_artist("Isaac Hayes and David Porter", known) == "Isaac Hayes"
    assert C.main_artist("Janet Jackson feat. BLACKstreet", known) == "Janet Jackson"
    assert C.main_artist("Someone ft. Other") == "Someone"
    assert C.main_artist("Janet Jackson Feat\u2024 Carly Simon") == "Janet Jackson"
    assert C.main_artist("Sam & Dave", known) == "Sam & Dave"  # a duo, not a duet
    assert C.main_artist("Barbara and Joe", known) == "Barbara and Joe"
    assert C.main_artist("Diana Ross & The Supremes", frozenset({"diana ross"})) == "Diana Ross & The Supremes"
    M._KNOWN["a"] = known
    f = {"artist": "Johnnie Taylor & Carla Thomas", "title": "Just Keep On Loving Me", "album": "Singles", "year": 1969,
         "album_year": None, "genre": "R&B"}
    d, _ = M._dest(root / "Motown" / "x.flac", f, set(), files=[])
    assert d.parent.name == "Singles" and d.parent.parent.name == "Johnnie Taylor" and f["era"] == "60's"
    M._KNOWN.clear()


def test_instrumental_is_never_a_copy_of_the_vocal():
    """Dec 23: Starjunk 95 "Grimestar" and "Grimestar (Instrumental)" (same length) were both set aside as copies."""
    from pathlib import Path
    import catalog_move as M
    assert M._version("Grimestar (Instrumental)", Path("x.flac")) == ("instrumental",)
    assert M._version("Grimestar", Path("Starjunk 95 - Grimestar.flac")) == ()
    assert M._version("Grimestar", Path("Starjunk 95 - Grimestar (Inst).flac")) == ("instrumental",)
