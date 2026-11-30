#!/bin/bash
# Starts LeagueIQ in a Terminal window when the League client is running.
# Installed as a LaunchAgent; safe to run manually with LEAGUEIQ_ONCE=1.

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PATTERN="${LEAGUEIQ_PROCESS_PATTERN:-LeagueClient}"
COOLDOWN_FILE="${TMPDIR:-/tmp}/leagueiq-autostart-last"
COOLDOWN_SECONDS=300

UV_BIN="$(command -v uv)"
for candidate in /opt/homebrew/bin/uv /usr/local/bin/uv "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv"; do
    if [ -z "$UV_BIN" ] && [ -x "$candidate" ]; then
        UV_BIN="$candidate"
    fi
done
if [ -z "$UV_BIN" ]; then
    echo "$(date '+%H:%M:%S') uv not found; not starting LeagueIQ"
    exit 1
fi

client_running() {
    pgrep -f "$PATTERN" > /dev/null
}

leagueiq_running() {
    pgrep -f "leagueiq both" > /dev/null || pgrep -f "leagueiq watch" > /dev/null
}

launch_leagueiq() {
    osascript -e "tell application \"Terminal\" to do script \"cd '$REPO_DIR' && '$UV_BIN' run leagueiq both\""
}

check_once() {
    if client_running && ! leagueiq_running; then
        now=$(date +%s)
        last=$(cat "$COOLDOWN_FILE" 2>/dev/null || echo 0)
        if (( now - last > COOLDOWN_SECONDS )); then
            date +%s > "$COOLDOWN_FILE"
            echo "$(date '+%H:%M:%S') League detected, starting LeagueIQ"
            launch_leagueiq
        fi
    fi
}

if [ "${LEAGUEIQ_ONCE:-0}" = "1" ]; then
    check_once
else
    while true; do
        check_once
        sleep 30
    done
fi
