# 1. Personal tool only

Date: 2026-12-03
Status: Accepted

## Context

Stem extraction models and their weights come with a mix of licenses. Many strong community checkpoints are trained on MUSDB18 or other datasets with non-commercial terms. A product used by other people would need accounts, billing, abuse handling and commercially clean weights.

## Decision

The app is a personal tool for Andy only. It will not be offered to other users.

## Consequences

- No accounts, authentication beyond protecting Andy's own cloud endpoint, billing or multi-tenant concerns.
- Non-commercial checkpoints are acceptable to use, which opens up the full community model catalogue (for example MSST and UVR checkpoints). Each checkpoint's license is still recorded in the model registry so this can be revisited.
- If the app is ever opened to others, this ADR must be superseded and every checkpoint's license re-checked.
