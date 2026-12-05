#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
compose=(doas docker compose --project-directory "$PROJECT_ROOT" --file "$PROJECT_ROOT/docker-compose.yml")

"${compose[@]}" --profile tunnel up -d --build

logs="$("${compose[@]}" logs --no-color --tail=100 tunnel)"
urls="$(printf '%s\n' "$logs" | grep ' INF ' | grep -oE 'https://[^[:space:]]+\.trycloudflare\.com' || true)"

if [[ -n "$urls" ]]; then
  printf '%s\n' "$urls"
else
  printf '%s\n' "$logs" >&2
  exit 1
fi
