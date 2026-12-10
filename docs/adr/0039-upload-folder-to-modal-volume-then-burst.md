# 0039. Upload the whole folder to a Modal Volume, then split on a burst of GPUs

Date: 2026-12-10

## Status

Accepted. Changes how ADR 0005/0024's Modal run feeds the GPUs.

## Context

Andy's upload is about 15 Mbps, which kept only about 4 L4s busy when each song was uploaded and split straight
away. GPUs sat idle waiting on upload.

## Decision

- Step one uploads the folder's full tracks to a Modal Volume, resuming where it stopped.
- Step two starts as many GPUs as needed on the Volume, several songs per container, and stems are downloaded.
- Upload runs while Live warps the full tracks on the M1 (ADR 0035).

## Consequences

- `max_gpus = 4` no longer reflects upload speed; it becomes a plain cost/speed setting.
- Uploaded files are deleted from the Volume once their stems are back, so storage does not pile up.
