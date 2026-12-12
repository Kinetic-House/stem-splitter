# 0056. A separation model per stem type

Date: 2026-12-10

## Status

Accepted (Andy, 2026-12-10). Extends the swappable model of ADR 0051.

## Decision

- Settings can choose a model for each stem type instead of one model for all three. For example: a vocal
  specialist (such as Mel-RoFormer) takes the vocals first, a drum specialist splits drums from what's left, and
  tonal is everything else.
- Candidates include BS-RoFormer SW (today's default), Mel-RoFormer vocal models, drum-specialist models and
  SubRoformer.
- Before any of this becomes the default, a model bake-off runs on the format-proof songs: each combination against
  BS-RoFormer alone. Andy picks by ear in the page player, and the app reports each combination's Modal cost.
- Whatever chain is chosen, the stems must still add up to the full song (checked by the line-up check), so tonal is
  always the remainder.

## Consequences

- A chain runs about twice the GPU time per song (two or three passes instead of one). Modal cost rises to match,
  and the estimate and $75 cap still apply.
- A change of model for any stem type counts as a rule change, so it needs a new test run (ADR 0044).
- Each model's licence is checked before use; community checkpoints often state none.
