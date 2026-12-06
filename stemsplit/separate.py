"""Stage 3: stem separation with BS-RoFormer (ADR 0007, 0014).

One code path for every backend (ADR 0003): CUDA on Modal, MPS or CPU on the Mac.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

from .models import DEFAULT, STEM_RECIPES, Checkpoint


def pick_device(preferred: str | None = None) -> str:
    """CUDA, then Apple MPS, then CPU. ``preferred`` (or $STEMSPLIT_DEVICE) overrides."""
    import torch

    choice = preferred or os.environ.get("STEMSPLIT_DEVICE")
    if choice:
        return choice
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        # Some STFT ops are not implemented on MPS; let PyTorch fall back to CPU for those.
        os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
        return "mps"
    return "cpu"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ensure_weights(ckpt: Checkpoint, weights_dir: Path) -> Path:
    """Download the checkpoint into ``weights_dir`` if it is not there yet."""
    weights_dir.mkdir(parents=True, exist_ok=True)
    target = weights_dir / ckpt.filename
    if target.exists() and target.stat().st_size > 0:
        return target
    last_error = None
    for url in ckpt.urls:
        tmp = target.with_suffix(".part")
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, open(tmp, "wb") as out:
                shutil.copyfileobj(resp, out, length=1 << 20)
            tmp.rename(target)
            break
        except Exception as e:  # try the mirror
            last_error = e
            tmp.unlink(missing_ok=True)
    else:
        raise RuntimeError(f"could not download {ckpt.filename}: {last_error}")
    digest = sha256_of(target)
    if ckpt.sha256 and digest != ckpt.sha256:
        target.unlink()
        raise RuntimeError(f"checksum mismatch for {ckpt.filename}: {digest}")
    print(f"downloaded {ckpt.filename} sha256={digest}")
    return target


def load_model(ckpt: Checkpoint, weights_path: Path, device: str):
    import torch
    from bs_roformer import BSRoformer

    model = BSRoformer(**ckpt.model_kwargs)
    state = torch.load(weights_path, map_location="cpu", weights_only=False)
    if isinstance(state, dict) and "state_dict" in state:
        state = state["state_dict"]
    if isinstance(state, dict) and "model" in state and isinstance(state["model"], dict):
        state = state["model"]
    state = {k.removeprefix("module."): v for k, v in state.items()}
    model.load_state_dict(state, strict=True)  # fail loudly if the architecture drifted
    return model.to(device).eval()


def decode_audio(path_or_bytes: Path | bytes, sample_rate: int, suffix: str = "") -> np.ndarray:
    """Decode any format with ffmpeg to float32 stereo at ``sample_rate``. Returns (2, samples).

    ``suffix`` (".mp3") names the temp file like the original, which helps ffmpeg pick the
    right demuxer for files with odd headers."""
    # Temp files, not stdin/stdout pipes: piping both ways deadlocked ffmpeg inside Modal containers.
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"in{suffix}"
        dst = Path(tmp) / "out.f32"
        if isinstance(path_or_bytes, Path):
            src = path_or_bytes
        else:
            src.write_bytes(path_or_bytes)
        out = ["-f", "f32le", "-ac", "2", "-ar", str(sample_rate), str(dst)]
        # Second try tolerates damaged frames (some MP3s the Mac plays but strict decoding rejects).
        for extra in ([], ["-err_detect", "ignore_err", "-fflags", "+discardcorrupt+genpts"]):
            cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", *extra, "-i", str(src), *out]
            proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300, check=False)
            if proc.returncode == 0 and dst.exists() and dst.stat().st_size > 0:
                break
        if proc.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
            raise RuntimeError(f"ffmpeg could not decode audio: {proc.stderr.decode(errors='replace')[:300]}")
        return np.fromfile(dst, dtype=np.float32).reshape(-1, 2).T.copy()


def _window(chunk: int, fade: int):
    import torch

    w = torch.ones(chunk)
    ramp = torch.linspace(0.0, 1.0, fade + 2)[1:-1]
    w[:fade] = ramp
    w[-fade:] = ramp.flip(0)
    return w


def demix(model, mix: np.ndarray, chunk: int, num_overlap: int, device: str, num_stems: int) -> np.ndarray:
    """Chunked overlap-add inference. ``mix`` is (2, T); returns (num_stems, 2, T)."""
    import torch

    step = chunk // num_overlap
    fade = chunk - step if num_overlap > 1 else 0
    fade = min(fade, chunk // 2)
    total = mix.shape[1]
    pad = fade
    x = torch.from_numpy(mix)
    x = torch.nn.functional.pad(x, (pad, pad + chunk))  # room for the final chunk
    length = x.shape[1]
    out = torch.zeros(num_stems, 2, length)
    weight = torch.zeros(length)
    window = _window(chunk, fade) if fade > 0 else torch.ones(chunk)
    use_amp = device == "cuda"
    with torch.inference_mode():
        start = 0
        while start < pad + total:
            seg = x[:, start : start + chunk]
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=use_amp):
                y = model(seg.unsqueeze(0).to(device))
            y = y.float().cpu()[0]  # (stems, 2, chunk)
            if y.dim() == 2:  # single-stem model returns (2, chunk)
                y = y.unsqueeze(0)
            n = y.shape[-1]
            out[..., start : start + n] += y * window[:n]
            weight[start : start + n] += window[:n]
            start += step
    out = out / weight.clamp_min(1e-8)
    return out[..., pad : pad + total].numpy()


class Separator:
    """Loads a checkpoint once and turns a mix into the three product stems."""

    def __init__(self, ckpt: Checkpoint = DEFAULT, weights_dir: Path | str = "weights", device: str | None = None):
        self.ckpt = ckpt
        self.device = pick_device(device)
        path = ensure_weights(ckpt, Path(weights_dir))
        self.model = load_model(ckpt, path, self.device)

    def separate(self, mix: np.ndarray, recipes: dict | None = None) -> dict[str, np.ndarray]:
        """``mix`` (2, T) at the checkpoint's sample rate -> {'vocals','tonal','drums'}: (T, 2).

        ``recipes`` (label -> model parts) comes from stemsplit.toml [stems]; default STEM_RECIPES."""
        raw = demix(self.model, mix, self.ckpt.chunk_size, self.ckpt.num_overlap, self.device, len(self.ckpt.stems))
        by_name = dict(zip(self.ckpt.stems, raw))
        recipes = recipes or STEM_RECIPES
        return {label: sum(by_name[s] for s in parts).T.astype(np.float32) for label, parts in recipes.items()}
