#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$INFRA_DIR"

for proyecto in finper fragmento; do
  docker compose run --rm --no-deps "$proyecto" \
    python manage.py demo_cleanup --settings="vvdemo.settings_${proyecto}" \
    || echo "Limpieza fallida: $proyecto" >&2
done
