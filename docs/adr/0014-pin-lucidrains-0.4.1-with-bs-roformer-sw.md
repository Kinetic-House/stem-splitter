# 14. Pin lucidrains BS-RoFormer 0.4.1 and use the BS-RoFormer SW checkpoint

Date: 2026-12-03
Status: Accepted. Refines ADR 0007.

## Context

ADR 0007 chose BS-RoFormer via the lucidrains package, with community weights. Checked on 2026-12-03:

- The SW checkpoint (`BS-Rofo-SW-Fixed.ckpt`, by jarredou, mirrored at `enerjazzer/BS-ROFO-SW-Fixed` and `FractalSurfer/BS-RoFormer-SW-6stem` on Hugging Face) outputs six stems in one pass: bass, drums, other, vocals, guitar, piano, at 44.1 kHz. MVSep reports Multisong SDR of 11.30 dB vocals and 14.11 dB drums.
- Current lucidrains releases (0.5 and later, up to 1.4.2) added value-residual mixing and hyper-connections, so their layer layout no longer matches checkpoints trained with ZFTurbo's MSST code.
- lucidrains 0.4.1 builds exactly the layer layout MSST uses for this config (gated attention, no extra modules). Compared by reading MSST's `models/bs_roformer/bs_roformer.py` against the 0.4.1 source.
- The checkpoint's provenance and license are unclear (see openmirlab/bs-roformer-infer issue #3).

## Decision

- Pin `BS-RoFormer==0.4.1` and load `BS-Rofo-SW-Fixed.ckpt` with `strict=True`, so any mismatch fails loudly.
- Build the product stems from the six outputs: vocals = vocals; drums = drums; tonal = bass + other + guitar + piano.
- Inference: 588,800-sample chunks (multiple of the 512 hop), 2x overlap, linear cross-fades, fp16 autocast on CUDA.

## Consequences

- One model pass gives all three stems, which halves GPU time versus running separate vocal and drum models.
- MSST applies a DC-bin zero on output that 0.4.1 does not; the effect is a negligible DC offset difference.
- The first real load (on Modal or the Mac) is the true compatibility test; the weights host is not reachable from Claude's cloud sandbox.
- Acceptable only because the tool is personal (ADR 0001). Record the checkpoint's SHA-256 in `stemsplit/models.py` after the first download.
