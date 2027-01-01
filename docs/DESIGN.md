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

**Family:** **DM Sans** (Andy picked it 2026-12-18 over Live's own Ableton Sans and the Mac system font; pictures `app-mockups/font-2026-12-18/`). It is the closest free font to Live's Ableton Sans, which is all rights reserved and must never go in the repo. DM Sans (SIL OFL, `app/ui/dm-sans-OFL.txt`) is bundled in `app/ui/` as woff2, so it works offline; the Mac system font is the fallback. One token holds it: `--font` in the app.css `:root`; every `font:` rule uses `var(--font)` and canvas text uses `FONT` (core.js, read from the token, redrawn once the font loads). `--font-mono` (`ui-monospace, SFMono-Regular, Menlo, monospace`) is only for logs, file names and the job line. Numbers in columns (BPM, counts) use tabular figures. Weights 400 and 600 only; sizes 10 / 12 / 14 (canvas labels on the waveform may stay at their own sizes, they are measured to fit).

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
- The set is drawn in **Ableton Live's style** (Andy, 17 Dec 2026, thread "Use Live's icons in the app"): thin 1.5 px lines with square ends and corners, mostly straight lines on a 24 px grid. They are our own drawings, made to sit beside Live 13; never copy Ableton's artwork in. They live in `app/ui/icons.js`; call `ic('name', size)` for an `<svg>`, and use `IC_ATTR` for the stroke on any hand-built `<svg>`. A new icon is drawn there in the same style; never use an emoji. Play, stop and record are filled; the rest are strokes in `currentColor`.
- Stem icons: ful = an audio clip (box with wave bars), drm = a snare drum, ton = piano keys, vox = a mic.
- Set = a **floppy disk** (`save`), green (`--lock`) when the song is set, grey when not; it replaced the padlock (and the lock stage icon in the library). Tabs (icons, the word on hover; Andy, Dec 24): Downloads = arrow down into a tray, Library = records on a shelf, Exports = arrow up out of a tray, Lab = squared flask (not a tick box: ticks mean Check). The metronome stays two dots like Live's transport button.
- Keyboard hints (⌘ ⇧ ⌥ ← →) and the · separator stay as text: they are type, not icons.
- They replace the emoji: 🧠 Tuning, 🗑 bin, 📁 folders, ⚙ settings, ⋯ more, ↻ rescan, ✂ cut, search and pads.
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
| needs you | 1 px orange | "N ready", highlighted rows. The question bubble has a 1px grey box edge (Andy 2026-12-17, UI audit; it was 2px orange) |
| empty / guess / drop here | 1 px dashed `--line-guess`, dashes 3 on 3 off | empty pads and parts, drop zones, the app's guesses. A guess with a stem colour is 2 px dashed in that colour |

- Stem and part coloured edges are all 2 px. A part's start line on the waveform is 2 px in the part's own colour.
- Every canvas dash is 3 on, 3 off.
- Play lines, like Live: the **play-from line** is a thin solid white line through the waves only, with a small white point at the top of the warp strip. The **real-time playhead** is 2 px white, full height, drawn in front of everything.
- Ruler: each bar number has a line from its top to the ruler's foot.
- Keyboard focus: 2 px white outline. Exception: the Home / Tests / Export tabs show focus as a white icon (on a slightly lighter cell if it isn't the open tab), no outline (Andy, Dec 18).

## 9. Live 12 feel (2026-12-17)

Andy, 2026-12-17 (thread "Build a design system for the app"). Pictures: `design-img/live12-before-after.png`.

- **Greys are Live 12's**, a step lighter than before. The ramp in `app.css` is now `--grey-950` #1e1e1e, `--grey-900` #2a2a2a, `--grey-850` #323232, `--grey-800` #363636, `--grey-750` #3e3e3e, `--grey-700` #474747, `--grey-650` #4e4e4e, `--grey-600` #5a5a5a, `--grey-500` #7a7a7a, `--grey-400` #b2b2b2, `--grey-350` #b0b0b0, `--grey-200` #cfcfcf, `--grey-150` #dcdcdc. Every role token (window, panel, button, text) sits on this ramp, so the hex values in section 1's greys row are now these.
- **Floating panels.** The library, song view, Home/Tests/Export panel and Song rack are separate rounded panels (`--radius-panel` 5px) on a darker page (`--gap` #141414), `--panel-gap` 4px apart. Inside a panel the line kinds of section 8 still apply.
- **Top bars join their panel** (Andy 2026-12-17): no gap under a top bar. The search bar is the top of the library panel (search, then the column headers), and the Home | Tests | Export tabs are the top of the panel under them. Only the outer corners are rounded.
- **Song rows are 30px** (`--row-h`, was 38). `LIB_RH` in `app/ui/tray.js` must equal it, because the long-list scroller counts rows by that height. The row preview waveform is 24px tall.
- **Text stays 12** for everyday reading (Andy kept it over Live's 11). Only 10, 12 and 14 are used in `app.css`; the 72px countdown is the one exception.
- **Corners:** `--radius` 3px on controls, `--radius-panel` 5px on panels and on floating boxes (menus, pop-ups, the Learn bubble). Pills (9, 12, 15px) and round dots stay.
- **Gaps** in `app.css` are on the scale: `--sp-1` 4, `--sp-2` 8, `--sp-3` 12 (plus 2px inside tight icon clusters and 16px between big blocks). The library row keeps `column-gap:6px` because `colNeed()` in `tray.js` counts it.

### Sizes the code depends on

Change these only together with the JavaScript that measures them:

| size | in CSS | in JS |
|---|---|---|
| song row 30px | `--row-h` | `LIB_RH` in `tray.js` |
| library column gap 6px | `.lrow` `column-gap` | `SL_GAP` in `songlist.js` |
| ▶ column 24px, pick mark 6px | song list grid | `SL_PLAY_W`, `SL_PICK` in `songlist.js` |
| warp strip 18px | song view bands | `WARP_LANE` in `song.js` |
| Song rack pad gap 8px | `.rkgrid` `gap` | `rkFit()` / `rkLowH()` in `rack.js` |

## 10. Done green, Set green, one job for orange (2026-12-17)

Andy, 2026-12-17 (design-system grill, picture `g1-done-colour.png` in project files): **soft green `--ring-done` #5fbf6a is official** and is the fourth colour with a meaning: **done / Scan got it right**. It marks finished Learn steps, "Scan was right", good scores and the ✓ Set tag. It is soft on purpose so it never reads as the bright vox green #22e05a. This replaces section 1's "done ticks are light grey (no green)".

**Set is green too** (Andy, same day, picture `g2-set-colour.png`): the Set icon (a floppy since Dec 17), the library stage icons when on (floppy, lit bulb, exported arrow) and the ✓ Set tag use `--ring-done`. `--lock` is now an alias of it. Yellow means only the ton stem.

**Orange keeps one job** (Andy, same day, picture `g3-tab-underline.png`): the open Home / Tests / Export tab has a **white** underline, like Live, and the search box's focus edge is white. Orange stays on the next-step button, the lightbulb, question marks, "N ready", the Learn bubble and the step you are on.

**Two weights only:** 400 for reading, 600 for titles, names and buttons (the old 500 and 700 moved to 600). The 72px countdown keeps its own size.

- **Font (Andy 2026-12-18):** DM Sans, bundled (was the Mac system font, 2026-12-17). All text now names one token, `--font` (was ~45 separate font lists); the last 700 weights and 11 px shorthands went to 600 / 12.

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
- **Disabled:** 45% opacity and the normal arrow cursor. A next-step (orange) button that can't be pressed yet is **grey** (`--btn` with faint text), never faded orange, and turns orange once it's ready (Andy, 2026-12-17, UI audit; replaces "a disabled next-step button is a faded orange").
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

**One colour table.** Every stem, part and warp-marker colour is a token there too: `--ful`, `--drm`, `--ton`, `--vox`, `--ful-ink` (the black main waveform), `--ful-text`, `--drm-text`, `--part-intro` … `--part-instrumental`, `--part-outro`, `--mark-drop` … `--mark-section`. `app/ui/core.js` reads them with `tok('name')` to build `TAGC`, `COLORS`, `TXTC`, `PARTC` and `LABC` for the canvas drawing and the Push LEDs, and `rings.js` reads `--ring-done` and `--needs`. To change a stem or part colour, change the token in `app.css` only.

## Design kit

`docs/kit.html` shows every colour token, text size, button, panel, line kind, song row, part, stem, pad, status mark, gap and corner, drawn with `app/ui/app.css` itself. Open it in a browser from the repo; it updates whenever app.css changes.

## Before and after

The after picture is the live :8770 app restyled in a preview tab, not a drawing.

![before/after](design-img/design-hifi-before-after.png)

## 11. Scan's guesses: one minimal look (2026-12-17)

Andy, thread "Make Scan's guesses minimal and matching".

- **Every Scan guess is only its name between two thin edges.** No colour, no box, no "?". Tokens `--guess-edge` and `--guess-text` in app.css.
- Parts and the drum / singer names sit on the dark parts row in grey; fills and loops sit just under the warp strip in ink, on every stem.
- Single-point guesses (Groove, Intro, Pickup, a part start in Check, a question's other guess) are a faint dashed ink line with the name beside it, drawn by `guessLine()` in core.js. The question's other guess is no longer yellow.
- Once Andy checks or sets something it gets its full colour back, as before.
- In Check, the section bar shows Scan's guesses for the stem that is open: parts while he taps the Parts step (Scan's own parts, guess look, only his taps count), drum names on drums, chords on tonal, voices on vocals.

## 12. Tidy-up (2026-12-17)

Andy, UI audit (thread "Audit the app's UI and design system"):

- **Every click spot is at least 24px** tall and wide (row play buttons, the This song / Default switch, the search clear button).
- **No underlined words as buttons:** Skip song, Settings, Empty the tray and the Scan scores links are grey buttons (`.tlink`, `.xlink`).
- **A button that can't be pressed yet is grey**, never faded orange (see States).
- Empty Song rack pad names are `--grey-200` so they can be read.
- **Calmer Check** (same day): the question box has a 1px grey edge, and "you fixed" in the score key is white. Next, the step you're on and the bulb stay orange.

## 13. Live 12 default skin (2026-12-17)

Andy sent a screenshot of Live 12's default skin and asked for the app to look "as close to this as possible" (thread "Match the app to Live 12's default skin"). Values were measured from that screenshot. These rules replace the older ones where they differ.

- **Greys:** panels `--grey-800` #434343, rows #3e3e3e, window #383838, picked/hover steps #4b4b4b and #575757, buttons #5a5a5a, words `--grey-200` #d3d3d3. The gaps between panels and the panel lines (`--gap`, `--line-panel`) are #2e2e2e, not near-black.
- **One weight:** every word is regular (400), as in Live. This replaces "two weights only" in section 2.
- **Waveform bars:** dark like Live's clip view, alternating `--lane-a` #4d4d4d and `--lane-b` #464646 per bar (read by `LANE_A`/`LANE_B` in core.js). This replaces the Dec 12 lighter bars. The ruler sits on `--lane-a` with light numbers.
- **Picked song or folder:** Live's blue-grey row `--picked` #748890 with dark words (`--picked-ink`, `--picked-quiet` for the artist, `--picked-box` for the key chip). This is the one colour that doesn't mean a stem, a part or "needs you": it means "picked", as in Live's browser.
- **Waveform lanes, top to bottom:** bar.beat ruler, parts bar, warp strip (Andy, same evening). The stem column's labels follow the same order (Bars, Parts, Warp).

Andy also looked at light panels with black words (like Live's Mid Light theme) and chose the default skin instead.

![Live 12 default skin](design-img/live12-default-skin.png)
- **Waveform like Live (Andy 04:08-04:09, from his Live 13 screenshots):** no part-colour wash on the waveform. The picked part (and a dragged highlight) is Live's blue-grey `--picked` behind the dark wave. Each block on the parts bar has a thin black outline; the picked block's edge is the lighter `--picked-box`, with no outline running down the waveform. Warp markers are Live's small orange square on their grid line (was a tab with a point). Andy's Live is version 13; "Live 12" above means the same default skin.

![waveform like Live](design-img/live-waveform.png)
- **Part colours from Live's clip palette (Andy 04:16, "use the most cohesive yet contrasting"):** all from the palette's bright top row, so they share one brightness, with the hues spread round the wheel and kept off the stem colours and the needs-you orange. Intro `#c49b40` ochre, Verse `#8dfce8` aqua, Pre `#96a6f9` periwinkle, Chorus `#d45d9e` rose, Post `#cbf94f` lime, Bridge `#79fbaf` mint, Instrumental `#ca72de` orchid, Break `#a9a9a9` grey (from the palette's grey column), Outro `#f2a948` orange (Andy 2026-12-17, "close to the intro colour": the palette's top row, next to Intro). These replace the part table in section 1. They all read with black words. The Song rack still shows Intro and Break in its own greys (`RK_COL` in rack.js).

## 14. Song strip like Live's clip title (2026-12-17)

Andy asked for the strip above the waveform to be more minimal, combining Live's clip title (name on the left) with Live's top toolbar for the controls (thread "Make the waveform header minimal like Live").

- **One thin strip, 32px** (20px controls with 6px above and below), panel grey, like Live's clip title bar. Song name on the left (not the file name), nothing in grey after it.
- **Scan's guessed part names** on the parts bar use the same thin black words (`--part-ink` #111, 12px, weight 400) as Andy's own parts; only the thin left and right edges and no fill say it is a guess (Andy 05:39).
- **Song title only** on the left (no artist; the full name is in the tooltip). The bar count between the transport and key is a fixed 112px cell ("1.2 bars", or "1.2 of 4 bars" inside a picked part; numbers only until Andy's card Dec 26), blank when stopped, so changing numbers never move the controls (Andy 05:33).
- **Controls in the middle**, like the Sample and Envelopes tabs in Live's clip title: sound and click, play and stop, then key, tempo and feel.
- **Live toolbar cells (Andy 05:40, from his Live 13 transport screenshot):** the strip is `--tool-strip` #363636, each group is lighter cells (`--tool-cell` #464646, hover `--tool-cell-hover`), play and stop have no box. Was: dark cells (old `--tool-cell`) 1px apart, rounded only on the group's outer corners, no outlines. Play turns Live's green (`--play-on` #00cc82) while playing.
- **Tempo and feel are two boxes** (Andy picked these over the one tempo + feel grid). Tempo shows two decimals like Live (100.00) and opens a short plain list: half, as is, double. Feel opens Straight, Shuffle, Triplet and Live tempo. Lists are Live's plain dark menu, with the current pick in `--picked` blue-grey. A pick is still tried on first: Set keeps it, Revert goes back.

![song strip](design-img/song-strip-live.png)

## 15. Every stem's bar works like Full's parts bar (2026-12-17)
Andy (thread "Make the parts bar work the same for every stem"): on Drums, Tonal and Vocals the bar above the waveform edits the same way as Full's parts.
- **Own starts per stem:** click a block to pick it (white outline, play line on its start, Space plays it), drag an edge to move where it starts, double-click to start a new one (it copies the block it splits, then shows that stem's names), drag a block onto another to swap names (⌥ copies), ← → nudge a bar (⇧ a beat), Delete leaves nothing set there (Delete again joins the gap to the block before), ⌘Z undoes. The numbers 1-9 name a block at the play line from that stem's own names, shown on the name row (Andy, Dec 17 19:46). Right-click: the stem's names (drums also a letter A-D for this block only), start a new one, remove, back to Scan's blocks.
- **A click on a Tonal chord plays it** once on a soft piano, through the app's volume (Andy, 2026-12-29; piano.js, notes in piano-samples.js). Another chord, Play or Stop fades it out. The piano-keys button right of the metronome works like it: click = on/off, hover = level, both remembered. ⌥Space plays the chord under the play line, whatever stem is open.
- **Highlight on Tonal + ⌘R = Scan's chords for that stretch** (Andy, 2026-12-29): the type box opens at once with "Scan is listening…" and nothing lit; Scan hears only the highlighted stretch, then its best four chords go first, tagged "Scan", the top one lit for Enter. Typing works all along, and what he lit or typed stays. If nothing plays there it says "Scan hears no clear chord here". Right-click on the highlight has the same as "Pick the chord… (⌘R)". In the chord box, moving the mouse over a chord (or ↑ ↓) plays it on the piano, if the piano button is on.
- **⌘E splits, like Live** (Andy, 2026-12-29): with a highlight, a cut at its start and at its end; without one, at the play line. The pieces keep the block's name, the highlight stays, so ⌘R then changes only that piece. Works on every bar; a right-click on the highlight has "Split (⌘E)". A right-click on the strip inside a highlight names the highlight, not the whole block under it.
- **Song parts don't move them:** moving a part on Full leaves every stem's starts where they are.
- **One colour per stem:** blocks wear `--drm-soft`, `--ton` or `--vox` (`SBCOL` in bars.js); Scan's guesses keep the edges-only guess look (section 11).
- **Waits for Set, like the parts (Andy, Dec 17 19:43):** an edit shows on the save icon ("Drums bar changed"), Revert throws it away, and ⌘Z / ⇧⌘Z walk one history for every bar. Set writes one list per stem to the song's marks, `lane_cuts` (in Check a draft until the step is saved).
- **Drum rhythm names (Andy, Dec 17 20:04-20:22):** one level of 19 drummers' groove names (app/grooves.py): Rock, Motown, Funk, Four on the floor, Hip-hop, Half-time, Shuffle, Two-step, Reggae (keys 1-9), then Reggaeton, Breakbeat, Half-time shuffle, Swing, Train beat, Second line, Bossa nova, Samba, Cuban, Afrobeat. Right-click (or ⌘R) opens the type box with all 19: Scan's three closest (marked "Scan"), then the sampling essentials (Shuffle, Swing, Half-time, Half-time shuffle, Four on the floor, Two-step, Breakbeat, Funk, Hip-hop), then the rest. Time (4/4, 3/4, 6/8, 12/8) is at the bottom of the Feel list: a Live tag only, the grid stays 4/4. Naming one block names every block Scan heard playing the same beat that he hasn't named himself. Typing a letter after the name ("Funk B") sets that block's letter, for a different beat with the same name; a block given a letter doesn't fill its twins.
- **One editor:** Full and the stem bars share app/ui/bars.js (each bar is a small description: its names, colour, what can't move); the list rule (one start per beat, named wins) is app/starts.py on the server.
- **Type box (right-click = ⌘R):** right-click a block, or pick it and press ⌘R: a box opens with "Type a part / groove / chord / voice…" and the list (Scan's guess first, tagged; on Full then what usually follows the part before; number keys on the right). Typing narrows it (start of a name, then start of any word), Enter sets it, Esc closes. Nothing else is in the box (Andy, Dec 17): Delete removes, double-click adds, dragging moves. Right-click past the last block starts a new one there. Select bars on the waveform + ⌘R: what you type becomes that stretch (start to end; the block after keeps its name), on every bar.

## 16. Audit picks, afternoon (2026-12-17)
Andy (thread "Audit every panel of the app's UI"), one card each:
- **Never an empty bottom half:** opening a folder, or switching tab with nothing open, opens the lit row or else the top song of the list, without playing (`openTopSong()` in library.js). His last song still reopens at start-up.
- **Song rack keeps all 16 pads** on screen, empty rows too, so it mirrors the Push.
- **One naming rule:** racks follow Preferences > Names, the stems' rule, without the stem tag ("64_G#m Albert King - Angel of Mercy.adg"). The Export settings show the example name and a link to Names; no separate Rack name pattern.
- **Two right-click menus:** the coloured part blocks hold part things (type, remove, new part, chords); the waveform holds warp, Bar 1, Warp from here, zoom and Quantize.
- **Part blocks show only their name.** The chords show when the block is hovered.
- **Smaller windows shrink the left side first:** the Home/Tests/Export + Song rack column is `clamp(300px, 30vw, 420px)`; the pads size from it.
- **Small labels are `--grey-300`** (#b4b4b4, at least 4.5:1 on panels and rows): list headings, "Song rack", the Check panel's small headings, empty score boxes. Still quieter than song names.
- **Readable floor (Impeccable check, Andy Dec 24 2026):** every word reaches 4.5:1 on the panel `#434343` it sits on, and no working label is under 11px. So `--grey-350` is #b0b0b0 (was #9e9e9e, 3.7:1), `--grey-400` #b2b2b2 (was #a8a8a8, 4.2:1), `--picked-quiet` #1a1d1f on the picked row (was #2a2f31, 3.7:1), and `--fs-label` (column heads, small caps labels) is 11px (was 10px).
- **The Export corner arrow is grey while the tray is empty** (section "States": grey until ready).
- **Song rack ⋯ menu in plain words:** "Use this pad layout for all songs" / "Go back to the shared layout".

## 17. Lines, edges and order (2026-12-17)
Andy (thread "Tidy the app's lines, edges and order"), one card each:
- **Song rack top strip:** the same 32px dark strip (`--tool-strip`, line under it) as the song bar beside it, so one edge runs across the bottom half. The rack panel is the same `--panel` grey as every other panel; empty pads are `--grey-850` so they still show.
- **Search box has no outline at rest**, like Live's; the white edge shows only while typing.
- **Row lines in both lists:** the folder list gets the same faint `--line-row` as the song list.
- **Song-row play button** shows only on the row under the mouse, the picked row and the one playing. Its space stays, so nothing moves.
- **Part lengths under the waveform** are plain light numbers (`--grey-200`, 16px, regular), no box or edge.
- **One flat song list per tab:** no "To check / Ready to export / Done" headings. Home keeps the stage order (to check first, then ready, waiting, done, problems); the stage icon on each row says where it is.
- Test run titles and counts are regular weight (section 13's one weight).
- **Song rack + waveform are one panel** (Andy 16:33 Dec 17): one 32px header strip across both ("Song rack ⋯" on the left, the song bar on the right), square inner corners, a thin panel line between pads and waveform under the strip.

## 18. One header bar, balanced (2026-12-17)
- Andy 16:43: the song's save icon (padlock / Set tag) and name sit at the left end of the joined Song rack + waveform header bar, over the pads (`#rksong`, moved there by `sbIntoRack` in shell.js). The "Song rack" label and its ⋯ menu are gone; its two actions live in Preferences > Song rack.
- Bar grill 16:46: the bar counter (`#barctr`) is the bar's centre point. `sbCentre` (shell.js) shifts `#sbmid` so the counter's cell sits on the middle of the page, never past the bar's edges; it reruns on resize and when the bar's width changes. The counter keeps a fixed-width cell (6 × `--sp-3`) even when blank so the transport never shifts.
- Bar grill 16:48: sound, metronome, play and stop stay left of the counter; key, tempo and feel stay right of it. The bar's right end stays empty.

## 19. Scan results in the waveform area (2026-12-17)
- Andy 16:52-16:59 (grill): on the Tests tab, a two-icon switch at the right end of the pads' header (Andy 17:19; first built at the waveform header's left end) flips the bottom right between the waveform and the picked song's scan results. Icons: `ful` (waveform) and `list` (results), Live toolbar cells (`--tool-cell`), the picked one `--btn-on` with `--ink`. The pick is remembered (`stemapp.wview`); Tests opens on Results the first time. Only on Tests, and never while checking (Check needs the waveform).
- `#resview` fills the whole bottom right under the header, ruler and parts bar included (Andy 17:15, replaces "parts bar on top"); the header stays the same: one row per Check step (Bar 1, Parts, Drums, Chords, Vocals) with "N of M right" and a chip per guess, left edge green (`--ring-done`) = Scan was right, orange (`--needs`) = he fixed it, grey words = still to check.
- The Tests panel no longer lists the song's steps (outside Check); its test results (open run, earlier runs, all songs) sit at the panel's bottom.
- Andy 17:22 (card): on Results the pads keep his set parts, each marked against Scan's guess at the same spot: `--needs` 2px inner edge + "Scan: Chorus" (10px, `--part-ink`) where Scan guessed another part, `--ring-done` edge where it was right. Only songs whose parts he set; fills unmarked. The switch moved to the right end of the pads' header (17:19), and Results cover the whole bottom right under the header (17:15).
- Andy 17:28: his own part edits update Results at once (before Set): the page sends his current parts to `/api/song/score` and the Parts row and pad marks (`rkVsScan`) show what the server judged with the one parts rule (`app/partscore.py`); the other rows refresh after a save.
- Andy 17:36: the Set (save) icon is a line icon with no box: an arrow down onto a line (`save` in icons.js), grey #6b6b6b = not set, yellow `--lock` #fcf15e (THE ABLETON COLOR PALETTE row 2) = set; no hover box. The switch icons are redrawn in Live style: `wave` (open waveform bars) and `list` (three list rows).

## 20. Sleeker edges (2026-12-17)
Andy (thread "Make the app's panel edges sleeker"), one card each:
- **Small buttons and fields have no outline:** the ⋯ menu, folder and Export corner buttons, Preferences dropdowns and fields, the option buttons and help circles are filled cells (`--tool-cell`, hover `--tool-cell-hover`) like the song bar's Live toolbar cells. A field shows a white edge only while you type in it. Menus and pop-ups keep their box edge and shadow (section 8).
- **Folder rows line up with song rows:** a line under the Home / Tests / Export tabs, then a 22px FOLDER · SONGS heading like the song list's, so the first folder row and first song row start at the same height and every row line runs straight across. Folder rows are 30px (`--row-h`).
- **Empty spots are plain darker boxes** (`--grey-850`, no edge): empty Song rack pads and Export's "Drop songs here" box. The dashed edge shows only while something is dragged over them.
- The page behind every panel is one grey, `--gap` (the song-list column was darker).
- **Panels join on thin lines** (Andy 20:04, from his screenshot of the four-panel corner; replaces section 9's floating panels): `--panel-gap` is 1px, the window has no outer margin, and the library, song list, Home/Tests/Export and pads + waveform panels have square corners, so every panel edge is one straight `--gap` line, like Live's main window. Menus, pop-ups and the Check bubble keep `--radius-panel`.

## 21. One bar for every stem, one guess look (2026-12-17)
Andy (thread "Unify block borders on every parts bar"): Full, Drums, Tonal and Vocals are the same bar; only the kinds of block on it differ.
- **Shape:** every block (his parts, his stem blocks, fills on the Drums bar, Scan's guesses) is Full's block: the strip's full 18px height, square corners, 12px regular name at the left.
- **One line all the way round:** set blocks are filled with their colour, Scan's guesses are empty with grey words (`--guess-text`); both have the same thin dark line (`--block-line`, #111) on all four sides. Two touching blocks share one line.
- **Picked = white:** the picked block's line turns into a 2px white line (`--block-pick`, `--block-pick-w`) on every bar. Grabbing an edge shows the same white bar on that side on every bar.
- **Guesses anywhere** (pending Andy's card): a single-point guess on the waveform (a question's Bar 1 / Next part, Intro or part starts in Check) is a dashed line with its name in the same empty thin-lined box; the Check list's "app 0:12" times use the same box.

## 22. One Preferences menu (2026-12-18)
Andy's picks (thread "Unify the Preferences menu"):
- Pages grouped by what they change. **App-wide**: Library (watched folder, new songs start by themselves, restart pickup, keep finished songs, songs at once, split as songs land), Waveform (scroll speed; "While you check" keys), Names, Song rack. **This folder**: Scan, Clips.
- The folder's preset row ("<folder> uses [preset] · Save as… · Use for …") shows only on the folder pages, grey buttons. No Re-run button (Dec 20: folded into Rescan this folder, §29).
- Scan = warp markers, drift, felt tempo + "Flag a song when" (grid misses drums, quiet stem). Clips = Launch per stem, then Loop and Quantize. The clips' start levels are gone (clips follow the marked parts). Clips also has Velocity and a Fills group (Fill quantize, Fill velocity), and Scan's ms/dB sit inside their dropdowns.
- Song rack page holds the rack export settings (Racks folder, Live tags, Missing part) as well as the Export arrow; same settings, either place. Pad layout buttons under them.
- No orange words in page titles; section words in 10px caps (h4) as everywhere else.

## 23. Layers: one ladder (2026-12-18)

Andy picked one fixed stacking order for the whole app (pop-ups always on top of what they came from) and one look for every floating box. Every `z-index` above 5 uses a token from `:root`; the ladder block sits at the end of app.css. Inside one panel (sticky headers, the parts bar's picked block, joins) use plain 1 to 5 only.

| Rung | Token | What sits there |
|---|---|---|
| Covers | `--z-cover` 9 | a grey cover over one panel while it saves or rebuilds the grid |
| Slide-outs | `--z-slide` 10 | pads drawer, drum rows, stem column |
| Floating in the song | `--z-float` 12 | the Check question bubble and its flash, the active panel's outline |
| Song strip | `--z-bar` 15 | the strip above the waveform, so the volume, metronome and key pop-ups hang over the ruler |
| Floating panels | `--z-panel` 20 | the Export tray |
| Pop-ups and menus | `--z-pop` 30 | right-click menus, ⋯ menu, volume and metronome sliders, key and tempo lists, stem settings, history, Check batch box |
| Pop-up from a pop-up | `--z-pop-2` 31 | type box (⌘R), name row, skip menu, chord box |
| Pop-ups and tips | `--z-note` 40 | waveform pop-ups, hover tips |
| Windows | `--z-window` 50 | Preferences, the leave-this-song question, count-in, pause, the old ask window |
| Tip on a window | `--z-window-tip` 51 | Preferences' ⓘ tip |

- **Floating look:** every floating box has a 1px dark edge (`--line-float`) and one soft shadow (`--shadow-pop`). The Check batch box keeps its orange edge.
- **Grey-out:** windows grey the app with one dim, `--dim` (black at 55%).

## 20. Tests panel and the Check button (2026-12-18)
- Check is a full-width orange button inside the test box, under its progress bar: "Check next song · <title>  N left". It
  lights ("Checking · Esc to stop") while checking. The corner lightbulb is gone on Tests; elsewhere it shows only while
  checking, as the stop button.
- Test box at the top of the panel, All songs pinned to the bottom.
- On Tests the library gets a Scan column (after Song): 4 thin lines, Bar 1 · Intro · Parts · Drums, green = Scan right,
  orange = Scan missed, grey = not scored; empty for songs not set yet. Sorts most-right first.
- While checking, the song's steps are one plain line each ("3 of 10 right", "done", "now", "to check", "no stem", same
  words as the Results view); the one-box-per-marker detail lives only in Results. The run's 5 score boxes (Beats, Bar 1, Intro, Parts, Drums) hide while checking.

### 20b. Tests redesign (Andy 02:29-03:05 Dec 18, "concise and large")
- Panel: test name (small caps, ▾; click opens the Scan page; replaced by §28) · big "2 of 36" (56px) + "songs done" · progress bar ·
  "Scan right so far" with 4 bar rows (Bar 1 · Intro · Parts · Drums, 15px) · Check (40px) under them. No All songs row,
  no earlier runs, no Scores button on the panel. While checking: steps on top, then name · "2 of 36 songs done" · bar · Check.
- Scan page (gone Dec 20, see §28) (bottom right, where Scores opened; Esc / Close): left, one row per score (Bar 1, Intro, Parts, Drums, Next
  part, Tempo, Fills) with this test next to all songs and the trend line, then Lanes; right, Tests (click one to show it,
  "+ Make the next test" once the open one is finished), What Scan learned (no Learn now), songs learned from, Fix songs.

## 24. Names for messages (2026-12-18)

Andy: the dark note over the waveform about the open song (toast() in core.js) is called a **waveform pop-up**. App-wide messages sit in the **status line** (the footer). Notes Andy writes on a song no longer exist.

## 25. Check's questions live in the left panel (2026-12-18)

- **The part's rule under its names** (Andy 07:25 UTC Dec 29, "remind me what the rules are for each section"): Check's Parts question shows one short rule for the part's name (`.brule`, --fs-body, --grey-350, always three lines tall so Next stays put). When this part looks off its rule, a sentence saying why comes first in --needs-soft. The rules live in app/parttypes.py; hovering a name's button shows its rule too. A review round can ask only his parts (`asks: "parts"`): one step row, "Your parts", and a change saves the parts and nothing else. The grid can be fixed there too (Andy 18:28 UTC Dec 29): the tempo box and Warp keep full strength, a change of tempo, Bar 1 or a warp marker keeps every part on the same spot in the music, and the last Enter then saves the grid with the parts (a set song stays set).
- **A highlight is what gets named** (Andy 20:08 UTC Dec 29): in Check, right-click on a highlight lists the section names under the highlight's bars, and only that stretch changes; a number pressed straight after corrects the same stretch. Beside the highlight, the menu is the part's own, as before.
- **All parts are open at once** (Andy 20:14 UTC Dec 29, "changed or added in any order, all together not serial"): in a parts round the question follows him. Clicking a part asks about that part; clicking the waveform asks "Start a part at bar X?"; a highlight asks "Name bars X to Y". "Song done" (⌘Enter, the one orange button) finishes the song at any moment; "Next part" (Enter) goes to the next part he hasn't been on and only finishes the song once none is left. His own named parts are never removed by naming another one: Intro still opens the song and Outro still ends it, so an Intro in the middle is refused with a note. Which parts he has been on is kept with his place in the round.
- **The question box sits under the step it asks** (Andy 16:24, card, thread "Move the pop-up questions into the Tests panel"): while checking, the box (question, choice buttons, Next, Skip song) opens inside the left panel right under the "now" row of This song (Beats, Bar 1, Parts…). The rows below move down. It no longer floats over the song list or the waveform; it falls back to floating only when the panel has no steps list.
- **The "Next: … Continue / Stay" box takes the Checking button's place** in the test box, and the panel scrolls to show it. While checking, the left panel scrolls rather than cutting anything off.
- Both are part of the panel, not boxes (Andy 16:35 "make them look like part of the panel"): no edge, no own background, no shadow. The question reads as the open part of its step row (indented to the step name, one row line under it); the Continue line sits in the test box with a full-width orange Continue like the Checking button, Stay grey beside it.
- **Balance while checking** (Andy 16:36 "check for balance and hierarchy"): the question's Next is the one orange thing, so the Checking button goes quiet grey (bulb stays orange) and the question dims while the Continue line asks. The test's "what it's for" text hides while checking (shown outside Check). Nothing in the scrolling panel squashes.
- **Whole test on top, this song at the bottom** (Andy 16:46): while checking on Tests the panel starts with the test (name, N of M, bar, Checking or the Continue line) and the song block (title, steps, the question under its step) sits at the panel's bottom, above a thin row line.
- **Fits the MacBook Pro panel** (Andy 16:58: test on real sizes, about 1512x820 window, left panel ~340px while checking): steps Check won't ask aren't listed (warp first: Beats + Bar 1 on test songs), Checking and Continue are 28px, and the song block drops its "This song" caps (the song name says it).

### 20c. Score bar details (Andy 20:00 Dec 18)
- Each score bar (Bar 1, Intro, Parts, Drums) on the Lab tab is a button. It opens "how Scan finds it" in the same left panel, in place of the bars,
  with a ‹ Back arrow on top. Order: title + this test's score · "Needs" · What Scan has learned (real lessons for that step, or "nothing learned yet")
  · How Scan decides, in order (numbered steps; a yellow "learns" tag marks the ones that learn from your set songs). The panel scrolls when it is longer than the room.
## Draft moves and the "Keep your moves" question (Andy, Dec 18 2026)
Bar 1 moves, markers and auto markers are a draft: they show as they will look but nothing is confirmed until Next song / Set. Leaving a song (or Esc in Check) with moves opens `#leaveask`: three click-only cards, `Keep my moves` (orange, `--needs`), `Throw away`, `Keep editing` (grey, `--btn`). Enter and Esc = Keep editing; no key keeps or throws away. After the 1 is dropped, the new 1 gets a white outline for ~2.2 s and a dashed `1 was here` ghost marks the old spot (`.bar1.flash`, `.bar1.ghost`). One ⌘Z undoes the 1 and its auto markers together.
- Size (Andy 20:28 Dec 18, bigger monitor): the page's text scales with the window (clamp(13px, min(.95vw, 1.7vh), 20px), everything else in em), and on windows 1000px or taller the left panel grows to 60% of the window height while a step page is open (the pads shrink). The last line fades while there is more to scroll. Checked at 1512x820, 1920x1080 and 2560x1440.

## 26. One Check, Scan learns when you say (Andy, Dec 18 2026, thread "Simplify how Scan, Check and Teach work")
- The loop is Scan guesses, you Check, Scan learns. The Lab tab has ONE Check block: label "Check", a big count of every song
  to check, one grey line ("2 test songs first, then 4 of yours"), the test's progress bar, one orange "Check next song ·
  name · N left" button. No "Your songs" block. (Dec 20: the test name in the grey line is the test menu, §28.)
- Check walks the open test's songs first, then his own unsure songs in the open folder, always on the Lab tab.
- Every song he hasn't set asks only Beats and Bar 1 (warp first). The last Enter keeps his answers and opens the next
  song; it never Sets. Set stays a hand action (the song strip's Set button).
- "Scan right so far" row: Teach Scan (orange text, "· N new" = checked songs since Scan last learned; grey when none)
  ("Scores and past tests ›" went Dec 20, §28.)
- Library row icon: a yellow tick = Beats and Bar 1 checked, not set (grey bulb = to check, yellow Set icon = set).
- §19's Results view and its Waveform | Results switch are gone: the Lab tab always shows the waveform.

## 27. Warp button (Andy, Dec 19 2026)
**Tap's box** (`#tappop`): the filled button is the one Enter presses. When Scan's beats hold one steady tempo all song and he taps within 3% of it (or of half / double), that exact tempo comes first ("Set to 164 · The song's exact tempo"), then what he tapped, then Keep (Andy, Dec 28). A song that moves gets Set / Keep as before.

A **Warp** toggle sits after Tap in the song strip's tempo group (same `.tb.q` cell; on = yellow words `--lock`, off = grey `--grey-400`, Andy 23:34 Dec 19). Off plays the song as it was recorded; grid, markers and saves are untouched. Remembered in localStorage `stemapp.warpOff`; a regrid ("Regrid from this 1" / "…and drop my markers") turns it back on.

## 28. Scores live on the Lab tab only (Andy, Dec 20 2026, thread "Find what in the app could be unified")
- No Scores page. The Lab tab's "Scan right so far" bars (Beats, Bar 1, Intro, Parts, Drums) are the one place Scan's
  scores show. Each bar has a thin `--grey-300` tick (2x10px) at the last earlier test that scored that step; hover says
  "Last test (name): N%". No tick when no earlier test scored it.
- (Replaced Dec 26, §36 "One Check test": no test menu, no rename; one test, "+ Add 50 more songs".)
- Fix songs (Check keys…, Sort N songs into piles…) are on a folder's right-click menu,
  under Rescan this folder, and work on that folder. Only the ones with songs to fix show; none while a scan runs.

## 29. One smart Rescan (Andy's card, Dec 20 2026, thread "Find what in the app could be unified")
- One way to redo Scan: right-click a folder › "Rescan this folder (N out of date)…". "Update N songs to today's
  Bar 1", Preferences › Scan's "Re-run N unset songs" and Preferences › Library's "Keep finished songs" are gone.
- Out of date = not scanned yet, scanned by an older Scan (before Scan kept its beat guesses, an older `SCAN_VERSION`,
  or Sort into piles found its saved Bar 1 off), or scanned with other Scan settings than its folder has now
  (`scan_sig`). Bump `engine.SCAN_VERSION` when Scan's own rules change.
- One keep-rule for every redo (`engine.keeps`): a song he set, answered, or whose Beats or Bar 1 he checked never changes.
- The pop-up is the dark question box (`#rescanask.waveask`, `.la-box`/`.la-card`, max 520px): "Rescan <folder>?", one
  line per kind with its count (`--grey-300`, counts `--grey-150`), a box "Also redo the N already up to date (slower)",
  a quiet `--text-quiet` 12px line for kept songs + undo, then Rescan N songs (orange, Enter) and Cancel (Esc). It runs
  straight away with the last run's answers (no second Scan pop-up). Undo stays on the folder's right-click menu.

## 30. One way Scan learns (Andy's card, Dec 20 2026, thread "Find what in the app could be unified")
- Teach Scan (Lab tab, "Scan right so far" row) is the only way Scan learns. The old Chords / Drums / Vocals Learn
  buttons are gone (what they kept still shapes the scan); the old "Learning" list with its Undo is gone.
- Under the Teach Scan row, one quiet line for the last lesson (`.tlesson`, `--grey-300`, body size): "Learned today
  10:52: better at <what helped>; moved Bar 1 on 3 songs" (or "nothing better found, nothing changed", or "undone"),
  then a plain underlined Undo (`.tundo`, `--grey-200`) when it changed numbers or songs.
- Each bar's page (click a bar) lists every lesson for that step under "What Scan has learned": Helps / Kept old /
  Making it worse, what it said, how many songs it moved, when; Undo once per lesson.
- Undo asks in the app's dark ask box (`askBox()` in core.js, `#askbox`): the lesson's numbers go back and the songs it
  moved go back, unless he changed them since.


## 31. A new 1 always redraws the grid (Andy's card, Dec 20 2026, thread "Find what in the app could be unified")
- Dropping the ruler's 1, picking guess A/B, taking a Check guess and ⌘⇧←/→ all redraw the grid from the new 1
  (`bar1Regrid()` in edit.js; his hand warp markers stay as hints). Same in Check and outside it.
- ⌥-drag the 1 (and Shift-drag, as in Live) slides the waveform under it: the 1 keeps beat 0, no regrid (Andy 20:56
  Dec 20: "dropping the 1 anywhere regrid but option drag moves the waveform underneath it"). ⌥ pressed during a plain
  drag only turns snapping off; the drop still regrids. ⌥←/→ still nudges only the 1 by 10 ms.
- Auto warp markers follow the Drums stem, and the low end (40-300 Hz) of the Tonal stem wherever the drums are quiet
  (Behind Blue Eyes: 73 bars of intro with no drums). `warp_hits()` in engine.py.
- Right-click the 1 keeps "Regrid from this 1" and "Regrid and drop my markers".

## 32. One Undo list (Andy's card, 17:22 UTC Dec 20)
- The footer always ends with **History** (Dec 23: Undo… and Log became one button, §34). History opens one list above the footer, right-aligned, 440px wide, styled like every pop-up (`--grey-850`, `--line-float`, `--shadow-pop`, `--radius`).
- Top section, when a song is open: its name and "⌘Z steps back". An orange "Not saved yet" row with Revert when there are unsaved changes, then every saved version (You / App / Teach Scan), newest first; the current one says "· now", the others have **Go back**. Clicking a version's words opens it locked to look and listen (the old History pop-up, which is gone, and so is right-click on the song name).
- "Whole app" section: deleted songs, rescans, Teach Scan lessons, racks sent to Live, export renames, Scan resets and Set-all songs sent back to Check, newest first, kept 30 days (40 at most). Undone ones stay, greyed, with "· undone".
- Every Undo and Go back asks first in the dark question box (`askBox`), never a browser dialog. Esc or a click outside closes the list.
- No action shows its own Undo button in the footer any more, and none vanish. Notes don't point to it either (Dec 23): everything you can undo is always in History. The lesson Undo on the Lab tab (§30) stays as a shortcut to the same undo.

## 33. One question box, no browser boxes (Andy's card, 17:45 UTC Dec 20: "All of them")
- Every yes/no question uses the dark box (`askBox(q, yes, yesSub, sub)` in core.js): the question in words, an orange card for the action (Enter) and Cancel (Esc). Name the action on the orange card ("Delete", "Rescan", "No beat"), never "OK". Extra detail goes in `sub`, which keeps line breaks.
- Typing a value (a chord, a preset's name) uses `typeBox(q, value, yes, hint)`: the same box with one text line, the old value selected. Enter gives the words back, Esc or a blank line gives nothing.
- Never `confirm()`, `prompt()` or `alert()`: the grey "localhost says" box breaks the look, and the Push can't answer it. tools/ui_smoke/popups.test.js fails if one comes back.
- Where an action can be taken back, the question ends "Undo… (bottom right) …" (§32).

## 25. One Settings window (2026-12-23)
Andy's grill (thread "Unify the app's settings into one menu"). Replaces section 22's page list.
- **One window, "Settings" (⌘,)**, opened from ⋯ › Settings… or a "Settings › <page>" link. It opens on the page for the tab on screen (Downloads, Library, Exports).
- **Pages in the order songs travel**, no numbers. App: **General** (Scroll speed; "Runs by itself": File downloads, Split and scan new songs; "Speed": Songs at once, Split as songs land). Process: **Downloads** (Downloading + Completed folders; Filing: Fake FLAC check, Genres, Look up years on Discogs/Deezer, Discogs key; Renaming), **Library** (Music Stems folder, Watched folder), **Scan** (this folder's preset), **Exports** (Racks folder, Live tags, Missing part; Clips, this folder's preset, under a divider).
- **⋯ menu** keeps only actions: Refresh folders, Settings…. (Lab moved into the health pop-up, §36, Dec 24.)
- **On/Off** are Live-style two-button switches (`.seg`), the lit one is the setting.
- **Every page is 760px wide.**
- **Renaming blocks:** one-line rows of blocks in a dark box (`--grey-900`), drag a block onto another to move it, × on hover takes it out, "+ Block" chips (dashed) under the box add one back. Folders always end in the song's own folder (grey, fixed). Under each row an "EXAMPLE" caption (10px caps) with a wave or folder icon shows Al Green's Love and Happiness as it would be filed. No left edge bar. Applies to new downloads only.
- **Folder preset sections** start with "<Section> for this folder: <name>" and "uses [preset]" with Save as… / Delete / Use for …. Under Exports they sit below a 1px `--grey-500` divider.
- The yellow Exports arrow shows the rack settings, then asks "Send N set songs to Live?" (Cancel / Send).
- Pad layout buttons moved to the pads' right-click menu.

## 34. One song list: Downloads, Library, Exports (Andy's grills, Dec 23 + Dec 24 2026)

Dec 24 (thread "Design a look for Ableton tag values", replaces the Dec 23 own blocks and shade). Pictures:
`app-mockups/tag-look-2026-12-24/` in the project files. Code: `app/ui/songlist.js`.
- **The same columns on every tab; the tabs only filter:** Status | ▶ | Song · Artist | BPM · Key · Chords · Genre ·
  Drums · Time | Date Modified. No Era, Vocals, Progress, Quality, Soulseek folder, Rack name or Live tags columns (Era
  stays a Live tag; Vocals and Instruments are on hover of the song).
- **Placement:** Status pinned left (11.5px, `--text-quiet`), Song · Artist right after it (title `--grey-0` weight 500,
  artist quiet), the tag block centred on the list (the song column is `max(200px, 50% − left columns − half the tag
  block)`), Date Modified pinned right (quiet, right aligned). Same grey for every row, no shaded block.
- **Status words:** Library Not scanned / Old scan / Ready / Set / Exporting / Exported / Problem. Old scan = an
  older Scan (or other Scan settings, or the old Beat This) heard it; the orange Scan button redoes it with the new
  songs ("Scan 12 songs · 4 old", or "Rescan 4 songs"), backed up first, undo in History (Andy's card Dec 24 17:15:
  Rescan's home now that the folder list is gone). Downloads say the step: Downloading, Waiting in
  line, Splitting, Filed in R&B, Split · scanning next; orange (`--needs`) "Not lossless" and "Needs a genre". Quality,
  Soulseek folder and where it sits are on hover of the Status. Date Modified is the last thing that happened
  (downloaded, filed, scanned, set, exported); hover says which.
- **Exports** = the set songs (Set > Exporting > Exported). Every set song shows there by itself; the orange Export
  button (it asks first) is the ONE way to send songs to Live (Andy's card Dec 24 17:15: no right-click Send to Export,
  no dropping songs on the Exports tab).
- **The ▶** is always there in `--grey-400`, no circle; the row under the mouse lights it (`--grey-600` circle, white
  ▶); the song that is playing shows a white circle with a dark pause sign. Downloads still downloading have none.
- **The search box sits dead centre of the window** (Andy, Dec 24), 380px wide, with no line between it and the tabs.
- No status buttons. Lists run in process order (earliest step on top, Problem last); each click on the Status heading
  brings the next status to the top. Every other heading sorts on click; heading edges drag to resize (saved as `colW2`).
- A Completed or Processing download opens below for plain playback only: minutes:seconds ruler, play/stop, no grid,
  parts, key, tempo or Set, nothing saved. The pads always start closed on Downloads.

### Live tags look like tags
Anything that ends up a Live tag is a small grey box: `--tag-bg` (`--grey-700`), `--radius`, 3px 6px padding, 12px
type; on the picked row `--picked-box` with `--picked-ink`. A coloured 1.5px inner edge (`--tag-edge`) only where the
colour means something:

| column | look |
|---|---|
| BPM | plain box |
| Key | edge `--key-major` #97c3fa (blue) or `--key-minor` #eb4a41 (red); hover lists key changes |
| Chords | one box per part with its own loop, edge = that part's `--part-*` colour; chord names (A♯m F♯ G♯), hover = part and numbers (Chorus: 1-♭6-♭7) |
| Genre | edge `--genre-*`, soft colours from THE ABLETON COLOR PALETTE's 4th row: R&B #baa0bc, Pop #8ba4bf, Hip Hop #beba74, Electronic #94c0ba, Rock #be948d, World #88af5a, Garage #a296b3 |
| Drums | plain box |
| Time | plain words, no box |

- **♯ and ♭ are real music signs** drawn in Bravura Text (SIL OFL, `ui/bravura-text.woff2`, `.sg`), because DM Sans has
  none. Only the drawing changes: stored keys, file names and Live tags keep `#` and `b`, and typing either finds the
  song (Bbm finds A#m, `keyFold`).
- Live gets both `Chords|1-b6-b7` and `Chord names|A#m F# G#` for every part loop (`engine.chord_tags`).
- **A checklist in the Lab** (Andy Dec 30: "make these into a checklist in the lab with what to look for in a column"): a
  round made with a text per song (`testruns.review_run(look=)`) lists only ☐ | ▶ | Song · Artist | What to look for; the
  other columns come back with the next round. The tick is a 16px box in a 24px target, saves at once and never changes
  the song; checking the song in Check ticks it too. Check shows the song's text whole under the round's name (`.tlook`).

## 34. The footer (Andy's grill, Dec 23 2026, thread "Make the footer easier to read")
Like Live's status bar. Pictures: `app-mockups/footer-2026-12-23/` in the project files.
- **Left:** the busy sign ("Loading songs…") then short notes, split by a thin line. Every note fades (8 s, or its own time); a finished run's line ("6 songs scanned") shows once as a note and fades. Nothing lingers.
- **Centre:** what is running, pinned while it runs: "Scanning 3 of 6 · Getting Older" or "Checking 3 of 36 · AI tools test", the thin orange fill bar under it, and a thin grey ✕ (Lucide x, no box, brighter on hover) to stop a Scan (`shell.js stripHtml`).
- **Right, never moving:** **History**. (The amber ⚠ N problems button is gone, Andy's card 20:29 Dec 24: the health
  slide-out's Needs you, §36, is the one problems list.)
  - History = the old Undo list plus what the app did, one list newest first: the open song's versions on top (Go back), then "Whole app": undo rows (Undo) mixed with scan started / songs scanned / songs that went wrong (amber) in plain words. **Full log…** at the bottom shows the computer's raw lines (Esc hides them).
- **Words** (`tray.js logProblem / logHeadline`, every `status()` call):
  - Working now: "Scanning 3 of 6 · song", "Loading songs…" ("…" only on busy signs).
  - Finished: number first, past tense: "6 songs scanned", "2 songs moved to the Trash", "3 racks sent to Live".
  - Can't: "Can't rescan · pause the scan first".
  - A song's problem: "Here Today · no beat grid". Song names never carry the tempo/key or the file ending.
  - "·" splits the main words from the extra ones. No full stops, no quotes, no "(bottom right)", no undo hints.

## 35. The main button (Andy's grill, Dec 24 2026, thread "Design a main button for each tab")
One orange button (`#rpgo`, app/ui/maingo.js) at the top right of the top bar, just left of ⋯, on every tab. It names the
next step for that tab's songs with a count, and the count goes down as songs move on:
- Downloads: "Split and scan N songs" (filed songs; songs that need Andy, Needs a genre / Not lossless, are left out).
- Library: "Scan N songs" while any song waits for Scan, then "Check N songs" (top of the list down, in the shown sort).
  While checking: orange "Stop checking · 2 of 5" (Esc works too).
- Exports: "Export N songs", then a small "Export N songs to Live?" Cancel / Export box under the button.
- Lab: "Check next test song".
- Picked songs: the button does only those ("Check 2 picked songs").
- Busy or nothing to do: grey (disabled) with words: "Scanning 2 of 3…", "Nothing to split", "Nothing to export".
- No keyboard key. One orange button per screen: the old corner lightbulb, the Export arrow, the Exports bottom strip and
  the Lab test box's Check button are gone.

## 36. The library health button (Andy's grill, Dec 24 2026, thread "Design an overview button with a slide-out")
A percent (`#hlbtn`, app/ui/health.js, numbers from app/health.py) at the top right, just left of the orange main button.
Pictures: `app-mockups/overview-2026-12-24/` in the project files.
- **The percent** (green, `--ring-done`): songs Scan has done with no problem mark, of every song in Music Stems.
- **Orange dot** (`--needs`): something new since he last looked: a job finished, or more problems. Looking clears it
  (`localStorage stemapp.healthSeen`).
- **Rest the mouse on it** (or click / focus it) and the slide-out opens under it at the right edge; it closes a beat
  after the mouse leaves both, or on Esc. Top to bottom, problems first:
  - the big number: "1,240 songs scanned", with "31% of 4,000 songs · no problems" and a green bar under it;
  - **Needs you** (only kinds with songs): every ORANGE status of §37 in orange (Waiting for Split and scan, Filing is
    off, Needs a genre, Not lossless, Not scanned, Old scan, Set, not exported), broken files in rose first (Damaged,
    Couldn't file, Scan couldn't finish, No beat found) (Andy's card 20:28 Dec 24);
  - **Running now**: every job, in the app or not ("Scanning 3 of 12 · song", "Filing Motown", "Cloud scan on Modal"),
    with an orange bar, start time and time left; "Nothing running" when quiet;
  - **Songs by step**: Downloading, Processing, Ready, (Exporting), Exported: the same
    words as the lists' Status column and Status menus (Andy's card Dec 24 17:15, unify idea 3);
  - **Finished**: the last 5 jobs, newest first, with song count and end time; a job that stopped with an error is orange.
- Clicking a count opens its tab with those songs on top (the Status menu's pick).
- **Room and no tip** (Andy's card, Dec 24 20:35 UTC, thread "Find a better place for the Library health button"): it
  stays top right with ~12 px between it and the orange button, and has no black hover tip (it covered the pop-up).
- **The Lab lives in this pop-up** (Andy, Dec 24 20:33-20:38 UTC, same thread). The health view gets a **Lab** button
  (under Needs you: "Lab · 5 to check ›"). Clicking it turns the same pop-up into the Lab: "‹ Library health" on top,
  then Check (songs to check, the test's name menu: switch / rename / make the next), the last lesson, and "Scan right
  so far". A score opens "how Scan finds it" in the pop-up ("‹ Lab" back). Going in also lists the test songs (the Lab
  view: a wide list like the Library, the flask icon shows as a fourth tab while it's open) and the orange button says
  "Check next test song". **Back to Library health leaves the Lab** (and Check, if he is checking) and puts the list back
  where it was. While the Lab is in the pop-up it stays open over its own menus and boxes. The left panel has no Lab block
  any more; ⋯ has no Lab item. §27-§30's "Lab tab" means this pop-up.
- **The Lab is its own tab again** (Andy's card 23:14 UTC Dec 26, same thread as below, "should we just have a lab tab
  button"; replaces the Lab button and "‹ Library health" above). The flask is a **fourth tab, always shown**, after
  Exports (⌘4). Opening it lists the test songs (wide, like the Library; shift-click / ⌘-click picking works as there)
  and opens the Lab box top right, **pinned open** while the tab is on (mouse-away doesn't close it; hovering the %
  button shows the Lab). The box has no Back link; another tab leaves the Lab and closes it. The health pop-up has no
  Lab row.
- **The Lab, simpler** (Andy's card, Dec 26 2026, thread "Move Check into the health slide-out"): "Lab", the test's name
  (its menu, no black tip), a big "26 of 26 checked", "Scan right so far" with ONLY the steps Check has scored (Beats,
  Bar 1 today; Intro/Parts/Drums come back once scored), then one quiet line "Then 4,710 of your songs to check". The
  test name is a plain label (`.tnm`, `--grey-200`).
- **One Check test** (Andy's card 22:58 UTC Dec 26 2026, same thread, "lets simplify this"): every beat test shows as
  ONE test named "Check test" (the server merges them in `testruns._one_test`; test-runs.json keeps each run, and his
  answers are per song, so nothing is lost and it can be undone). The Parts test stays apart (parts are parked) and isn't
  shown. No test menu and no rename. "Make the next test" is a quiet text button at the bottom, **"+ Add 50 more
  songs"** (`.tadd`, `--grey-350`, hover `--grey-0`), which grows the same test. Check walks its unchecked songs, newest
  batch first.
- **Check runs in this pop-up** (Andy's grill, Dec 26 2026, same thread). "Check next test song" opens Check here, top
  right; it **stays open** until he stops or finishes (hover-out, clicks and Esc on the pop-up don't close it; Esc still
  leaves Check as before). The left panel shows no Check (its `#rptop` moves into the pop-up whole, a `#rptophome`
  stand-in keeps the panel's shape), and the song list runs full width (`body.wide` while checking). The box is
  **430 px wide with no song name line and no progress bar** (the song bar has the name), so on his M1 window it ends
  above the waveform even with all 7 tempo picks. Stop or finish: the panel goes home and the pop-up is the Lab again.
  Pictures: `app-mockups/check-in-health-2026-12-26/`.
- Jobs outside the app report into `Stem App/Logs/jobs.json` with `jobs.run(kind, label)` (app/jobs.py): catalog
  filing (tools/catalog_move.py), the cloud scan's Mac steps (tools/cloud_scan/mac.py) and `modal run modal_app.py::listen`.

## 37. One look per status word (Andy's grill, Dec 24 2026, thread "Unify the status words and colours")
Every Status cell on Downloads, Library and Exports is drawn by `songlist.js stCellHtml` (looks in `stLook`).
Pictures: `app-mockups/status-colour-2026-12-24/` in the project files.
- **Orange** (`--needs`, `.st-wait`) = your move; the tab's orange button does it. Downloads: Filed in <genre>, Filing
  is off, Needs a genre, Not lossless. Library: Not scanned, Old scan (Ready stays grey: checking is up to you).
  Exports: Set (not sent to Live yet).
- **Finished** (`.st-done`) = a green icon (`--ring-done`) and no word: ✓ (`check`) for Set in the Library, ↑ (`exp`, the
  Exports tab's icon) for Exported. The word stays for screen readers and search.
- **Busy** (`.st-busy`) = the app at work (Downloading, Waiting in line, Splitting, Exporting): the word fills grey to
  white over the step's usual time (`ST_BUSY_S`) and holds at 95% until it's done, with a soft pulse; reduced motion
  keeps the fill, drops the pulse. No percent number: the app gets no real progress for these yet.
- **Rose** (`--bad`, `.st-bad`) = a broken file: Damaged, Couldn't file, Problem.
- **Everything else** one grey (`--text-quiet`). The words themselves are today's words (Andy 20:13).
- **Hover** (black tip): line 1 says what the song waits on ("Waiting for you: press Split and scan", "Set · finished,
  nothing to do"), then its details (where it's filed, quality, Soulseek folder, dates, tempo and key, what a click does).
- Clicking a status word does nothing (Andy's card 20:26): only the orange button runs steps.
- **Scan wasn't sure** (Andy's card Dec 27 23:22 UTC): a small `?` (`.st-q`, 4px after the word, the word's own grey)
  after Ready on a song where Scan's two listens disagreed on the tempo or the 1 (`engine.unsure_word`, row field
  `unsure`). It asks nothing: never orange, no tab dot. Hover line 2 says why and "Nothing to do unless it sounds
  off". Songs he set or checked never show it. Within a status they sort after the sure ones; typing "unsure" in
  the search box finds them.
- **Tabs:** a 7px orange dot (`.tabdot`) on a tab icon while its list has orange songs (Andy's card 20:24).

## 38. Search chips and Filters (Andy's grill, Dec 25 2026, thread "Make song search robust and extensive", ADR 0096)
All in `app/ui/search.js`; looks in `app.css` "search chips + Filters". Pictures: `app-mockups/search-grill-2026-12-25/`.
- **Chips** (`.lschip`) sit inside the search box before the typing: 20px tall, `--grey-650`, radius `--radius`, group word
  in `--grey-300` then the value in `--grey-0` (keys with ♯ ♭ signs via `musicHtml`), a small ✕. A Not chip is darker
  (`--grey-850`, thin `--grey-600` ring) with the value struck through. The box widens 380 → 560 px while it holds chips
  (`shell.js SEARCH_W_CHIPS`), still centred; chips scroll sideways if they still don't fit.
- **Filters icon** (`#lsf`, Lucide list-filter `ic('filter')`): 22x20 inside the box, left of ✕, grey; lit (`--grey-700`
  square, white icon) while the box is open.
- **Filters box** (`#lsfbox`): one fixed-size box, centred under the search box, 6px gap. `--grey-950`, 1px `--gap` edge,
  4px radius, `--shadow-pop`, `--z-pop`. Rows 26px, 12px side padding, 4px from the edge, radius `--radius` highlight
  bars (hover/current `--grey-700`, picked `--picked` with `--picked-ink`). Left column 178px of groups (picked value in
  `--grey-400` at the right), a 1px `--gap` line, right column 190px x 234px (9 rows) of tags with counts, scrolling inside.
- The same box shows the "#" tag suggestions (`.suggest`, 260px wide, tag left, group · count right).


## 39. UI/UX Pro Max audit picks (Andy, Dec 26 2026: "Do 1-11")

Report: `audits/uiux-pro-max-audit-2026-12-26.md` in the project files.

- **Health %:** green only when nothing needs you; plain light grey while the slide-out lists anything under Needs you. Opened from the keyboard, the slide-out closes when the keyboard moves on. Its headings are `--text-quiet`.
- **Tab key walks the window in screen order:** tabs, top bar, song list, fold + Set, song bar, pads, waveform, footer (`TAB_AREAS` in shell.js). The volume and metronome sliders are not Tab stops; ↑/↓ on their buttons changes the level.
- **Keyboard ring on the search box and waveform** only after Tab (`body.kbd`, cleared by the mouse), so a click or Space never draws it; the waveform's ring sits inside its edge.
- **Downloads and Exports hide a tag column that's empty for every song** in the list, as the Library does.
- **An empty Exports tab** says it once at the top; the rack and waveform below stay blank.
- **24 px** row play buttons, Filters and Set (section 12's rule).
- **A line above "Delete … from everywhere"** in the song right-click menu.
- **Dates** (Andy's card, Dec 26, replacing Dec 24's "never Today / Yesterday"): "Today 5:06 PM", "Yesterday 5:06 PM", "Dec 24 5:06 PM", the year only for another year. One look everywhere (`fmtDate`, `fmtDateCol` in core.js).
- **Bar count says "bars"** (Andy's card, Dec 26): "4 bars", "1.2 of 4 bars", in a 112px cell.

## 40. Pick the closest beat grid (Andy's card, Dec 27 2026)
Songs that other beat finders were run on (BeatNet+, PLPDP; STATE/alt-grids, worked out on the Mac) open Check on
"Which beat grid is closest?". Three thin rows (16 px, 2 px apart, from 4 px) sit over the top of the waveform, one per
finder: Scan in `--grey-150`, BeatNet+ in `--vox`, PLPDP in `--ton`; each beat a thin tick, each 1 a tall 3 px one; the row
in use is lighter with a 3 px bar at its left and a ✓. 1/2/3 or a click on a row uses it (tempo, Bar 1 and Q's warp
redone from it); Enter goes on to the tempo and the rows leave. Code: ui/grids.js, engine.alt_grids.

## 41. Live / Alt cut mark (Andy, Dec 27 2026, thread "Flag live versions and alternate cuts")
A small tag box (`.tg.cut`: 11px, 1px 5px padding, 4px after the name) right after the song's name on all three lists:
**Live** or **Alt cut** when the song's own words say so, **Live?** / **Alt cut?** when it is a guess from its length on
Deezer or from crowd noise; hover says why. Grey, never orange: nothing waits on him and nothing is moved. Right-click a
Library song > "This song is a…" Studio version / Live version / Alternate cut (every picked song at once); his answer
wins and stays with the file. Filters has a Version group. Settings › Downloads › Live and alternate. The step runs before
the file check, for new downloads and in a Scan. Code: app/cuts.py.

## 42. How sure Scan is (Andy's cards, Jan 1 2027, thread "Sort songs by Scan's confidence")
One Library column after the tags, **Sure: Bar 1**, shows one part of Scan at a time as a percent. Its heading opens a menu
of the parts (Tempo + Bar 1, Warp, Key, Sections) and the two directions; picking a part sorts by it, least sure on top. The part is
remembered. Grey `--text-quiet`, under 60% `--grey-0`; never orange, since nothing waits on him. Blank, and last in both
directions: songs he set or checked, and songs Scan kept no number for. Tempo and Bar 1 share one number (the second
listen judges both). The column is hidden in the Lab, Downloads and Exports, and first to go in a narrow window. The
percent is Scan's own feeling, not how often it is right. Sections have a number once the
taught parts AI has heard the song (partsai.how_sure). Parts with no saved number (chords, hits, groove,
vocals, fills) join the menu once they have one. Code: engine.sureness, songlist.js SURE.
