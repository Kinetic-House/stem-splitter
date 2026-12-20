"""Compare ways to find hits where a song has no drums (Andy 21:10 Dec 20, Behind Blue Eyes: 73 bars of intro with no
drums). Read-only: writes a JSON summary and an SVG picture, changes nothing in the song.

Ways compared, in the drumless stretch from Bar 1 to where the drums start:
  low   the low end of the Tonal stem (40-300 Hz), what the app uses since PR 335/336
  tonal the whole Tonal stem (60 Hz-10 kHz)
  bt    Beat This on the full song (the beats the grid is built from)
  hand  Andy's own warp markers, when the song has any (the answer key)

Usage (from the app folder): python3 ../tools/hits_compare.py "Behind Blue Eyes" OUT_DIR
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path.cwd()))  # run from the app folder
import engine as E  # noqa: E402
from warpmap import WarpMap, drift_bars  # noqa: E402


def find_song(name):
    for x in E.tray():
        if name.lower() in x["rel"].lower():
            return E.rel_to_path(x["rel"])
    raise SystemExit(f"no song matching {name!r}")


def drums_start(dh, reach=2.0, few=3):
    """First drum hit with at least `few` drum hits within `reach` s either side (a stray bleed hit doesn't count)."""
    H = np.asarray(sorted(dh or []), float)
    for h in H:
        if ((H > h - reach) & (H < h + reach)).sum() >= few + 1:
            return float(h)
    return None


def score(hits, wm, b0, b1, tol_frac=0.125):
    """How a set of hits sits on the grid between beats b0 and b1: share of beats with a hit within an eighth of a beat,
    and the median offset (ms) of those hits from their beat."""
    H = np.asarray(sorted(hits), float)
    got, offs = 0, []
    for b in range(int(np.ceil(b0)), int(b1)):
        t, P = wm.time(b), wm.time(b + 1) - wm.time(b)
        if not len(H):
            continue
        j = int(np.argmin(abs(H - t)))
        if abs(H[j] - t) <= tol_frac * P:
            got += 1
            offs.append(1000 * (H[j] - t))
    n = max(1, int(b1) - int(np.ceil(b0)))
    return {"beats": n, "beats_with_hit": round(got / n, 3),
            "median_ms": round(float(np.median(offs)), 1) if offs else None,
            "spread_ms": round(float(np.median(np.abs(np.asarray(offs) - np.median(offs)))), 1) if offs else None}


def main():
    name, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    song = find_song(name)
    full = E.read_asd(song) or {}
    mk = full.get("markers") or []
    if len(mk) < 2:
        raise SystemExit("song has no warp map")
    wm = WarpMap(mk)
    mark = E.mark_of(song) if hasattr(E, "mark_of") else {}
    dh = E.drum_hits(song) or []
    t0 = wm.time(0)
    td = drums_start(dh) or wm.time(mk[-1][0])
    b_end = int(np.floor(wm.beat(td)))
    ton = E.stem_hits(song, "ton") or []
    ts = min([h for h in ton] + [td])  # the first Tonal sound: the drumless stretch can sit before Bar 1
    b_start = int(np.floor(wm.beat(ts)))
    t0 = wm.time(b_start)
    ways = {
        "low": E.stem_hits(song, "ton", band=E.LOW_TONAL) or [],
        "tonal": E.stem_hits(song, "ton") or [],
        "bt": [float(x) for x in E.beats_for(song)[0]],
    }
    hand = [float(t) for t in (mark.get("my_markers") or [])]
    tol = float(E.settings(song.parent).get("driftMs", E.DEFAULT_SETTINGS["driftMs"])) / 1000
    bl = E.bar_len(song)
    res = {"song": song.name, "bar1_s": round(wm.time(0), 3), "drums_start_s": round(td, 3), "drumless_bars": round((b_end - b_start) / bl, 1), "stretch_beats": [b_start, b_end], "stretch_s": [round(t0, 2), round(td, 2)],
           "hand_markers_in_stretch": len([t for t in hand if t0 <= t < td]), "ways": {}}
    inside = lambda hs: [h for h in hs if t0 - 0.2 <= h < td]
    for k, hs in ways.items():
        hs_in = inside(hs)
        add = [m for m in drift_bars(mk, hs, tol, bl) if b_start <= m[0] < b_end]
        res["ways"][k] = dict(hits=len(hs_in), per_bar=round(len(hs_in) / max(1, (b_end - b_start) / bl), 1),
                              **score(hs_in, wm, b_start, b_end), auto_markers=len(add),
                              auto_marker_bars=[int(m[0] // bl) + (1 if m[0] >= 0 else 0) for m in add][:60])
        if hand:  # against his hand warp: how far each of his markers is from this way's nearest hit
            H = np.asarray(sorted(hs_in), float)
            d = [1000 * float(np.min(abs(H - t))) for t in hand if t0 <= t < td] if len(H) else []
            res["ways"][k]["hand_median_ms"] = round(float(np.median(d)), 1) if d else None
    fg = E._nb().first_grid(song) or E.beats_for(song)  # what a Regrid would now start from (fill_half, Dec 20)
    fb, fd, fnote = E.fill_half(song, *fg)
    sb = E.beats_for(song)
    res["saved_grid"] = {"beats": len(sb[0]), "note": sb[2], "median_s_after_bar1": round(float(np.median(np.diff([x for x in sb[0] if x >= wm.time(0)][:40]))), 4) if len(sb[0]) > 40 else None,
                         "median_s_before": round(float(np.median(np.diff([x for x in sb[0] if x < wm.time(0)]))), 4) if sum(1 for x in sb[0] if x < wm.time(0)) > 2 else None,
                         "warp_bpm_after_bar1": round(60 / (wm.time(1) - wm.time(0)), 2), "warp_bpm_intro": round(60 / (wm.time(-80) - wm.time(-81)), 2)}
    res["regrid_fill"] = {"note": fnote, "beats_before": len(fg[0]), "beats_after": len(fb),
                          "bars_before_drums_after": round(sum(1 for x in fb if x < td) / bl, 1)}
    (out / "hits-compare.json").write_text(json.dumps(res, indent=1))
    svg(out / "hits-compare.svg", song, wm, ways, hand, t0, td, bl, b_start)
    print(json.dumps(res, indent=1))


def svg(path, song, wm, ways, hand, t0, td, bl, b_start=0):
    """Two 4-bar windows (start of the drumless stretch, and its middle): the Tonal stem's level, the grid, and a row
    of ticks per way."""
    import soundfile as sf
    f = E.stem_path(song, "ton")
    x, sr = sf.read(str(f), dtype="float32", always_2d=True)
    x = np.abs(x.mean(1))
    bs = b_start // bl * bl
    b_mid = int(wm.beat((t0 + td) / 2)) // bl * bl
    wins = [(bs + 2 * bl, bs + 6 * bl), (b_mid, b_mid + 4 * bl)]
    W, rowh, top = 1400, 26, 120
    names = [("bt", "Beat This (full song)", "#8fb7ff"), ("low", "Tonal low end (now)", "#f5a623"),
             ("tonal", "Tonal whole", "#7ed321")] + ([("hand", "Your markers", "#ffffff")] if hand else [])
    H1 = top + rowh * len(names) + 40
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H1 * 2 + 20}" font-family="Helvetica" font-size="13">',
             f'<rect width="100%" height="100%" fill="#2b2b2b"/>']
    for wi, (b0, b1) in enumerate(wins):
        y0 = wi * (H1 + 20)
        ta, tb = wm.time(b0), wm.time(b1)
        X = lambda t: 160 + (t - ta) / (tb - ta) * (W - 180)
        parts.append(f'<text x="10" y="{y0 + 18}" fill="#ddd">Bars {b0 // bl + (1 if b0 >= 0 else 0)} to {b1 // bl + (1 if b1 > 0 else 0)} ({ta:.1f}-{tb:.1f} s)</text>')
        seg = x[int(ta * sr):int(tb * sr)]
        if len(seg):
            n = W - 180
            env = np.array([c.max() if len(c) else 0 for c in np.array_split(seg, n)])
            env = env / (env.max() or 1)
            pts = " ".join(f"{160 + i},{y0 + 75 - 45 * v:.1f}" for i, v in enumerate(env))
            pts2 = " ".join(f"{160 + i},{y0 + 75 + 45 * v:.1f}" for i, v in reversed(list(enumerate(env))))
            parts.append(f'<polygon points="{pts} {pts2}" fill="#5a5a5a"/>')
        parts.append(f'<text x="10" y="{y0 + 80}" fill="#aaa">Tonal stem</text>')
        for b in range(b0, b1 + 1):
            t = wm.time(b)
            col, wdt = ("#e0e0e0", 1.5) if b % bl == 0 else ("#666", 1)
            parts.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{y0 + 28}" y2="{y0 + H1 - 30}" stroke="{col}" stroke-width="{wdt}"/>')
        for ri, (k, label, col) in enumerate(names):
            yy = y0 + top + ri * rowh
            parts.append(f'<text x="10" y="{yy + 4}" fill="{col}">{label}</text>')
            hs = hand if k == "hand" else ways[k]
            for h in hs:
                if ta <= h <= tb:
                    parts.append(f'<line x1="{X(h):.1f}" x2="{X(h):.1f}" y1="{yy - 9}" y2="{yy + 9}" stroke="{col}" stroke-width="2"/>')
    parts.append("</svg>")
    Path(path).write_text("\n".join(parts))


if __name__ == "__main__":
    main()
