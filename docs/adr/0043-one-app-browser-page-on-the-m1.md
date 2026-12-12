# 0043. One app: a browser page on the M1 that Andy drives

Date: 2026-12-10

## Status

Accepted.

## Context

The pipeline is spread over `stemsplit`, `tools/warpfirst.py`, `live16/run16.py`, the Modal app and the rename tools,
and every run so far has been started and watched by Claude through Remote Control and screen control. Runs stalled
when approvals lapsed or context was lost.

## Decision

- The whole pipeline becomes one app on the M1 (the Mac with the 4TB drive).
- Andy drives it himself. It does not need Claude, Remote Control or screen-control approvals.
- Its window is a local page in the browser, served by a Python backend built on the existing pipeline code. It is not
  a native Mac app; one can wrap the page later if wanted.
- Andy runs Mixed In Key (with decimal tempo) on a folder before pointing the app at it. The app does not analyse key
  itself, and it flags files that have no MIK key (ADR 0037 stays).

## Consequences

- The page is reachable only on the M1 (localhost).
- The pipeline code needs one engine with resumable state per folder, which the page reads and drives.
