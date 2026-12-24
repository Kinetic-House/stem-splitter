"""Settings › each pipeline step's switches and dials (Andy's grill Dec 24, thread "Unify settings with the pipeline
steps"). One set of settings for every song (no folder presets). Read here so every step asks the same way:
on("chordsOn") is True unless Andy turned it off; val("mdModels", 1) is his number or the default."""
from __future__ import annotations

import time

import engine as E

_C = {"at": 0.0, "s": {}}

# every step switch and rule, default On (Andy: "Switches, On by default")
DEFAULT_ON = ("chordsOn", "partsOn", "grooveOn", "vocalKindOn", "fillsOn", "lossBoth", "remixRule", "keyChordFit",
              "hitsHats", "hitsTonal", "bar1SkipPickup", "bar1Snap", "vocalSex", "fillsNewPart", "fillsOnePerKind",
              "grooveWritten", "grooveGmd", "grooveMine",
              "markDamaged", "markTrimmed", "markMissing", "markNoBeat", "markKey")


def _s() -> dict:
    if time.time() - _C["at"] > 2.0:
        try:
            _C["s"] = E.settings()
        except Exception:  # noqa: BLE001
            _C["s"] = {}
        _C["at"] = time.time()
    return _C["s"]


def on(key: str, default: bool = True) -> bool:
    v = _s().get(key)
    if v is None:
        return default
    return v not in (False, "Off", "off", 0, "0")


def val(key: str, default):
    v = _s().get(key)
    if v in (None, ""):
        return default
    try:
        return type(default)(v)
    except (TypeError, ValueError):
        return default


def forget():
    _C["at"] = 0.0
