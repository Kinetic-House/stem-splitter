# 0072: One settings panel; a folder's preset holds the whole recipe

Date: 2026-12-12. Decided by Andy (decision cards in the app thread).

## Context

The app had two panels that both decide how a folder is processed: ⚙ Settings (grid, stems, clips, names,
export) and the Beat finder (Drop/Intro/Start/Fill numbers, teaching songs, groups, Fit, hold-out, spot-check).
Start levels were in both. ADR 0071 made each folder learn its own preset from review.

## Decision

1. **One panel in sections**, opened by ⚙: Beat finder, Grid, Stems, Clips, Names/Export. The Beat finder
   button goes. Start levels appear once.
2. **A folder's preset is everything in the panel** except Names/Export, which stay app-wide. "Start from" (ADR
   0071) copies all of it.
3. **The panel opens on the open folder's preset**, with a picker at the top to switch to any folder's preset or
   Default. Edits save to the preset shown.
4. **Lessons replace the manual teaching tools.** The Beat finder section lists the preset's lessons (songs Andy
   saved or confirmed) with how many the numbers get right, and a Re-fit button. Groups, the 5-songs-per-group
   flow, hold-out and spot-check are removed.
5. **Changing a setting never re-runs songs by itself.** The panel offers "Re-run N unconfirmed songs with these
   settings". Confirmed songs are never touched.
6. **A batch is: pick a preset, glance at the findings, Go** (Andy 01:20-01:21). Where drum and vocal/tonal clips
   start, the pickup and the felt tempo are preset settings (Clips section), not batch questions. Before Go,
   one summary shows what the app found: songs with stems (reused), already warped (kept), broken files
   (skipped, Replace these files) and the Modal estimate for the rest.
