# 0024: Repeatable runbook with one settings file

## Context

Motown, Sade and the Music Stems library were processed partly with the app and partly with
one-off scripts on the Mac: the health check, choosing duplicates, the library-wide trim, and
moving silent stems aside. Andy wants to rerun the whole process on new artist folders and to
change the rules later without code changes.

## Decision

- One command per step: `check`, `dupes-plan/apply/undo`, `rename-plan/apply/undo`, the Modal
  run (with `--dry-run`), `trim-preview/apply`. `docs/RUNBOOK.md` is the plain-language guide.
- Every step that changes files has a look-first form and an apply form; moves and renames are
  logged and undoable; nothing is deleted.
- All rules live in `stemsplit.toml` (naming pattern, BPM range, extra whole-act names, stem
  recipes, format, trim level and fade, silent folder, duplicate policy, GPU, max GPUs,
  dollars per song, monthly cap). A folder's own `stemsplit.toml` overrides it. Unknown keys
  are errors, so a typo can't silently do nothing.
- Duplicates: group by the cleaned `Artist - Song`; keep the original album version unless it is
  below `min_kbps` and a better copy exists, then highest bitrate, then longest. Policy
  `one-per-song` (Andy's Sade choice) or `exact-copies-only`.
- Silent stems are kept for a listen in `_Silent stems to check`, never deleted (Andy,
  2026-12-06). New runs write them there untrimmed; `trim-apply` moves existing ones there with
  their `.asd`.
- Cost guard: before a Modal run, estimate songs × `dollars_per_song`, read this month's spend
  from `modal billing report --json`, and send only the songs that fit under `monthly_cap`.

## Consequences

- Max GPUs now defaults to 4 (was 10 via env), matching Andy's upload speed.
  `STEMSPLIT_GPU` and `STEMSPLIT_MAX_GPUS` still override.
- Python 3.11+ is required (`tomllib`).
- `dollars_per_song` is an estimate from past runs; update it if GPU prices or the model change.
