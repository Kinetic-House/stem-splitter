# Stem app design system

Settled with Andy on 2026-12-14 (thread "Unify the stem app's design system"). Reference look: Ableton Live 12 Clip View.
The decision record is [ADR 0085](adr/0085-design-system.md). Pictures are in `docs/design-img/`.

![summary](design-img/design-system-summary.png)

## 1. The colour rule

Colour **only means something**. Only three things carry colour:

1. **Stems**: ful, drm, ton, vox.
2. **Part types**: Intro, Verse, Chorus and the rest. Loops and fills use part colours too.
3. **Orange `#ffa529` = "this needs you"**: questions (the `?` badges), the next-step button and "N ready" counts.

Everything else is grey or white, as in Live. That covers buttons, selection, ticks, the playhead, markers and folder icons.

Put every colour in **one table at the top of `app/index.html`**. The page, the canvas drawing and the Push LED code all read from that table. Today the colours live in `COLORS`, `TAGC`, `TXTC`, `PARTC`, `LABC` and about 150 inline hex values.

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
| needs you | orange `#ffa529`: `?` badges, next-step button, "To answer / Fills to check / Loops to check" counts |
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

## 2. Text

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

- Stem and part coloured edges are all 2 px.
- Every canvas dash is 3 on, 3 off.
- Play lines, like Live: the **play-from line** is a thin solid white line through the waves only, with a small white point at the top of the warp strip. The **real-time playhead** is 2 px white, full height, drawn in front of everything.
- Ruler: each bar number has a line from its top to the ruler's foot.
- Keyboard focus: 2 px white outline.

## 9. Library step tabs

Picked by Andy, 2026-12-14. Today's row ("All > ✓ Listen > ✓ Check types > Skim easy > ...") reads like a Finder path. It becomes a row of real tabs.

- **Tabs, in order:** All, then 1 Listen, 2 Check types, 3 Quick check, 4 Answer, 5 Fills, 6 Loops, 7 Export. No arrows.
- **Renames:** Skim easy → Quick check. To answer → Answer. Fills to check → Fills. Loops to check → Loops. Ready to export → Export.
- **Search** (ADR 0080) stays at the very left, before All: a narrow box with a line-icon magnifier that widens while typing. ⌘F focuses it. Typing keeps you on the open tab, and every bubble shrinks to the matching songs; orange still means they need you, and a tab with no matches shows a dim 0. Clicking another tab keeps the words and searches that tab. Esc or ✕ clears.
- **All** sits left, after search, with a 1px divider after it, because it's a view of every song, not a step.
- **Numbers:** each step shows a quiet grey number before its name. Once a step is finished, a grey ✓ replaces the number and the name goes quiet grey.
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

## 10. Stem settings column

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
