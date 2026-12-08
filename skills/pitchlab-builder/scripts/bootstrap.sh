#!/usr/bin/env bash
# Non-interactive scaffold for a PitchLab SAR demo app.
# Usage: bootstrap.sh <target-dir> <COMPANY_UPPER> "<App Title>" "<one-line description>"
# Never prompts: stdin is closed, CI=1, every step has a hard timeout and a no-output watchdog.
set -euo pipefail

TARGET="$1"; COMPANY="$2"; TITLE="$3"; DESC="${4:-Demo application}"
SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TEMPLATE="$SKILL_DIR/templates/sar-app"
SLUG="$(echo "$COMPANY" | tr '[:upper:]_' '[:lower:]-')-demo"
LOG_DIR="$TARGET/.build-logs"
export CI=1 npm_config_yes=true npm_config_fund=false npm_config_audit=false NEXT_TELEMETRY_DISABLED=1

# run_step <name> <max_seconds> <idle_seconds> <cmd...>
# Kills the command if it exceeds max_seconds, or produces no output for idle_seconds
# (the usual sign it is waiting on a hidden prompt). Prints the log tail on failure.
run_step() {
  local name="$1" max="$2" idle="$3"; shift 3
  local log="$LOG_DIR/$name.log"
  echo "[bootstrap] $name: starting (timeout ${max}s, idle ${idle}s)"
  ( "$@" < /dev/null > "$log" 2>&1 ) &
  local pid=$! start=$SECONDS last_size=0 last_change=$SECONDS
  while kill -0 "$pid" 2>/dev/null; do
    sleep 5
    local size; size=$(wc -c < "$log" 2>/dev/null || echo 0)
    if [ "$size" != "$last_size" ]; then last_size=$size; last_change=$SECONDS; fi
    if (( SECONDS - start > max )) || (( SECONDS - last_change > idle )); then
      kill "$pid" 2>/dev/null || true; sleep 1; kill -9 "$pid" 2>/dev/null || true
      echo "[bootstrap] $name: STOPPED after $((SECONDS - start))s (timeout or no output). Last lines:"
      tail -20 "$log"
      return 124
    fi
  done
  if wait "$pid"; then
    echo "[bootstrap] $name: done in $((SECONDS - start))s"
  else
    echo "[bootstrap] $name: FAILED. Last lines:"; tail -20 "$log"; return 1
  fi
}

if [ -e "$TARGET/package.json" ]; then
  echo "[bootstrap] $TARGET already scaffolded - skipping copy (resume)"
else
  mkdir -p "$TARGET"
  cp -R "$TEMPLATE/." "$TARGET/"
  # Escape sed replacement metacharacters (& | \) so titles like "Quality & Operations" survive.
  esc() { printf '%s' "$1" | sed -e 's/[\\&|]/\\&/g'; }
  E_TITLE="$(esc "$TITLE")"; E_DESC="$(esc "$DESC")"
  find "$TARGET" -type f \( -name '*.json' -o -name '*.yml' -o -name '*.tsx' -o -name '*.ts' -o -name '*.sql' \) -not -path '*/node_modules/*' -print0 |
    xargs -0 sed -i '' -e "s/__COMPANY__/$COMPANY/g" -e "s/__APP_SLUG__/$SLUG/g" -e "s|__APP_TITLE__|$E_TITLE|g" -e "s|__APP_DESCRIPTION__|$E_DESC|g"
  # Shared validation / script-check tools
  mkdir -p "$TARGET/scripts" "$TARGET/demo_scripts"
  cp "$SKILL_DIR/scripts/check_scripts.py" "$SKILL_DIR/scripts/validate.py" "$TARGET/scripts/"
fi
mkdir -p "$LOG_DIR"
cd "$TARGET"

[ -d node_modules ] || run_step npm-install 600 180 npm install --no-audit --no-fund
[ -f components/ui/button.tsx ] || run_step shadcn-add 300 120 npx --yes shadcn@2.10.0 add -y -o button card select tabs slider switch table badge separator
run_step typecheck 300 180 npx --no-install tsc --noEmit
echo "[bootstrap] scaffold ready at $TARGET"
