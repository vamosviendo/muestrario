#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="${WSDA_SOURCE_DIR:-$HOME/prog/wlili/src}"
SOURCE_DB="$SOURCE_DIR/db.sqlite3"
SOURCE_MEDIA="$SOURCE_DIR/media"
DEST_HOST="${DEPLOY_HOST:-vv@pc-living}"
DEST_DIR="${WSDA_DEST_DIR:-/home/vv/sites/muestrario/data/source/wsda}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

[ -f "$SOURCE_DB" ] || { echo "Falta $SOURCE_DB" >&2; exit 1; }
[ -d "$SOURCE_MEDIA" ] || { echo "Falta $SOURCE_MEDIA" >&2; exit 1; }

python3 - "$SOURCE_DB" "$TMP_DIR/db.sqlite3" <<'PY'
import sqlite3
import sys

src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
try:
    with dst:
        src.backup(dst)
finally:
    src.close()
    dst.close()
PY

ssh "$DEST_HOST" "mkdir -p '$DEST_DIR'"
rsync -av "$TMP_DIR/db.sqlite3" "$DEST_HOST:$DEST_DIR/db.sqlite3"
rsync -av --delete "$SOURCE_MEDIA/" "$DEST_HOST:$DEST_DIR/media/"
