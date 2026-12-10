# 0031. Beats are found on the M1; Live warps and saves on the 16"

Date: 2026-12-09

## Status

Accepted.

## Context

Andy runs Live warping on his 16" MacBook (Intel, Live 12; Live 11 cannot be scripted, ADR 0030). Beat detection needs a GPU to be quick: the M1 has one and
already holds cached results for about 8,500 files, while the 16" ran at about a third speed overnight.

## Decision

The M1 finds beats and downbeats and writes a plan file per folder. The 16" reads the plan and only
loads, warps and saves in Live 12. Neither machine does the other's half.

## Consequences

- The plan file is the only hand-off between the two machines, so it must hold everything Live needs.
- The 16" works on a copy on the 2TB drive (ADR 0032), so plans give paths relative to `Music Stems`, not full paths.
- A file renamed or re-trimmed after its plan was written needs a new plan from the M1.
