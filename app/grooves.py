"""The drum rhythm names (Andy 20:04-20:11 UTC Dec 17, thread "Name rhythm types for drum parts and tags").

One level of names only (no families or styles: quick to search on Push 2), in the words drummers use for grooves
(Tommy Igoe's Groove Essentials, common "first grooves to learn" lists). They name the Drums bar's blocks and become
Live tags (Groove|Funk) on the drum stem and the full song.

Scan names a drum part by comparing its 16-step kick / snare / hat pattern with example grooves:
  - a few written patterns per name (below),
  - the Groove MIDI Dataset's beats (Google Magenta, CC BY 4.0: pro drummers labelled by style), boiled down to
    16-step patterns in grooves_gmd.json by tools/groove_examples.py,
  - and every drum part Andy has set himself on songs Scan learns from (learned "drum_examples").
The closest names come first in the right-click menu; the top one is Scan's guess.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

# Keys 1-9 on the Drums bar name the first nine, so the ones his folders use most come first.
# Andy's final list (20:22 UTC Dec 17): his folders are 50s-80s soul, rock and pop plus electronic (UK garage).
# Breakbeat = jungle, breaks, broken-beat garage; Cuban = every Cuban style (son, salsa, mambo, cha-cha, rumba...).
# Reggaeton (the dembow beat) added by Andy 20:32 UTC.
NAMES = ["Rock", "Motown", "Funk", "Four on the floor", "Hip-hop", "Half-time", "Shuffle", "Two-step", "Reggae",
         "Reggaeton", "Breakbeat", "Half-time shuffle", "Swing", "Train beat", "Second line", "Bossa nova", "Samba", "Cuban",
         "Afrobeat"]

# names used before Dec 17 -> today's (saved picks keep working)
OLD = {"Backbeat": "Rock", "Disco": "Four on the floor", "Boom bap": "Hip-hop", "One drop": "Reggae",
       "Bossa": "Bossa nova"}

SWUNG = {"Shuffle", "Half-time shuffle", "Swing"}  # want a swung song (the Feel setting)
EITHER = {"Two-step", "Hip-hop", "Funk", "Second line", "Train beat", "Breakbeat"}  # played straight or swung
# tempo the name usually sits at (the app's BPM, slow songs at half-time like the file names); outside = a bit less likely
TEMPO = {"Four on the floor": (108, 135), "Two-step": (124, 142), "Hip-hop": (78, 105), "Breakbeat": (120, 180), "Reggaeton": (84, 105),
         "Reggae": (60, 100), "Train beat": (100, 180), "Swing": (90, 260), "Half-time": (60, 100)}

W = np.r_[np.full(16, 1.0), np.full(16, 1.2), np.full(16, 0.6)]  # kick, snare (the backbeat says most), hat


# Andy 20:28 UTC Dec 17 (tag plan, settled in the project chat): four drum tag layers, broadest first on Push 2.
#   Time|4/4 3/4 6/8 12/8 (beats in a bar; Live's grid stays 4/4), Feel|Straight Shuffle Triplet (GONE Dec 23: Andy's
#   grill put the shuffle in the Groove names and the triplet in the time signature; see export.rhythm_tags),
#   Groove|<name> (one per rhythm on the Drums bar), Tempo|<10-BPM range> (slow songs at half-time like the names).
# Drums and the full song get all four; tonal and vocal stems get Time and Tempo only.
TIMES = ["4/4", "3/4", "6/8", "12/8"]
# the sampling essentials (how a loop sits on a 4/4 grid), next in the right-click menu after Scan's closest
ESSENTIAL = ["Shuffle", "Swing", "Half-time", "Half-time shuffle", "Four on the floor", "Two-step", "Breakbeat", "Funk",
             "Hip-hop"]
FEEL_TAG = {"straight": "Straight", "swung": "Shuffle", "slow128": "Triplet", "in3": "Triplet", "mpc": "Shuffle",
            "twostep": "Shuffle"}  # the app's feels -> the three tag words (the rest of the extra feels read as Straight)


def time_sig(m: dict, feel: str | None = None) -> str:
    """His Time pick, else Scan's guess for a song heard in 3s (meter.py, Dec 23), else the old count answer (3 = 3/4,
    12/8) or a Triplet feel (12/8), else 4/4."""
    if m.get("time") in TIMES:
        return m["time"]
    if m.get("time_scan") in TIMES:
        return m["time_scan"]
    if m.get("meter") == "3":
        return "3/4"
    if m.get("meter") == "12/8" or (feel or m.get("feel")) in ("slow128", "in3"):
        return "12/8"
    return "4/4"


SHUFFLES = ("Shuffle", "Half-time shuffle", "Swing")  # the Groove names that swing (triplet quantize, Dec 23)


def feel_word(feel: str | None) -> str | None:
    if not feel or feel == "nobeat":
        return None
    return FEEL_TAG.get(feel, "Straight")


def tempo_tag(bpm: float | None) -> str | None:
    if not bpm:
        return None
    lo = int(float(bpm) // 10 * 10)
    return f"Tempo|{lo}-{lo + 9}"


def new_name(n: str | None) -> str | None:
    return OLD.get(n, n) if n else n


def _p(s: str) -> np.ndarray:
    return np.array([1.0 if c == "x" else 0.5 if c == "o" else 0.0 for c in s.replace(" ", "")])


# kick / snare / hat over one bar of 16ths ("1 e & a 2 e & a ..."); x = hit, o = soft hit (ghost note, light hat)
WRITTEN = {
    "Rock": [("x... .... x.x. ....", ".... x... .... x...", "x.x. x.x. x.x. x.x."),
             ("x... ..x. x... ....", ".... x... .... x...", "xxxx xxxx xxxx xxxx")],
    "Motown": [("x... ..x. x... ....", "x... x... x... x...", "x.x. x.x. x.x. x.x.")],
    "Funk": [("x..x ..x. ..x. .x..", ".o.. x..o .o.o x..o", "xxxx xxxx xxxx xxxx"),
             ("x.x. ..x. ..x. ....", ".... x..o .o.. x...", "x.x. x.x. x.x. x.x.")],
    "Four on the floor": [("x... x... x... x...", ".... x... .... x...", "..x. ..x. ..x. ..x."),
                          ("x... x... x... x...", ".... x... .... x...", "xxxx xxxx xxxx xxxx")],
    "Hip-hop": [("x... ...x ..x. ....", ".... x... .... x...", "x.x. x.x. x.x. x.x."),
                ("x.x. .... ..x. ...x", ".... x... .... x...", "x.x. x.x. x.x. x.x.")],
    "Half-time": [("x... .... ..x. ....", ".... .... x... ....", "x.x. x.x. x.x. x.x.")],
    "Shuffle": [("x... .... x... ....", ".... x... .... x...", "x..x x..x x..x x..x")],
    "Two-step": [("x... .... ..x. .x..", ".... x... .... x...", "..x. ..x. ..xx ..x."),
                 ("x... .... ...x ..x.", ".... x... .... x...", ".xx. .xx. .xx. .xx.")],
    "Reggae": [(".... .... x... ....", ".... .... x... ....", "x.x. x.x. x.x. x.x."),
               ("x... x... x... x...", ".... .... x... ....", "..x. ..x. ..x. ..x.")],
    "Half-time shuffle": [("x... .... ..x. ...x", ".o.o .o.o x..o .o.o", "x..x x..x x..x x..x")],
    "Swing": [("o... o... o... o...", ".... .... .... ....", ".... x... .... x...")],
    "Train beat": [("x... .... x... ....", "oooo xooo oooo xooo", ".... x... .... x...")],
    "Second line": [("x..x ..x. x... ....", "x.ox .xo. x.xo xx.x", ".... x... .... x...")],
    "Reggaeton": [("x... x... x... x...", "...x ..x. ...x ..x.", "x.x. x.x. x.x. x.x."),
                  ("x... x... x... x...", "...x ..x. ...x ..x.", "................")],
    "Breakbeat": [("x.x. .... ..xx ....", ".... x..x .x.. x..x", "x.x. x.x. x.x. x.x."),
                  ("x... .... ..x. ....", ".... x... .... x..x", "x.x. x.x. x.x. x.x.")],
    "Bossa nova": [("x..x x..x x..x x..x", "x..x ..x. ..x. .x..", "x.x. x.x. x.x. x.x.")],
    "Samba": [("x..x x..x x..x x..x", "x.xx .x.x x.xx .x.x", "xxxx xxxx xxxx xxxx")],
    "Cuban": [("...x .... ..x. ....", "x..x ..x. ..x. x...", "x.x. x.x. x.x. x.x."),
                   ("x..x x..x x..x x..x", "...x ..x. ...x ..x.", "x.x. x.x. x.x. x.x.")],
    "Afrobeat": [("x... ..x. ..x. ....", "...x ..x. x..x .x..", "xx.x x.xx xx.x x.xx")],
}

_GMD = Path(__file__).with_name("grooves_gmd.json")
_EX: list | None = None


def examples() -> list:
    """[(name, 48-step vector, weight)] from the written patterns and the Groove MIDI beats (Settings › Drum groove
    names › Learn from picks which)."""
    import stepset
    w, g = stepset.on("grooveWritten"), stepset.on("grooveGmd")
    return [(n, v, wt) for n, v, wt, written in _all_examples() if (w if written else g)]


def _all_examples() -> list:
    global _EX
    if _EX is None:
        ex = [(n, np.r_[_p(k), _p(s), _p(h)], 1.0, True) for n, pats in WRITTEN.items() for k, s, h in pats]
        try:
            for x in json.loads(_GMD.read_text())["examples"]:
                if x["name"] in NAMES:
                    ex.append((x["name"], np.asarray(x["v"], float), 1.0, False))
        except FileNotFoundError:
            pass
        _EX = ex
    return _EX


def _cos(a, b) -> float:
    a, b = a * W, b * W
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def rank(vec, bpm: float | None = None, swung: bool = False, mine: list | None = None) -> list:
    """Every name, closest first: [(name, score 0-1)]. mine = Andy's own set parts [(name, vector)], which count most."""
    v = np.asarray(vec, float)
    best = {n: 0.0 for n in NAMES}
    if v.sum() <= 0:
        return [(n, 0.0) for n in NAMES]
    for n, e, w in examples():
        best[n] = max(best[n], _cos(v, e) * w)
    import stepset
    for n, e in (mine or []) if stepset.on("grooveMine") else []:
        n = new_name(n)
        if n in best:
            best[n] = max(best[n], min(1.0, _cos(v, np.asarray(e, float)) * 1.05))
    for n in NAMES:
        f = 1.0
        if n in SWUNG:
            f *= 1.1 if swung else 0.8
        elif swung and n not in EITHER:
            f *= 0.9
        lo_hi = TEMPO.get(n)
        if bpm and lo_hi and not (lo_hi[0] <= bpm <= lo_hi[1]):
            f *= 0.88
        best[n] *= f
    order = sorted(NAMES, key=lambda n: (-best[n], NAMES.index(n)))
    return [(n, round(best[n], 3)) for n in order]
