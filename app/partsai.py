"""Scan's parts from the parts AI taught Andy's sections (Andy 05:29 UTC Dec 30 2026: "ok teach the ai the 69 songs").

SongFormer was taught on the songs he ticked in the Lab list "Set songs: sections" (tools/parts_teach). On ticked songs
it had never heard it found 75% of his parts on the right bar and 55% with the right name too; SongFormer as it came,
65% and 44% (his goal: 70%).

It runs where the songs are split (modal_app.py), and leaves one file per song here: STATE/partsai/<key>.json = {"rel",
"v": which teaching, "fps", "names": base64 of float16 [frames, 9] (how likely each of NAMES and silence is, as
logarithms), "starts": base64 of float16 [frames] (how much it sounds like a part starts), "sure": how_sure(names), in percent}. Songs without a file keep
SongFormer's parts (songformer.py asks here first).

decode() turns that into parts in one go, on his bar lines: the likeliest run of parts given what was heard in each bar
and his habits, learned from the same songs (partsai_habits.json: how many bars each kind of part lasts, and what
follows what). Then the app's own rules: no part before Bar 1 when the music there is a pickup (pickup.py), a name only
where it may be (parttypes.py), touching parts with one name are one.

Everything here is numbers in, parts out: no model and no sound.
"""
from __future__ import annotations

import base64
import json
import math
import re
from pathlib import Path

import numpy as np

import parttypes as PT
import pickup
import relfiles

FOLDER = "partsai"
NAMES = ["Intro", "Verse", "Chorus", "Bridge", "Instrumental", "Outro", "Pre", "Post"]  # the order in the files
LONGEST = 48        # bars
QUIET = 0.5         # more likely silence than this: no music yet
UNSURE = 0.35       # the name was this likely or less, over the whole part: drawn orange
HABITS = Path(__file__).with_name("partsai_habits.json")
_habits = None


# ---- a song's file ------------------------------------------------------------------------------------------------------
def pack(a) -> str:
    return base64.b64encode(np.asarray(a, "<f2").tobytes()).decode()


def unpack(s: str, width: int = 0):
    a = np.frombuffer(base64.b64decode(s), "<f2").astype("float32")
    return a.reshape(-1, width) if width else a


def save(rel: str, heard: dict) -> Path:
    """Keep what the taught AI heard (cloud.take_split calls this)."""
    names, starts = unpack(heard["names"], len(NAMES) + 1), unpack(heard["starts"])
    if len(names) != len(starts) or not len(starts) or not (np.isfinite(names).all() and np.isfinite(starts).all()):
        raise ValueError("not a whole answer from the parts AI")
    p = relfiles.path_for(FOLDER, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"rel": rel, "sure": how_sure(names), **{k: heard[k] for k in ("v", "fps", "names", "starts")}}))
    tmp.replace(p)
    return p


def load(rel: str) -> tuple | None:
    """(names [frames, 9], starts [frames], frames a second), or None when the taught AI hasn't heard the song."""
    p = relfiles.find(FOLDER, rel)
    try:
        d = json.loads(p.read_text()) if p else None
        return (unpack(d["names"], len(NAMES) + 1), unpack(d["starts"]), float(d["fps"])) if d else None
    except (OSError, ValueError, KeyError):
        return None


def how_sure(names) -> int | None:
    """How sure the taught AI is of the song's sections, in percent: how likely its best name is, averaged over the music.
    On the 69 songs it was tested on without having heard them: 73% and up = 3 bars in 4 named right, under = half."""
    lp = names[:, :len(NAMES)] - np.logaddexp.reduce(names[:, :len(NAMES)], axis=1, keepdims=True)
    music = np.exp(names[:, -1] - np.logaddexp.reduce(names, axis=1)) < QUIET
    return round(100 * float(np.exp(lp.max(1))[music].mean())) if music.any() else None


def saved_sure(rel: str) -> int | None:
    """how_sure from the song's file, read from its first lines only (the Library asks for every song). None when the
    taught AI hasn't heard it, or nobody sings on it: its parts come from nosing.py then."""
    p = relfiles.find(FOLDER, rel)
    if p is None or relfiles.find("nosing", rel):
        return None
    try:
        with p.open() as f:
            m = re.search(r'"sure": (\d+)', f.read(4000))
        return int(m[1]) if m else None
    except OSError:
        return None


# ---- his habits ---------------------------------------------------------------------------------------------------------
def learn(songs: list) -> dict:
    """songs: [([(bar, name), ...] in order, the bar after the last)]. How likely one part follows another (the last row is
    the song's start, the last column its end) and how likely each length is, both as logarithms."""
    L = len(NAMES)
    nx = np.full((L + 1, L + 1), 0.5)
    ln = np.zeros((L, LONGEST + 1))
    every = np.zeros(LONGEST + 1)
    for parts, end in songs:
        prev = L
        for i, (b, n) in enumerate(parts):
            n = NAMES.index(n)
            nx[prev, n] += 1
            prev = n
            m = min(LONGEST, max(1, round((parts[i + 1][0] if i + 1 < len(parts) else end) - b)))
            ln[n, m] += 1
            every[m] += 1
        nx[prev, -1] += 1
    np.fill_diagonal(nx[:-1, :-1], 1e-6)  # touching parts of one name count as one
    k = np.exp(-0.5 * np.arange(-3, 4) ** 2)
    ln = np.stack([np.convolve(r, k / k.sum(), "same") * 0.3 + r * 0.7 for r in ln])
    ln = ln + 6 * (every + 0.5) / (every + 0.5).sum()
    return {"next": np.log(nx / nx.sum(1, keepdims=True)), "len": np.log(ln[:, 1:] / ln[:, 1:].sum(1, keepdims=True))}


def habits() -> dict:
    global _habits
    if _habits is None:
        d = json.loads(HABITS.read_text())
        _habits = {"next": np.array(d["next"]), "len": np.array(d["len"]), "weigh": tuple(d["weigh"])}
    return _habits


# ---- parts --------------------------------------------------------------------------------------------------------------
def on_bars(names, starts, fps: float, lines: list) -> tuple:
    """What was heard, bar by bar: (names [bars, 8], how much each bar line sounds like a start [bars])."""
    at = [min(len(starts) - 1, max(0, round(t * fps))) for t in lines]
    lp = names[:, :len(NAMES)] - np.logaddexp.reduce(names[:, :len(NAMES)], axis=1, keepdims=True)
    per = np.stack([lp[a:max(a + 1, z)].mean(0) for a, z in zip(at, at[1:])])
    st = np.array([starts[max(0, a - 3):a + 4].max() for a in at[:-1]])
    return per, st - np.median(st)


def decode(per, st, hab: dict, weigh: tuple) -> list:
    """The likeliest run of parts: [(bar index, name index)]. weigh = (names heard, starts heard, his habits)."""
    wn, ws, wh = weigh
    B, L = per.shape
    cum = np.vstack([np.zeros(L), np.cumsum(per, 0)]) * wn
    nx, ln, st = hab["next"] * wh, hab["len"] * wh, st * ws
    best = np.full((B + 1, L), -np.inf)  # best[i][n]: bars 0..i-1 are done and the last part is n
    where, frm = np.zeros((B + 1, L), int), np.zeros((B + 1, L), int)
    every = np.arange(L)
    for i in range(1, B + 1):
        m = np.arange(1, min(LONGEST, i) + 1)
        j = i - m
        t = best[j][:, :, None] + nx[:-1, :-1][None]
        f = t.argmax(1)
        c = np.take_along_axis(t, f[:, None], 1)[:, 0]
        c[j == 0] = nx[-1, :-1]
        c = c + cum[i] - cum[j] + ln[:, m - 1].T + np.where(j > 0, st[np.minimum(j, B - 1)], 0)[:, None]
        k = c.argmax(0)
        best[i], where[i], frm[i] = c[k, every], j[k], f[k, every]
    n, i, out = int((best[B] + nx[:-1, -1]).argmax()), B, []
    while i > 0:
        out.append((int(where[i, n]), n))
        i, n = out[-1][0], int(frm[i, n])
    return out[::-1]


def guess(names, starts, fps: float, wm, lead_of=None, hab: dict | None = None, weigh: tuple | None = None) -> list:
    """Scan's parts [{b, name, src, unsure, at}] on the grid of warp wm, like songformer.to_parts. lead_of: seconds of
    the first music -> how long it plays before Bar 1, in its own beats."""
    hab = hab or habits()
    weigh = weigh or hab["weigh"]
    quiet = np.exp(names[:, -1] - np.logaddexp.reduce(names, axis=1))
    music = np.flatnonzero(quiet < QUIET)
    if not len(music):
        return []
    t0, t1 = float(music[0]) / fps, len(starts) / fps
    first = float(wm.beat(t0))
    lead = float(lead_of(t0)) if lead_of is not None and first < -0.01 else -first
    # the first bar line: Bar 1 when only a pickup plays before it, else the first line the music reaches (a beat of slack)
    a = 0 if first < -0.01 and pickup.is_pickup(lead, 4) else math.ceil(first / 4 - 0.25)
    z = max(a + 1, math.floor(float(wm.beat(t1)) / 4) + 1)
    lines = [float(wm.time(4 * k)) for k in range(a, z)] + [t1]
    per, st = on_bars(names, starts, fps, lines)
    got = decode(per, st, hab, weigh)
    out = []
    for i, (k, n) in enumerate(got):
        end = got[i + 1][0] if i + 1 < len(got) else len(per)
        out.append({"b": float(4 * (a + k)), "name": NAMES[n], "src": FOLDER, "at": float(4 * (a + k)),
                    "unsure": bool(math.exp(per[k:end, n].mean()) <= UNSURE)})
    for p, name in zip(out, PT.put_in_place([p["name"] for p in out])):
        p["name"] = name
    return [p for i, p in enumerate(out) if not i or p["name"] != out[i - 1]["name"]]
