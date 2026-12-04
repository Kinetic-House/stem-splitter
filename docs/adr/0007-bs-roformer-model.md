# 7. BS-RoFormer as the separation model

Date: 2026-12-03
Status: Accepted

## Context

Andy chose BS-RoFormer, using the open implementation at https://github.com/lucidrains/BS-RoFormer (MIT, `pip install BS-RoFormer`). That repository is the model architecture only: it ships no trained weights. Its README points to ZFTurbo's Music-Source-Separation-Training (MSST) repository for open-sourced trained BS-RoFormer weights. The earlier research thread also found SubRoformer (Nov 2026) slightly ahead on benchmarks; Andy has SubRoformer installed locally.

## Decision

Use BS-RoFormer (lucidrains `bs_roformer` package) as the separation model, loaded with community-trained checkpoints from the MSST ecosystem. Because the tool is personal (ADR 0001), non-commercial checkpoints are allowed.

## Consequences

- Stems needed are Acapella, Tonal and Drums (ADR 0004). This needs a checkpoint that outputs at least vocals and drums, or two checkpoints (a vocals model and a drums model) run in sequence. Choosing the exact checkpoint(s) is a follow-up decision.
- Checkpoint configs (dim, depth, band splits, sample rate) must match the lucidrains constructor arguments; MSST configs are the reference.
- Each checkpoint's source URL, SHA-256 and license are recorded in the model registry.
- The engine keeps a model interface so SubRoformer or Mel-RoFormer can be swapped in later for comparison.
