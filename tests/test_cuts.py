"""Live versions and alternate cuts are spotted before the file check and only marked (Andy, Dec 27 2026)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cuts as K  # noqa: E402
from test_downloads import _setup  # noqa: E402
from test_filing import _song  # noqa: E402

SR = 44100


@pytest.mark.parametrize("title,album,want", [
    ("The Ghetto (Live)", "", "live"), ("The Ghetto - Live", "", "live"), ("Song", "Marvin Gaye Live!", "live"),
    ("Bring It On Home to Me (Live at the Harlem Square Club, Miami, FL - January 1963)", "", "live"),
    ("Song", "Frampton Comes Alive!", "live"), ("Song", "MTV Unplugged", "live"), ("Song", "Live at the Apollo", "live"),
    ("She Has Funny Cars (Live May 1969, The Filmore)", "", "live"), ("Song (Live - 02.01.1968 Matrix)", "", "live"),
    ('Song (BBC "Sounds Of The Seventies" Sessions 23/06/1970)', "", "live"),
    ("Riders on the Storm (L.A. Woman sessions)", "", "alt"), ("Care Of Cell 44 (Takes 1 & 2 Backing Track)", "", "alt"),
    ("Looking The World Over (Undubbed Version)", "", "alt"), ("Acoustic Soul", "Acoustic Soul", None),
    ("Ghetto Child (Demo)", "", "alt"), ("Song [Alternate Take]", "", "alt"), ("Let The Music Play Alt 2", "", "alt"),
    ("Song (Take 3)", "", "alt"), ("Baby Come Back - Re-Recorded", "", "alt"),
    # songs whose own name holds the word, and versions that are the same performance or a song of their own
    ("Live and Let Die", "", None), ("Live Your Life (feat. Rihanna)", "", None), ("Take Five", "", None),
    ("Song", "Live Through This", None), ("Learning to Live", "", None), ("Song (Where I Want to Live)", "", None),
    ("Demolition Man", "", None), ("Move on Up (Extended Version)", "Curtis", None), ("Song - 2011 Remaster", "", None),
    ("What's Going On (Mono Single Version)", "", None), ("Song (Kaytranada Remix)", "", None), ("Song (feat. Demo)", "", None),
])
def test_words(title, album, want):
    got = K.words(title, album)
    assert (got and got["kind"]) == want, got


REL = [[162, "studio", "a"], [164, "studio", "b"], [326, "live", "Song (Live at the Harlem Square Club)"]]


def test_length():
    assert K.by_length(166, REL) is None and K.is_studio(166, REL)
    live = K.by_length(325.4, REL)
    assert live["kind"] == "live" and not live["sure"] and "Harlem" in live["why"]
    assert K.by_length(240, REL) is None  # a radio edit or a long version, not another cut
    assert K.by_length(325.4, REL, "Song (Dub Mix)") is None  # a song of its own
    assert K.by_length(326, REL[2:]) is None and K.by_length(240, None) is None  # no studio release to compare with
    assert K.by_length(264, [[256, "studio", "a"], [263, "live", "b (Live)"]]) is None  # too near the studio one (Avalon)


def test_deezer_hits_are_only_this_song_by_this_artist():
    h = lambda t, a, s, al="Al": {"title": t, "artist": {"name": a}, "duration": s, "album": {"title": al}}  # noqa: E731
    got = K._sort([h("Respect", "Aretha Franklin", 147), h("Respect (Live)", "Aretha Franklin", 200), h("Respect", "Otis Redding", 130),
                   h("Respect (Karaoke Version)", "Aretha Franklin", 150), h("Respect", "Aretha Franklin", 220, "Live at Fillmore West")],
                  "Aretha Franklin", "Respect")
    assert [(s, k) for s, k, _n in got] == [(147, "studio"), (200, "live"), (220, "live")]


def _music(sec=60):
    t = np.arange(SR * sec) / SR
    return sum(np.sin(2 * np.pi * f * t) / (i + 1) for i, f in enumerate([110, 220, 440, 880, 1320, 1760, 2640])) * 0.1


def _claps(sec):
    r, n = np.random.default_rng(0), SR * sec
    c = np.zeros(n)
    for a in r.integers(0, n - 1500, sec * 800):
        c[a:a + 1500] += np.exp(-np.arange(1500) / 200) * r.normal(0, 0.05, 1500)
    return c


def test_crowd(tmp_path):
    import soundfile as sf
    x, r = _music(), np.random.default_rng(1)
    hiss = x + r.normal(0, 0.0003, len(x))
    hiss[-SR * 8:] = r.normal(0, 0.0003, SR * 8)  # a studio song ending in tape hiss
    sf.write(tmp_path / "studio.flac", hiss, SR)
    y = hiss.copy()
    y[-SR * 8:] += _claps(8)
    sf.write(tmp_path / "live.flac", np.clip(y, -1, 1), SR)
    assert K.crowd(tmp_path / "studio.flac") is None
    assert K.crowd(tmp_path / "live.flac") == {"kind": "live", "sure": False, "why": "Sounds like a crowd at the end"}


def test_no_crowd_in_dance_music():
    assert K._dance("x.flac", {"genre": "UK Garage"}) and K._dance("/m/2020's/Electronic/A/Singles/S/a.flac", {})
    assert not K._dance("/m/70's/R&B/A/Singles/S/a.flac", {"genre": "Soul"})


def test_a_live_download_is_marked_before_the_file_check_and_still_filed(tmp_path, monkeypatch):
    import lossless
    E, D, dl, _started = _setup(tmp_path, monkeypatch)
    order = []
    check, fake = K.check, lossless.check
    monkeypatch.setattr(K, "check", lambda *a, **k: order.append("cut") or check(*a, **k))
    monkeypatch.setattr(lossless, "check", lambda *a, **k: order.append("file") or fake(*a, **k))
    _song(dl / "u" / "03 - Little Ghetto Boy.flac", artist="Donny Hathaway", title="Little Ghetto Boy (Live)", album="Live", date="1972", genre="Soul")
    rel = D.file_now()["filed"][0]
    assert order == ["cut", "file"]
    m = K.mark(E.rel_to_path(rel))
    assert m["label"] == "Live" and m["sure"]
    D._VIEW.update(at=0.0, sig=None, out=None)
    assert next(r for r in D._view_now()["rows"] if r.get("rel") == rel)["cut"]["kind"] == "live"
    # his answer wins, and a rename keeps it
    K.pick(rel, None)
    p = E.rel_to_path(rel)
    K.keep(p, {"kind": "live", "sure": True, "why": "again"})
    assert K.mark(p) is None and K.of(p)["by"] == "andy"
    q = p.with_name(p.name.replace(" (ful)", " [Am 90] (ful)"))
    p.rename(q)
    assert K.of(q)["by"] == "andy"


def test_switch_off(tmp_path, monkeypatch):
    import stepset
    E, D, dl, _s = _setup(tmp_path, monkeypatch)
    st = json.loads((E.STATE / "settings.json").read_text())
    (E.STATE / "settings.json").write_text(json.dumps({**st, "cutCheck": False}))
    stepset.forget()
    _song(dl / "a.flac", artist="Donny Hathaway", title="The Ghetto (Live)", date="1972", genre="Soul")
    rel = D.file_now()["filed"][0]
    assert K.of(E.rel_to_path(rel)) is None
    stepset.forget()
