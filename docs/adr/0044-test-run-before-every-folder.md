# 0044. A test run before every folder, then the rules freeze

Date: 2026-12-10

## Status

Accepted.

## Context

On 2026-12-09 and 12-10, naming and warp rules changed in the middle of whole-folder runs, and the rework cost more
than the runs.

## Decision

- Before a folder runs, the app suggests about 10 varied songs: slow (halftime), fast, no MIK key, odd lengths,
  likely listen-list cases. Andy can add or remove songs before it starts.
- The test runs every step through rename. Live opens the test songs once so Andy can check they load and play
  right (ADR 0046).
- The test review screen shows the results, the duplicates set aside (ADR 0050) and the folder's GPU cost estimate
  (ADR 0049). Andy's OK freezes the folder's rules.
- Any later rule change needs a fresh test run before it applies to a folder.

## Consequences

- Every folder records the rule set it ran with (ADR 0048).
