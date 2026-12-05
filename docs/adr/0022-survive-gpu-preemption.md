# 22. Survive GPU preemption and part-damaged files

Date: 2026-12-05
Status: Accepted

## Context

On the resumed Motown run, Modal preempted L4 containers in bursts. Only the running input was restarted; inputs already queued to that container came back as cancelled, so about half the run was lost (114 ok vs 159 cancelled in 25 minutes). Separately, 8 MP3s that decode on the Mac failed on Modal.

## Decision

- `Splitter` retries preempted inputs (`modal.Retries(max_retries=3)`).
- `modal run` makes up to 5 passes, each over whatever is still missing, stopping when a pass makes no progress. Tracks that failed for a real reason are not retried within the run.
- The container names its temp input with the original extension, and if strict decoding fails it retries with ffmpeg's error-tolerant flags.
