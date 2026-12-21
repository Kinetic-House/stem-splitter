"""Trial: teach md_beat_this (Scan's beat listener) from Andy's hand-checked songs.

Andy's card 18:28 UTC Dec 21 ("Trial now on the 62"): learn from about 50 of the songs he checked by hand, score on the
rest held back, and switch only if the new model scores better on songs it never saw. The released model stays as the undo.

Answers come from his warp markers ([beat, sec] in each song's .asd, Bar 1 = beat 0): every whole beat from Bar 1 to his
last marker, read off the warp map, is a beat; every 4th from Bar 1 is a 1. Free-time intros before Bar 1 are left out.

  python tools/md_retrain/retrain.py prep     # on the Mac: his songs, the split, answers + spectrograms (read-only)
  python tools/md_retrain/retrain.py base     # score today's model on the held-back songs
  python tools/md_retrain/retrain.py train    # fine-tune, scoring the held-back songs as it goes; keeps the best
Andy 18:37 Dec 21: base + train run on Modal (modal run tools/md_retrain/modal_train.py), from prep's spectrograms.
Nothing in the app or the library changes; output goes to OUT (default ~/Documents/Stem Extractor/md-retrain).
"""
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "app"))
OUT = Path(os.environ.get("MDR_OUT") or Path.home() / "Documents/Stem Extractor/md-retrain")
FPS, CHUNK, HOLD = 50, 1500, 12


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------- answers from his warp markers ----------
def answers_from_markers(markers, bar=4):
    """[beat, sec] warp markers -> (beat times, downbeat times) for every whole beat from Bar 1 (beat 0) to his last marker."""
    m = sorted((float(b), float(s)) for b, s in markers if b is not None and s is not None)
    m = [x for x in m if x[0] >= 0]
    if len(m) < 8:
        return None
    bs, ss = np.array([x[0] for x in m]), np.array([x[1] for x in m])
    if np.any(np.diff(bs) <= 0) or np.any(np.diff(ss) <= 0):
        keep = np.r_[True, (np.diff(bs) > 0) & (np.diff(ss) > 0)]
        bs, ss = bs[keep], ss[keep]
    k = np.arange(0, int(np.floor(bs[-1])) + 1)
    t = np.interp(k, bs, ss)
    return t.tolist(), t[k % bar == 0].tolist()


def is_hand_checked(song, mk: dict) -> bool:
    """The 62 (count Dec 21 18:2x): his own markers or his tapped tempo saved, and the song not set."""
    import engine as E
    if mk.get("confirmed") or mk.get("locked"):
        return False
    g = E._nb().grid(song)
    return bool(mk.get("my_markers")) or bool(g and E.andy_tempo(g[2]))


def gather():
    import engine as E
    rows = []
    for r in E.tray():
        rel = r.get("rel")
        if not rel:
            continue
        song = E.rel_to_path(rel)
        if not song.exists():
            continue
        mk = E.mark_of(song)
        if not is_hand_checked(song, mk):
            continue
        asd = E.read_asd(song) or {}
        ans = answers_from_markers(asd.get("markers") or [])
        if not ans or len(ans[0]) < 32:
            continue
        rows.append({"rel": rel, "path": str(song), "beats": ans[0], "downs": ans[1]})
    rows.sort(key=lambda x: hashlib.md5(x["rel"].encode()).hexdigest())  # a fixed split, not chosen by hand
    for i, x in enumerate(rows):
        x["held_back"] = i < HOLD
    write_spects(rows)
    log(f"{len(rows)} hand-checked songs with answers: {len(rows) - HOLD} to learn from, {HOLD} held back -> {OUT / 'songs.json'}")
    return rows


def write_spects(rows):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "spects").mkdir(exist_ok=True)
    import torch
    from md_beat_this.preprocessing import LogMelSpect, load_audio, prepare_signal, rms_trim_bounds, SAMPLE_RATE
    mel = LogMelSpect(device="cpu")
    for i, x in enumerate(rows):  # trimmed like the app's tracker (File2Beats), so times = frame / 50 + offset
        sig, sr = load_audio(x["path"]); sig = prepare_signal(sig, sr); a, z = rms_trim_bounds(sig)
        with torch.inference_mode():
            S = mel(torch.tensor(sig[a:z])).numpy().astype(np.float16)
        x["spect"], x["offset"] = f"{i:03d}.npy", a / SAMPLE_RATE
        np.save(OUT / "spects" / x["spect"], S)
        log(f"{i + 1}/{len(rows)} {Path(x['path']).name}")
    (OUT / "songs.json").write_text(json.dumps(rows, indent=1))


# ---------- model ----------
def device():
    import torch
    return "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")


def spect_of(x, dev):
    import torch
    return torch.from_numpy(np.load(OUT / "spects" / x["spect"]).astype(np.float32)).to(dev)  # (frames at 50 fps, 128)


def tracker(ckpt, dev):
    from md_beat_this.inference import Spect2Frames
    return Spect2Frames(checkpoint_path=ckpt, device=dev, steps=8, snippets=True, num_models=1)


def score_song(pred_b, pred_d, ans_b, ans_d):
    """Beats and 1s against his, inside his answered span: F-measure at 70 ms, ms off on matched beats, tempo within 3%."""
    def fmeasure(ref, est, w=0.07):  # mir_eval's beat F-measure (each beat matched at most once within 70 ms), no extra package
        if not len(ref) or not len(est):
            return 0.0
        used, hit = set(), 0
        for t in ref:
            j = int(np.argmin(np.abs(est - t)))
            if abs(est[j] - t) <= w and j not in used:
                used.add(j); hit += 1
        p, r = hit / len(est), hit / len(ref)
        return 2 * p * r / (p + r) if p + r else 0.0
    a0, a1 = ans_b[0] - 0.1, ans_b[-1] + 0.1
    pb = np.array([x for x in pred_b if a0 <= x <= a1]); pd = np.array([x for x in pred_d if a0 <= x <= a1])
    ab, ad = np.array(ans_b), np.array(ans_d)
    fb = fmeasure(ab, pb)
    fd = fmeasure(ad, pd)
    off = [abs(pb[np.argmin(np.abs(pb - t))] - t) for t in ab if len(pb) and np.min(np.abs(pb - t)) < 0.07]
    tp = 60 / np.median(np.diff(pb)) if len(pb) > 4 else 0
    ta = 60 / np.median(np.diff(ab))
    return {"beat_f": round(float(fb), 3), "one_f": round(float(fd), 3), "ms": round(float(np.median(off) * 1000), 1) if off else None,
            "tempo_ok": bool(tp and abs(tp / ta - 1) <= 0.03)}


def evaluate(ckpt, rows, dev, tag):
    tr = tracker(ckpt, dev)
    out = []
    for x in rows:
        fb, fd = tr(spect_of(x, dev))
        fr = fb.nonzero()[:, 0].cpu()
        b = (fr.float() / FPS + x["offset"]).numpy(); d = b[fd.cpu()[fr].numpy()]
        s = score_song(list(b), list(d), x["beats"], x["downs"]); s["rel"] = x["rel"]; out.append(s)
    tot = {"beat_f": round(float(np.mean([s["beat_f"] for s in out])), 3), "one_f": round(float(np.mean([s["one_f"] for s in out])), 3),
           "ms": round(float(np.median([s["ms"] for s in out if s["ms"] is not None])), 1), "tempo_ok": sum(s["tempo_ok"] for s in out), "n": len(out)}
    log(tag, json.dumps(tot))
    return tot, out


def frame_targets(times, n):
    y = np.zeros(n, np.float32)
    for t in times:
        f = int(round(t * FPS))
        if 0 <= f < n:
            y[f] = 1
    return y


def train(epochs=int(os.environ.get("MDR_EPOCHS") or 12), steps=int(os.environ.get("MDR_STEPS") or 150), lr=float(os.environ.get("MDR_LR") or 2e-5)):
    import torch
    import torch.nn.functional as F
    from md_beat_this.inference import load_models
    from md_beat_this.model.beat_tracker import EVENT, MASK, NO_EVENT
    rows = json.loads((OUT / "songs.json").read_text())
    learn, held = [x for x in rows if not x["held_back"]], [x for x in rows if x["held_back"]]
    dev = device()
    log(f"device {dev}; spectrograms for {len(learn)} songs")
    data = []
    for x in learn:
        S = spect_of(x, dev)
        n, o = S.shape[0], x["offset"]
        a = max(0, int((x["beats"][0] - o - 0.2) * FPS)); z = min(n, int((x["beats"][-1] - o + 0.2) * FPS))
        if z - a < 400:
            continue
        data.append((S, frame_targets([t - o for t in x["beats"]], n), frame_targets([t - o for t in x["downs"]], n), a, z))
    model = load_models("run1", dev, num_models=1)[0].train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.1, betas=(0.9, 0.95))
    pool = torch.nn.MaxPool1d(7, 1, 3)  # Beat This's shift tolerance: a hit 3 frames off still counts
    base = json.loads((OUT / "base.json").read_text())["total"] if (OUT / "base.json").exists() else None
    best, hist = None, []
    stamp = time.strftime("%Y%m%d-%H%M")
    for ep in range(1, epochs + 1):
        losses = []
        for _ in range(steps):
            bs, ys, yd, ms = [], [], [], []
            for _ in range(4):
                S, tb, td, a, z = random.choice(data)
                L = min(CHUNK, z - a); s0 = random.randint(a, max(a, z - L))
                sp = torch.zeros(CHUNK, S.shape[1], device=dev); sp[:L] = S[s0:s0 + L]
                b = torch.zeros(CHUNK, device=dev); b[:L] = torch.tensor(tb[s0:s0 + L], device=dev)
                d = torch.zeros(CHUNK, device=dev); d[:L] = torch.tensor(td[s0:s0 + L], device=dev)
                valid = torch.zeros(CHUNK, dtype=torch.bool, device=dev); valid[:L] = True
                bs.append(sp); ys.append(b); yd.append(d); ms.append(valid)
            sp, yb, ydn, valid = torch.stack(bs), torch.stack(ys), torch.stack(yd), torch.stack(ms)
            # masked diffusion: a random share of each answer sequence is hidden, the model fills it in from the audio
            # and the rest; the loss is on the hidden frames (the paper's set-up, as far as its inference code shows)
            r = torch.rand(sp.shape[0], 1, device=dev)
            hide_b = (torch.rand_like(yb) < r) & valid; hide_d = (torch.rand_like(ydn) < r) & valid
            tok_b = torch.where(yb > 0, EVENT, NO_EVENT).long(); tok_b[hide_b] = MASK; tok_b[~valid] = 1
            tok_d = torch.where(ydn > 0, EVENT, NO_EVENT).long(); tok_d[hide_d] = MASK; tok_d[~valid] = 1
            out = model(sp, tok_b, tok_d)
            loss = 0
            for lg, y, hide in ((out["beat"], yb, hide_b), (out["downbeat"], ydn, hide_d)):
                near = pool(y[:, None])[:, 0]  # a frame next to a beat counts as neither right nor wrong (shift-tolerant, like Beat This)
                w = (torch.where((near > 0) & (y == 0), 0.0, 1.0) * hide).float()
                npos = (y * w).sum().clamp(min=1); nneg = ((1 - y) * w).sum().clamp(min=1)
                bce = F.binary_cross_entropy_with_logits(lg, y, reduction="none", pos_weight=(nneg / npos).clamp(max=100).detach())
                loss = loss + (bce * w).sum() / w.sum().clamp(min=1)
            opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step()
            losses.append(float(loss))
        ck = OUT / f"andy-{stamp}-ep{ep}.ckpt"
        torch.save({"state_dicts": [model.state_dict()]}, ck)
        model.eval()
        tot, per = evaluate(str(ck), held, dev, f"epoch {ep} loss {np.mean(losses):.4f}")
        model.train()
        hist.append({"epoch": ep, "loss": float(np.mean(losses)), **tot})
        good = tot["beat_f"] + tot["one_f"]
        if best is None or good > best[0]:
            best = (good, ep, str(ck), tot, per)
        else:
            ck.unlink(missing_ok=True)
        (OUT / "train.json").write_text(json.dumps({"base": base, "history": hist, "best": {"epoch": best[1], "ckpt": best[2], "total": best[3], "songs": best[4]}}, indent=1))
    log("best", best[1], json.dumps(best[3]), "base", json.dumps(base))


def base():
    rows = json.loads((OUT / "songs.json").read_text())
    held = [x for x in rows if x["held_back"]]
    tot, per = evaluate("run1", held, device(), "today's model")
    (OUT / "base.json").write_text(json.dumps({"total": tot, "songs": per}, indent=1))


if __name__ == "__main__":
    {"prep": gather, "base": base, "train": train}[sys.argv[1]]()
