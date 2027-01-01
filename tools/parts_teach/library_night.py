"""The taught parts AI hears songs Scan already did, a few dozen at a time, and keeps its sections as GUESSES (Andy 07:57 UTC
Jan 1 2027: "ok im going to bed scan a bunch of songs"). Runs on the Mac with the parts-teach python.

    library_night.py run  OUT --state DIR --notebooks DIR --music DIR --model DIR --taught FILE --until 2027-01-01T15:00 [--chunk 40] [--limit N] [--plan]
    library_night.py undo OUT [--write]

run: songs with SongFormer's sections but none from the taught AI. Left out: songs Andy set, checked, or gave parts; songs in
a Check or Lab round; songs nobody sings on (nosing.py does those); songs whose file is gone or is over 10 minutes. Only
new files in STATE/partsai are written, never a notebook; each one is listed in OUT/written.jsonl, which undo goes by.
It waits while the Mac is used, the app works, or memory is short, and stops at --until (UTC), on OUT/STOP, or when the
disk or the battery runs low. Started again with the same OUT it goes on.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HIS = ("locked", "confirmed", "parts_by_andy", "parts_kept", "sec_by_andy", "train")
SWAP_MB, FREE_LOW, FREE_START, IDLE_S, DISK_GB, BATTERY, LONGEST_S = 2048, 20, 25, 180, 15, 30, 600
MAX_STOPS = 15


def sha(rel: str) -> str:
    return hashlib.sha1(rel.encode("utf-8")).hexdigest()


def read(p: Path, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


# ---- which songs -------------------------------------------------------------------------------------------------------
class Books:
    """Andy's notebooks, read only."""
    def __init__(self, folder: Path):
        self.folder, self.paths = folder, read(folder / "index.json", {}).get("paths") or {}

    def marks(self, rel: str) -> dict | None:
        for form in (str, lambda r: unicodedata.normalize("NFC", r), lambda r: unicodedata.normalize("NFD", r)):
            row = self.paths.get("Music Stems/" + form(rel))
            if row:
                d = read(self.folder / "songs" / row[2][:2] / f"{row[2]}.json")
                return d.get("marks") if d else None
        return None


def his(marks: dict | None) -> bool:
    """True when the song is Andy's (or its notebook can't be read: then it is left alone)."""
    return marks is None or any(marks.get(k) for k in HIS)


def queue(state: Path, books: Books, music: Path) -> tuple:
    """([{key, rel, path, dur}], why the others were left out). Songs Scan has warped come first; mixed by name's hash."""
    rounds = {r for x in (read(state / "test-runs.json", {}).get("runs") or []) for r in x.get("rels") or []}
    got, why = [], {}

    def no(w):
        why[w] = why.get(w, 0) + 1
    for f in sorted((state / "songformer").glob("[0-9a-f]*.json")):
        d = read(f)
        if not d or not d.get("rel") or not d.get("segments"):
            no("unreadable")
            continue
        rel, name = d["rel"], sha(d["rel"])[:20] + ".json"
        dur = float(d["segments"][-1][1])
        if (state / "partsai" / name).exists():
            no("already heard")
        elif (state / "nosing" / name).exists():
            no("nobody sings")
        elif rel in rounds:
            no("in a round")
        elif dur > LONGEST_S:
            no("over 10 minutes")
        elif his(m := books.marks(rel)):
            no("his, or no notebook")
        elif not (music / rel).exists():
            no("file gone")
        else:
            got.append({"key": sha(rel)[:20], "rel": rel, "path": str(music / rel), "dur": dur, "warp": bool(m.get("scan_warp"))})
    got.sort(key=lambda s: (not s["warp"], s["key"]))
    return got, why


# ---- the Mac -----------------------------------------------------------------------------------------------------------
def sh(*a) -> str:
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def num(pattern: str, text: str, default: float) -> float:
    m = re.search(pattern, text)
    return float(m[1]) if m else default


def swap() -> float:
    return num(r"used = ([\d.]+)M", sh("sysctl", "-n", "vm.swapusage"), 0)


def free() -> float:
    return num(r"free percentage: (\d+)%", sh("memory_pressure"), 0)


def idle() -> float:
    return num(r'"HIDIdleTime" = (\d+)', sh("ioreg", "-c", "IOHIDSystem", "-d", "4", "-r"), 0) / 1e9


def battery() -> float:
    t = sh("pmset", "-g", "batt")
    return 100 if "AC Power" in t else num(r"(\d+)%", t, 100)


def app_works() -> bool:
    try:
        with urllib.request.urlopen("http://localhost:8770/api/health", timeout=5) as r:
            return bool(json.load(r).get("running"))
    except (OSError, ValueError):
        return False  # closed or busy answering: the memory guard still holds


def not_now() -> str:
    return ("the Mac is used" if idle() < IDLE_S else "the app is working" if app_works()
            else "memory is short" if free() < FREE_START else "")


# ---- the run -----------------------------------------------------------------------------------------------------------
class Night:
    def __init__(self, a):
        self.a, self.out = a, Path(a.out)
        self.state, self.books = Path(a.state), Books(Path(a.notebooks))
        self.until = dt.datetime.fromisoformat(a.until).replace(tzinfo=dt.timezone.utc).timestamp()
        self.n = {"saved": 0, "failed": 0, "skipped": 0, "stops": 0}

    def log(self, *x):
        line = time.strftime("%H:%M:%S ") + " ".join(map(str, x))
        print(line, flush=True)
        with (self.out / "run.log").open("a") as f:
            f.write(line + "\n")

    def over(self) -> str:
        return ("it is time" if time.time() >= self.until else "STOP file" if (self.out / "STOP").exists()
                else "disk is low" if shutil.disk_usage(self.out).free < DISK_GB * 1e9
                else "battery is low" if battery() < BATTERY
                else "stopped too often" if self.n["stops"] >= MAX_STOPS else "")

    def wait(self) -> str:
        """Until it may go on; returns why it must end, if so."""
        said = ""
        while not (end := self.over()):
            w = not_now()
            if not w:
                return ""
            if w != said:
                self.log("waiting:", w)
                said = w
            time.sleep(30)
        return end

    def listen(self, songs: Path, heard: Path) -> bool:
        """One go of listen.py under guard. True when it ran to its end."""
        s0, t, why = swap(), 0, ""
        with (self.out / "listen.log").open("a") as f:
            p = subprocess.Popen(["nice", "-n", "10", sys.executable, str(HERE / "listen.py"), "--model", self.a.model, "--songs", str(songs),
                                  "--out", str(heard)], stdout=f, stderr=subprocess.STDOUT)
            try:
                while p.poll() is None:
                    time.sleep(3)
                    t += 1
                    g, fr = swap() - s0, free()
                    why = f"swap +{g:.0f} MB" if g > SWAP_MB else f"free memory {fr:.0f}%" if fr < FREE_LOW else ""
                    if not why and t % 10 == 0:
                        why = self.over() or ("the app is working" if app_works() else "")
                    if why:
                        break
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(30)
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.wait()
        if why:
            self.n["stops"] += 1
            self.log("listening stopped:", why)
        elif p.returncode:
            self.n["stops"] += 1
            self.log("listening failed with", p.returncode, "(see listen.log)")
        return not why and p.returncode == 0

    def keep(self, songs: list, answers: dict):
        for s in songs:
            a = answers.get(s["key"])
            if not a:
                self.n["failed"] += 1
                self.log("not heard:", s["rel"])
                continue
            try:
                done = save(self.state, self.books, s["rel"], a)
            except (ValueError, OSError) as e:
                self.n["failed"] += 1
                self.log("not saved:", s["rel"], e)
                continue
            if done is None:
                self.n["skipped"] += 1
                self.log("left alone:", s["rel"])
                continue
            with (self.out / "written.jsonl").open("a") as f:
                f.write(json.dumps({"rel": s["rel"], **done}) + "\n")
            self.n["saved"] += 1

    def status(self, left: int, end: str = ""):
        (self.out / "status.json").write_text(json.dumps({**self.n, "left": left, "at": time.strftime("%F %T"), "ended": end}))

    def run(self):
        songs, why = queue(self.state, self.books, Path(self.a.music))
        songs = songs[:self.a.limit] if self.a.limit else songs
        self.log(len(songs), "songs to hear,", f"{sum(s['dur'] for s in songs) / 3600:.1f} h of music; left out:", json.dumps(why))
        if self.a.plan:
            return
        end = ""
        while songs and not end:
            part, songs = songs[:self.a.chunk], songs[self.a.chunk:]
            d = self.out / "chunks" / part[0]["key"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "songs.json").write_text(json.dumps(part))
            while not (end := self.wait()) and not self.listen(d / "songs.json", d / "heard"):
                pass
            # what was heard whole is kept, also when the night ends in the middle
            ready = [s for s in part if (d / "heard" / f"{s['key']}.npz").exists()]
            if ready:
                r = subprocess.run([sys.executable, str(HERE / "guess.py"), "--taught", self.a.taught, "--heard", str(d / "heard"), "--out",
                                    str(d / "answers.json"), "--device", "cpu"], capture_output=True, text=True)
                if r.returncode:
                    self.log("guess.py failed:", r.stderr[-400:])
                    end = end or "guess.py failed"
                    break
                self.keep(ready if end else part, read(d / "answers.json", {}))
            elif not end:
                self.n["failed"] += len(part)
                end = "a whole group failed"
            self.status(len(songs), end)
            self.log("so far", json.dumps(self.n), "left", len(songs))
        self.status(len(songs), end or "all done")
        self.log("ended:", end or "all done", json.dumps(self.n))


def save(state: Path, books: Books, rel: str, heard: dict) -> dict | None:
    """One song's file in STATE/partsai, as partsai.save writes it. None when it's Andy's by now or has one already."""
    import numpy as np
    import partsai as P
    f = state / "partsai" / (sha(rel)[:20] + ".json")
    if f.exists() or his(books.marks(rel)):
        return None
    names, starts = P.unpack(heard["names"], len(P.NAMES) + 1), P.unpack(heard["starts"])
    if len(names) != len(starts) or not len(starts) or not (np.isfinite(names).all() and np.isfinite(starts).all()):
        raise ValueError("not a whole answer")
    sure = P.how_sure(names)
    text = json.dumps({"rel": rel, "sure": sure, **{k: heard[k] for k in ("v", "fps", "names", "starts")}})
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(text)
    tmp.replace(f)
    return {"file": str(f), "sure": sure, "sha": hashlib.sha1(text.encode()).hexdigest()}


def undo(out: Path, write: bool):
    """Takes away the files this run wrote and nobody changed since."""
    n = {"gone": 0, "changed since": 0, "taken back": 0}
    for line in (out / "written.jsonl").read_text().splitlines():
        d = json.loads(line)
        f = Path(d["file"])
        if not f.exists():
            n["gone"] += 1
        elif hashlib.sha1(f.read_bytes()).hexdigest() != d["sha"]:
            n["changed since"] += 1
        else:
            n["taken back"] += 1
            if write:
                f.unlink()
    print(json.dumps(n), "" if write else "(nothing done: add --write)")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    r, u = sub.add_parser("run"), sub.add_parser("undo")
    for p in (r, u):
        p.add_argument("out")
    for k in ("state", "notebooks", "music", "model", "taught", "until"):
        r.add_argument("--" + k, required=True)
    r.add_argument("--chunk", type=int, default=40)
    r.add_argument("--limit", type=int, default=0)
    r.add_argument("--plan", action="store_true")
    u.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.do == "undo":
        return undo(out, a.write)
    out.mkdir(parents=True, exist_ok=True)
    os.environ["STEMAPP_STATE"] = str(out / "scratch-state")  # partsai pulls in the engine: it must not touch the real state
    (out / "scratch-state").mkdir(exist_ok=True)
    sys.path.insert(0, str(HERE.parents[1] / "app"))
    Night(a).run()


if __name__ == "__main__":
    main()
