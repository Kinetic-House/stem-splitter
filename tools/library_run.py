"""The library run: Scan listens again to songs Andy hasn't touched and fills in the ones it is sure of.

Andy's cards Dec 28 2026: "Yes, sure songs first", "Run it, parts as guesses", chords pass at 80%; then "Can we do a run
that lasts 30 minutes?" (--minutes). Plan: https://claude.ai/artifact/TXkK543pYFY45GVKzL2SNW

  python tools/library_run.py plan [--n 20]                       what it would take (reads only)
  python tools/library_run.py run --minutes 30 [--songs N] [--write]   dry unless --write
  python tools/library_run.py undo RUN_FOLDER [--rel REL] [--write]
  touch RUN_FOLDER/STOP                                           stops it after the song it is on

What a song gets, in its notebook only (no .asd, no audio, nothing in Live, never Set):
- sure: Scan's Bar 1 and "scan_warp" = {"bar1", "markers", "bpm", "beats"}. The page opens the song with it (song.js
  startWarp) as long as the song has no saved warp and the same beats; the first save by Andy makes it a real warp.
- sure, but many beats have no hit under them: the same without markers, plus the unsure mark.
- unsure: only the unsure mark and why. Tempo and Bar 1 stay.
All of them: the chords are heard with today's reader, and a song nobody sings on is measured for its parts (nosing.py).
Both go into the app's own caches, and the page shows the parts as guesses.

A song is taken only when it is untouched(); that is asked again right before the save. RUN_FOLDER (STATE/undo/library-run/
<stamp>) keeps every notebook as it was, a line per song (songs.jsonl), what the second listen heard (second.jsonl) and the report. At the end every other notebook on
the drive must be exactly as it was.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
import engine as E  # noqa: E402

RUN_V = 2            # kept with each song's answer: a song a run has done isn't taken again, except close_call()
PAUSE, STOP = 25, 20  # percent of memory free: wait under PAUSE, end the run under STOP
AWAY_S = 180         # the run waits while the Mac was used in the last 3 minutes
LISTENS = ("rescan", "undo rescan", "track the beats again")  # Andy pressed Scan: not an edit of the song (2,625 songs, Dec 28)
TWO = re.compile(r"two tempos \((\d+) and (\d+)\)")
ODD = re.compile(r"TEMPO JUMP|MISMATCH|TEMPO OFF")


# ---------- which songs ----------
class Hands:
    """Everything that says a song is Andy's, read once."""

    def __init__(self):
        import testruns
        import train
        self.ans, self.checked, self.train = E.answer_key(), E._checked(), set(train._read().get("songs") or {})
        self.rounds = {r for run in testruns._read().get("runs") or [] for r in run.get("rels") or []}
        self.tray = E.tray_map()

    def why_not(self, rel: str) -> str | None:
        """Why the run must leave this song alone, or None."""
        song = E.rel_to_path(rel)
        if not song.is_file():
            return "file missing"
        x = self.tray.get(rel)
        if not x or x.get("st") != "done":
            return "not scanned"
        m = E.mark_of(song)
        if E.keeps(rel, m, x, self.ans, self.checked) or rel in self.train:
            return "Andy's"
        if any(e.get("by") == "andy" and not str(e.get("why") or "").startswith(LISTENS) for e in E._nb().history(song)):
            return "Andy's"
        if rel in self.rounds:
            return "in a Check round"
        if E.has_warp(song):
            return "has a saved warp"
        sv = m.get("scan_sure") or {}
        if sv.get("run") and not close_call(sv):
            return "done by a run"
        return hard(song, m)


def close_call(sv: dict) -> bool:
    """Run 1 called two readings a few percent apart (100 and 103) two tempos; often that was only the listener's 20 ms
    steps (sure.steady_tempo), so these songs get heard once more."""
    two = TWO.search(sv.get("why") or "")
    return sv.get("run") == 1 and bool(two) and abs(int(two[1]) / int(two[2]) - 1) < 0.08


def hard(song: Path, m: dict) -> str | None:
    """The kinds of song the run leaves out: Scan isn't good enough at them yet."""
    import timing_board as TB
    g = E._nb().grid(song)
    if g is None or len(g[0]) < 48 or m.get("feel") == "nobeat":
        return "hard: no beat"
    if E._nb().grid_model(song) != "md_beat_this run1":
        return "heard by the old listener"
    if ODD.search(g[2] or ""):
        return "hard: tempo jump or odd tempo"
    if m.get("time") in ("3/4", "6/8", "12/8") or m.get("time_scan") in ("3/4", "6/8", "12/8") or TB.threes(g[0], g[1]) > 0.5:
        return "hard: in 3"
    if TB.tempo_moves(g[0]):
        return "hard: tempo moves"
    if not E.stem_path(song, "drm") or "drm" in E.silent_stems(song):
        return "hard: no drums"
    return None if E.stem_path(song, "ton") else "no Tonal stem"


def choose(rels, hands: Hands, n: int | None = None, seed: int = 1) -> tuple[list, dict]:
    """(songs to take, {why: how many were left out}). Songs come from every genre folder in turn, so a short run is a mix."""
    piles: dict = {}
    for r in rels:
        piles.setdefault("/".join(r.split("/")[:2]), []).append(r)
    rnd = random.Random(seed)
    for p in piles.values():
        rnd.shuffle(p)
    out, left = [], {}
    order = [p for _, p in sorted(piles.items())]
    while any(order) and (n is None or len(out) < n):
        for p in order:
            while p:
                r = p.pop()
                w = hands.why_not(r)
                if w is None:
                    out.append(r)
                    break
                left[w] = left.get(w, 0) + 1
            if n is not None and len(out) >= n:
                break
    return out, left


# ---------- one song ----------
def even_tempo(beats) -> float:
    """The page's beatLen (song.js) as a tempo: the average ordinary gap, not the middle one (beats sit on 20 ms steps)."""
    import sure as SU
    return SU.steady_tempo(sorted(beats), 0.08)


def hear(rel: str) -> dict:
    """The listening and the answer for one song, in a helper process (apart.py). Saves nothing on the song; the chords,
    the hits and the no-singing measurements go into the app's own caches."""
    import numpy as np
    import fills as FL
    import hits as H
    import scanwarp
    import soundfile as sf
    import sure as SU
    from scan_score import firsts_of
    song, t0, secs = E.rel_to_path(rel), time.time(), {}

    def lap(k):
        nonlocal t0
        secs[k], t0 = round(time.time() - t0, 1), time.time()
    b, d, note = E._nb().grid(song)
    b, d, fenced = SU.fence_grid(np.asarray(b, float), np.asarray(d, float))
    firsts = firsts_of(E, song)
    heard = E.sure_listen(song, b, {k: {"t": v} for k, v in firsts.items()})
    lap("second listen")
    sh = H.song_hits(song, b, d)
    one, sv = E.sure_of(b, E.scan_bar1(song, b, d, firsts, sh.get("clear", sh["ful"])), heard, d)
    out = {"sure": sv, "bar1": None if one is None else round(float(one), 4), "errors": [heard[k] for k in ("second_error", "drums_error") if heard.get(k)]}
    if heard.get("second_error"):  # not an answer about the song: leave it for the next run
        raise RuntimeError(heard["second_error"])
    sec = heard.get("second") or {}
    out["second"] = {"cut": sec.get("cut"), **{k: [round(float(x), 3) for x in sec.get(k) or []] for k in ("beats", "downs")}}
    if sv.get("sure") and one is not None:
        fl = [f["t"] for f in FL.find(song, b, d, float(d[0]) if len(d) else None, one_per_kind=False)]
        sh, drm_all = H.for_warp(song, sh)
        trust, bpm = scanwarp.on_hits(b, sh, one), even_tempo(b)
        mk = scanwarp.markers(b, sh, one, sf.info(str(song)).duration, bpm, fl, E.loose_song(song, b), drm_all) if trust >= scanwarp.TRUST else []
        if any(y[0] <= x[0] or y[1] <= x[1] for x, y in zip(mk, mk[1:])):
            raise RuntimeError("the markers are out of order")
        out["warp"] = {"bar1": out["bar1"], "bpm": round(bpm, 3), "trust": round(trust, 3), "markers": mk,
                       "beats": [len(b), round(float(b[0]), 4), round(float(b[-1]), 4)]}
    if fenced and sv.get("sure"):
        out["grid"] = {"b": b.tolist(), "d": np.asarray(d, float).tolist(), "note": f"{note}; {fenced}"}
    lap("markers")
    ton = E.stem_path(song, "ton")
    try:
        E._chord_frames(ton, song, fresh=True, downs=[float(x) for x in d])
        out["chords"] = True
    except Exception as e:  # noqa: BLE001  the page keeps the older reading
        out["errors"].append(f"chords: {type(e).__name__}: {e}"[:200])
    lap("chords")
    if "vox" in E.silent_stems(song):
        import nosing
        import nosing_run
        try:
            if nosing.load(rel) is None:
                nosing.save(rel, *nosing_run.measure(rel))
            out["unsung"] = True
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"no-singing parts: {type(e).__name__}: {e}"[:200])
        lap("no-singing parts")
    out["secs"] = secs
    return out


def fields_for(got: dict, m: dict) -> dict:
    """What goes into the song's notebook."""
    if "fields" in got:  # tools/double_check.py works them out itself
        return got["fields"]
    sv, w = {**got["sure"], "run": RUN_V}, got.get("warp")
    if not w:
        return {"scan_sure": {**sv, "sure": False, "why": sv.get("why") or "no Bar 1 found"}}
    if not w["markers"]:
        sv.update(sure=False, why="many beats have no hit under them, so no warp markers")
    out = {"scan_sure": sv, "scan_warp": w}
    if m.get("drop") is None or abs(float(m["drop"]) - w["bar1"]) > 0.005:
        out.update(drop=w["bar1"], drop_how=E.BAR1_GUESS_HOW, confirmed=False)
    return out


def keep_song(rel: str, got: dict, hands: Hands, at: int, folder: Path) -> str | None:
    """Save one song. Returns why it was left alone instead, or None. `at` = its notebook's length before the listening."""
    song, nb = E.rel_to_path(rel), E._nb()
    nb._STAMP["t"] = 0.0  # look now, not a second later, whether the app has written
    w = hands.why_not(rel)
    if w or nb.position(song) != at:
        return w or "changed while it was heard"
    sid = nb.id_of(song)
    f = nb._doc_file(sid)
    if f.exists():
        (folder / "before").mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, folder / "before" / f.name)
    g = got.get("grid")
    if g:
        nb.set_grid(song, g["b"], g["d"], g["note"], by="app", why="library run", model="md_beat_this run1")
    nb.update(song, by="app", why="library run", **fields_for(got, E.mark_of(song)))
    line(folder, {"rel": rel, "sid": nb.id_of(song), "at": at, "end": nb.position(song), **word(got), "errors": got["errors"], "secs": got["secs"]})
    if got.get("second"):  # so a later rule can be judged without listening again
        with (folder / "second.jsonl").open("a") as f:
            f.write(json.dumps({"rel": rel, **got["second"]}) + "\n")
    return None


def word(got: dict) -> dict:
    w = got.get("warp")
    return {"what": "unsure" if not w else "sure" if w["markers"] else "no markers", "why": got["sure"].get("why"), **({"did": got["did"]} if got.get("did") else {}), "bar1": got.get("bar1"),
            "bpm": w and w["bpm"], "markers": len(w["markers"]) if w else 0, "unsung": bool(got.get("unsung")), "chords": bool(got.get("chords"))}


def line(folder: Path, row: dict):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "songs.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")


def lines(folder: Path) -> list:
    f = folder / "songs.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []


# ---------- the Mac ----------
def idle_seconds() -> float | None:
    """Seconds since the Mac's keyboard, mouse or trackpad was last used; None where that can't be read."""
    try:
        out = subprocess.run(["ioreg", "-c", "IOHIDSystem", "-d", "4", "-r"], capture_output=True, text=True, timeout=20).stdout
        return int(re.search(r'"HIDIdleTime" = (\d+)', out).group(1)) / 1e9
    except (OSError, AttributeError, subprocess.SubprocessError):
        return None


def free_memory() -> int | None:
    import nosing_run
    return nosing_run.free_memory()


def wait_or_stop(folder: Path, until: float | None, say=print) -> str | None:
    """Waits while Andy uses the Mac or memory is short. Returns why the run must end, or None to go on."""
    said = None
    while True:
        if (folder / "STOP").exists():
            return "stopped by hand"
        if until is not None and time.time() >= until:
            return "time is up"
        free, idle = free_memory(), idle_seconds()
        if free is not None and free < STOP:
            return f"only {free}% of the memory is free"
        why = f"{free}% of the memory is free" if free is not None and free < PAUSE else "the Mac is in use" if idle is not None and idle < AWAY_S else None
        if why is None:
            return None
        if why != said:
            say(f"waiting: {why}")
            said = why
        time.sleep(15)


# ---------- the run ----------
def prints(nb) -> dict:
    """Every notebook on the drive as a fingerprint, to show at the end that no other song changed."""
    return {f.stem: hashlib.sha1(f.read_bytes()).hexdigest() for f in (nb.home() / "songs").glob("*/*.json")}


def run(rels, hands: Hands, folder: Path, minutes: float | None, songs: int | None, write: bool, listen=None, say=print) -> dict:
    """rels in the order to take them. The time limit is checked before each song with the usual time a song takes, so the
    run ends inside it. listen: hear() in the helper process (tests pass their own)."""
    import apart
    if listen is None:
        apart.ON = True
        listen = lambda r: apart.call("library_run.hear", r)  # noqa: E731
    nb, t0 = E._nb(), time.time()
    folder.mkdir(parents=True, exist_ok=True)
    was = prints(nb) if write else {}
    until = t0 + 60 * minutes if minutes else None
    took, left, errs, end, done = [], {}, [], "all songs done", 0
    for rel in rels:
        if songs is not None and done >= songs:
            end = f"{songs} songs done"
            break
        usual = sorted(took)[len(took) // 2] if took else 60.0
        why = wait_or_stop(folder, until and until - usual, say)
        if why:
            end = why
            break
        t, song = time.time(), E.rel_to_path(rel)
        try:
            at = nb.position(song)
            got = listen(rel)
            if write:
                skip = keep_song(rel, got, hands, at, folder)
                if skip:
                    left[skip] = left.get(skip, 0) + 1
                    continue
            else:
                line(folder, {"rel": rel, "dry": True, **word(got), "errors": got["errors"], "secs": got["secs"]})
            done += 1
            took.append(time.time() - t)
            say(f"{done}  {took[-1]:.0f}s  {word(got)['what']:<10} {song.stem}")
        except Exception as e:  # noqa: BLE001  one bad song never ends the run
            errs.append([rel, f"{type(e).__name__}: {e}"[:300]])
            say(f"ERROR {song.stem}: {errs[-1][1]}")
            if len(errs) >= 5 and len(errs) > done:
                end = "too many errors"
                break
    apart.rest(now=time.time() + apart.IDLE + 1)
    rows = lines(folder)
    mine, now = {r.get("sid") for r in rows}, prints(nb) if write else {}
    other = sorted(k for k in set(was) | set(now) if was.get(k) != now.get(k) and k not in mine)
    count = lambda w: sum(r["what"] == w for r in rows)  # noqa: E731
    rep = {"folder": str(folder), "wrote": write, "ended": end, "minutes": round((time.time() - t0) / 60, 1), "songs": len(rows),
           "sure": count("sure"), "no markers": count("no markers"), "unsure": count("unsure"), "unsung": sum(r["unsung"] for r in rows),
           "seconds a song": round(sum(took) / len(took), 1) if took else None, "left alone": left, "errors": errs, "other notebooks changed": other}
    (folder / "report.json").write_text(json.dumps(rep, indent=1))
    return rep


def undo(folder: Path, only: str | None = None, write: bool = False, say=print) -> dict:
    """Puts the run's songs back as they were. A song with any later change is left alone."""
    nb, back, left = E._nb(), [], []
    for r in reversed(lines(folder)):
        if r.get("dry") or (only and r["rel"] != only):
            continue
        song = E.rel_to_path(r["rel"])
        if not song.is_file() or nb.id_of(song) != r["sid"] or nb.position(song) != r["end"]:
            left.append(r["rel"])
            continue
        if write and r["end"] > r["at"]:
            nb.undo(song, to=r["at"], by="app")
        back.append(r["rel"])
    say(f"{'put back' if write else 'would put back'} {len(back)} songs; {len(left)} changed since and stay as they are")
    return {"back": back, "left": left}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("plan", "run", "undo"))
    ap.add_argument("folder", nargs="?", type=Path)
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--songs", type=int)
    ap.add_argument("--n", type=int, help="plan: show this many songs instead of counting them all")
    ap.add_argument("--rel", help="undo: only this song")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    if a.do == "undo":
        undo(a.folder, a.rel, a.write)
        return
    hands = Hands()
    rels = [r for r, x in hands.tray.items() if x.get("st") == "done"]
    if a.do == "plan":
        got, left = choose(rels, hands, a.n)
        print(json.dumps({"would take": len(got), "left out": left}, indent=1))
        for r in got[:a.n or 0]:
            print(" ", r)
        return
    if not a.minutes and not a.songs:
        raise SystemExit("say how long: --minutes or --songs")
    want = a.songs or int(a.minutes * 60 / 4) + 20  # no song takes under 4 seconds
    got, left = choose(rels, hands, want)
    print(f"{len(got)} songs lined up", flush=True)
    folder = E.STATE / "undo" / "library-run" / time.strftime("%Y%m%d-%H%M%S")
    rep = run(got, hands, folder, a.minutes, a.songs, a.write, say=lambda s: print(s, flush=True))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
