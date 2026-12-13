# 0080 A search box in the library

Date: 2026-12-13 · Decided by: Andy (01:41-01:47 UTC, grilling on cards in the thread
"Add a search bar to the library")

Reference: Ableton Live 12's browser search. Code read at 20d79c3 (`app/index.html` `renderTray`, `engine.library`).
Nothing in the app was changed by this ADR; the build goes to the app thread. Library only: nothing here touches
the waveform (ADR 0079 is being built at the same time).

## Where things stood

The library lists one folder at a time (subfolders included, `engine.library`), with tabs All / Waiting /
To answer / Easy / Confirmed / Problems / Re-fixed, sortable columns, and Settings, Start extracting and ··· on the
right of the top bar. There was no way to find a song by name except scrolling or sorting.

## Decision

1. **Searches the open folder only** (subfolders included), like Live searching the place picked on its left.
   No whole-drive search. (Andy, 01:41)
2. **Matches artist, title, key and tags** (the song-type tags and Instrumental shown in the Tags column).
   No BPM ranges. (01:41)
3. **Search stays on the tab you're on.** On To answer, typing "Marvin" shows only the Marvin Gaye songs waiting
   for an answer. Every tab's count shrinks to the matches, so the counts show where the artist's other songs
   are. (01:46, re-asked at Andy's request; replaces his 01:42 "jump to All")
4. **Clicking a tab while searching keeps the search** and narrows it to that tab; the words stay in the box.
   (01:42)
5. **The box sits far left of the library's top bar, before the tabs**:
   `[🔍 Search…      ✕] [All · Waiting · To answer · …]  ……  Settings  Start extracting  ···`. (01:43)
6. **⌘F anywhere in the app puts the cursor in the box** and selects what's there (Live's key). It replaces the
   browser's own find-on-page. Plain F stays the fill pad key. (01:46)
7. **The search stays when you open another folder** on the left, so one artist can be hunted folder by folder
   without retyping. Esc or the ✕ clears it. (01:47)

## Details the builder settles the same way (Live-like defaults, not asked)

- Filters as you type, no Enter needed. Case and accents don't matter ("beyonce" finds Beyoncé). Several words
  must all match, in any column and any order ("marvin love" finds Marvin Gaye songs with "love" in the title).
- A word shaped like a key (A-G, optional # or b, optional m, e.g. `Am`, `C#m`, `Bb`) matches the Key column
  exactly, or a whole word elsewhere. So `Am` finds songs in A minor but not "Amy Winehouse"; `A` alone finds
  songs in A major, not every song with an "a" in it.
- Esc in the box: first press clears the words, second press leaves the box. ↓ leaves the box onto the first
  shown song (library framed), so Enter loads it and ↑ ↓ / Space / pad keys work as today.
- While the cursor is in the box, typed letters never trigger pad keys, Space, L, 1/2/3 or other shortcuts.
- Nothing found: the list says `No songs match "xyz" in this folder` with a Clear button.
- Ticks, Tick all, Start extracting (ticked) and Confirm all Easy act only on the songs shown. When a search
  hides songs, Start extracting with nothing ticked still runs every waiting song in the folder, as its tooltip
  says; Tick all only ticks the shown songs.
- The search is not saved when the app reloads.
- Narrow window: the box shrinks to ~120 px before anything else in the bar wraps; it never hides.

## Not doing

Whole-drive search, BPM range search, saved searches.
