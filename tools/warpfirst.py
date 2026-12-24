"""Warp-first steps on the M1 (ADR 0035-0042). Lives in the repo; copied into the M1 warp kit
(~/Documents/Stem Extractor/warp) so it can reuse plan.py (Beat This), songmap.py (song map) and live16/run16.py.

Usage, folder relative to /Volumes/Andy 4TB/Music Stems:
  python warpfirst.py plan-full  "<folder>"   # Beat This + song map for every full track -> _warp-plan.json
  (then)  WARP_MAPPED=1 python live16/run16.py "<folder>" 100     # Live warps + saves + verifies the full tracks
  python warpfirst.py mark-saved "<folder>"   # remember when each full track's warp was saved by the script
  (then)  modal run modal_app.py::main --folder "<4TB>/<folder>" --warp-first        # untrimmed stems beside each full track
  python warpfirst.py plan-stems "<folder>"   # cut each stem, plan it from its full track's saved warp
  (then)  WARP_MAPPED=1 python live16/run16.py "<folder>" 100     # Live saves the stems' warps
  python warpfirst.py rename-plan "<folder>"  # _rename-plan.csv to Andy's standard names, for his OK
  python warpfirst.py rename-apply "<folder>" # renames audio + .asd, logged in _rename-log.csv

The pure functions at the top have no Mac dependencies and are tested in tests/test_warpfirst.py.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import sys
import time
from pathlib import Path

THRESHOLD_DB = -20.0
FADE_S = 0.005
TEMPO_TOL = 0.02  # ADR 0037: Beat This vs Mixed In Key
# 'A - 101.18 - John Gary Williams - Come What May (ful)' -> key, decimal BPM, song, tag
MIK = re.compile(r"^(?P<key>[A-G][#b]?m?) - (?P<bpm>\d{2,3}(?:\.\d+)?) - (?P<song>.+?) \((?P<tag>ful|vox|drm|ton)\)$")
WARP_MODE = {"drm": 0, "vox": 6, "ton": 6, "ful": 6}  # Beats for drums, Complex Pro for the rest


# ---------------------------------------------------------------- pure logic

def _segments(markers, bpm):
    """Seconds per beat before the first marker, between markers, after the last."""
    spb = 60.0 / bpm
    if len(markers) < 2:
        return spb, spb
    (b0, s0), (b1, s1) = markers[0], markers[1]
    (bn1, sn1), (bn, sn) = markers[-2], markers[-1]
    return (s1 - s0) / (b1 - b0), (sn - sn1) / (bn - bn1)


def beat_at(markers, t, bpm):
    """Beat (full track's 1.1.1 = 0) at time t, following the warp markers; straight lines outside them."""
    first, last = _segments(markers, bpm)
    if t <= markers[0][1]:
        return markers[0][0] + (t - markers[0][1]) / first
    for (b0, s0), (b1, s1) in zip(markers, markers[1:]):
        if t <= s1:
            return b0 + (t - s0) * (b1 - b0) / (s1 - s0)
    return markers[-1][0] + (t - markers[-1][1]) / last


def time_at(markers, beat, bpm):
    first, last = _segments(markers, bpm)
    if beat <= markers[0][0]:
        return markers[0][1] + (beat - markers[0][0]) * first
    for (b0, s0), (b1, s1) in zip(markers, markers[1:]):
        if beat <= b1:
            return s0 + (beat - b0) * (s1 - s0) / (b1 - b0)
    return markers[-1][1] + (beat - markers[-1][0]) * last


def stem_plan(full_markers, bpm, first_sound, last_sound, duration, fade=FADE_S, beats_per_bar=4):
    """ADR 0036. A stem shares the full track's timeline. Its 1.1.1 is the first full-track bar downbeat at or after
    its first sound (never before the full track's own 1.1.1). The audio is cut at the first sound (a pickup before
    the 1 stays in the file, ahead of 1.1.1) and after the last sound; markers move back by exactly the cut.
    Returns {cut_start, cut_end, markers} with times in the cut file, or None if no downbeat follows the first sound."""
    b = beat_at(full_markers, first_sound, bpm)
    down = max(0, math.ceil(b / beats_per_bar - 1e-6) * beats_per_bar)
    cut_start = max(0.0, first_sound - fade)
    cut_end = min(duration, last_sound + fade)
    t1 = time_at(full_markers, down, bpm)
    if t1 >= cut_end:
        return None
    mk = [[0.0, round(t1 - cut_start, 4)]]
    mk += [[float(bb - down), round(s - cut_start, 4)] for bb, s in full_markers if bb > down and s < cut_end]
    return {"cut_start": round(cut_start, 4), "cut_end": round(cut_end, 4), "downbeat": float(down), "markers": mk}


def tempo_agrees(mik_bpm, measured_bpm, tol=TEMPO_TOL):
    """ADR 0037: Beat This's tempo fits MIK's within 2%, allowing half, double or dotted time."""
    if not measured_bpm:
        return False
    return any(abs(measured_bpm * r / mik_bpm - 1) <= tol for r in (1, 2, 0.5, 1.5, 2 / 3))


def sound_span(peaks, sr, threshold_db=THRESHOLD_DB):
    """(first, last) seconds above the threshold, from per-sample peak across channels; None when silent."""
    import numpy as np

    loud = np.flatnonzero(peaks > 10 ** (threshold_db / 20))
    if loud.size == 0:
        return None
    return loud[0] / sr, (loud[-1] + 1) / sr


def song_key(name):
    m = MIK.match(Path(name).stem)
    return (m["key"], m["bpm"], m["song"]) if m else None


# ---------------------------------------------------------------- Mac steps

ROOT = Path(os.environ.get("WARP_ROOT", "/Volumes/Andy 4TB/Music Stems"))


def _plan_io(folder):
    pf = folder / "_warp-plan.json"
    return pf, (json.load(open(pf)) if pf.exists() else [])


def _save(pf, plan):
    tmp = Path(str(pf) + ".tmp")
    tmp.write_text(json.dumps(plan, indent=1))
    tmp.replace(pf)


def plan_full(rel_folder):
    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(Path(__file__).parent))
    from plan import detect
    from songmap import first_beat, prune, song_map

    from beat_this.inference import File2Beats

    folder = ROOT / rel_folder
    pf, plan = _plan_io(folder)
    have = {e["rel"] for e in plan}
    f2b = File2Beats(checkpoint_path="final0", device="mps", dbn=False)
    for p in sorted(folder.iterdir()):
        m = MIK.match(p.stem)
        if p.name.startswith(".") or not m or m["tag"] != "ful":
            continue
        rel = str(p.relative_to(ROOT))
        if rel in have:
            continue
        bpm = float(m["bpm"])
        r = detect(f2b, p)  # Beat This, cached in beats-cache
        e = {"rel": rel, "bpm": bpm, "trim": "none", "kind": "ful", "warp_mode": WARP_MODE["ful"], "source": rel,
             "start_beat": 0.0, "mapped": True, "status": "ok", "check_why": None}
        try:
            if not r or not r[1]:
                raise ValueError("Beat This found no downbeat")
            from straight import flux, snap
            f, fps = flux(p, r[1][0] + 1)
            t1 = round(float(snap(f, fps, r[1][0])), 4)  # first downbeat, snapped to the hit
            mk = prune([x for x in song_map(rel, t1, bpm) if x[1] <= sf.info(str(p)).duration - 0.05])
            measured = 60 / float(np.median(np.diff(r[0]))) if len(r[0]) > 8 else None
            ok = tempo_agrees(bpm, measured)
            e.update(markers=mk, clip_bpm=round(60 * (mk[-1][0] - mk[0][0]) / (mk[-1][1] - mk[0][1]), 3) if len(mk) > 1 else bpm,
                     measured_bpm=round(measured, 2) if measured else None)
            if not ok:
                e.update(status="check", check_why=f"Beat This {measured and round(measured, 1)} vs MIK {bpm}")
        except Exception as x:  # Andy: low confidence -> 1.1.1 on the first beat, and listen
            e.update(markers=[[0.0, first_beat(rel)]], clip_bpm=bpm, status="check", check_why=f"first beat only ({x})")
        plan.append(e)
        print(f"{e['status']:5s} {len(e['markers']):3d} markers {e['clip_bpm']:8.3f}  {p.name}", flush=True)
        _save(pf, plan)
    print(rel_folder, "full tracks planned:", sum(e["kind"] == "ful" for e in plan))


def mark_saved(rel_folder):
    """Run right after run16 has warped the full tracks: records each verified full track's .asd time, so a later
    save by Andy (a newer .asd) can be told apart from the script's own (ADR 0040)."""
    folder = ROOT / rel_folder
    pf, plan = _plan_io(folder)
    rf = folder / "_warp-results.json"
    results = {r["rel"]: r for r in json.load(open(rf))} if rf.exists() else {}
    n = 0
    for e in plan:
        asd = ROOT / (e["rel"] + ".asd")
        if e["kind"] == "ful" and "saved_mtime" not in e and results.get(e["rel"], {}).get("ok") and asd.exists():
            e["saved_mtime"] = asd.stat().st_mtime
            n += 1
    _save(pf, plan)
    print(n, "full tracks marked as saved by the script")


def _full_markers(full, results):
    """The full track's SAVED warp (ADR 0040). run16 verified it equals the plan, unless Andy has re-saved the
    full track in Live since: then Live is asked to read the clip back."""
    asd = ROOT / (full["rel"] + ".asd")
    if not results.get(full["rel"], {}).get("ok") or "saved_mtime" not in full:
        return None, "full track not warped yet (or mark-saved not run)"
    saved_at = full["saved_mtime"]
    if asd.exists() and asd.stat().st_mtime > saved_at + 5:
        sys.path.insert(0, str(Path(__file__).parent / "live16"))
        from run16 import job
        path = str(ROOT / full["rel"])
        job("load", [{"path": path}])
        got = job("read", [{"path": path}])[0]
        if not got.get("ok") or not got.get("markers"):
            return None, "could not read Andy's saved warp"
        return [[float(b), float(s)] for b, s in got["markers"]], "re-saved by Andy"
    if full["status"] == "check":
        return None, "on the listen list: waiting for Andy to save the full track in Live"
    return full["markers"], ""


def plan_stems(rel_folder):
    import numpy as np
    import soundfile as sf

    folder = ROOT / rel_folder
    pf, plan = _plan_io(folder)
    rf = folder / "_warp-results.json"
    results = {r["rel"]: r for r in json.load(open(rf))} if rf.exists() else {}
    fulls = {song_key(e["rel"]): e for e in plan if e["kind"] == "ful"}
    have = {e["rel"]: e for e in plan}
    waiting = []
    for p in sorted(folder.iterdir()):
        m = MIK.match(p.stem)
        if p.name.startswith(".") or not m or m["tag"] == "ful":
            continue
        rel = str(p.relative_to(ROOT))
        if have.get(rel, {}).get("cut"):
            continue  # already cut and planned: cutting twice would shift it again
        full = fulls.get(song_key(p.name))
        if not full:
            print("no full track:", p.name)
            continue
        mk, why = _full_markers(full, results)
        if mk is None:
            waiting.append(f"{p.name}: {why}")
            continue
        audio, sr = sf.read(str(p), always_2d=True)
        info = sf.info(str(p))
        span = sound_span(np.max(np.abs(audio), axis=1), sr)
        sp = span and stem_plan(mk, full["clip_bpm"], span[0], span[1], len(audio) / sr)
        if not sp:
            waiting.append(f"{p.name}: nothing above {THRESHOLD_DB} dB on a downbeat")
            continue
        a, z = int(round(sp["cut_start"] * sr)), int(round(sp["cut_end"] * sr))
        out = audio[a:z].copy()
        n = min(int(FADE_S * sr), len(out) // 2)
        if n > 1:
            ramp = np.linspace(0, 1, n)[:, None]
            if a > 0:
                out[:n] *= ramp
            if z < len(audio):
                out[-n:] *= ramp[::-1]
        tmp = p.with_name(p.stem + ".cut" + p.suffix)
        sf.write(str(tmp), out, sr, subtype=info.subtype, format=info.format)
        tmp.replace(p)
        e = {"rel": rel, "bpm": full["bpm"], "trim": f"{sp['cut_start']:.4f}", "kind": m["tag"], "warp_mode": WARP_MODE[m["tag"]],
             "markers": sp["markers"], "status": "ok", "source": full["rel"], "clip_bpm": full["clip_bpm"],
             "start_beat": 0.0, "mapped": True, "cut": sp, "check_why": why or None}
        plan = [x for x in plan if x["rel"] != rel] + [e]
        _save(pf, plan)
        print(f"cut {sp['cut_start']:7.3f}s  1.1.1 at full bar {int(sp['downbeat'] // 4) + 1:3d}  {p.name}", flush=True)
    for w in waiting:
        print("waiting:", w)


def _new_name(p, rules):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from stemsplit.naming import stem_filename
    tag = MIK.match(p.stem)["tag"]
    label = {"ful": "full", "vox": "vocals", "drm": "drums", "ton": "tonal"}[tag]
    return stem_filename(label, p, p.suffix[1:], rules, ("vocals", "tonal", "drums", "full"))


def rename_plan(rel_folder):
    from stemsplit.naming import DEFAULT_NAMING
    folder = ROOT / rel_folder
    rows = []
    for p in sorted(folder.iterdir()):
        if not p.name.startswith(".") and MIK.match(p.stem):
            rows.append([p.name, _new_name(p, DEFAULT_NAMING)])
    with open(folder / "_rename-plan.csv", "w", newline="") as f:
        csv.writer(f).writerows([["old_name", "new_name"]] + rows)
    print(len(rows), "rows ->", folder / "_rename-plan.csv")


def rename_apply(rel_folder):
    folder = ROOT / rel_folder
    rows = list(csv.DictReader(open(folder / "_rename-plan.csv")))
    news = [r["new_name"] for r in rows]
    if len(set(news)) != len(news):
        sys.exit("two rows have the same new_name; fix the CSV first")
    with open(folder / "_rename-log.csv", "a", newline="") as log:
        w = csv.writer(log)
        for r in rows:
            src, dst = folder / r["old_name"], folder / r["new_name"]
            if src == dst or not src.exists():
                continue
            if dst.exists():
                print("refusing to overwrite", dst.name)
                continue
            src.rename(dst)
            w.writerow([time.strftime("%F %T"), src.name, dst.name])
            if Path(str(src) + ".asd").exists():  # the warp travels with its audio (ADR 0041)
                Path(str(src) + ".asd").rename(str(dst) + ".asd")
                w.writerow([time.strftime("%F %T"), src.name + ".asd", dst.name + ".asd"])
    print("renamed; log in", folder / "_rename-log.csv")


if __name__ == "__main__":
    steps = {"plan-full": plan_full, "mark-saved": mark_saved, "plan-stems": plan_stems, "rename-plan": rename_plan, "rename-apply": rename_apply}
    if len(sys.argv) != 3 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]](sys.argv[2])
