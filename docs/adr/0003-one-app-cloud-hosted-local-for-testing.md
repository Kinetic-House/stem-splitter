# 3. One app: hosted in the cloud, run locally for testing

Date: 2026-12-03
Status: Accepted

## Context

The web page could either live in the cloud next to the GPU, or always run on Andy's Mac and offload work to the cloud. Andy wants to run it "virtually on a fast GPU" and test on his Mac.

## Decision

There is one app (web page + separation engine). It is deployed to a cloud GPU host for real use, behind a password, reachable from any browser. The same app runs on Andy's Mac for testing, using the Mac's own chip.

## Consequences

- The separation engine must pick its backend automatically: CUDA in the cloud; Core ML, then MPS, then CPU on the Mac. An override flag allows forcing one.
- The cloud deployment needs simple auth (a single shared password or token), since the URL is public.
- No code path for "Mac page sends work to cloud GPU". If that is wanted later, it is a new ADR.
- Local runs are slower (roughly real time on the M1 Pro with Core ML for SubRoformer) and are for testing, not daily use.
