"""Is this the same recording? One rule for the overnight catalog job, Downloads and the review list (app/samesong.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import samesong as S  # noqa: E402


def _it(name, title, length=200.0, q=1, artist="Belle"):
    return {"item": name, "artist": artist, "title": title, "stem": "", "length": length, "quality": (q,)}


def test_same_song_same_length_keeps_the_better_copy():
    kept, dups = S.copies([_it("mp3", "Belle", 200, 1), _it("flac", "Belle", 201, 2)])
    assert kept == ["flac"] and dups == [("mp3", "flac")]


def test_another_length_is_another_take():  # Sam Cooke's takes stay (Andy Dec 23 17:06)
    kept, dups = S.copies([_it("a", "Belle", 200), _it("b", "Belle", 240)])
    assert kept == ["a", "b"] and not dups


def test_instrumental_goes_when_the_full_version_is_there():  # Andy Dec 24 04:58 UTC
    kept, dups = S.copies([_it("full", "Belle", 200), _it("inst", "Belle (Instrumental)", 185)])
    assert kept == ["full"] and dups == [("inst", "full")]
    kept, dups = S.copies([_it("full", "Belle", 200), _it("inst", "Belle - Instrumental", 185)])
    assert kept == ["full"] and dups == [("inst", "full")]


def test_instrumental_alone_stays():
    kept, dups = S.copies([_it("inst", "Belle (Instrumental)", 185)])
    assert kept == ["inst"] and not dups


def test_remix_is_its_own_song():  # Andy Dec 24 04:58 UTC
    kept, dups = S.copies([_it("full", "Belle", 200), _it("rmx", "Belle (Remix)", 200),
                           _it("rmx inst", "Belle (Remix Instrumental)", 300)])
    assert kept == ["full", "rmx"] and dups == [("rmx inst", "rmx")]


def test_acapella_stays():
    kept, dups = S.copies([_it("full", "Belle", 200), _it("acap", "Belle (Acapella)", 200)])
    assert kept == ["full", "acap"] and not dups


def test_who_ignores_version_and_v2():
    assert S.who("Al Green", "Belle V2") == S.who("Al Green", "Belle (Instrumental)") == S.who("Al Green", "Belle")
    assert S.who("x", "Mix It Up") != S.who("x", "It Up")
