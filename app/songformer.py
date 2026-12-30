"""SongFormer's parts as Scan's parts guess (Andy 2026-12-22, parts grill in thread "Settle the rules for how Scan works").

SongFormer (github ASLP-lab/SongFormer, an AI trained on songs with their parts written down) is run outside the app,
on the Mac (tools/songformer_run.py), and leaves one file per song here: STATE/songformer/<key>.json =
{"rel": ..., "model": "SongFormer", "segments": [[start s, end s, label], ...]}. Only the songs it was run on have a
file, so only they get its parts (Andy's card: the 67 test songs first, the rest keep the old guesses until it's scored).

Andy's rules, turning its segments into parts on his bars:
- Names: SongFormer's 7 (Intro, Verse, Pre, Chorus, Bridge, Instrumental, Outro). Post (his 8th, back by his card the
  same night) is never guessed: SongFormer has no post-chorus; his Post parts teach a later add-on. "silence" is no part: the part
  before it runs on. An Intro anywhere but first and an Outro with a named part after it become Instrumental (the
  app's place rules: Intro always first, Outro always last).
- Starts: every part starts on a bar's 1 (snapped to the nearest bar line of his grid). A pickup stays in the part
  before.
- Music before Bar 1: 2 bars or less is a pickup (no part: the part that plays across Bar 1 starts on Bar 1). Longer is
  an Intro that starts on the first 1 counted back from Bar 1 (a beat of slack, so a hit just late still counts).
- Verses that touch are one long Verse (parttypes.join_verses, Dec 28).
- A start that had to move more than a beat to reach a 1 is "unsure" (drawn orange; Check stops on every line anyway).

Songs the taught AI has heard (partsai.py, Dec 30) get its parts instead; the rest keep these.

to_parts() is pure (no audio, no files); parts_for() reads a song's file and its warp.
"""
from __future__ import annotations

import hashlib
import json
import math

import nosing
import partsai
import pickup
import parttypes as PT
from pathlib import Path

import engine as E

DIR = E.STATE / "songformer"
LABELS = {"intro": "Intro", "verse": "Verse", "pre-chorus": "Pre", "prechorus": "Pre", "pre_chorus": "Pre", "pre": "Pre",
          "chorus": "Chorus", "bridge": "Bridge", "inst": "Instrumental", "instrumental": "Instrumental",
          "outro": "Outro", "silence": None, "end": None, "start": None}  # "start": All-In-One's silence before the music
LATE_SLACK = 1.0     # beats: an Intro's first sound up to a beat after a bar line still starts on that line
UNSURE_BEATS = 1.0   # beats: a start moved further than this to reach a 1 is drawn orange


def key_of(rel: str) -> str:
    return hashlib.sha1(rel.encode("utf-8")).hexdigest()[:20]


def path_for(rel: str) -> Path:
    return DIR / (key_of(rel) + ".json")


def save(rel: str, segments, model: str = "SongFormer") -> Path:
    """Keep SongFormer's raw segments for a song (the runner calls this)."""
    DIR.mkdir(parents=True, exist_ok=True)
    p = path_for(rel)
    segs = [[round(float(a), 3), round(float(b), 3), str(lab)] for a, b, lab in segments]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"rel": rel, "model": model, "segments": segs}, indent=1))
    tmp.replace(p)
    return p


def load(rel: str) -> list | None:
    """The song's raw segments [(start, end, label)], or None when SongFormer wasn't run on it."""
    try:
        d = json.loads(path_for(rel).read_text())
    except (OSError, ValueError):
        return None
    if d.get("rel") not in (None, rel):
        return None
    return [(float(a), float(b), str(lab)) for a, b, lab in d.get("segments") or []]


def name_of(label: str) -> str | None:
    lab = str(label or "").strip().lower()
    return LABELS.get(lab, LABELS.get(lab.split()[0] if lab else "", "Instrumental"))


def unsure_beats() -> float:
    """Settings › Parts › "Unsure start after" (default 1 beat)."""
    try:
        import stepset
        return float(stepset.val("partsUnsureBeats", UNSURE_BEATS))
    except Exception:  # noqa: BLE001
        return UNSURE_BEATS


def to_parts(segments, beat_of, bar: int = 4, lead_of=None) -> list:
    """SongFormer's segments -> Scan's parts [{b, name, src, unsure, at}] on his bars.
    segments: [(start s, end s, label)]; beat_of: seconds -> beats from Bar 1 (0 = Bar 1); bar: beats in a bar.
    "at" is SongFormer's own start in beats (before snapping), for the hover and the score.
    lead_of: seconds of the first part -> how long the music before Bar 1 is in its own beats (pickup.lead_beats);
    by default counted on beat_of (his grid)."""
    segs = sorted(((float(a), float(z), name_of(lab)) for a, z, lab in segments or []), key=lambda s: s[0])
    segs = [s for s in segs if s[2]]  # silence is no part: the part before runs on
    if not segs:
        return []
    raw = [{"at": float(beat_of(a)), "name": nm} for a, _, nm in segs]
    first = raw[0]["at"]
    lead = float(lead_of(segs[0][0])) if lead_of is not None and first < -0.01 else -first
    if first < -0.01 and pickup.is_pickup(lead, bar):  # pickup.py: 2 bars and half a beat
        # a pickup: no part before Bar 1, the part that plays across Bar 1 starts on it
        across = [r for r in raw if r["at"] <= 0.01]
        keep = across[-1]
        raw = [{**keep, "b": 0.0}] + [r for r in raw if r["at"] > 0.01]
        if raw[0]["name"] == "Intro" and len(raw) > 1 and raw[1]["at"] < bar * 0.5:
            raw = raw[1:]
            raw[0]["b"] = 0.0
    elif first < -0.01:
        # music before Bar 1 longer than a pickup: an Intro from the first 1 counted back from Bar 1
        raw[0]["b"] = float(math.ceil((first - LATE_SLACK) / bar) * bar)
        raw[0]["name"] = "Intro"
    for r in raw:
        if "b" not in r:
            r["b"] = float(round(r["at"] / bar) * bar)
    if raw[0]["b"] > 0 and raw[0]["b"] <= bar:  # music starts on Bar 1 (or just after): the first part starts there
        raw[0]["b"] = 0.0
    out = []
    for r in raw:  # one part per bar line, in order: two starts on one line keep the one that moved least
        if out and r["b"] <= out[-1]["b"] + 1e-6:
            if r["b"] < out[-1]["b"] - 1e-6:
                continue
            if abs(r["at"] - r["b"]) < abs(out[-1]["at"] - out[-1]["b"]):
                out[-1] = r
            continue
        out.append(r)
    for r, nm in zip(out, PT.put_in_place([r["name"] for r in out])):  # the place rules (parttypes.py)
        r["name"] = nm
    out = PT.join_verses(out)
    while len(out) > 1 and out[-1]["name"] == "Outro" and out[-2]["name"] == "Outro":
        out.pop()  # one Outro: the last part
    return [{"b": r["b"], "name": r["name"], "src": "songformer", "at": round(r["at"], 3),
             "unsure": abs(r["at"] - r["b"]) > unsure_beats() and not (r is out[0] and r["b"] == 0.0 and r["at"] < 0)}
            for r in out]


def parts_for(song: Path, rel: str | None = None, segs=None, markers=None, on_screen=False) -> list | None:
    """Scan's parts for a song from SongFormer's file (or segs, another model's segments: the All-In-One test), on its
    warp; None when there is no file or no warp yet. markers: the straight grid the page draws on a song Scan only
    listened to (song.js startWarp), used only while the song has no saved warp. on_screen: markers is the grid he is
    working on, not saved yet, so it wins over the saved one (train.redo after a Tempo or Bar 1 answer)."""
    from warpmap import WarpMap
    rel = rel or E.path_to_rel(song)
    unsung = nosing.load(rel) is not None if segs is None else False  # a song nobody sings on goes by its energy and chords
    taught = partsai.load(rel) if segs is None and not unsung else None  # taught Andy's sections (Dec 30)
    segs = load(rel) if segs is None else segs
    if segs is None and not unsung and taught is None:
        return None
    wm = None if on_screen and markers else WarpMap.of(song)
    if wm is None and markers and len(markers) >= 2:
        wm = WarpMap(markers)
    if wm is None:
        return None
    try:  # the music before Bar 1 is counted in its own heard beats (Andy Dec 22: it can be slower or faster)
        heard = E.beats_for(song)[0]
        b1t = float(wm.time(0))
        lead_of = lambda t: pickup.lead_beats(t, b1t, heard)  # noqa: E731
    except Exception:  # noqa: BLE001
        lead_of = None
    if unsung:
        return nosing.parts_for(rel, wm, E.bar_len(song), lead_of)
    if taught is not None:
        return partsai.guess(*taught, wm, lead_of)
    return to_parts(segs, wm.beat, E.bar_len(song), lead_of)
