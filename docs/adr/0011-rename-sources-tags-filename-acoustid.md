# 11. Rename uses tags, then filename, then audio fingerprint lookup

Date: 2026-12-03
Status: Accepted

## Context

Library filenames contain track numbers, stray hyphens and other junk. Some files have good tags, some have neither good tags nor a usable filename.

## Decision

For each track, Rename resolves artist and title in this order:

1. Embedded tags (ID3/Vorbis/MP4 artist and title), if both are present and look sane.
2. Cleaned filename: strip leading track numbers, underscores, duplicate separators, site watermarks and similar junk, then split on ` - `.
3. Audio fingerprint lookup with Chromaprint (`fpcalc`) and AcoustID/MusicBrainz, for tracks where 1 and 2 fail or disagree.

Every proposed name, with its source (tags, filename or lookup) and a confidence flag, goes into a before/after list. Nothing is renamed until Andy approves it. Low-confidence rows are highlighted for manual fixing.

## Consequences

- Rename runs on Andy's Mac (files stay local); it needs `fpcalc` installed and a free AcoustID API key.
- Lookups are rate limited (about 3 requests per second), so only the tracks that need them are looked up.
- Renames are logged (old name, new name) so the whole stage can be undone.
- Tags are not modified by Rename, only filenames.
