"""Model outputs heard in the cloud (Andy 16:01 UTC Dec 23: "lets try lightning.ai").

Scan's two slow steps are the beat model (md_beat_this on the full song) and the chord model (lv-chordia on the
Tonal stem). tools/cloud_scan runs just those two models on a Lightning AI GPU and drops their raw outputs here,
one small JSON per audio file. When Scan reaches a model step it looks here first: a result made from the same
file (same size and modified time) is used instead of running the model on the Mac. Everything after the model
(feel, half-speed fill, hits, Bar 1, flags) is the Mac's own code, so the rules never fork.

A file that changed since it went up has no result here, and the Mac runs the model as before.
STEMAPP_CLOUD=off ignores every cloud result."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

KINDS = ("md_beats", "lv_segs")  # md_beats: {"beats", "downs", "model"}; lv_segs: {"segs": [[start, end, harte]]}


def _dir() -> Path:
    state = Path(os.environ.get("STEMAPP_STATE", Path.home() / "Documents" / "Stem Extractor" / "state" / "app"))
    return Path(os.environ.get("STEMAPP_CLOUD_DIR", state / "cloud"))


def on() -> bool:
    return os.environ.get("STEMAPP_CLOUD", "on").lower() not in ("off", "0", "no")


def sig(f) -> dict:
    """What a result is tied to: the file's size and whole-second modified time (like the app's other caches)."""
    st = Path(f).stat()
    return {"size": int(st.st_size), "mtime": int(st.st_mtime)}


def key(f, kind: str) -> str:
    s = sig(f)
    return hashlib.sha1(f"{Path(f)}|{s['size']}|{s['mtime']}|{kind}".encode()).hexdigest()[:24]


def path_for(f, kind: str) -> Path:
    return _dir() / kind / f"{key(f, kind)}.json"


def put(f, kind: str, data: dict, made: dict) -> Path:
    """Keeps one cloud result for audio file f. made = the size/mtime the cloud copy had (from sig() at upload);
    a result whose file changed since then is refused, so it can never stand in for different audio."""
    if kind not in KINDS:
        raise ValueError(kind)
    if {k: int(made[k]) for k in ("size", "mtime")} != sig(f):
        raise ValueError(f"{Path(f).name} changed since it was sent")
    out = path_for(f, kind)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"file": str(f), **sig(f), **data}))
    os.replace(tmp, out)
    return out


def get(f, kind: str) -> dict | None:
    if not on():
        return None
    try:
        p = path_for(f, kind)
        d = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    if d.get("file") != str(f) or {"size": d.get("size"), "mtime": d.get("mtime")} != sig(f):
        return None
    return d


def beats(full_path):
    """format_proof.CLOUD_BEATS: (beats, downs, model name) heard in the cloud, or None."""
    d = get(full_path, "md_beats")
    if d is None:
        return None
    return d["beats"], d["downs"], d["model"]


def segs(ton_path):
    """chords.CLOUD_SEGS: lv-chordia's [(start, end, harte)] heard in the cloud, or None."""
    d = get(ton_path, "lv_segs")
    if d is None:
        return None
    return [(float(a), float(b), str(c)) for a, b, c in d["segs"]]
