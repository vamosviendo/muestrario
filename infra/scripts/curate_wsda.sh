#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="${MUESTRARIO_DATA:-/home/vv/sites/muestrario/data}"
SOURCE_DIR="${WSDA_SOURCE_DIR:-$DATA_DIR/source/wsda}"
DEST_DIR="$DATA_DIR/demo/wsda/seed"
CURATE_UID="${CURATE_UID:-$(id -u)}"
CURATE_GID="${CURATE_GID:-$(id -g)}"

mkdir -p "$DEST_DIR"

docker run --rm \
  --user "$CURATE_UID:$CURATE_GID" \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -e PYTHONPATH=/src \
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