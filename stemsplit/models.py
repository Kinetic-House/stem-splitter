"""Model registry (ADR 0007, 0014). Each checkpoint records source, stems and license."""

from __future__ import annotations

from dataclasses import dataclass, field

_SW_BANDS = (2,) * 24 + (4,) * 12 + (12,) * 8 + (24,) * 8 + (48,) * 8 + (128, 129)


@dataclass(frozen=True)
class Checkpoint:
    name: str
    filename: str
    urls: tuple[str, ...]
    stems: tuple[str, ...]  # output order of the model
    sample_rate: int
    chunk_size: int  # samples per inference chunk (multiple of the STFT hop)
    num_overlap: int
    license: str
    model_kwargs: dict = field(default_factory=dict)
    sha256: str | None = None  # filled in after the first verified download


BS_ROFORMER_SW = Checkpoint(
    name="bs-roformer-sw",
    filename="BS-Rofo-SW-Fixed.ckpt",
    urls=(
        "https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed/resolve/main/BS-Rofo-SW-Fixed.ckpt",
        "https://huggingface.co/FractalSurfer/BS-RoFormer-SW-6stem/resolve/main/BS-Rofo-SW-Fixed.ckpt",
    ),
    stems=("bass", "drums", "other", "vocals", "guitar", "piano"),
    sample_rate=44100,
    chunk_size=588800,
    num_overlap=2,
    license="Community checkpoint (jarredou), provenance/license unclear; personal use only (ADR 0001).",
    model_kwargs=dict(
        dim=256,
        depth=12,
        stereo=True,
        num_stems=6,
        time_transformer_depth=1,
        freq_transformer_depth=1,
        freqs_per_bands=_SW_BANDS,
        dim_head=64,
        heads=8,
        attn_dropout=0.0,  # dropout is training-only
        ff_dropout=0.0,
        flash_attn=True,
        dim_freqs_in=1025,
        stft_n_fft=2048,
        stft_hop_length=512,
        stft_win_length=2048,
        stft_normalized=False,
        mask_estimator_depth=2,
    ),
)

DEFAULT = BS_ROFORMER_SW

# How the three product stems (ADR 0004) are built from model outputs.
STEM_RECIPES = {
    "vocals": ("vocals",),
    "drums": ("drums",),
    "tonal": ("bass", "other", "guitar", "piano"),
}
