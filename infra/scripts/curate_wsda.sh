#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="${MUESTRARIO_DATA:-/home/vv/muestrario-data}"
SOURCE_DIR="${WSDA_SOURCE_DIR:-$DATA_DIR/source/wsda}"
DEST_DIR="$DATA_DIR/demo/seed/wsda"

docker run --rm \
  --user 1234:1234 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -e DJANGO_SETTINGS_MODULE=wlili.settings.production \
  -e DJANGO_SECRET_KEY=curation-only \
  -e DJANGO_ALLOWED_HOST=wsda.hernandotejedor.com.ar \
  -v "$SOURCE_DIR:/source:ro" \
  -v "$DEST_DIR:/dest" \
  -v "$INFRA_DIR/scripts/curate_wsda.py:/curate_wsda.py:ro" \
  wsda:local \
  python /curate_wsda.py \
    --source-db /source/db.sqlite3 \
    --source-media /source/media \
    --dest-dir /dest \
    --hostname wsda.hernandotejedor.com.ar \
    --port 443