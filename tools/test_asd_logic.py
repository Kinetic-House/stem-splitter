#!/usr/bin/env python3
"""End-to-end check of the app's warp markers, clip Start/End and loop brace against the real .asd writer.

Works on COPIES only: one full song + its three stems are copied into OUT, the app engine is pointed at OUT, and
both the automatic path (batch: grid from Beat This + Drop, stems copy the map) and Andy's edits (extra warp
marker, Intro pin, per-clip Starts/End, loop on, launch, Set 1.1.1 Here) are written with the real asdtool and read
back. Prints PASS/FAIL per rule and leaves the files in OUT/Live check for a look in Live.

  python3 tools/test_asd_logic.py --src "/Volumes/Andy 4TB/Music Stems/Test" --out ~/Documents/Stem\\ Extractor/asd-logic-test
  python3 tools/test_asd_logic.py --read some.asd     # dump one .asd's warp + clip fields (e.g. a clip Live saved)
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def clip_start(c):
    """Live's start marker in beats: LoopStart when the loop is off, LoopStart + SampleOffset when it is on."""
    return c["LoopStart"] + (c.get("SampleOffset") or 0) if c["LoopOn"] else c["LoopStart"]


def clip_end(c):
    return c["LoopEnd"] if not c["LoopOn"] else c.get("HiddenLoopEnd", c["LoopEnd"])


def t_of(beat, mk):
    b = np.array([m[0] for m in mk], float)
    t = np.array([m[1] for m in mk], float)
    return float(np.interp(beat, b, t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--out")
    ap.add_argument("--song", help="part of the song's name to pick (default: first with all three stems)")
    ap.add_argument("--read")
    ap.add_argument("--limit", type=int, default=0, help="with --audit: stop after N songs")
    ap.add_argument("--audit", help="read-only: check every song in this folder that the app has gridded")
    a = ap.parse_args()
    sys.path.insert(0, str(HERE))
    if a.read:
        import format_proof as fp
        g = fp.tool("read", Path(a.read))
        print(json.dumps({"markers": g["markers"], "warp": g["warp"], "clip": g["clip"]}, indent=1))
        return
    if a.audit:
        return audit(Path(a.audit).expanduser(), a.limit)
    src, out = Path(a.src).expanduser(), Path(a.out).expanduser()
    if out.exists():
        shutil.rmtree(out)
    lib = out / "lib"
    (lib / "Stems").mkdir(parents=True)
    os.environ["STEMAPP_ROOT"] = str(out / "lib")
    os.environ["STEMAPP_STATE"] = str(out / "state")
    os.environ["STEMAPP_UNDO"] = str(out / "undo")  # marks/beat cache stay inside the test folder
    sys.path.insert(0, str(HERE.parent / "app"))
    import engine as E

    # ---- pick a song with all three stems and copy it (originals are never touched) ----
    pick = None
    for f in sorted(src.glob("*.flac")):
        if f.name.startswith("._"):  # macOS AppleDouble files on external drives
            continue
        if a.song and a.song.lower() not in f.name.lower():
            continue
        st = {t: E.stem_path(f, t) for t in ("drm", "ton", "vox")}
        if all(st.values()):
            pick = (f, st)
            break
    if not pick:
        sys.exit(f"no song in {src} with (drm), (ton) and (vox) stems")
    f, st = pick
    song = lib / f.name
    shutil.copy2(f, song)
    for t, p in st.items():
        shutil.copy2(p, lib / "Stems" / f"{song.stem} ({t}).flac")
    print(f"song: {f.name}\n")
    rel = song.name
    fp, aps = E._fp(), E._aps()
    read = lambda p: fp.tool("read", p.with_name(p.name + ".asd"))
    stems = {t: E.stem_path(song, t) for t in ("drm", "ton", "vox")}

    # ---- A. automatic path (what the batch does) ----
    print("A. automatic grid + clips (batch)")
    b, d, note = E.beats_for(song)
    sug = E.suggest_drop(song, b, d)
    drop = float(sug[0]) if sug and sug[0] is not None else float(d[0])
    E.save_mark(song, drop=drop)
    E.write_full_warp(song, drop, False)
    E.clips(song, E.DEFAULT_ANSWERS)
    g = read(song)
    mk = g["markers"]
    z = [m for m in mk if m[0] == 0]
    check("full song has a warp with a marker on 1.1.1", len(mk) >= 2 and z, f"{len(mk)} markers")
    check("1.1.1 sits on the Drop (within 60 ms)", z and abs(z[0][1] - drop) < 0.06, f"drop {drop:.3f}s, 1.1.1 {z[0][1]:.3f}s" if z else "")
    c = g["clip"]
    check("full song: loop on by default, Start on 1.1.1", c["LoopOn"] and abs(clip_start(c)) < 1e-6, f"start {clip_start(c)}")
    check("full song: End on the last marker", abs(clip_end(c) - mk[-1][0]) < 1e-6, f"end {clip_end(c)} vs {mk[-1][0]}")
    check("full song: loop = its Start..End (Andy 2026-12-11)", abs(c.get("HiddenLoopStart", -1)) < 1e-6 and abs(c.get("HiddenLoopEnd", -1) - mk[-1][0]) < 1e-6,
          f"hidden {c.get('HiddenLoopStart')}..{c.get('HiddenLoopEnd')}")
    for t, p in stems.items():
        s = read(p)
        check(f"({t}) has exactly the full song's warp markers", s["markers"] == mk)
        cs = clip_start(s["clip"])
        check(f"({t}) Start is on a bar's 1", abs(cs / 4 - round(cs / 4)) < 1e-6, f"start beat {cs:+g}")
        if t == "drm":
            check("(drm) Start on the Drop by default", abs(cs) < 1e-6, f"{cs:+g}")
        check(f"({t}) Warp mode", s["warp"]["Mode"] in (("Beats",) if t == "drm" else ("ComplexPro",)), s["warp"]["Mode"])

    # ---- B. Andy's edits from the track view ----
    print("\nB. edits (extra warp marker, Intro, Starts/End, loop on, launch)")
    mk2 = [list(m) for m in mk]
    mid = next((m for m in mk2 if m[0] > 8), None)
    extra_b = 6.0
    extra_t = t_of(extra_b, mk2) + 0.03  # a drift fix: beat 6's hit 30 ms later than the straight grid
    mk2 = sorted(mk2 + [[extra_b, extra_t]])
    intro_beat = -16.0 if mk2[0][0] <= -16 else float(int(mk2[0][0] / 4) * 4 + 4) if mk2[0][0] < 0 else None
    edit = {"markers": mk2, "loop": [8.0, 16.0], "loop_on": True, "starts": {"ful": -4.0, "vox": 4.0}, "ends": {"ful": 64.0},
            "launch": {"drm": "Gate", "vox": "Toggle"}, "quant_all": "1 Bar"}
    if intro_beat is not None:
        it = t_of(intro_beat, mk2)
        edit.update(intro="downbeat", intro_time=it, intro_beat=intro_beat)
    E.save_song(rel, edit)
    g2 = read(song)
    m2 = g2["markers"]
    check("extra warp marker written (beat 6, +30 ms)", any(abs(m[0] - 6) < 1e-6 and abs(m[1] - extra_t) < 0.002 for m in m2))
    if intro_beat is not None:
        check(f"Intro pinned as a warp marker at beat {intro_beat:+g}", any(abs(m[0] - intro_beat) < 1e-6 and abs(m[1] - it) < 0.002 for m in m2))
    c2 = g2["clip"]
    check("full song: loop on = Start..End -4..64", c2["LoopOn"] and abs(c2["LoopStart"] + 4) < 1e-6 and abs(c2["LoopEnd"] - 64) < 1e-6, f"{c2['LoopStart']}..{c2['LoopEnd']}")
    check("full song: Start -4", abs(clip_start(c2) + 4) < 1e-6, f"start {clip_start(c2)}, offset {c2.get('SampleOffset')}")
    check("full song: quantize 1 Bar", c2.get("LaunchQuantization") == E.QUANTS.index("1 Bar"), str(c2.get("LaunchQuantization")))
    for t, p in stems.items():
        s = read(p)
        check(f"({t}) copies the edited map", s["markers"] == m2)
    sv, sd = read(stems["vox"])["clip"], read(stems["drm"])["clip"]
    check("(vox) Start moved to +4", abs(clip_start(sv) - 4) < 1e-6, f"{clip_start(sv)}")
    check("(vox) launch Toggle", sv.get("LaunchMode") == E.LAUNCH_MODES.index("Toggle"), str(sv.get("LaunchMode")))
    check("(drm) launch Gate", sd.get("LaunchMode") == E.LAUNCH_MODES.index("Gate"), str(sd.get("LaunchMode")))
    check("(drm) End follows the full song's End (64)", abs(clip_end(sd) - 64) < 1e-6, f"{clip_end(sd)}")

    # ---- C. Set 1.1.1 Here (as the app does it): renumber, Starts/loop keep their audio ----
    print("\nC. Set 1.1.1 Here on the beat-4 marker")
    k4 = 4.0
    m3 = sorted([list(m) for m in m2] + ([[k4, t_of(k4, m2)]] if not any(m[0] == k4 for m in m2) else []))
    t_start_vox = t_of(4.0, m3)
    m3 = [[round(m[0] - k4, 3), m[1]] for m in m3]
    mark = E.load_marks(lib)[song.stem]
    sh = lambda o: {k: v - k4 for k, v in (o or {}).items()}
    E.save_song(rel, {"markers": m3, "drop": t_of(0, m3), "starts": sh(mark.get("starts")), "ends": sh(mark.get("ends")),
                      })
    g3 = read(song)
    m3r = g3["markers"]
    z3 = [m for m in m3r if m[0] == 0]
    check("1.1.1 now on the old beat-4 audio", z3 and abs(z3[0][1] - t_of(4, m2)) < 0.002)
    sv3 = read(stems["vox"])["clip"]
    check("(vox) Start still on the same audio", abs(t_of(clip_start(sv3), m3r) - t_start_vox) < 0.002, f"{t_of(clip_start(sv3), m3r):.3f}s vs {t_start_vox:.3f}s")
    c3 = g3["clip"]
    st3, en3 = clip_start(c3), clip_end(c3)  # the loop is the clip's own Start..End (Andy 2026-12-11)
    lo3 = (c3["LoopStart"], c3["LoopEnd"]) if c3["LoopOn"] else (c3.get("HiddenLoopStart"), c3.get("HiddenLoopEnd"))
    check("loop = the full song's Start..End after the re-anchor", abs(lo3[0] - st3) < 1e-6 and abs(lo3[1] - en3) < 1e-6, f"loop {lo3}, start {st3}, end {en3}")

    # ---- files for a look in Live ----
    live = out / "Live check"
    live.mkdir()
    for p in [song] + list(stems.values()):
        shutil.copy2(p, live / p.name)
        shutil.copy2(p.with_name(p.name + ".asd"), live / (p.name + ".asd"))
    exp = {
        song.name: f"Loop ON, brace {c3['LoopStart']:g}..{c3['LoopEnd']:g} beats; Start {clip_start(c3):+g}; quantize 1 Bar; warp markers {len(m3r)}",
        stems["vox"].name: f"Start {clip_start(sv3):+g}; launch Toggle; same warp markers as the song",
        stems["drm"].name: f"launch Gate; Beats mode; same warp markers as the song",
    }
    (live / "what Live should show.json").write_text(json.dumps(exp, indent=1))
    n_ok = sum(ok for _, ok in RESULTS)
    print(f"\n{n_ok}/{len(RESULTS)} passed. Files for Live: {live}")
    sys.exit(0 if n_ok == len(RESULTS) else 1)


def audit(folder: Path, limit: int = 0):
    """Read-only check of a folder the app has processed: per song, the grid, stem maps, Starts and loop."""
    sys.path.insert(0, str(HERE.parent / "app"))
    import engine as E
    fp = E._fp()
    marks = E.load_marks(folder)
    rows = []
    for song in sorted(p for p in folder.glob("*.flac") if not p.name.startswith("._")) + sorted(p for p in folder.glob("*.wav") if not p.name.startswith("._")):
        if limit and len(rows) >= limit:
            break
        asd = song.with_name(song.name + ".asd")
        if not asd.exists():
            rows.append((song.name, "no warp yet")); continue
        g = fp.tool("read", asd); mk = g["markers"]; c = g["clip"]; m = marks.get(song.stem, {})
        if len(mk) < 2:
            rows.append((song.name, f"warped by hand, {len(mk)} markers (not the app's)  <-- skipped")); continue
        probs = []
        z = [x for x in mk if x[0] == 0]
        if not z:
            probs.append("no marker on 1.1.1")
        elif m.get("drop") is not None and abs(z[0][1] - float(m["drop"])) > 0.06:
            probs.append(f"1.1.1 {z[0][1]:.2f}s but Drop mark {float(m['drop']):.2f}s")
        bpm = 60 * (mk[-1][0] - mk[0][0]) / ((mk[-1][1] - mk[0][1]) or 1)
        starts = {"ful": clip_start(c)}
        for t in ("drm", "ton", "vox", "fill"):
            p = E.stem_path(song, t)
            if not p or "_Silent" in str(p.parent):
                continue
            sa = p.with_name(p.name + ".asd")
            if not sa.exists():
                probs.append(f"({t}) has no .asd"); continue
            s = fp.tool("read", sa)
            if t != "fill" and s["markers"] != mk:
                probs.append(f"({t}) warp differs from the song")
            starts[t] = clip_start(s["clip"])
            if t in ("drm", "ton", "vox") and (m.get("starts") or {}).get(t) is None and abs(starts[t] / 4 - round(starts[t] / 4)) > 1e-6:
                probs.append(f"({t}) Start {starts[t]:+g} not on a bar")
        st = " ".join(f"{k}{v:+g}" for k, v in starts.items())
        rows.append((song.name, f"{bpm:6.2f} BPM, {len(mk)} markers, 1.1.1 at {(f"{z[0][1]:.2f}s" if z else "none")}, starts {st}, loop {'on' if c['LoopOn'] else 'off'}"
                     + (f", flags: {'; '.join(m.get('flags', []))}" if m.get("flags") else "") + ("  <-- " + "; ".join(probs) if probs else "")))
    for n, r in rows:
        print(f"{n}\n    {r}")
    bad = sum("<--" in r for _, r in rows)
    print(f"\n{len(rows)} songs, {bad} with problems")


if __name__ == "__main__":
    main()
