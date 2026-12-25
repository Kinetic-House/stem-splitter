# 0096: Search that reaches everything, with chips and Filters, like Live's browser

Date: 2026-12-25 · Decided by: Andy (01:46-02:11 UTC, grilling on cards in the thread "Make song search robust and
extensive"). Builds on ADR 0080 (the search box); everything in 0080 not named here still holds (the box searches the
tab you're on, ⌘F, Esc, ↓ onto the first song, ticks act on shown songs, not kept across reloads).
Pictures: `app-mockups/search-grill-2026-12-25/` in the project files.

## Where things stood

The box matched artist, title, tags, chords, drums, vocals, era, instruments and the status word, every word required.
It skipped tempo, genre, album, year and mood, and Downloads and Exports matched fewer things than the Library. One
wrong letter, or a missing apostrophe ("dangelo"), found nothing. "funk horns 90" found nothing although four songs fit.

## Decision

1. **Works like Live 12's browser** (Andy: "function like ableton"): type words, or click tags. Words the app knows (a
   groove, an instrument, a genre, an era, a mood, a tempo, a key, "-horns") turn into **chips** in the box once the
   word is finished (space or Enter); other words stay as text. Every word and chip must match. Backspace in an empty
   box or a chip's ✕ removes a chip. A word that is a tag in two groups (Funk the genre and Funk the drums) makes a
   plain "Funk" chip that finds either.
2. **Reaches everything**: artist, title, album and year (from the folder), genre, era, key and every key a song uses,
   tempo, chords, drums, instruments, vocals, mood, time signature and the status word. Downloads and Exports use the
   same matcher (songs not in the Library yet are found by their names and folder only).
3. **Tempo**: "90" finds 88-92 BPM (a 90 in a title still counts); "90-100" finds that range. (Andy 01:56)
4. **Key**: "Am" finds A minor and C major (same notes), any spelling: Bbm = A#m. A key chip is made only from a
   capital letter ("Am"); "am" stays a word. (Andy 01:57)
5. **Forgiving**: one wrong, missing or extra letter in a word of 5+ letters; apostrophes, commas, dots and accents
   don't matter and "&" = "and", so "dangelo" finds D'Angelo and "kool and the gang" finds Kool & The Gang. Short
   words, numbers and keys stay exact. (Andy 01:58)
6. **Leaving out**: "-horns" makes a Not Horns chip. Only the minus sign, so a title with "no" in it is never
   mistaken for one. (Andy 02:00)
7. **Filters**: an icon in the search box, left of ✕ (Andy 02:06), opens ONE box of fixed size centred under the box
   (Andy 02:08-02:09): groups on the left (Genre, Era, Key, Tempo, Drums, Instrument, Vocals, Mood) with what's picked in
   grey; the picked group's tags on the right with song counts, scrolling inside the box. Clicking a tag adds its chip
   (again takes it off). It drops down over the list and closes on a click outside or Esc (Andy's card 02:02). Airy
   Live menu look (Andy 02:05). Tempo tags in the box are 10-BPM ranges, like Live's Tempo tags.

## Details settled without asking

- "#" + letters lists the tags that start with them (Live's # search); ↑ ↓ Enter or a click makes the chip.
- While the box holds chips it widens from 380 to 560 px, still centred, so chips don't crowd the typing.
- Counts in Filters are over the tab's songs before the search.
- "No songs match …" names the chips and words in plain text.
- Speed: each song's searchable text is built once per list load (`srEntry`, kept per Library row), so 5,000 songs
  filter in well under a frame after the first keystroke.

## Not doing

Saved searches, sound-alike search, BPM half/double time (Andy picked "near" only).
