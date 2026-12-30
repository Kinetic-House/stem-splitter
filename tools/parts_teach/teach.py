"""Teach SongFormer's last part Andy's sections, and test it on songs it never heard (Andy 05:29 UTC Dec 30 2026).

    teach.py --songs songs.json --heard DIR --model SONGFORMER_DIR [--epochs 12] [--lr 1e-4] [--folds 5] [--seeds 1] [--out DIR]

The songs are cut in groups; each group is guessed by a copy taught on the other groups only, and copies of one song stay in
one group. What the listeners hear (listen.py) stays as it is; only the small transformer and its two answers are taught. The
score is tools/score_ticked.py's: right bar, and right bar + name. Printed for the AI as it is (it should land near what
Scan scores today) and after teaching, each with the app's own way of turning it into parts and with the bar-by-bar one
(app/partsai.py: his grid, how long his parts are and what follows what, learned from the teaching songs only).
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import partsai  # noqa: E402  (app/: how what it hears becomes parts)
from net import FPS, Net, hear  # noqa: E402

ID = {"Intro": 0, "Verse": 1, "Chorus": 2, "Bridge": 3, "Instrumental": 4, "Outro": 5, "Pre": 26, "Post": 40}
NAMES = list(ID)
QUIET = 6


# ---- songs ------------------------------------------------------------------------------------------------------------
class Song:
    def __init__(self, row: dict, heard: Path):
        from score_ticked import join
        from warpmap import WarpMap
        self.row, self.key, self.title = row, row["key"], row["title"]
        self.w = WarpMap(row["markers"])
        self.x = torch.from_numpy(np.load(heard / f"{self.key}.npz")["x"].astype("float32"))
        self.dur = float(row["dur"])
        self.his = join(row["parts"])
        n = len(self.x)
        self.y = torch.full((n,), -1, dtype=torch.long)
        self.edge = torch.zeros(n)
        ps = row["parts"]
        for i, p in enumerate(ps):
            t0 = float(self.w.time(p["b"]))
            t1 = float(self.w.time(ps[i + 1]["b"])) if i + 1 < len(ps) else self.dur
            if p.get("name") in ID:
                self.y[max(0, round(t0 * FPS)):max(0, round(t1 * FPS))] = ID[p["name"]]
        for b, _ in self.his:  # a part's start, wide as in SongFormer's own training: a bump of about half a second
            c = float(self.w.time((b - 1) * 4)) * FPS
            t = torch.arange(n)
            self.edge = torch.maximum(self.edge, torch.exp(-0.5 * ((t - c) / 2.0) ** 2) * ((t - c).abs() <= 6))
        a, z = math.ceil(float(self.w.beat(0.0)) / 4 - 0.25), float(self.w.beat(self.dur)) / 4
        self.bars = list(range(a, max(a + 1, math.floor(z) + 1)))  # bar line k is beat 4k; Bar 1 = 0
        self.lines = [float(self.w.time(4 * k)) for k in self.bars] + [self.dur]


def folds(songs: list, k: int, seed: int = 7) -> list:
    """k groups of indexes. Copies of a song stay together; the biggest titles go first, each to the group with the fewest parts."""
    by = collections.defaultdict(list)
    for i, s in enumerate(songs):
        by[s.title].append(i)
    rng = np.random.default_rng(seed)
    groups = [by[t] for t in rng.permutation(sorted(by))]
    out, load = [[] for _ in range(k)], [0] * k
    for g in sorted(groups, key=lambda g: -sum(len(songs[i].his) for i in g)):
        j = int(np.argmin(load))
        out[j] += g
        load[j] += sum(len(songs[i].his) for i in g)
    return out


# ---- the AI -----------------------------------------------------------------------------------------------------------
def weights(root: Path) -> dict:
    from safetensors import safe_open
    with safe_open(str(root / "model.safetensors"), "pt") as f:
        return {k[len("songformer."):]: f.get_tensor(k) for k in f.keys() if k.startswith("songformer.")}


def teach(songs: list, w: dict, a, seed: int, dev: str):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = Net(w).to(dev)
    head = [p for n, p in net.named_parameters() if n.startswith(("name", "edge", "cond"))]
    body = [p for n, p in net.named_parameters() if not n.startswith(("name", "edge", "cond"))]
    opt = torch.optim.AdamW([{"params": head, "lr": a.lr * 4}, {"params": body, "lr": a.lr}], weight_decay=0.01)
    ids = torch.tensor(sorted(ID.values()) + [QUIET], device=dev)
    at = torch.full((128,), -1, dtype=torch.long, device=dev)
    at[ids] = torch.arange(len(ids), device=dev)
    count = collections.Counter(int(ID[n]) for s in songs for _, n in s.his)
    top = max(count.values())
    cls = torch.tensor([min(3.0, (top / max(1, count[int(i)])) ** 0.3) if int(i) != QUIET else 1.0 for i in ids], device=dev)
    steps, k = a.epochs * len(songs), 0
    for _ in range(a.epochs):
        net.train()
        for i in rng.permutation(len(songs)):
            for g, base in zip(opt.param_groups, (a.lr * 4, a.lr)):
                g["lr"] = base * min(1, (k + 1) / (0.1 * steps)) * 0.5 * (1 + math.cos(math.pi * k / steps))
            s, n = songs[i], len(songs[i].x)
            p, q = 0, n
            if rng.random() < 0.5 and n > 800:  # half the time only a stretch of the song
                m = int(rng.uniform(0.5, 1) * n)
                p = int(rng.integers(0, n - m + 1))
                q = p + m
            q = min(q, p + round(420 * FPS))
            x, y, e = s.x[p:q].to(dev), s.y[p:q].to(dev), s.edge[p:q].to(dev)
            if a.stretch:  # the same song a little slower or faster
                m = max(64, int(len(x) * rng.uniform(1 - a.stretch, 1 + a.stretch)))
                ix = (torch.arange(m, device=x.device) * (len(x) / m)).long().clamp(max=len(x) - 1)
                x, y, e = x[ix], y[ix], e[ix]
            with torch.autocast("cpu", dtype=torch.bfloat16, enabled=a.half and dev == "cpu"):
                nl, el = net(x)
            nl, el = nl.float(), el.float()
            tgt = torch.where(y >= 0, at[y.clamp(min=0)], torch.full_like(y, -100))
            loss = 0.8 * F.cross_entropy(nl[:, ids], tgt, weight=cls, ignore_index=-100, label_smoothing=0.05) if (tgt >= 0).any() else 0.0 * nl.sum()
            loss = loss + a.edge * F.binary_cross_entropy_with_logits(el, e, pos_weight=torch.tensor(a.pos, device=dev))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            k += 1
    return net


# ---- from what it hears to parts -------------------------------------------------------------------------------------
def app_way(nl, el, song: Song, post: bool) -> list:
    """SongFormer's own cutting (its postprocessing) and then the app's rules (songformer.to_parts), as Scan does today."""
    import pickup
    import songformer as SF
    from score_ticked import join
    p = torch.sigmoid(el).numpy()
    n = len(p)
    pad = np.pad(p, 1)
    peak = np.where((p >= pad[:-2]) & (p >= pad[2:]), p, 0.0)
    k = int(12 * FPS)
    cut = []
    for i in np.flatnonzero(peak):  # louder than the 12 s before and after it, and above their average (SongFormer's peak_picking)
        a, z = max(0, i - k), min(n, i + k + 1)
        if peak[i] >= peak[a:z].max() and peak[i] > (peak[a:z].sum() - peak[i]) / (2 * k):
            cut.append(int(i))
    cut = sorted({0, *cut, n})
    ids = torch.tensor([i for m, i in ID.items() if post or m != "Post"] + [QUIET])
    pr = torch.full_like(nl, -1e9)
    pr[:, ids] = nl[:, ids]
    pr = torch.softmax(pr, 1).numpy()
    back = {v: m for m, v in ID.items()}
    SF.LABELS["post"] = "Post"
    lab = {"Instrumental": "inst", "Pre": "pre-chorus"}
    segs = []
    for a, z in zip(cut, cut[1:]):
        i = int(pr[a:z].mean(0).argmax())
        m = back.get(i)
        segs.append((a / FPS, z / FPS, "silence" if m is None else lab.get(m, m.lower())))
    b1 = float(song.w.time(0))
    lead = (lambda t: pickup.lead_beats(t, b1, song.row["beats"])) if song.row["beats"] else None
    return join(SF.to_parts(segs, song.w.beat, 4, lead))


def nine(nl):
    """The answers the app keeps (partsai.py): its 8 names and silence, as logarithms."""
    return torch.log_softmax(nl[:, torch.tensor([ID[m] for m in partsai.NAMES] + [QUIET])], 1).numpy().astype("float16")


def habits(songs: list) -> dict:
    return partsai.learn([([(b - 1, n) for b, n in s.his], s.bars[-1] + 1) for s in songs])


def bars(names, el, song: Song, hab: dict, weigh: tuple) -> list:
    """The app's own way with the taught AI (partsai.guess): what Scan would show on his grid."""
    import pickup
    from score_ticked import join
    b1 = float(song.w.time(0))
    lead = (lambda t: pickup.lead_beats(t, b1, song.row["beats"])) if song.row["beats"] else None
    return join(partsai.guess(names, el, FPS, song.w, lead, hab, weigh))


# ---- the score ---------------------------------------------------------------------------------------------------------
def total(rows: list) -> tuple:
    return tuple(sum(r[k] for r in rows) for k in ("n", "scan", "bar", "both"))


def show(name: str, rows: list, more=False):
    n, q, bar, both = total(rows)
    print(f"{name}: {len(rows)} songs, {n} parts, right bar {100 * bar / n:.1f}%, bar + name {100 * both / n:.1f}%, drew {q}", flush=True)
    if more:
        by = collections.defaultdict(collections.Counter)
        for r in rows:
            for m, c in r["by"].items():
                by[m].update(c)
        for m, c in sorted(by.items(), key=lambda x: -sum(x[1].values())):
            t = sum(c.values())
            print(f"   {m}: {t}, right bar {100 * (t - c['missed']) / t:.0f}%, bar + name {100 * c[m] / t:.0f}%", dict(c))


GRID = [(wn, we, wh) for wn in (0.5, 1.0, 2.0) for we in (0.25, 0.5, 1.0) for wh in (0.5, 1.0)]


def pick(heard: list, songs: list) -> tuple:
    """The weights of bars() that do best on these songs (never the ones being tested)."""
    from score_ticked import compare
    hab = habits(songs)

    def f1(w):
        n, q, _, both = total([compare(s.his, bars(*h, s, hab, w)) for h, s in zip(heard, songs)])
        return 2 * both / max(1, n + q)
    return max(GRID, key=f1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--songs", required=True)
    ap.add_argument("--heard", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--stretch", type=float, default=0.1, help="each time a song is up to this much slower or faster")
    ap.add_argument("--half", action="store_true", help="16-bit sums while teaching: faster on a CPU made for them")
    ap.add_argument("--final", default="", help="teach one copy on every song and keep it in this folder; no test")
    ap.add_argument("--edge", type=float, default=0.4)
    ap.add_argument("--pos", type=float, default=2.0)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--score", default="", help="no teaching: score the answers an earlier run left in this folder (--out)")
    ap.add_argument("--only", type=int, default=-1, help="teach for this one group only, so groups can run side by side")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from score_ticked import compare
    songs = [Song(r, Path(a.heard)) for r in json.loads(Path(a.songs).read_text()) if (Path(a.heard) / f"{r['key']}.npz").exists()]
    w, out = weights(Path(a.model)), Path(a.out) if a.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    print(len(songs), "songs,", sum(len(s.his) for s in songs), "parts", flush=True)
    if a.final:
        return keep(songs, w, a)
    base = Net(w).to(a.device)
    was = [hear(base, s.x) for s in songs]
    parts = folds(songs, a.folds)
    now = [None] * len(songs)
    if a.score:
        for i, s in enumerate(songs):
            z = np.load(Path(a.score) / f"{s.key}.npz")
            now[i] = (torch.from_numpy(z["n"].astype("float32")), torch.from_numpy(z["e"].astype("float32")))
        return report(songs, parts, was, now, compare)
    for f, test in enumerate(parts):
        if a.only >= 0 and f != a.only:
            continue
        known, t = [i for i in range(len(songs)) if i not in set(test)], time.time()
        sums = [None] * len(songs)
        for seed in range(a.seeds):
            net = teach([songs[i] for i in known], w, a, seed, a.device)
            for i in test:
                g = hear(net, songs[i].x)
                sums[i] = g if sums[i] is None else (sums[i][0] + g[0], sums[i][1] + g[1])
        for i in test:
            now[i] = (sums[i][0] / a.seeds, sums[i][1] / a.seeds)
            if out:
                np.savez_compressed(out / f"{songs[i].key}.npz", n=now[i][0].numpy().astype("float16"), e=now[i][1].numpy().astype("float16"))
        print(f"group {f + 1}/{a.folds}: taught on {len(known)}, tested on {len(test)}, {time.time() - t:.0f} s", flush=True)
    if a.only >= 0:
        return
    report(songs, parts, was, now, compare)


def keep(songs: list, w: dict, a):
    """One copy taught on every song, for Scan: DIR/taught.safetensors (goes to the cloud) and his habits for the app."""
    from safetensors.torch import save_file
    out = Path(a.final)
    out.mkdir(parents=True, exist_ok=True)
    net = teach(songs, w, a, 0, a.device)
    save_file({k: v.half().cpu().contiguous() for k, v in net.state_dict().items()}, str(out / "taught.safetensors"))
    scored = [np.load(Path(a.score) / f"{s.key}.npz") for s in songs]  # guessed by copies that never heard the song
    heard = [(nine(torch.from_numpy(z["n"].astype("float32"))), z["e"].astype("float32")) for z in scored]
    hab, wts = habits(songs), pick(heard, songs)
    partsai.HABITS.write_text(json.dumps({"songs": len(songs), "weigh": wts, "next": hab["next"].round(3).tolist(), "len": hab["len"].round(3).tolist()}))
    print("kept:", out / "taught.safetensors", "weights", wts)


def report(songs, parts, was, now, compare):
    show("AS IT IS, the app's way", [compare(s.his, app_way(*h, s, False)) for s, h in zip(songs, was)], True)
    for name, heard in (("AS IT IS", was), ("TAUGHT", now)):
        heard = [(nine(n), e.numpy()) for n, e in heard]
        rows, guess = [None] * len(songs), {}
        for test in parts:  # the weights come from the other groups, each guessed by a copy that hadn't heard it
            known = [i for i in range(len(songs)) if i not in set(test)]
            wts, hab = pick([heard[i] for i in known], [songs[i] for i in known]), habits([songs[i] for i in known])
            for i in test:
                g = bars(*heard[i], songs[i], hab, wts)
                rows[i], guess[songs[i].row["rel"]] = compare(songs[i].his, g), g
        show(f"{name}, bar by bar", rows, True)
        for t, on in (("the 40-song round", True), ("the others", False)):
            show(f"   {t}", [r for r, s in zip(rows, songs) if s.row["round26"] == on] or rows)
    return guess


if __name__ == "__main__":
    main()
