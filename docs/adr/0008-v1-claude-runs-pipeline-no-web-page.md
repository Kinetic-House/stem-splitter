# 8. v1: Claude runs the pipeline, web page deferred

Date: 2026-12-03
Status: Accepted. Defers ADR 0002 and the hosted-page part of ADR 0003.

## Context

Andy's immediate goal is to process his ~20 GB library. Claude can reach Andy's Mac folders directly (to rename files) and can run scripts on his Mac through a Remote Control session. Building the web page first would delay getting stems.

## Decision

Version 1 has no web page. Claude runs the pipeline for Andy:

1. Claude renames files in place in an approved folder on Andy's Mac, after Andy approves a before/after list.
2. Andy runs Mixed In Key on the renamed files.
3. Claude runs a batch script on Andy's Mac that uploads tracks directly to Modal, separates and trims them on cloud GPUs, and downloads the stems next to the originals.

## Consequences

- The separation engine is a plain Python package with a batch runner; the Modal app wraps it. The web page from ADR 0002 can be added later on the same engine.
- Andy needs a Modal account and a one-time `modal token new` login on his Mac.
- Files go Mac to Modal directly, not through Claude's cloud container.
- No public URL or password is needed for v1.
