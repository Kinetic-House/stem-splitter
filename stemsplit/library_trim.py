"""Trim stems that already exist on disk (ADR 0006, 0024).

New runs trim inside the stem split. This is for stems made elsewhere or before the standard:
the same rule (cut start and end below the threshold, each stem on its own, short fades),
written back over the file. Ported from the script that trimmed /Volumes/Andy 4TB/Music Stems.

Two passes so Andy sees it first:
    preview -> _trim-preview.tsv says what would happen to each stem, nothing changes
    apply   -> trims, and moves stems that are silent all the way through (plus their Ableton
               .asd) into <root>/<silent folder>/<same subfolders> for a listen; never deletes.
Progress goes to _trim-log.tsv; re-running skips files already logged.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from .config import Trim

AUDIO = {".wav", ".mp3", ".flac", ".m4a", ".aif", ".aiff"}
LOG = "_trim-log.tsv"
PREVIEW = "_trim-preview.tsv"


def stem_pattern(labels: tuple[str, ...]) -> re.Pattern:
    """Files that look like stems: '<label> [..' or '<label> <Capital>..', plus old 'tonal bass'/'tonal other'."""
    names = sorted(set(labels) | {f"tonal {x}" for x in ("bass", "other")}, key=len, reverse=True)
    return re.compile(r"^(?:%s) (?:\[|[A-Z0-9])" % "|".join(map(re.escape, names)))


def _probe(p: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-select_streams", "a:0", "-of", "json", p],
                         capture_output=True, text=True, check=False).stdout
    return json.loads(out)["streams"][0]


def measure(p: str, threshold_db: float) -> tuple[str, int, int, int, int, dict]:
    """('silent'|'tight'|'trim'|'unreadable', first, last, total, sample_rate, stream)."""
    st = _probe(p)
    sr, ch = int(st["sample_rate"]), int(st.get("channels", 2))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", str(ch), "-"],
                         capture_output=True, check=False).stdout
    a = np.frombuffer(raw, dtype=np.float32)
    if a.size == 0:
        return "unreadable", 0, 0, 0, sr, st
    env = np.abs(a[: a.size // ch * ch].reshape(-1, ch)).max(1)
    idx = np.nonzero(env >= 10 ** (threshold_db / 20))[0]
    n = env.size
    if idx.size == 0:
        return "silent", 0, n, n, sr, st
    s, e = int(idx[0]), int(idx[-1]) + 1
    if s < sr * 0.05 and n - e < sr * 0.05:
        return "tight", s, e, n, sr, st
    return "trim", s, e, n, sr, st


def _codec_args(ext: str, st: dict) -> list[str]:
    if ext in (".wav", ".aif", ".aiff"):
        return ["-c:a", st["codec_name"]]
    if ext == ".flac":
        return ["-c:a", "flac", "-sample_fmt", st.get("sample_fmt", "s16")]
    if ext == ".mp3":
        return ["-c:a", "libmp3lame", "-b:a", str(max(int(st.get("bit_rate") or 320000), 192000))]
    return ["-c:a", "aac", "-b:a", str(max(int(st.get("bit_rate") or 256000), 192000))]


def silent_destination(p: str, root: str, silent_folder: str) -> str:
    return os.path.join(root, silent_folder, os.path.relpath(p, root))


def handle(p: str, root: str, rules: Trim, apply: bool) -> tuple[str, str]:
    try:
        kind, s, e, n, sr, st = measure(p, rules.threshold_db)
        if kind == "unreadable":
            return p, "empty or unreadable, left alone"
        if kind == "tight":
            return p, "already tight"
        if kind == "silent":
            if not apply:
                return p, f"silent, would move to {rules.silent_folder}"
            dest = silent_destination(p, root, rules.silent_folder)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.exists(dest):
                return p, "ERROR silent copy already in review folder, left alone"
            shutil.move(p, dest)
            if os.path.exists(p + ".asd"):
                shutil.move(p + ".asd", dest + ".asd")
            return p, f"silent, moved to {rules.silent_folder}"
        if not apply:
            return p, "would trim %.2fs start, %.2fs end" % (s / sr, (n - e) / sr)
        ext = os.path.splitext(p)[1].lower()
        dur, fade = (e - s) / sr, rules.fade_ms / 1000
        tmp = os.path.join(os.path.dirname(p), ".trimtmp%d%s" % (os.getpid(), ext))
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", "%.6f" % (s / sr), "-i", p, "-t", "%.6f" % dur, "-map", "0:a:0",
             "-map_metadata", "0", "-af", "afade=t=in:d=%.4f,afade=t=out:st=%.6f:d=%.4f" % (fade, max(dur - fade, 0), fade)]
            + _codec_args(ext, st) + [tmp],
            capture_output=True, text=True, check=False)
        if r.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 1000:
            if os.path.exists(tmp):
                os.remove(tmp)
            return p, "ERROR " + r.stderr[-200:].replace("\n", " ")
        os.replace(tmp, p)
        return p, "trimmed %.2fs start, %.2fs end" % (s / sr, (n - e) / sr)
    except Exception as ex:  # one bad file must not stop the rest
        return p, "ERROR " + str(ex)[:200]


def find_stems(root: Path, labels: tuple[str, ...], rules: Trim, skip: set[str]) -> list[str]:
    pat = stem_pattern(labels)
    files = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.endswith(" Project") and d != rules.silent_folder and not d.startswith("_backup")]
        for f in fn:
            if f.startswith(".") or os.path.splitext(f)[1].lower() not in AUDIO or not pat.match(f):
                continue
            p = os.path.join(dp, f)
            if p not in skip:
                files.append(p)
    return sorted(files)


def run(root: Path, labels: tuple[str, ...], rules: Trim, apply: bool, workers: int = 6, log=print) -> dict[str, int]:
    root = root.expanduser()
    log_path = root / (LOG if apply else PREVIEW)
    seen = set()
    if apply and log_path.exists():
        seen = {line.split("\t")[0] for line in open(log_path, encoding="utf-8")}
    files = find_stems(root, labels, rules, seen)
    log(f"{len(files)} stems to check in {root}")
    counts: dict[str, int] = {}
    with open(log_path, "a" if apply else "w", encoding="utf-8") as fh, ProcessPoolExecutor(workers) as ex:
        for i, (p, res) in enumerate(ex.map(partial(handle, root=str(root), rules=rules, apply=apply), files, chunksize=4), 1):
            fh.write(p + "\t" + res + "\n")
            fh.flush()
            bucket = res.split(" ")[0].rstrip(",")
            counts[bucket] = counts.get(bucket, 0) + 1
            if i % 200 == 0:
                log(f"{i} of {len(files)}")
    return counts
