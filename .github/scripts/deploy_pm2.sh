#!/usr/bin/env bash
# Deploy one release of the Celery worker and beat that pm2 runs on the server.
#
# The CI deploy job streams this script over SSH, so it is never stored on the
# server. It runs as the deploy user:
#
#   deploy_pm2.sh <upload_dir> <release_name>
#
# <upload_dir> holds release.tar.gz with the runtime files of one commit. The
# script installs that release next to the running one, validates it, switches
# the ~/bet_app symlink, and restarts the pm2 processes. When the processes do
# not stay online, it points the symlink back to the previous release.
set -euo pipefail

upload_dir=$1
release_name=$2

releases_dir="$HOME/releases"
release_dir="$releases_dir/$release_name"
app_link="$HOME/bet_app"
shared_env="$HOME/shared/.env"
processes=(bet-celery-worker bet-celery-beat)
# Includes the running release, so two earlier releases stay for rollback.
releases_to_keep=3
# Processes must stay up at least this long before the release counts as live.
stability_seconds=20
# The shared server is often under heavy load, and a fresh worker can take
# over a minute to boot after the old one finishes its running tasks.
worker_ready_timeout_seconds=180

export DJANGO_SETTINGS_MODULE=config.settings.production
export DJANGO_READ_DOT_ENV_FILE=True

previous_release=$(readlink -f "$app_link")

# Removes the upload and, unless the new release went live, its directory.
cleanup() {
  cd "$HOME"
  rm -rf "$upload_dir"
  if [ "$(readlink -f "$app_link")" != "$release_dir" ]; then
    rm -rf "$release_dir"
  fi
}
trap cleanup EXIT

switch_to() {
  ln -sfn "$1" "$app_link.next"
  mv -T "$app_link.next" "$app_link"
}

# Prints "<name> <status> <restart count>" for each managed pm2 process.
process_states() {
  pm2 jlist | "$release_dir/.venv/bin/python" -c '
import json
import sys

wanted = sys.argv[1:]
for process in json.load(sys.stdin):
    if process["name"] in wanted:
        env = process["pm2_env"]
        print(process["name"], env["status"], env["restart_time"])
' "${processes[@]}"
}

# Healthy means the worker answers a ping through the broker within the
# timeout, and after at least the stability window every process is online
# and none restarted.
release_is_healthy() {
  local states_after_restart states_after_wait
  local started=$SECONDS
  local deadline=$((started + worker_ready_timeout_seconds))
  states_after_restart=$(process_states)
  sleep "$stability_seconds"
  until .venv/bin/celery -A config.celery_app inspect ping --timeout 5 >/dev/null 2>&1; do
    if [ "$SECONDS" -ge "$deadline" ]; then
      echo "The worker did not answer a ping within ${worker_ready_timeout_seconds}s." >&2
      return 1
    fi
    sleep 5
  done
  echo "The worker answered a ping after $((SECONDS - started))s."
  states_after_wait=$(process_states)
  echo "$states_after_wait"
  [ "$(wc -l <<<"$states_after_wait")" -eq "${#processes[@]}" ] \
    && ! grep -qv " online " <<<"$states_after_wait" \
    && [ "$states_after_restart" = "$states_after_wait" ]
}

echo "Preparing release $release_name"
mkdir -p "$release_dir"
tar -xzf "$upload_dir/release.tar.gz" -C "$release_dir"
ln -s "$shared_env" "$release_dir/.env"
cd "$release_dir"
# Compiling bytecode here, before the switch, shortens the worker's first boot.
"$HOME/.local/bin/uv" sync --frozen --no-dev --compile-bytecode
.venv/bin/python manage.py check
# Migrations run before the switch, so the running release must tolerate the
# new schema for a few seconds. Rolling back the code does not revert them.
.venv/bin/python manage.py migrate --noinput

echo "Switching from $(basename "$previous_release") to $release_name"
switch_to "$release_dir"
if ! { pm2 restart "${processes[@]}" && release_is_healthy; }; then
  echo "Release $release_name is unhealthy. Restoring $(basename "$previous_release")." >&2
  switch_to "$previous_release"
  pm2 restart "${processes[@]}"
  exit 1
fi
pm2 save

find "$releases_dir" -mindepth 1 -maxdepth 1 -type d | sort | head -n "-$releases_to_keep" \
  | while read -r old_release; do
      if [ "$old_release" != "$release_dir" ]; then
        rm -rf "$old_release"
      fi
    done
echo "Release $release_name is live"
