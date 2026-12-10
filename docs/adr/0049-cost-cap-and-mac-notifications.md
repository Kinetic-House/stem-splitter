# 0049. GPU cost guard and Mac notifications

Date: 2026-12-10

## Status

Accepted.

## Decision

- The test review screen shows the folder's estimated Modal cost.
- A monthly cap in Settings (now $75) pauses any run that would pass it.
- The app tells Andy through macOS notifications on the M1 only: test ready to check, folder done, run paused (cap hit,
  drive missing, errors). No phone push.
