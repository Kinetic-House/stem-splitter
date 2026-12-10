# 0063 Watch folder linked to Live's Places

Date: 2026-12-10. Decided by Andy.

Andy can mark a folder (one he has in Live's browser under Places) as a **watch folder**. Songs he drops into it are
queued and processed automatically, and the stems appear next to them, so they show up in Live's browser right away.

Rules that still apply to a watched folder:
- The folder's rules must already be frozen (its test run OK'd, ADR 0044); a brand-new folder starts with a test run.
- A song waits until its file has stopped changing (copy finished) and until Mixed In Key has put the key/BPM in its
  name; songs without it are held back (ADR 0051), as are MP3s (ADR 0057).
- The monthly cost cap and the time/cost estimate still apply; past the cap, new songs wait.
- Live's own Places list is only read, never written; the app simply watches the folder on disk.
- Unclear drops and low-confidence songs go on the listen list as usual (ADR 0045, 0060).

Fits with the queue (release 2). The M1 must be awake with the 4TB mounted for the watch to run.
