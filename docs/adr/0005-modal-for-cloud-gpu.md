# 5. Modal for the cloud GPU

Date: 2026-12-03
Status: Accepted (recommended; Andy did not object)

## Context

The app needs a cloud GPU for Stem split and a public host for the web page (ADR 0003). Candidates were Modal and RunPod Serverless. Both bill per second and scale to zero. Late-2026 list prices: Modal H100 about $3.95/hr, A100 80GB about $2.50/hr; RunPod Serverless H100 about $5.89/hr, A100 about $2.99/hr.

## Decision

Use Modal for both the GPU separation workers and the web page.

## Consequences

- Deploy with Python decorators and one command; no Docker images to manage.
- A batch can fan out to many GPUs in parallel (estimate: ~2,000 tracks in 1 to 2 hours wall time, roughly $30 to $80).
- Pay nothing when idle; first request after idle pays a cold start (container plus model load).
- Model weights are cached in a Modal Volume so they are not downloaded per job.
- Ties the cloud side to Modal's API; the separation engine itself stays plain Python so it also runs locally (ADR 0003).
