from pathlib import Path

import pytest

from stemsplit.rename import Proposal, _dedupe, apply, clean_part, parse_filename, plan, split_mik_prefix, undo


@pytest.mark.parametrize(
    "stem,expected",
    [
        ("01 - Sade - Sweetest Taboo", ("Sade", "Sweetest Taboo")),
        ("01_Sade-Sweetest Taboo (Remastered)", ("Sade", "Sweetest Taboo")),
        ("03. Daft Punk - One More Time [Radio Edit]", ("Daft Punk", "One More Time")),
        ("A2 - Artist Name - Track Title (Extended Mix)", ("Artist Name", "Track Title")),
        ("Drake ft. Rihanna - Take Care (Official Video)", ("Drake", "Take Care")),
        ("Calvin Harris - Feel So Close feat. Someone", ("Calvin Harris", "Feel So Close")),
        ("www.musicsite.com - Sade - Kiss Of Life", ("Sade", "Kiss Of Life")),
        ("SADE - SMOOTH OPERATOR", ("Sade", "Smooth Operator")),
        ("Simon & Garfunkel – The Boxer", ("Simon & Garfunkel", "The Boxer")),
        ("Dancing With Myself", (None, "Dancing With Myself")),
        ("06 - Mr. Wrong", (None, "Mr. Wrong")),
        ("09 Cousin of Mine", (None, "Cousin of Mine")),
    ],
)
def test_parse_filename(stem, expected):
    assert parse_filename(stem) == expected


@pytest.mark.parametrize(
    "stem,prefix,rest",
    [
        ("Bm - 120 - 01_Sade-Sweetest Taboo", "Bm - 120", "01_Sade-Sweetest Taboo"),
        ("8A - 124 - Artist - Song", "8A - 124", "Artist - Song"),
        ("F#m - 128.5 - Artist - Song", "F#m - 128.5", "Artist - Song"),
        ("12B-90-Artist - Song", "12B - 90", "Artist - Song"),
        ("Ab - Artist - Song", "Ab", "Artist - Song"),
        ("Sade - Sweetest Taboo", "", "Sade - Sweetest Taboo"),
    ],
)
def test_split_mik_prefix(stem, prefix, rest):
    assert split_mik_prefix(stem) == (prefix, rest)


def test_clean_part_keeps_with_in_titles():
    assert clean_part("Dancing With Myself (2001 Remaster)") == "Dancing With Myself"


def test_dedupe_numbers_clashes():
    ps = [Proposal("a.mp3", "Bm - 120 - X - Y.mp3", "filename", "high"), Proposal("b.mp3", "Bm - 120 - X - Y.mp3", "filename", "high")]
    _dedupe(ps, {"a.mp3", "b.mp3"})
    assert [p.new_name for p in ps] == ["Bm - 120 - X - Y.mp3", "Bm - 120 - X - Y (2).mp3"]
    assert ps[1].confidence == "medium"


def test_plan_apply_undo(tmp_path: Path):
    names = ["Bm - 120 - 01_Sade-Sweetest Taboo (Remaster).mp3", "8A - 124 - 02 Daft Punk - One More Time [Edit].mp3", "notes.txt"]
    for n in names:
        (tmp_path / n).write_bytes(b"not really audio")
    props = plan(tmp_path, tmp_path / "plan.csv")
    assert {p.new_name for p in props} == {"Bm - 120 - Sade - Sweetest Taboo.mp3", "8A - 124 - Daft Punk - One More Time.mp3"}
    assert apply(tmp_path, tmp_path / "plan.csv", tmp_path / "log.jsonl") == 2
    assert (tmp_path / "Bm - 120 - Sade - Sweetest Taboo.mp3").exists()
    assert undo(tmp_path, tmp_path / "log.jsonl") == 2
    assert all((tmp_path / n).exists() for n in names)


@pytest.mark.parametrize(
    "text,expected",
    [("Sweetest Taboo 2011", "Sweetest Taboo"), ("Blink-182", "Blink"), ("50 Cent", "Cent"), ("1999", "1999"), ("Track 3 Mix 2", "Track Mix")],
)
def test_strip_numbers(text, expected):
    from stemsplit.rename import strip_numbers

    assert strip_numbers(text) == expected


def test_numbers_removed_after_prefix_only(tmp_path):
    from stemsplit.rename import propose

    f = tmp_path / "Bm - 120 - 07 Sade - Sweetest Taboo 2011 Remaster.mp3"
    f.write_bytes(b"x")
    p = propose(f)
    assert p.new_name == "Bm - 120 - Sade - Sweetest Taboo.mp3"
    assert "numbers removed" in p.note


def test_artist_left_out_when_unsure(tmp_path):
    from stemsplit.rename import propose

    f = tmp_path / "Bb - 90 - 09 Cousin of Mine.mp3"
    f.write_bytes(b"x")  # no tags, filename has no artist
    assert propose(f).new_name == "Bb - 90 - Cousin of Mine.mp3"


def test_all_numbers_removed_after_prefix(tmp_path):
    from stemsplit.rename import propose

    f = tmp_path / "Ab - 98 - 01 - Jackson 5 - I Want You Back 2009.mp3"
    f.write_bytes(b"x")
    assert propose(f).new_name == "Ab - 98 - Jackson - I Want You Back.mp3"


def test_meaningful_brackets_kept_version_brackets_stripped():
    from stemsplit.rename import clean_part, strip_numbers

    assert clean_part("La La (Means I Love You)") == "La La (Means I Love You)"
    assert clean_part("Bad (Extended Dance Version)") == "Bad"
    assert clean_part("Soul Twist / Introduction") == "Soul Twist Introduction"
    assert strip_numbers("Save Your Love (For #1)") == "Save Your Love"
    assert strip_numbers("I Want You Back (Jackson 5)") == "I Want You Back"
    assert strip_numbers("Bad (7' Version)") == "Bad"


def test_artist_album_title_uses_last_part():
    from stemsplit.rename import parse_filename

    assert parse_filename("05 - Stevie Wonder - Talking Book  - You've Got It Bad Girl") == ("Stevie Wonder", "You've Got It Bad Girl")


def test_clashing_versions_keep_mix_name(tmp_path):
    from stemsplit.rename import plan

    for n in ["Am - 118 - Smooth Criminal.mp3", "Am - 118 - Smooth Criminal (Annie Mix).mp3", "Am - 118 - Smooth Criminal (Radio Edit).mp3"]:
        (tmp_path / n).write_bytes(b"x")
    names = {p.new_name for p in plan(tmp_path, tmp_path / "p.csv")}
    assert names == {"Am - 118 - Smooth Criminal.mp3", "Am - 118 - Smooth Criminal (Annie Mix).mp3", "Am - 118 - Smooth Criminal (Radio Edit).mp3"}


def test_truncated_id3v1_title_uses_filename(tmp_path, monkeypatch):
    from stemsplit import rename
    from stemsplit.rename import propose

    f = tmp_path / "Dm - 88 - 14.Girl Don't Take Your Love From Me.mp3"
    f.write_bytes(b"x")
    monkeypatch.setattr(rename, "read_tags", lambda p: ("Gladys Knight", "Girl Don't Take Your Love From"))
    assert propose(f).new_name == "Dm - 88 - Gladys Knight - Girl Don't Take Your Love From Me.mp3"


def test_blank_files_skipped(tmp_path):
    from stemsplit.rename import is_blank_file, plan

    (tmp_path / "Bm - 90 - Blank - Song.mp3").write_bytes(b"\0" * 300_000)
    (tmp_path / "Bm - 90 - Real - Song.mp3").write_bytes(b"\0" * 1000 + b"x")
    assert is_blank_file(tmp_path / "Bm - 90 - Blank - Song.mp3")
    assert [p.old_name for p in plan(tmp_path, tmp_path / "p.csv")] == ["Bm - 90 - Real - Song.mp3"]


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Funky Drummer (Parts 1 & 2)", "Funky Drummer"),
        ("Soul Power Parts 1 & 2", "Soul Power"),
        ("Make It Funky (Part 1) (Single Version (Stereo))", "Make It Funky"),
        ("Get On The Good Foot, Pt. 1 (Single Version (Stereo))", "Get On The Good Foot"),
        ("There Was A Time (I Got Move) (Studio Version))", "There Was A Time (I Got Move)"),
        ("Where You There _ [False Start] (Takes 1-4)", "Where You There [False Start]"),
        ("Let's Make Tonight (An Evening To Remember", "Let's Make Tonight (An Evening To Remember)"),
        ("Superwoman ( Where Were You When I Needed You )", "Superwoman (Where Were You When I Needed You)"),
    ],
)
def test_title_cleanup_edge_cases(raw, expected):
    from stemsplit.rename import clean_part, strip_numbers

    out = clean_part(raw)
    if any(c.isdigit() for c in out):
        out = strip_numbers(out)
    assert out == expected


def _write_plan(path, pairs):
    import csv

    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["old_name", "new_name", "source", "confidence", "note"])
        w.writeheader()
        for o, n in pairs:
            w.writerow({"old_name": o, "new_name": n})


def test_apply_handles_waiting_names_swaps_and_resume(tmp_path):
    from stemsplit.rename import apply, undo

    for n in ["a.mp3", "b.mp3", "x.mp3", "y.mp3", "done.mp3"]:
        (tmp_path / n).write_text(n)
    # b -> a.mp3 must wait until a.mp3 moves on; x and y swap; c.mp3 was already renamed to done.mp3.
    _write_plan(tmp_path / "p.csv", [("b.mp3", "a.mp3"), ("a.mp3", "a (3).mp3"), ("x.mp3", "y.mp3"), ("y.mp3", "x.mp3"), ("c.mp3", "done.mp3")])
    assert apply(tmp_path, tmp_path / "p.csv", tmp_path / "log.jsonl") == 4
    assert (tmp_path / "a.mp3").read_text() == "b.mp3"
    assert (tmp_path / "a (3).mp3").read_text() == "a.mp3"
    assert (tmp_path / "y.mp3").read_text() == "x.mp3" and (tmp_path / "x.mp3").read_text() == "y.mp3"
    assert not list(tmp_path.glob(".stemsplit-tmp-*"))
    undo(tmp_path, tmp_path / "log.jsonl")
    for n in ["a.mp3", "b.mp3", "x.mp3", "y.mp3"]:
        assert (tmp_path / n).read_text() == n


def test_apply_refuses_to_overwrite_unrelated_file(tmp_path):
    from stemsplit.rename import apply

    (tmp_path / "a.mp3").write_text("a")
    (tmp_path / "keep.mp3").write_text("keep")
    _write_plan(tmp_path / "p.csv", [("a.mp3", "keep.mp3")])
    with pytest.raises(FileExistsError):
        apply(tmp_path, tmp_path / "p.csv", tmp_path / "log.jsonl")
    assert (tmp_path / "keep.mp3").read_text() == "keep"
