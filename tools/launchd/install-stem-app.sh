#!/bin/bash
# Fix 1 (Andy 2026-12-11): keep the stem app on :8770 running. launchd starts it at login and restarts it if it
# crashes; the app then puts songs left mid-run back to waiting and picks up an unfinished run by itself.
# Usage: tools/launchd/install-stem-app.sh          (install + start)
#        tools/launchd/install-stem-app.sh --remove (stop + remove)
set -euo pipefail
LABEL=com.kinetichouse.stem-app
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
APP="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${STEMAPP_PYTHON:-$(cd "$APP/../warp" && pwd)/.venv/bin/python}"
LOGDIR="$HOME/Documents/Stem Extractor/state/app"
if [ "${1:-}" = "--remove" ]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$PLIST"; echo "removed $LABEL"; exit 0
fi
[ -x "$PY" ] || { echo "python not found: $PY"; exit 1; }
if lsof -nP -iTCP:8770 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "something is already listening on :8770 - stop that app first (only when no run is going)"; exit 1
fi
mkdir -p "$HOME/Library/LaunchAgents" "$LOGDIR"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$PY</string><string>$APP/app/server.py</string></array>
  <key>WorkingDirectory</key><string>$APP</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
  <key>StandardOutPath</key><string>$LOGDIR/server.log</string>
  <key>StandardErrorPath</key><string>$LOGDIR/server.log</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "installed $LABEL -> http://localhost:8770"
