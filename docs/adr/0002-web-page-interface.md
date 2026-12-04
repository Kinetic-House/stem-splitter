# 2. A simple web page is the interface

Date: 2026-12-03
Status: Accepted

## Context

Options were a command line, a web page, or both. Andy wants to use the tool through a simple web page with a clean, friendly UI.

## Decision

The primary interface is a single web page: drop in a track, wait for separation, preview and download stems. No command line is planned as a user-facing interface.

## Consequences

- The separation engine still sits behind a small internal Python API so the page, tests and any later scripts all call the same code.
- UI quality matters: clear upload, progress, preview and download states, including errors (bad file, job failed, GPU cold start).
- A CLI may still exist for development and testing, but it is not a product surface.
