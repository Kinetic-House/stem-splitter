"""Scan's parts for a song nobody sings on (Andy Dec 28 2026: "for songs like this where its just instrumental can we
make the sections into different chord progressions or variations in energy").

SongFormer names parts by the singing, so on these songs its names mean little. Here the parts come from what the music
does. The rules are Andy's, from the parts he set himself on Flawed Mangoes "The Beginning" and KAYTRANADA "WEIGHT OFF"
(tests/test_nosing.py keeps both):
- A part starts where the energy clearly changes (STEP dB over the bars either side). Smaller changes inside a part,
  such as new notes over the same beat, don't split it. No part is shorter than 8 bars, except the Intro and the Outro.
- A song that stays equally loud (within LEVEL dB) is split where its chord progression changes instead, and its parts
  are Instrumental 1, 2, 3.
- Chorus = the full part that comes back. When none does: the last full part, after a quieter one.
- Pre = a quieter part, or a short one, between a Verse and a Chorus. With no drums and another chord progression than
  the Verse it is a Bridge (Andy 02:10 UTC Dec 29, "With no drums, the different chord progression part before the
  Chorus is now a Bridge"), and parts start on the bar the loudness jumps. When the riff's chords come back to end the
  song, that is a Verse again, and a short part between it and the Chorus a Post (his Missing Pieces). Bridge = also the
  last quieter part between two Choruses, once a Verse has been heard. Anything else = Verse. Touching parts with one name are one part.
- Outro = an ending that is quieter, or starts where the drums leave for good.
- Intro = the music before Bar 1 when it is longer than a pickup (pickup.py), else the bars before the first big change.
  But an opening that is the song's main riff is a Verse (Andy 02:06 UTC Dec 29, "for these guitar only songs ... scan
  was naming a section and intro when it was the main riff of the song"): one longer than INTRO_MAX, or, with no drums,
  one about as loud as the song gets (02:11 UTC he made the Intro of The Beginning a Verse). With the drums already
  playing, an opening that loud is a Chorus: his names on The Widow and Speed of Life in the check round of Dec 29.

What it reads was measured outside the app (tools/nosing_run.py) and is kept in STATE/nosing/<key>.json = {"rel": ...,
"curves": {name: values every quarter second, in dB}, "chords": [[start s, end s, label], ...]}. Only songs with no
singing get a file, so only they get these parts. guess() is pure: curves and a grid in, parts out.
"""
from __future__ import annotations

import json
import math
import re

import numpy as np

import pickup
import relfiles

FOLDER = "nosing"
RATE = 4         # curve values a second
STEP = 1.8       # dB: a change in loudness that starts a part
LEVEL = 2.0      # dB: loudest and quietest part closer than this = a song that stays equally loud
NEW_CHORDS = 0.5  # share of the chords that must differ before and after a chord cut
SHORTEST = 8     # bars
INTRO_BY = 32    # bars: with no change in loudness by here, the Intro ends at the clearest change in sound
INTRO_MAX = 16   # bars: an opening longer than this is the song's main riff, a Verse (Andy Dec 29)
FULL = 1.5       # dB below the loudest part: still a full part
SAME = 1.0       # how different two parts may sound and still be the same part coming back
DRUMS_IN = 10    # dB below the song's loud bars: the drums play in this part
DRUMS_GONE = 12  # dB under the song's own drums
JUMP = 1.5       # dB: how much more a neighbouring bar must jump for a part to start there
SILENT = 35      # dB under the song's loud bars: no music yet
_ROOT = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def save(rel: str, curves: dict, chords=()):
    """Keep what was measured on a song (tools/nosing_run.py calls this)."""
    p = relfiles.path_for(FOLDER, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"rel": rel, "curves": {k: np.round(np.asarray(v, float), 1).tolist() for k, v in curves.items()},
                               "chords": [[float(a), float(b), str(c)] for a, b, c in chords]}))
    tmp.replace(p)
    return p


def load(rel: str) -> dict | None:
    p = relfiles.find(FOLDER, rel)
    if p is None:
        return None
    try:
        d = json.loads(p.read_text())
        return d if "ful_db" in d["curves"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def parts_for(rel: str, wm, bar: int = 4, lead_of=None) -> list | None:
    """The song's parts on its warp map (warpmap.WarpMap), or None when it isn't one of these songs."""
    d = load(rel)
    return guess(d["curves"], d.get("chords") or [], wm.time, wm.beat, bar, lead_of) if d else None


def _db(x) -> float:
    """The average loudness of some dB values."""
    return float(10 * np.log10(np.mean(10 ** (np.asarray(x, float) / 10)) + 1e-9))


class Bars:
    """The curves bar by bar from Bar 1: ful, drm (dB), mel and chroma (rows x bars), chords (24 x bars, a share)."""

    def __init__(self, curves: dict, chords, time_of, bar: int):
        ful = np.asarray(curves["ful_db"], float)
        end = len(ful) / RATE
        t = [float(time_of(0))]
        while t[-1] < end and len(t) < 5000:
            t.append(float(time_of(len(t) * bar)))
        if len(t) > 1 and end - t[-2] < 0.6 * (t[-1] - t[-2]):
            t.pop()  # less than most of a bar at the end
        self.t = t = np.minimum(np.maximum(t, 0), end)
        self.n = n = len(t) - 1
        mean = lambda x: np.stack([self._cut(x, i).mean(-1) for i in range(n)], -1)  # noqa: E731
        loud = lambda x: np.maximum(10 * np.log10(mean(10 ** (np.asarray(x, float) / 10)) + 1e-9), -60)  # noqa: E731
        if n < 1:
            return
        self.ful = loud(ful)
        self.drm = loud(curves["drm_db"]) if "drm_db" in curves else np.full(n, -60.0)
        self.mel = mean(np.asarray(curves["ton_mel"], float))
        c = mean(np.asarray(curves["ton_chroma"], float))
        self.chroma = c / (np.linalg.norm(c, axis=0) + 1e-9)
        self.top = float(np.percentile(self.ful, 90))
        self.chords = np.zeros((24, n))
        for a, b, name in chords or []:
            k = _chord(name)
            for i in range(max(0, int(np.searchsorted(t, a, "right")) - 1), n) if k is not None else ():
                if t[i] >= b:
                    break
                self.chords[k, i] += max(0.0, min(b, t[i + 1]) - max(a, t[i])) / max(1e-6, t[i + 1] - t[i])
        self.no_drums = bool(np.percentile(self.drm, 90) <= self.top - 20)
        # what a listener would call the sound: the beat (absent 0, full 3), the loudness, the layers, the notes
        self._sound = (np.clip(self.drm - (self.top - 22), 0, 18) / 6, np.clip(self.ful - self.top, -24, 6) / 2.5,
                       np.clip(self.mel - np.percentile(self.mel, 95), -50, 5) / 6)

    def _cut(self, x, i):
        x = np.asarray(x, float)
        a = min(int(round(self.t[i] * RATE)), x.shape[-1] - 1)
        return x[..., a:max(a + 1, int(round(self.t[i + 1] * RATE)))]

    def other_chords(self, a, b) -> float:
        """The share of the chords that differ between two stretches (first bar, end bar), 0 when too few are heard."""
        x, y = self.chords[:, a[0]:a[1]], self.chords[:, b[0]:b[1]]
        heard = x.shape[1] and y.shape[1] and x.sum() >= 0.6 * x.shape[1] and y.sum() >= 0.6 * y.shape[1]
        return float(0.5 * np.abs(x.sum(1) / x.sum() - y.sum(1) / y.sum()).sum()) if heard else 0.0

    def unlike(self, a, b) -> float:
        """How different two stretches (first bar, end bar) sound; under about 1 is the same music."""
        drums, loud, layers = self._sound
        m = lambda x, r: x[..., r[0]:r[1]].mean(-1)  # noqa: E731
        ca, cb = m(self.chroma, a), m(self.chroma, b)
        notes = 1 - ca @ cb / (np.linalg.norm(ca) * np.linalg.norm(cb) + 1e-9)
        return float(np.linalg.norm([m(drums, a) - m(drums, b), m(loud, a) - m(loud, b),
                                     np.abs(m(layers, a) - m(layers, b)).mean(), 6 * notes]))


def _chord(name: str):
    """A chord's root and major/minor as one number (sevenths and bass notes flicker), None for no chord."""
    root, _, kind = str(name).partition(":")
    if not root or root[0] not in _ROOT:
        return None
    k = (_ROOT[root[0]] + root.count("#") - root[1:].count("b")) % 12
    return k + (12 if re.match("min|dim|hdim", kind) else 0)


def _phrase(b: int, on8: float, on4: float, on2: float, off: float) -> float:
    """Music changes on 8s and 4s: how much a change at this bar counts."""
    return on8 if b % 8 == 0 else on4 if b % 4 == 0 else on2 if b % 2 == 0 else off


def _pick(weight, floor: float, got: list, n: int, alone: int = 0) -> list:
    """The bars where weight peaks, strongest first, that leave every part long enough. alone: also the highest of
    the bars this close by."""
    new = []
    for b in map(int, np.argsort(-weight, kind="stable")):
        if weight[b] < floor:
            break
        if alone and weight[b] < weight[max(0, b - alone):b + alone + 1].max():
            continue
        if n - b >= SHORTEST and all(abs(b - c) >= (4 if c == 0 and alone else SHORTEST) for c in got + new):
            new.append(b)
    return new


def energy_cuts(s: Bars) -> list:
    n, f = s.n, s.ful
    step = np.zeros(n)
    for b in range(4, n - 3):
        step[b] = min(abs(_db(f[b:b + 4]) - _db(f[b - 4:b])), abs(_db(f[b:b + 8]) - _db(f[max(0, b - 8):b])))
        step[b] *= _phrase(b, 1.15, 1, 0.7, 0.55)
    return sorted([0] + _pick(step, STEP, [0], n, alone=3))


def intro_end(s: Bars, cuts: list, longest: int = INTRO_MAX) -> list:
    """An Intro that ends without getting much louder: at the clearest change in sound in the first bars."""
    if len(cuts) > 1 and cuts[1] <= INTRO_BY:
        return cuts
    last = min(INTRO_BY, (cuts[1] if len(cuts) > 1 else s.n) - SHORTEST)
    at = [(s.unlike((max(0, b - 8), b), (b, min(s.n, b + 8))) * _phrase(b, 1.2, 1, 1, 1), b) for b in range(4, last + 1, 4)]
    if not at:
        return cuts
    b = max(at)[1]
    return sorted(cuts + [b]) if b <= longest else cuts  # it changes later than that: the song opens on its main riff


def chord_cuts(s: Bars, cuts: list) -> list:
    """Bars where the chords before and after differ, over 8 bars and over 16 (so a long progression isn't cut in two)."""
    new = np.zeros(s.n)
    for b in range(8, s.n - 7):
        new[b] = min(s.other_chords((max(0, b - w), b), (b, min(s.n, b + w))) for w in (8, 16)) * _phrase(b, 1.1, 1, 0.8, 0.8)
    return _pick(new, NEW_CHORDS, cuts, s.n)


def on_the_bar(s: Bars, c: int) -> int:
    """With no drums a part can start off the 4s: the bar next to this one (up to 2 away) where the loudness itself jumps,
    when it jumps clearly more there."""
    jump = lambda b: abs(float(s.ful[b] - s.ful[b - 1])) if 0 < b < s.n else 0.0  # noqa: E731
    best = max(range(max(1, c - 2), min(s.n - 1, c + 2) + 1), key=lambda b: (jump(b), -abs(b - c)))
    return best if c and jump(best) > jump(c) + JUMP else c


def opens_on_the_riff(s: Bars, cuts: list) -> bool:
    """The first part is the song's main riff, not an Intro: it is long, or, with no drums, already about as loud as the
    song gets."""
    if len(cuts) < 2:
        return False
    loud = [_db(s.ful[a:b]) for a, b in zip(cuts, cuts[1:] + [s.n])]
    return cuts[1] > INTRO_MAX or (s.no_drums and loud[0] >= max(loud) - FULL)


def riff_back(s: Bars, cuts: list) -> int | None:
    """The bar from which the opening Verse's chords come back and stay to the end, after a last part with others."""
    verse = (0, cuts[1])
    if len(cuts) < 3 or s.other_chords(verse, (cuts[-2], cuts[-1])) < NEW_CHORDS:
        return None  # the part before the ending has the Verse's chords too: nothing comes back
    for b in range(cuts[-1], s.n - SHORTEST + 1):
        if s.other_chords(verse, (b, b + SHORTEST)) < 0.2 and s.other_chords(verse, (b, s.n)) < 0.2:
            return on_the_bar(s, b)
    return None


def drums_leave(s: Bars) -> int | None:
    """The bar (on a 4) from which the song plays on to its end without its drums."""
    usual = np.percentile(s.drm, 60)
    if usual < s.top - 20:
        return None  # no beat to leave
    b = s.n
    while b > 0 and s.drm[b - 1] < usual - DRUMS_GONE:
        b -= 1
    b = int(round(b / 4) * 4)
    return b if b >= 16 and s.n - b >= 4 else None


def _names(s: Bars, cuts: list, intro_before: bool, no_drums, by_chords: list, riff: bool = False) -> list:
    k = len(cuts)
    spans = list(zip(cuts, cuts[1:] + [s.n]))
    loud = [_db(s.ful[a:b]) for a, b in spans]
    nm = [""] * k
    if not intro_before and k > 1:
        hook = not s.no_drums and _db(s.drm[:cuts[1]]) > s.top - DRUMS_IN and loud[0] >= max(loud) - FULL
        nm[0] = "Chorus" if hook else "Verse" if riff else "Intro"
    if k > 2 and (cuts[-1] in (no_drums, *by_chords) or loud[-1] < max(loud[0 if intro_before else 1:]) - 2):
        nm[-1] = "Outro"
    mid = [i for i in range(k) if not nm[i]]
    if not mid:
        return nm
    top = max(loud[i] for i in mid)
    if by_chords and len(mid) > 2 and top - min(loud[i] for i in mid) < LEVEL:
        return [x if x and not (riff and i == 0) else "Instrumental" for i, x in enumerate(nm)]
    full = [i for i in mid if loud[i] >= top - FULL]
    alike = [[j for j in full if s.unlike(spans[i], spans[j]) < SAME] for i in full]
    back = max(alike, key=lambda f: sum(spans[j][1] - spans[j][0] for j in f))
    if sum(j - 1 not in back for j in back) < 2:  # nothing comes back: the last full part, unless it opens the song
        back = [full[-1]] if (loud[full[-1]] > loud[0] - FULL if riff else full[-1] != mid[0]) else []
    for i in back:
        nm[i] = "Chorus"
    between = lambda i: any(not nm[j] and nm[j - 1] == nm[j + 1] == "Chorus" for j in range(i + 1, k - 1))  # noqa: E731
    for i in mid:
        if nm[i]:
            continue
        before, after = nm[i - 1] if i else "", nm[i + 1] if i + 1 < k else ""
        quieter = i > 0 and loud[i] < loud[i - 1] - 1.5
        if before == "Verse" and after == "Chorus" and (quieter or spans[i][1] - spans[i][0] <= 8):
            nm[i] = "Bridge" if s.no_drums and s.other_chords(spans[i - 1], spans[i]) >= NEW_CHORDS else "Pre"
        elif before == after == "Chorus" and "Verse" in nm[:i] and "Bridge" not in nm and not (riff and between(i)):
            nm[i] = "Bridge"
        else:
            nm[i] = "Verse"
    return nm


def guess(curves: dict, chords, time_of, beat_of, bar: int = 4, lead_of=None) -> list:
    """[{b, name, src, unsure, at}] like songformer.to_parts. time_of / beat_of: beats from Bar 1 <-> seconds; lead_of:
    seconds of the first music -> how long the music before Bar 1 is in its own beats (pickup.lead_beats)."""
    s = Bars(curves, chords, time_of, bar)
    if s.n < 1:
        return []
    playing = np.flatnonzero(np.asarray(curves["ful_db"], float) > s.top - SILENT)
    first_t = float(playing[0]) / RATE if len(playing) else 0.0
    first = float(beat_of(first_t))
    lead = 0.0 if first >= -0.01 else float(lead_of(first_t)) if lead_of is not None else -first
    intro_before = lead > 0 and not pickup.is_pickup(lead, bar)
    cuts = energy_cuts(s)
    if not intro_before:
        cuts = intro_end(s, cuts)
    ends = cuts + [s.n]
    loud = [_db(s.ful[a:b]) for a, b in zip(ends, ends[1:])]
    inner = loud[1:-1] if len(loud) > 3 else loud
    by_chords = chord_cuts(s, cuts) if len(cuts) < 2 or max(inner) - min(inner) < LEVEL else []
    cuts = sorted(cuts + by_chords)
    if s.no_drums:
        cuts = sorted({on_the_bar(s, c) for c in cuts})
    riff = not intro_before and opens_on_the_riff(s, cuts)
    if len(cuts) == 1 and not intro_before:
        cuts = intro_end(s, cuts, INTRO_BY)  # nothing else splits this song
        loud = [_db(s.ful[a:b]) for a, b in zip(cuts, cuts[1:] + [s.n])]
    no_drums = drums_leave(s)
    if no_drums is not None and loud[-1] >= max(loud) - 2 and all(abs(no_drums - c) >= 4 for c in cuts):
        cuts = sorted(cuts + [no_drums])  # an ending that got quieter earlier is the Outro already
    names = _names(s, cuts, intro_before, no_drums, by_chords, riff)
    back = riff_back(s, cuts) if riff and s.no_drums and names[-2:-1] == ["Chorus"] else None
    if back is not None:  # what is left between the last Chorus and the riff is a Post (Andy's Missing Pieces)
        names[-1:] = ["Verse"] if back == cuts[-1] else ["Post", "Verse"]
        cuts = sorted({*cuts, back})
    out = []
    if intro_before:
        out.append((float(math.ceil((first - 1.0) / bar) * bar), "Intro"))  # the first 1 counted back from Bar 1, as in to_parts
    for c, nm in zip(cuts, names):
        if not out or nm != out[-1][1] or nm == "Instrumental":
            out.append((float(c * bar), nm))
    return [{"b": b, "name": nm, "src": "energy", "at": b, "unsure": False} for b, nm in out]
