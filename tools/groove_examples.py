"""Builds app/grooves_gmd.json: 16-step kick / snare / hat patterns from the Groove MIDI Dataset's beats.

    pip install mido
    curl -O https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip && unzip it
    python tools/groove_examples.py groove/ app/grooves_gmd.json

Groove MIDI Dataset: Google LLC, CC BY 4.0 (Gillick et al., "Learning to Groove with Inverse Sequence
Transformations", ICML 2019). Only 4/4 beats (no fills) are used, cut into 8-bar pieces, each labelled with the app's
rhythm name for the drummer's style (styles with no clear name are left out).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import mido
import numpy as np

# drummer's style "<primary>/<secondary>" -> the app's name (app/grooves.py); the secondary wins when listed
STYLE = {
    "rock": "Rock", "pop": "Rock", "punk": "Rock", "rock/indie": "Rock", "rock/prog": None, "pop/soft": "Rock",
    "rock/shuffle": "Shuffle", "blues/shuffle": "Shuffle", "blues": "Shuffle", "rock/halftime": "Half-time",
    "funk": "Funk", "funk/fast": "Funk", "funk/latin": None, "jazz/funk": "Funk", "neworleans/funk": "Funk",
    "dance/breakbeat": "Breakbeat", "funk/purdieshuffle": "Half-time shuffle",
    "hiphop": "Hip-hop", "soul/motown": "Motown", "dance/disco": "Four on the floor", "dance": "Four on the floor",
    "jazz": "Swing", "jazz/swing": "Swing", "jazz/mediumfast": "Swing", "jazz/fast": "Swing",
    "neworleans/secondline": "Second line", "reggae": "Reggae", "reggae/slow": "Reggae", "latin/reggaeton": "Reggaeton",
    "latin/brazilian-samba": "Samba", "latin/samba": "Samba", "latin/brazilian-bossa": "Bossa nova",
    "afrocuban": "Cuban", "afrocuban/bembe": "Cuban", "latin/brazilian-songo": "Cuban", "afrocuban/calypso": None,
    "afrobeat": "Afrobeat", "highlife": "Afrobeat",
}
KICK, SNARE = {35, 36}, {37, 38, 40}
HAT = {42, 22, 44, 46, 26}  # hi-hat only: the app's drum reader hears ride and crash as cymbals, not hat
BARS = 8
CAP = 40  # per name, so rock (most of the set) doesn't swamp the menu


def style_name(style: str):
    if style in STYLE:
        return STYLE[style]
    return STYLE.get(style.split("/")[0])


def grids(path: Path, bpm: float):
    bar_s = 240.0 / bpm
    t, hits = 0.0, {"k": [], "s": [], "h": []}
    for msg in mido.MidiFile(str(path)):
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            g = "k" if msg.note in KICK else "s" if msg.note in SNARE else "h" if msg.note in HAT else None
            if g:
                hits[g].append(t)
    nbars = int(t / bar_s)
    for b0 in range(0, nbars - BARS + 1, BARS):
        v = []
        for g in "ksh":
            G = np.zeros(16)
            for x in hits[g]:
                if b0 * bar_s - 0.03 <= x < (b0 + BARS) * bar_s - 0.03:
                    G[int(round((x / bar_s % 1.0) * 16)) % 16] += 1
            v.append(np.clip(G / BARS, 0, 1))
        v = np.concatenate(v)
        if v[:32].sum() >= 1:
            yield v


def main(root: str, out: str):
    root_p = Path(root)
    by = {}
    for r in csv.DictReader(open(root_p / "info.csv")):
        if r["beat_type"] != "beat" or r["time_signature"] != "4-4":
            continue
        n = style_name(r["style"])
        if not n:
            continue
        for v in grids(root_p / r["midi_filename"], float(r["bpm"])):
            by.setdefault(n, []).append(v)
    ex = []
    for n, vs in sorted(by.items()):
        pick = np.linspace(0, len(vs) - 1, min(CAP, len(vs))).round().astype(int)
        ex += [{"name": n, "v": [round(float(x), 2) for x in vs[i]]} for i in sorted(set(pick))]
    Path(out).write_text(json.dumps({
        "source": "Groove MIDI Dataset (Google LLC, CC BY 4.0), https://magenta.tensorflow.org/datasets/groove",
        "made_by": "tools/groove_examples.py", "steps": "kick 16, snare 16, hat 16 (share of 8 bars with a hit)",
        "examples": ex}, separators=(",", ":")))
    print({n: len([x for x in ex if x["name"] == n]) for n in sorted(by)})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
