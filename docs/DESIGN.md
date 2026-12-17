# Stem app design system

Character: a dark, dense studio tool for one producer working long sessions, built to feel like Ableton Live 12's Clip View so moving between the app and Live costs nothing.

Settled with Andy on 2026-12-14 (thread "Unify the stem app's design system"). Reference look: Ableton Live 12 Clip View.
The decision record is [ADR 0085](adr/0085-design-system.md). Pictures are in `docs/design-img/`.

![summary](design-img/design-system-summary.png)

## 1. The colour rule

Colour **only means something**. Only three things carry colour:

1. **Stems**: ful, drm, ton, vox.
2. **Part types**: Intro, Verse, Chorus and the rest. Loops and fills use part colours too.
3. **Orange `#ffa529` = "this needs you"**: questions (the `?` badges), the next-step button and "N ready" counts.

The two signal tokens are the accent `--needs` #ffa529 (needs you) and danger `--bad` #ff7a90 (failed, damaged, wrong), 45° apart in hue so they are never mixed up at a glance.

Everything else is grey or white, as in Live. That covers buttons, selection, ticks, the playhead, markers and folder icons.

Every colour is a token in **one table: the `:root` block at the top of `app/ui/app.css`**. The page uses them as `var(--x)`; the canvas drawing and the Push LED code read the same values through `tok()` in `app/ui/core.js` (see Tokens in code).

### Stems

| stem | colour | text tint on dark grey | icon |
|---|---|---|---|
| ful | `#2f86ff` | `#6aa6ff` | waveform (vertical bars) |
| drm | `#ff2b2b` | `#ff8080` | drum |
| ton | `#ffd500` | `#ffd500` | small piano keyboard (white keys + 3 black keys) |
| vox | `#22e05a` | `#22e05a` | microphone |

- The library preview waveform is ful blue (`#2f86ff`), not the light blue `#8fb6ff`.
- The main waveform stays black on the grey bars, as it is now.
- Drop the old fill colour `#7fb2ff`, which looked like ful.

### Part types

These are the same on the app's parts, loops and fills bands, the Pads pane and the Push pads (exact match, §7). Every colour must read with **black lettering**, and all were checked at 6.8:1 contrast or better.

| part | colour | | part | colour |
|---|---|---|---|---|
| Intro | `#ffffff` | | Break | `#7a7a7a` (grey; brown can't show on an LED) |
| Verse | `#00d5ff` | | Build-up | `#a0ff00` |
| Pre | `#8f66ff` | | Outro | `#a0a0a0` |
| Chorus | `#ff1fa0` | | Groove A | `#00e0b0` |
| Post-chorus | `#ff8c00` | | Groove B | `#00c8b4` |
| Bridge | `#00e0a8` | | Groove C | `#46a2b8` |
| Instrumental | `#d8b8ff` | | | |

Compared with today's `PARTC`, these parts changed:
- Pre, Instrumental, Outro, Groove B and Groove C are lighter, so black text reads on them.
- Breakdown was yellow, the same as ton. It is now lavender.
- Instrumental was blue, close to ful. It is now violet.
- Groove A was green, close to vox. It is now teal.
- Groove C was red, the same as drm. It is now a lighter teal.

No part colour may sit next to a stem colour.

### Signals and greys

| what | look |
|---|---|
| accent (needs you) `--needs` | orange `#ffa529`: `?` badges, next-step button, "To answer / Fills to check / Loops to check" counts |
| danger (failed, damaged, wrong) `--bad` | rose `#ff7a90`, text and small marks only, never a fill or a button. It replaces the earlier reds for "bad" (`#ff6b6b`, `#ff5f5f`, `#ff7b7b`, `#ff8b8b`, then `#ff8a7a`), which sat 28-35° from orange and near drm red's hue; the rose is 45° from orange (Andy picked it, 2026-12-15). |
| picked (selected) | **white**: lighter grey row `#3d3d3d` with a 3 px white left bar; a picked part, loop, fill or marker gets a 2 px white outline |
| switched on (Follow, click, toggles) | light grey button `#9a9a9a` with dark text |
| done ticks | white/light grey `#e0e0e0` (no green) |
| warp markers | **pale cream `#efe3a0` thin ticks**, like Live's yellow markers. The grabbed one is brighter `#fff6c8`. They are drawn as thin ticks, so they never read as a ton block. |
| The One | black tab |
| Pickup | mid-grey tab `#6e6e6e` |
| moving playhead | solid white (replaces teal `#4fc8d6`) |
| play-from line | thin solid white, waves only, with a point at the top (see section 8) |
| note dot on a marker | white (replaces teal) |
| focus ring | white |
| greys | window `#1b1b1b`, panel `#2b2b2b`, row `#262626`, button `#444`, button on `#9a9a9a`, text `#d6d6d6`, quiet text `#a3a3a3` |

Remove from the page: green `#5fb85f`, `#8fd18f` and `#4cd964` used as "done/go", teal `#4fc8d6`, the selection blue `#2b4466`, and every other one-off shade.

## 2. Text (typography)

**Family:** the Mac system font (San Francisco), on purpose: it is what Live and macOS use, so the app reads as part of the same desk. Andy kept it on 2026-12-17 over IBM Plex Sans, Geist and DM Sans (picture `app-mockups/design-system-2026-12-16/g4-fonts.png`). One token holds it: `--font` (`-apple-system, BlinkMacSystemFont, system-ui, sans-serif`) in the app.css `:root`; every `font:` rule uses `var(--font)` and canvas text uses `FONT` (core.js, read from the token). No web font, nothing to bundle. `--font-mono` (`ui-monospace, SFMono-Regular, Menlo, monospace`) is only for logs, file names and the job line. Numbers in columns (BPM, counts) use tabular figures. Weights 400 and 600 only; sizes 10 / 12 / 14 (canvas labels on the waveform may stay at their own sizes, they are measured to fit).

There are only three sizes:

- **10 px** in small capitals with letter-spacing, for labels and column heads.
- **12 px** for everything you read.
- **14 px**, for the song title only.

Today's 9, 11, 13 and 16 px all move to one of these. The 72 px countdown is the one exception.

## 3. Buttons

| kind | look | used for |
|---|---|---|
| everyday | grey `#444`, light text | most buttons |
| on | light grey `#9a9a9a`, dark text | toggles that are on |
| next step | **solid orange**, dark bold text | the one button that moves the song on: Confirm, Save, Fix them, Listen to the folder, ✓ Right, Apply |
| ready | orange outline, orange text | "Fix similar · 3 ready" |

There are no green buttons. Every corner has one small rounding of 3 px. Spacing steps are 4, 8 and 12 px.

## 4. Icons

- Use **one set of thin line icons**, drawn as white or grey strokes at one size (about 14 px).
- They replace the emoji: 🧠 Tuning, 🗑 bin, 📁 folders, ⚙ settings, ⋯ more, ↻ rescan, lock, ✂ cut, search and pads.
- Big actions keep their word: Confirm, Fix similar, Use it, Tuning.

## 5. Song view bands

![bands](design-img/bands-black-text.png)

- **Order from the top:** bar numbers, **Parts**, **Loops**, **Fills**, warp-marker row, waveform.
  - Loops now sit directly under Parts. Today they sit at the bottom, under Fills.
- **Height:** each band is **22 px**, about the height of a Live clip row. Today's bands are about 16 px.
- **Loops and fills look and feel like parts.** Each is a solid block with its name inside in 12 px **black** text.
  - A loop block uses the colour of **its part**, for example Chorus 1 in Chorus colour.
  - A fill block uses the colour of **the part it leads into**, for example "Fill → Chorus 1" in Chorus colour.
  - The old loop1/loop2 orange and yellow and the fill light-blue go away.
  - Clicking, dragging and right-click menus work the same way on all three bands.

### Stem icons on parts, loops and fills

The stem icons sit at the **right edge** of each block. Their meaning depends on the band:

- **Part:** which stems start their clip at this part. Clicking an icon ticks it, as the app does today.
- **Loop:** which stems the loop is cut from.
- **Fill:** always the drum icon, since fills are always cut from drums.

How they look:

- **No background or box**: the icons are see-through.
- **On:** a solid, bold glyph in black (or white on a dark block), with a light fill. It has no stem colour.
- **Normal state:** only the icons that are on are shown, packed against the right edge.
- **On hover:** all four icons appear. The off ones are **skeleton ghosts**, drawn as faint dashed outlines, and clicking one turns it on.

![icons](design-img/bands-icons-transparent.png)

### Stem settings column

Each stem's heading becomes its **icon in the stem colour** followed by the plain name, for example a drum icon and "drm". The brackets go. The stem-coloured left edge stays.

![column](design-img/stem-column-icons.png)

## 6. Push 2: pads

- **Exact colours.** When the app takes the Push in User mode, it loads the app's colour table into the Push. It puts Live's colours back when the Push is handed back to Live.
- **Pad states:**
  - **dim:** set or available.
  - **full brightness:** picked, meaning the last pad hit, which the knobs act on. This matches the white outline in the app.
  - **pulsing in time:** playing.
  - **white:** only while a finger is on the pad.

![pads](design-img/design-q10-pad-states.png)

## 7. Push 2: buttons

The Push buttons follow the same colour rule as the app:

- **White for everything.** Dim means available; bright means on or held. Lock is bright white when the song is locked and dim when it isn't.
- **Amber, blinking, only for "needs you"**: answer buttons while a question waits, and Select (Confirm) when a Confirm is due.
- **WARP** is pale cream, to match the warp markers.
- **Play** is green and **Record** red while active, as in Live.
- The old colour-by-job scheme goes: blue for timing and grid, yellow for WARP and Lock, red for Revert.
- On white-only buttons (Undo, Tap, Master and others), only dim and bright apply.

![buttons](design-img/design-q11-push-buttons.png)

## 8. Lines and edges

Andy, 2026-12-16 (thread "Unify the app's edge and line styles"). Every edge in the app is one of five kinds, each with one job. Tokens are in the `:root` block of `app/ui/app.css`.

| kind | look | where |
|---|---|---|
| divider, panel | 1 px `--line-panel` (darkest grey) | between panels, bars, the ruler |
| divider, row | 1 px `--line-row` (faint) | between rows in a list (library, settings, drum rows) |
| box edge | 1 px `--line-box` (mid grey) | buttons, search box, menus, popups. Floating boxes add one shadow, `--shadow-pop` |
| picked | 2 px white | the picked part, pad or marker; also the drop spot under the mouse while dragging. The open library song has **no** white bar, only the lighter row |
| needs you | 1 px orange | "N ready", highlighted rows. Only the Learn question bubble is 2 px |
| empty / guess / drop here | 1 px dashed `--line-guess`, dashes 3 on 3 off | empty pads and parts, drop zones, the app's guesses. A guess with a stem colour is 2 px dashed in that colour |

- Stem and part coloured edges are all 2 px. A part's start line on the waveform is 2 px in the part's own colour.
- Every canvas dash is 3 on, 3 off.
- Play lines, like Live: the **play-from line** is a thin solid white line through the waves only, with a small white point at the top of the warp strip. The **real-time playhead** is 2 px white, full height, drawn in front of everything.
- Ruler: each bar number has a line from its top to the ruler's foot.
- Keyboard focus: 2 px white outline.

## 9. Live 12 feel (2026-12-17)

Andy, 2026-12-17 (thread "Build a design system for the app"). Pictures: `design-img/live12-before-after.png`.

- **Greys are Live 12's**, a step lighter than before. The ramp in `app.css` is now `--grey-950` #1e1e1e, `--grey-900` #2a2a2a, `--grey-850` #323232, `--grey-800` #363636, `--grey-750` #3e3e3e, `--grey-700` #474747, `--grey-650` #4e4e4e, `--grey-600` #5a5a5a, `--grey-500` #7a7a7a, `--grey-400` #a8a8a8, `--grey-350` #9e9e9e, `--grey-200` #cfcfcf, `--grey-150` #dcdcdc. Every role token (window, panel, button, text) sits on this ramp, so the hex values in section 1's greys row are now these.
- **Floating panels.** The top bar, library, song view, right-panel header, Home/Tests/Export panel and Song rack are separate rounded panels (`--radius-panel` 5px) on a darker page (`--gap` #141414), `--panel-gap` 4px apart. Inside a panel the line kinds of section 8 still apply.
- **Song rows are 30px** (`--row-h`, was 38). `LIB_RH` in `app/ui/tray.js` must equal it, because the long-list scroller counts rows by that height. The row preview waveform is 24px tall.
- **Text stays 12** for everyday reading (Andy kept it over Live's 11). Only 10, 12 and 14 are used in `app.css`; the 72px countdown is the one exception.
- **Corners:** `--radius` 3px on controls, `--radius-panel` 5px on panels and on floating boxes (menus, pop-ups, the Learn bubble). Pills (9, 12, 15px) and round dots stay.
- **Gaps** in `app.css` are on the scale: `--sp-1` 4, `--sp-2` 8, `--sp-3` 12 (plus 2px inside tight icon clusters and 16px between big blocks). The library row keeps `column-gap:6px` because `colNeed()` in `tray.js` counts it.

### Sizes the code depends on

Change these only together with the JavaScript that measures them:

| size | in CSS | in JS |
|---|---|---|
| song row 30px | `--row-h` | `LIB_RH` in `tray.js` |
| library column gap 6px | `.lrow` `column-gap` | `colNeed()` in `tray.js` |
| warp strip 18px | song view bands | `WARP_LANE` in `song.js` |
| Song rack pad gap 8px | `.rkgrid` `gap` | `rkFit()` / `rkLowH()` in `rack.js` |

## 10. Done green, Set green, one job for orange (2026-12-17)

Andy, 2026-12-17 (design-system grill, picture `g1-done-colour.png` in project files): **soft green `--ring-done` #5fbf6a is official** and is the fourth colour with a meaning: **done / Scan got it right**. It marks finished Learn steps, "Scan was right", good scores and the ✓ Set tag. It is soft on purpose so it never reads as the bright vox green #22e05a. This replaces section 1's "done ticks are light grey (no green)".

**Set is green too** (Andy, same day, picture `g2-set-colour.png`): the padlock, the library stage icons when on (lock, lit bulb, exported arrow) and the ✓ Set tag use `--ring-done`. `--lock` is now an alias of it. Yellow means only the ton stem.

**Orange keeps one job** (Andy, same day, picture `g3-tab-underline.png`): the open Home / Tests / Export tab has a **white** underline, like Live, and the search box's focus edge is white. Orange stays on the next-step button, the lightbulb, question marks, "N ready", the Learn bubble and the step you are on.

**Two weights only:** 400 for reading, 600 for titles, names and buttons (the old 500 and 700 moved to 600). The 72px countdown keeps its own size.

- **Font (Andy 2026-12-17):** keep the Mac system font. All text now names one token, `--font` (was ~45 separate font lists); the last 700 weights and 11 px shorthands went to 600 / 12.

## Shape

- **Radius `--radius` 3px** on every button, field, pane, key chip, pad and preview, as in Live (§3).
- **Pill 15px** (12px on the small library tabs) only on the library step tabs, so they read as tabs, not buttons.
- **Round** (50%) only on status dots.
- Separation is **flat**: the line kinds in §8, no shadows except floating boxes (`--shadow-pop`) and the song-list toolbar.

## Spacing

- **Base unit 4px; scale 4 / 8 / 12px** (`--sp-1`, `--sp-2`, `--sp-3`), as settled in §3. 16px is allowed between big blocks.
- Dense, like Live: tight inside a group (4px between icons and chips), 8px between controls, 12px around a pane's contents.
- Rows are 26px (folders, list heads) and 38px (songs); bands are 22px (§5).
- Today's code still has 2, 3, 5, 6, 9 and 10px gaps. They move to the nearest step when that area is next touched.

## States

All derived from the tokens above; no state adds a new colour.

- **Hover:** one step lighter grey. Everyday button `--btn` #444 goes to `--btn-hover` #555; list rows go from transparent to `--panel` #2b2b2b; library tabs to `--grey-750` #333. Quiet text goes to `--text` or white. Hover never turns a control orange, because orange means "needs you". (The song-list Listen button does today; it moves to the grey hover.)
- **Pressed:** 1px down (`translateY(1px)`). The next-step button darkens to `#d98a1a` while held.
- **On (switched on):** `--btn-on` #9a9a9a with dark `--window` text (§1, §3).
- **Picked:** white, as in §8: the lighter row `--row-picked` #3d3d3d (no white bar on the open library song), 2px white outline on parts, pads and markers.
- **Focus:** `--focus` white 2px outline, 1px offset, on keyboard focus only (`:focus-visible`).
- **Disabled:** 45% opacity and the normal arrow cursor. It keeps its colour, so a disabled next-step button is a faded orange.
- **Locked song:** the waveform drops to 25% saturation and 90% brightness.

## Status and badges

Library step columns, the job line and tray counts. Ratios are WCAG contrast on the song list's `--panel` #2b2b2b (the 26px row background is the same panel showing through).

| status | text / mark | ratio on #2b2b2b | look |
|---|---|---|---|
| done | `--done` #e0e0e0 | 10.7:1 | ✓ or a filled step |
| running | `--text-quiet` #a3a3a3 | 5.6:1 | ⋯ or a mid-grey step |
| needs you (to answer, to check) | `--needs` #ffa529 | 7.2:1 | `?`, orange step, orange count |
| failed / damaged | `--bad` #ff7a90 | 5.7:1 (4.8:1 on the step-tab bar #363636) | ✗, rose step |
| not started | `#6f6f6f` | 3.0:1 | faint dot only. It carries no words, the column head says what the step is; below 4.5:1 on purpose so empty steps stay quiet |

- Step-tab counts are small 9px-round pills: grey `#555` with white text normally, solid `--needs` with dark text (`#111`, 9.6:1) when they need you, and plain `--bad` text with no pill when something failed.
- On a picked row (`#3d3d3d`) running drops to 4.3:1 and failed to 4.4:1. Picked rows show the step marks only, the reason text stays on the panel.
- The next-step button is `--window` #1b1b1b text on orange: 8.8:1. The on button is #1b1b1b on #9a9a9a: 6.1:1. Everyday buttons are #eee on #444: 8.4:1.
- Off-system today, to fold in when touched: `#ffb84d` (flags, question dots) becomes `--needs`; the key pop-up's light blue heading `#7fd1ff` and the tag blue `#9fb4c8` become `--text-quiet`.

## Tokens in code

The tokens live in the `:root` block at the top of `app/ui/app.css`: one grey ramp (`--grey-950` … `--grey-0`), role names on top of it (`--window`, `--panel`, `--btn`, `--text`, `--needs`, `--bad` and the rest), `--accent` / `--danger` as aliases, spacing `--sp-1/2/3`, `--panel-gap`, `--row-h`, `--radius`, `--radius-panel`.

**One colour table.** Every stem, part and warp-marker colour is a token there too: `--ful`, `--drm`, `--ton`, `--vox`, `--ful-ink` (the black main waveform), `--ful-text`, `--drm-text`, `--part-intro` … `--part-break`, `--mark-drop` … `--mark-section`. `app/ui/core.js` reads them with `tok('name')` to build `TAGC`, `COLORS`, `TXTC`, `PARTC` and `LABC` for the canvas drawing and the Push LEDs, and `rings.js` reads `--ring-done` and `--needs`. To change a stem or part colour, change the token in `app.css` only.

## Design kit

`docs/kit.html` shows every colour token, text size, button, panel, line kind, song row, part, stem, pad, status mark, gap and corner, drawn with `app/ui/app.css` itself. Open it in a browser from the repo; it updates whenever app.css changes.

## 11. Library step tabs

Picked by Andy, 2026-12-14. Today's row ("All > ✓ Listen > ✓ Check types > Skim easy > ...") reads like a Finder path. It becomes a row of real tabs.

- **Tabs, in order:** All, then 1 Listen, 2 Check types, 3 Quick check, 4 Answer, 5 Fills, 6 Loops, 7 Export. No arrows.
- **Renames:** Skim easy → Quick check. To answer → Answer. Fills to check → Fills. Loops to check → Loops. Ready to export → Export.
- **Search** (ADR 0080) stays at the very left, before All: a narrow box with a line-icon magnifier that widens while typing. ⌘F focuses it. Typing keeps you on the open tab, and every bubble shrinks to the matching songs; orange still means they need you, and a tab with no matches shows a dim 0. Clicking another tab keeps the words and searches that tab. Esc or ✕ clears.
- **All** sits left, after search, with a 1px divider after it, because it's a view of every song, not a step.
- **Numbers:** each step shows a quiet grey number before its name. Once a step is finished, a ✓ replaces the number and the name goes quiet grey. Since section 10 (2026-12-17), done ticks are soft green `--ring-done`.
- **Count bubbles:** orange (#ffa529, black text) only when those songs need Andy (Quick check, Answer, Fills, Loops). Otherwise grey #555. Export's count is grey.
- **Empty tabs:** a tab is never hidden. It shows a dim 0, so positions never move.
- **Open tab:** the picked look, with background #3d3d3d, white text and a 2px white underline.
- **Hover:** one plain line on what the tab is for, e.g. "Answer: songs with a question for you".
- **Keys:** ⌘1 to ⌘7 open tabs 1 to 7.
- **Right end of the row:**
  - **This tab's next-step button,** solid orange, which changes with the tab:
    - Quick check: Confirm all
    - Answer: Fix similar
    - Fills and Loops: Cut all
    - Export: Export
    - Listen and Check types: grey Pause / Start scan, since nothing there needs Andy
    - All: no next-step button
  - **Tuning** (line icon and word), which opens the Tuning drop-down.
  - **⋯** opens a menu with Settings, Check keys, Rename files and Remove songs…. The settings and bin buttons leave the row, so removing songs is no longer one click from the tabs.

![step tabs](design-img/library-steps-final.png)

## 12. Stem settings column

Picked by Andy, 2026-12-14.

- **Height:** the column starts at the markers line (the top of the waveform canvas) and ends at the waveform's bottom. It no longer runs beside the bar numbers and bands, and it doesn't scroll.
- **Tall window:** ful, drm, ton and vox share that height in four even boxes. Settings sit at the top of each box, and each box keeps its 3px stem-colour edge on the right. In Lanes view the four lanes are the same height, so each box sits beside its own lane.
- **Short window:** when the four boxes don't fit, the stem you're on stays open and the other three fold to a 22px name line (icon + name). Clicking a name, or its stem pad on Push, opens that stem. All four open again once there's room.
- **Corner above the column:** beside the ruler and the three bands, it shows their names: Bars, Parts, Loops, Fills (10px caps, quiet grey #a3a3a3), like Live's track headers. The Pads button sits on the Bars line.

![line up](design-img/stemcol-q1-line-up.png)
![short window](design-img/stemcol-q2-short-window.png)

## Before and after

The after picture is the live :8770 app restyled in a preview tab, not a drawing.

![before/after](design-img/design-hifi-before-after.png)
