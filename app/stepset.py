"""Settings › each pipeline step's switches and dials (Andy's grill Dec 24, thread "Unify settings with the pipeline
steps"). One set of settings for every song (no folder presets). Read here so every step asks the same way:
on("chordsOn") is True unless Andy turned it off; val("mdModels", 1) is his number or the default."""
from __future__ import annotations

import time

import engine as E

_C = {"at": 0.0, "s": {}}

# One table of every Settings key a pipeline step reads (Dec 24 architecture review idea 3): its default and the
# module that reads it. stepset.on/val use these defaults, engine.settings() hands them to the page (so Settings draws
# the same default the step uses), and tests/test_settings_table.py fails when a Settings control has no row here or a
# row names a reader that doesn't read it. Switches are On by default (Andy: "Switches, On by default").
# "waits: ..." = drawn in Settings but read by no step yet; the test lists them so they can't hide.
TABLE = {
    # Lossless check, Rename and file
    "losslessCheck": (True, "downloads"), "lossBoth": (True, "downloads"), "remixRule": (True, "placement"),
    # Split
    "splitOverlap": (2, "waits: overnight pipeline PR 484"), "splitTonal": (["bass", "other", "guitar", "piano"], "waits: overnight pipeline PR 484"),
    # General › Cloud GPU
    "cloudGpu": ("L4", "waits: overnight pipeline PR 484"), "cloudMaxGpus": (4, "waits: overnight pipeline PR 484"),
    "cloudKeepWarmS": (60, "waits: overnight pipeline PR 484"), "cloudTimeoutMin": (15, "waits: overnight pipeline PR 484"),
    # Beats and tempo, Bar 1, Hits, Key
    "mdModels": (1, "tools/format_proof"), "mdSteps": (8, "tools/format_proof"),
    "bar1SkipPickup": (True, "engine"), "bar1Snap": (True, "engine"), "pickupBars": (2, "pickup"),
    "hitsHats": (True, "hits"), "hitsTonal": (True, "hits"), "keyChordFit": (True, "keys"),
    # Chords, Parts, Drum groove names, Vocal kind, Fills
    "chordsOn": (True, "lanes"), "partsOn": (True, "engine"), "partsUnsureBeats": (1, "songformer"),
    "grooveOn": (True, "lanes"), "grooveWritten": (True, "grooves"), "grooveGmd": (True, "grooves"), "grooveMine": (True, "grooves"),
    "vocalKindOn": (True, "lanes"), "vocalSex": (True, "lanes"),
    "fillsOn": (True, "fills"), "fillsNewPart": (True, "fills"), "fillsOnePerKind": (True, "fills"),
    # Problem marks (engine.MARK_KINDS holds what each one matches)
    "markDamaged": (True, "engine"), "markTrimmed": (True, "engine"), "markMissing": (True, "engine"),
    "markNoBeat": (True, "engine"), "markKey": (True, "engine"), "missingOnlyIfSound": (True, "engine"),
}
MARKS = tuple(k for k in TABLE if k.startswith("mark"))


def defaults() -> dict:
    """{key: default} for every row, for engine.settings() (so the page reads the same default)."""
    return {k: (list(v[0]) if isinstance(v[0], list) else v[0]) for k, v in TABLE.items()}


def waiting() -> list:
    """Keys drawn in Settings that no step reads yet."""
    return [k for k, v in TABLE.items() if v[1].startswith("waits")]


def _s() -> dict:
    if time.time() - _C["at"] > 2.0:
        try:
            _C["s"] = E.settings()
        except Exception:  # noqa: BLE001
            _C["s"] = {}
        _C["at"] = time.time()
    return _C["s"]


def on(key: str, default: bool | None = None) -> bool:
    v = _s().get(key)
    if v is None:
        return bool(TABLE[key][0]) if default is None and key in TABLE else (True if default is None else default)
    return v not in (False, "Off", "off", 0, "0")


def val(key: str, default=None):
    if default is None:
        default = TABLE[key][0]
    v = _s().get(key)
    if v in (None, ""):
        return default
    try:
        return type(default)(v)
    except (TypeError, ValueError):
        return default


def forget():
    _C["at"] = 0.0
