#!/usr/bin/env bash
# UI smoke test: a pretend 6-song library on port 8771, then a headless click-through of Home, Learn and Export.
# Usage: tools/ui_smoke/run.sh [--rebuild]   (needs python3 with the app's deps, node + playwright)
# Window size: the tests use his M1 window, 1440x780 (VW and VH change it); monitor.test.js adds one 2560x1440 check.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; SB="${SB:-/tmp/stemapp-sandbox}"; BASE="$SB.base.tgz"; export SB
PORT=8771
node "$HERE/status.test.js" >/dev/null || { echo "FAIL  song status rules (node tools/ui_smoke/status.test.js)"; exit 1; }
node "$HERE/maingo.unit.js" >/dev/null || { echo "FAIL  main button rules (node tools/ui_smoke/maingo.unit.js)"; exit 1; }
node "$HERE/indexes.unit.js" >/dev/null || { echo "FAIL  search/sort lookups (node tools/ui_smoke/indexes.unit.js)"; exit 1; }
node "$HERE/thin.unit.js" >/dev/null || { echo "FAIL  fewest warp markers (node tools/ui_smoke/thin.unit.js)"; exit 1; }
node "$HERE/qcount.unit.js" >/dev/null || { echo "FAIL  Q keeps the count (node tools/ui_smoke/qcount.unit.js)"; exit 1; }
node "$HERE/startgrid.unit.js" >/dev/null || { echo "FAIL  the grid a new song opens with (node tools/ui_smoke/startgrid.unit.js)"; exit 1; }
if [ "${1:-}" = "--rebuild" ] || [ ! -f "$BASE" ]; then rm -rf "$SB"; mkdir -p "$SB"; python3 "$HERE/make_sandbox.py" >/dev/null || exit 1; tar czf "$BASE" -C "$(dirname "$SB")" "$(basename "$SB")"; fi
pkill -f sandbox_server.py 2>/dev/null; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/smoke.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}"; rc=$?
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # a fresh library for the bar editor checks
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/bars.test.js" "http://localhost:$PORT/" || rc=1
node "$HERE/click.test.js" "http://localhost:$PORT/" || rc=1
node "$HERE/scores.test.js" "http://localhost:$PORT/" || rc=1  # scores on the Lab tab only (Andy 2026-12-20)
node "$HERE/xpsettings.test.js" "http://localhost:$PORT/" || rc=1  # Export tab settings = the app-wide settings (Andy Dec 24)
node "$HERE/rescan.test.js" "http://localhost:$PORT/" || rc=1  # one smart Rescan (Andy 2026-12-20)
node "$HERE/teach.test.js" "http://localhost:$PORT/" || rc=1  # one way Scan learns (Andy 2026-12-20)
node "$HERE/bar1one.test.js" "http://localhost:$PORT/" || rc=1  # a new 1 always redraws the grid (Andy 2026-12-20)
node "$HERE/delwarp.test.js" "http://localhost:$PORT/" || rc=1  # right-click a warp marker > delete all (Andy Dec 24)
node "$HERE/delall.test.js" "http://localhost:$PORT/" || rc=1  # delete all warp markers keeps Bar 1 and the tempo (Andy Dec 27)
node "$HERE/stutter.test.js" "http://localhost:$PORT/" || rc=1  # the list poll never freezes the play line (Andy Dec 27)
node "$HERE/handoff.test.js" "http://localhost:$PORT/" || rc=1  # Play moves onto the whole warped copy without starting again (Andy Dec 27)
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # Check by hand needs songs nobody checked yet
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/scandone.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # test songs open with Scan's work done (Andy 2026-12-21)
node "$HERE/thin.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # Q and Regrid use only the warp markers needed (Andy 2026-12-26)
node "$HERE/setparts.test.js" "http://localhost:$PORT/" || rc=1  # a Set song's parts stay on their audio on a grid change (Dec 29)
node "$HERE/setregrid.test.js" "http://localhost:$PORT/" || rc=1  # Q, Warp and Regrid on a Set song use Q's rules (Andy Dec 30)
node "$HERE/pastend.test.js" "http://localhost:$PORT/" || rc=1  # old parts past the end of the song never refuse an Outro (Andy Dec 30)
node "$HERE/hand.test.js" "http://localhost:$PORT/" || rc=1  # warp a song by hand, tempo from his markers (Andy 2026-12-20)
node "$HERE/nudge.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # drag the tempo box 1 BPM at a time, Bar 1 held (Andy 2026-12-24)
node "$HERE/allright.test.js" "http://localhost:$PORT/" || rc=1  # Cmd+Enter = Scan right on the rest of a test song (Andy Dec 24)
node "$HERE/undo.test.js" "http://localhost:$PORT/" || rc=1  # one Undo list in the footer (Andy 2026-12-20)
node "$HERE/footer.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # the footer: notes left, progress centre, History right, no ⚠ (Andy 2026-12-23/24)
node "$HERE/busy.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # one busy sign while the app loads or works (Andy 2026-12-20)
node "$HERE/moving.test.js" "http://localhost:$PORT/" || rc=1  # quick moves: kept folder list, arrows, hover-ready rows (Andy 2026-12-22)
node "$HERE/playrow.test.js" "http://localhost:$PORT/" || rc=1  # one player: a row plays at once, the waveform takes over (Andy 2026-12-24)
node "$HERE/outline.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # the whole outline at once while a song unpacks (Andy 2026-12-24)
node "$HERE/stuck.test.js" "http://localhost:$PORT/" || rc=1  # the last song never plays on into the next one (Andy 2026-12-24)
node "$HERE/popups.test.js" "http://localhost:$PORT/" || rc=1  # every question in the dark box, no old words (Andy 2026-12-20)
node "$HERE/tips.test.js" "http://localhost:$PORT/" || rc=1  # one black hover box, name then actions (Andy 2026-12-24)
node "$HERE/libscroll.test.js" "http://localhost:$PORT/" || rc=1  # the Library scrolls smoothly to the bottom (Andy 2026-12-24)
node "$HERE/libload.test.js" "http://localhost:$PORT/" || rc=1  # the Library never sits empty after a failed read (Andy 2026-12-24)
node "$HERE/tags.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # one song list, Live-tag boxes (Andy 2026-12-24)
node "$HERE/search.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # search box dead centre of the window (Andy 2026-12-24)
node "$HERE/sure.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # how sure Scan is, one part at a time (Andy 2027-01-01)
node "$HERE/searchchips.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # search chips + Filters (Andy 2026-12-25, ADR 0096)
node "$HERE/settings.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # settings by pipeline step (Andy 2026-12-24)
node "$HERE/fold.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # fold the pads, waveform full width (Andy 2026-12-21)
node "$HERE/title.test.js" "http://localhost:$PORT/" || rc=1  # header song name like a Library row (Andy 2026-12-24)
node "$HERE/songtags.test.js" "http://localhost:$PORT/" || rc=1  # Tags pop-up: instruments, vocals, mood (Andy 2026-12-24)
node "$HERE/cuts.test.js" "http://localhost:$PORT/" || rc=1  # Live / Alt cut marks (Andy 2026-12-27)
node "$HERE/optimistic.test.js" "http://localhost:$PORT/" || rc=1  # toggles and saves show at once, put back if the save fails (Andy 2026-12-25)
node "$HERE/monitor.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # the one big-monitor shot (Andy 2026-12-18)
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # a Parts test on SongFormer's parts (Andy 2026-12-22)
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
( export STEMAPP_STATE="$SB/state" STEMAPP_PORT=$PORT; python3 "$HERE/seed_parts.py" >/dev/null ) && node "$HERE/parts.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # songs Scan only listened to: no warp yet (Dec 21)
( export SANDBOX_NO_ASD=1 STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/scandone.test.js" "http://localhost:$PORT/" || rc=1  # a song with no warp still gets its 1 and Q's warp
node "$HERE/runwarp.test.js" "http://localhost:$PORT/" || rc=1  # the library run's Bar 1 and markers show, nothing saved until Set (Dec 28)
( export STEMAPP_STATE="$SB/state"; python3 "$HERE/seed_segments.py" ) && node "$HERE/scanparts.test.js" "http://localhost:$PORT/" "$SB/nb" "${SHOTS:-$SB/shots}" || rc=1  # its parts show too, nothing saved (Dec 28)
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # a round that asks Beats, Bar 1 and Parts (Dec 28)
( export STEMAPP_STATE="$SB/state" STEMAPP_ROOT="$SB/Music Stems" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb"; python3 "$HERE/seed_partsround.py" >/dev/null ) || rc=1
( export SANDBOX_NO_ASD=1 ASDTOOL="$HERE/fake_asdtool.py" STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/partsround.test.js" "http://localhost:$PORT/" "$SB/nb" "${SHOTS:-$SB/shots}" || rc=1
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # a Chords test: only the chords, part by part (Andy Dec 29)
( export STEMAPP_STATE="$SB/state" STEMAPP_ROOT="$SB/Music Stems" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb"; python3 "$HERE/seed_chords.py" >/dev/null ) || rc=1
( export SANDBOX_CHORDS=1 STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/chords.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
node "$HERE/chordbox.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
node "$HERE/split.test.js" "http://localhost:$PORT/" || rc=1
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # his own parts checked again, nothing else asked (Andy Dec 29)
( export STEMAPP_STATE="$SB/state" STEMAPP_ROOT="$SB/Music Stems" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb"; python3 "$HERE/seed_partsagain.py" "$SB" >/dev/null ) || rc=1
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/highlight.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # naming a highlight in Check changes only the highlight; saves nothing (Andy Dec 29)
node "$HERE/partsagain.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
( export STEMAPP_STATE="$SB/state" STEMAPP_ROOT="$SB/Music Stems" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb"; python3 "$HERE/seed_partsagain.py" "$SB" >/dev/null ) || rc=1
node "$HERE/partsopen.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # every part open at once, Song done at any moment (Andy Dec 29)
( export STEMAPP_STATE="$SB/state" STEMAPP_ROOT="$SB/Music Stems" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb"; python3 "$HERE/seed_lookrun.py" >/dev/null ) || rc=1
node "$HERE/lookrun.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # a checklist in the Lab: tick + What to look for (Andy Dec 30)
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # pick the closest beat grid in Check (Andy Dec 27)
python3 "$HERE/seed_grids.py" "$SB" || rc=1
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/grids.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # Scan's quiet "not sure" mark (Andy Dec 27)
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT
  python3 "$HERE/seed_unsure.py" >/dev/null || exit 1
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done
node "$HERE/unsure.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
node "$HERE/hitsfar.test.js" "http://localhost:$PORT/" || rc=1  # hit marks from the bars view on when a song has no drums (Andy Dec 28)
pkill -f sandbox_server.py; sleep 0.5; rm -rf "$SB"; tar xzf "$BASE" -C "$(dirname "$SB")"  # Downloads | Library | Exports (Andy Dec 23)
python3 "$HERE/seed_downloads.py" "$SB" || rc=1
( export STEMAPP_ROOT="$SB/Music Stems" STEMAPP_STATE="$SB/state" STEMAPP_HOME="$SB/Stem App" STEMAPP_NOTEBOOKS="$SB/nb" STEMAPP_SINGERS=off STEMAPP_PORT=$PORT STEMAPP_FILING_OFFLINE=1 STEMAPP_NO_AUTOSCAN=1
  cd "$HERE/../../app" && exec python3 "$HERE/sandbox_server.py" > "$SB/server.log" 2>&1 ) &
for i in $(seq 40); do curl -s -o /dev/null "localhost:$PORT/" && break; sleep 0.5; done; sleep 3
node "$HERE/health.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # first, while a Downloads song still needs a genre: the library health button (Andy 2026-12-24)
node "$HERE/checkpop.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # Check runs in the health pop-up, the Lab simpler (Andy 2026-12-26)
node "$HERE/downloads.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1
node "$HERE/range.test.js" "http://localhost:$PORT/" || rc=1  # shift-click picks a range, count in the footer (Andy Dec 26)
node "$HERE/maingo.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # the main button, top right on every tab (Andy 2026-12-24)
node "$HERE/statuslook.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # one look per status word, tab dots, Needs you (Andy 2026-12-24; sets a song, so last here)
node "$HERE/proaudit.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # UI/UX Pro Max audit picks (Andy Dec 26)
node "$HERE/bugscan.test.js" "http://localhost:$PORT/" "${SHOTS:-$SB/shots}" || rc=1  # bug scan Dec 24 evening: name click, hints, a big Rescan asks first
pkill -f sandbox_server.py; exit $rc
