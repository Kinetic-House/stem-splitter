"""Sends songs to the cloud listener on Lightning AI and brings the results back (Andy Dec 23).
Runs on the Mac in its own small Python with lightning-sdk (never the app's Python: the SDK's packages stay out of
the app). Sign-in comes from `lightning login` (kept in ~/.lightning), never from this repo.

    python tools/cloud_scan/lightning_send.py OUT_DIR --reqs REQS.txt [--gpu L4] [--batch 200] [--tf32]

OUT_DIR/manifest.json comes from mac.py pick. Per batch: the songs go up while the Studio runs on its free CPU
machine, the Studio switches to the GPU only to listen, then back to the CPU; the results come down to
OUT_DIR/results/ and the batch's audio is deleted from the Studio (nothing of Andy's stays in the cloud).
OUT_DIR/send-log.json keeps upload speed, GPU time and cost per batch."""
from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STUDIO = "stem-scan"
HOME = "/teamspace/studios/this_studio"
WORK = f"{HOME}/stemscan"
PRICE = {"L4": 0.79, "T4": 0.55}  # $ per GPU hour, lightning.ai/pricing on Dec 23 2026 (1 credit = $1)


def _studio():
    from lightning_sdk import Machine, Studio
    s = Studio(STUDIO, create_ok=True)
    if str(s.status).lower().endswith("running") is False:
        s.start(Machine.CPU)
    return s


def _code_dir(md_pkg: Path) -> Path:
    """The app's own model code for the worker: worker.py, format_proof.py, chords.py and the Mac's md_beat_this."""
    d = Path(tempfile.mkdtemp(prefix="stemscan-code-"))
    (d / "code").mkdir()
    shutil.copy2(REPO / "tools" / "cloud_scan" / "worker.py", d / "worker.py")
    shutil.copy2(REPO / "tools" / "format_proof.py", d / "code" / "format_proof.py")
    shutil.copy2(REPO / "app" / "chords.py", d / "code" / "chords.py")
    shutil.copytree(md_pkg, d / "code" / "md_beat_this", ignore=shutil.ignore_patterns("__pycache__"))
    return d


def setup(s, code: Path, reqs: Path, log: dict):
    """Once per Studio: the same package versions as the Mac's app, ffmpeg, and the code."""
    t0 = time.time()
    s.upload_file(str(reqs), f"{WORK}/requirements.txt", progress_bar=False)
    for f in code.rglob("*"):
        if f.is_file():
            s.upload_file(str(f), f"{WORK}/{f.relative_to(code)}", progress_bar=False)
    if not log.get("setup_done"):
        print(s.run(f"cd {WORK}",
                    "(which ffmpeg || (sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg) || conda install -y -q ffmpeg) >/dev/null 2>&1; which ffmpeg; ffmpeg -version | head -1",
                    "pip install -q -r requirements.txt 2>&1 | tail -3",
                    "python -c 'import torch, lv_chordia; print(torch.__version__, torch.cuda.is_available())'"))
        log["setup_done"] = True
    log["setup_s"] = round(time.time() - t0, 1)


def send_batch(s, songs: list, out: Path, gpu: str, tf32: bool, log: dict):
    from lightning_sdk import Machine
    inbox = f"{WORK}/inbox"
    jobs, files = [], []
    for x in songs:
        ful, ton = x.get("ful_up") or x["ful"], x.get("ton_up") or x["ton"]  # the 24-bit 22 kHz copies when mac.py made them
        j = {"id": x["id"], "ful": f"audio/{x['id']}.ful{Path(ful).suffix}", "ton": None}
        files.append((ful, f"{inbox}/{j['ful']}"))
        if ton:
            j["ton"] = f"audio/{x['id']}.ton{Path(ton).suffix}"
            files.append((ton, f"{inbox}/{j['ton']}"))
        jobs.append(j)
    tmp = Path(tempfile.mkdtemp()) / "jobs.json"
    tmp.write_text(json.dumps(jobs))
    b = {"songs": len(songs), "mb": round(sum(Path(a).stat().st_size for a, _ in files) / 1e6, 1)}
    t0 = time.time()
    s.upload_file(str(tmp), f"{inbox}/jobs.json", progress_bar=False)
    with ThreadPoolExecutor(4) as ex:  # a few at once, so the upload line stays full
        list(ex.map(lambda ab: s.upload_file(ab[0], ab[1], progress_bar=False), files))
    b["upload_s"] = round(time.time() - t0, 1)
    b["upload_mbps"] = round(b["mb"] * 8 / max(1e-6, b["upload_s"]), 1)
    print(f"uploaded {b['mb']} MB in {b['upload_s']} s ({b['upload_mbps']} Mbit/s)", flush=True)
    t0 = time.time()
    s.switch_machine(getattr(Machine, gpu))
    b["switch_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    try:
        b["worker_out"] = s.run(f"cd {WORK}", f"python worker.py inbox outbox {'--tf32' if tf32 else ''} 2>&1 | tail -40")[-4000:]
    finally:
        b["gpu_s"] = round(time.time() - t0 + b["switch_s"], 1)  # billed from the switch until it's back on the CPU
        t1 = time.time()
        s.switch_machine(Machine.CPU)
        b["gpu_s"] = round(b["gpu_s"] + time.time() - t1, 1)
    b["cost_usd"] = round(b["gpu_s"] / 3600 * PRICE[gpu], 3)
    res = out / "results"
    res.mkdir(parents=True, exist_ok=True)
    for x in songs + [{"id": "_worker"}]:
        try:
            s.download_file(f"{WORK}/outbox/{x['id']}.json", str(res / f"{x['id']}.json"))
        except Exception as e:  # noqa: BLE001
            print(f"no result for {x['id']}: {e}")
    s.run(f"rm -rf {inbox}")  # his audio never stays in the cloud
    for a, _ in files:  # the 24-bit copies mac.py made are spent once they're up (never an original)
        if Path(a).parent == out / "audio":
            Path(a).unlink(missing_ok=True)
    log.setdefault("batches", []).append(b)
    print(json.dumps({k: v for k, v in b.items() if k != "worker_out"}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--reqs", required=True, help="pinned package versions from the Mac app's Python")
    ap.add_argument("--md-pkg", required=True, help="the Mac app's installed md_beat_this package folder")
    ap.add_argument("--gpu", default="L4", choices=sorted(PRICE))
    ap.add_argument("--batch", type=int, default=200)
    ap.add_argument("--tf32", action="store_true")
    ap.add_argument("--stop", action="store_true", help="stop the Studio at the end (no CPU time left running)")
    a = ap.parse_args()
    out = Path(a.out)
    m = json.loads((out / "manifest.json").read_text())
    lf = out / "send-log.json"
    log = json.loads(lf.read_text()) if lf.exists() else {}
    have = {p.stem for p in (out / "results").glob("*.json")} if (out / "results").exists() else set()
    todo = [x for x in m["songs"] if x["id"] not in have]
    print(f"{len(todo)} of {len(m['songs'])} songs to send", flush=True)
    s = _studio()
    try:
        setup(s, _code_dir(Path(a.md_pkg)), Path(a.reqs), log)
        lf.write_text(json.dumps(log, indent=1))
        for i in range(0, len(todo), a.batch):
            send_batch(s, todo[i:i + a.batch], out, a.gpu, a.tf32, log)
            lf.write_text(json.dumps(log, indent=1))
    finally:
        if a.stop:
            s.stop()
    tot = log.get("batches", [])
    n = sum(b["songs"] for b in tot)
    cost = sum(b["cost_usd"] for b in tot)
    print(f"done: {n} songs, GPU cost ${cost:.2f} (${cost / max(1, n):.4f} a song)")


if __name__ == "__main__":
    main()
