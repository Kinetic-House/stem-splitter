"""Drum MIDI next to the drum stem (Andy 20:10 UTC Dec 17): a valid one-track file, GM drum notes on channel 10,
the song's tempo, a Bar 1 marker and the rhythm names on the drum parts."""
import struct
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
import drummidi  # noqa: E402
import engine as E  # noqa: E402
import lanes  # noqa: E402


def _events(data: bytes):
    """[(tick, status, bytes)] from a format-0 file (enough of a reader for these files)."""
    assert data[:4] == b"MThd" and struct.unpack(">IHHH", data[4:14]) == (6, 0, 1, drummidi.PPQ)
    assert data[14:18] == b"MTrk"
    n = struct.unpack(">I", data[18:22])[0]
    trk, i, t, out = data[22:22 + n], 0, 0, []
    assert len(trk) == n

    def vlq():
        nonlocal i
        v = 0
        while True:
            c = trk[i]
            i += 1
            v = (v << 7) | (c & 0x7F)
            if not c & 0x80:
                return v
    while i < len(trk):
        t += vlq()
        st = trk[i]
        if st == 0xFF:
            kind = trk[i + 1]
            i += 2
            ln = vlq()
            out.append((t, (0xFF, kind), trk[i:i + ln]))
            i += ln
        else:
            out.append((t, st, trk[i + 1:i + 3]))
            i += 3
    return out


def test_midi_bytes_notes_tempo_markers():
    ev = _events(drummidi.midi_bytes([(0, "kick"), (1, "snare"), (0.5, "hat")], 120, [(0, "Bar 1")]))
    tempo = next(d for t, s, d in ev if s == (0xFF, 0x51))
    assert int.from_bytes(tempo, "big") == 500000
    on = [(t, d[0]) for t, s, d in ev if s == 0x99]
    assert on == [(0, 36), (240, 42), (480, 38)]
    assert any(s == (0xFF, 0x06) and d == b"Bar 1" for t, s, d in ev)
    assert ev[-1][1] == (0xFF, 0x2F)


def test_song_midi_starts_on_a_whole_bar_and_marks_bar_1(monkeypatch, tmp_path):
    s = tmp_path / "Band - Song.flac"
    monkeypatch.setattr(E, "rel_to_path", lambda r: s)
    monkeypatch.setattr(E, "mark_of", lambda p: {"drop": 2.0})  # bar 1 at 2 s = beat 4 at 120 BPM
    monkeypatch.setattr(E, "_beat_map", lambda p: (lambda sec: sec * 2.0, lambda b: b / 2.0))
    raw = [{"b0": 0.0, "b1": 16.0, "bpm": 120.0, "hits": {"kick": [0.5, 2.0], "snare": [2.5], "hat": []}}]
    monkeypatch.setattr(lanes, "_cached", lambda rel, kind, fn: raw)
    monkeypatch.setattr(lanes, "drum_lane", lambda rel: {"blocks": [{"b0": 0.0, "name": "Funk", "letter": "A"}]})
    data, n = drummidi.song_midi("x")
    ev = _events(data)
    assert n == 3
    # first hit at beat 1 (0.5 s) -> bar 1 is one bar in: the file starts on the bar before, at beat 0
    assert [(t, d[0]) for t, s, d in ev if s == 0x99] == [(480, 36), (1920, 36), (2400, 38)]
    marks = {d.decode(): t for t, s, d in ev if s == (0xFF, 0x06)}
    assert marks == {"Bar 1": 1920, "Funk A": 0}


def test_time_and_feel_words():
    import grooves as G
    assert G.time_sig({}) == "4/4" and G.time_sig({"meter": "3"}) == "3/4" and G.time_sig({"meter": "12/8"}) == "12/8"
    assert G.time_sig({}, "slow128") == "12/8" and G.time_sig({"time": "6/8", "meter": "3"}) == "6/8"
    assert G.feel_word("swung") == "Shuffle" and G.feel_word("straight") == "Straight" and G.feel_word("nobeat") is None
    assert G.tempo_tag(128.7) == "Tempo|120-129" and G.tempo_tag(None) is None
    assert set(G.ESSENTIAL) <= set(G.NAMES) and len(G.NAMES) == 19
