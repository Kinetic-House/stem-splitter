#!/bin/bash
# A separate DEV build of the stem app (Andy 2026-12-12), so new work can be tried while the real app (:8770) runs.
# - its own code checkout:  ~/Documents/Stem Extractor Dev   (git pull there to update; restart freely)
# - its own state:          ~/Documents/Stem Extractor/state/app-dev
# - its own song folder:    /Volumes/Andy 4TB/Music Stems Dev (copies only; the real library is never opened)
# - port 8780:              http://localhost:8780
# Usage: tools/dev-app.sh [start|stop|restart|update]
set -euo pipefail
DEV="$HOME/Documents/Stem Extractor Dev"
MAIN="$HOME/Documents/Stem Extractor"
PY="${STEMAPP_PYTHON:-$MAIN/warp/.venv/bin/python}"
export STEMAPP_PORT=8780 STEMAPP_STATE="$MAIN/state/app-dev" STEMAPP_ROOT="/Volumes/Andy 4TB/Music Stems Dev"
LOG="$STEMAPP_STATE/server.log"; PIDF="$STEMAPP_STATE/server.pid"
mkdir -p "$STEMAPP_STATE" "$STEMAPP_ROOT"
stop() {
  if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then kill "$(cat "$PIDF")"; fi
  rm -f "$PIDF"
  # whatever still holds the dev port is an old dev server (the pid file used to be off by one)
  for p in $(lsof -ti tcp:8780 -sTCP:LISTEN 2>/dev/null || true); do kill "$p" 2>/dev/null || true; done
  for _ in 1 2 3 4 5 6 7 8 9 10; do lsof -ti tcp:8780 -sTCP:LISTEN >/dev/null 2>&1 || return 0; sleep 0.5; done
  echo "port 8780 still busy"; exit 1
}
start() {
  if [ ! -d "$DEV/.git" ]; then
    git clone -q "$(git -C "$MAIN" remote get-url origin)" "$DEV"
    git -C "$DEV" checkout -q "$(git -C "$MAIN" rev-parse --abbrev-ref HEAD)"
  fi
  # git-ignored build outputs (asdtool and AbleKit) come from the main install
  for d in tools/asdtool/bin vendor/AbleKit/src/AbleKit/bin; do
    [ -d "$DEV/$d" ] || { [ -d "$MAIN/$d" ] && mkdir -p "$DEV/$(dirname "$d")" && cp -R "$MAIN/$d" "$DEV/$d"; } || true
  done
  [ -x "$PY" ] || { echo "python not found: $PY"; exit 1; }
  stop
  (cd "$DEV" && exec nohup "$PY" app/server.py >>"$LOG" 2>&1) & echo $! >"$PIDF"
  sleep 2
  kill -0 "$(cat "$PIDF")" 2>/dev/null || { echo "dev app didn't start; see $LOG"; tail -5 "$LOG"; exit 1; }
  echo "dev app -> http://localhost:8780 (pid $(cat "$PIDF"), songs in $STEMAPP_ROOT)"
}
case "${1:-start}" in
  start) start ;; stop) stop; echo stopped ;; restart) start ;;
  update) git -C "$DEV" pull -q && start ;;
  *) echo "usage: $0 [start|stop|restart|update]"; exit 1 ;;
esac
