#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT_DIR="$(cd "$INFRA_DIR/.." && pwd)"
PLATFORM="linux/amd64"

# settings_app.py está gitignorado en finper. Se usa el archivo local si
# existe; si no, la plantilla versionada en infra/docker.
FINPER_SETTINGS_APP="${FINPER_SETTINGS_APP:-$ROOT_DIR/src/finper/src/diario/settings_app.py}"
if [ ! -f "$FINPER_SETTINGS_APP" ]; then
  FINPER_SETTINGS_APP="$INFRA_DIR/docker/finper_settings_app.py"
fi

build_with_vvdemo() (
  set -euo pipefail

  local app="$1"
  local dockerfile="$2"
  local tmp

  tmp="$(mktemp -d)"

  trap 'rm -rf "$tmp"' EXIT   # Limpia el contexto temporar aunque falle docker build

  cp -a "$ROOT_DIR/src/$app/." "$tmp/"
  mkdir -p "$tmp/src"
  cp -a "$ROOT_DIR/src/vvdemo" "$tmp/src/vvdemo"

  if [ "$app" = "finper" ]; then
    mkdir -p "$tmp/src/diario"
    cp "$FINPER_SETTINGS_APP" "$tmp/src/diario/settings_app.py"
  fi

  docker build \
    --platform "$PLATFORM" \
    -t "$app:local" \
    -f "$dockerfile" \
    "$tmp"

  rm -rf "$tmp"
)

docker build --platform "$PLATFORM" -t muestrario:local "$ROOT_DIR"
build_with_vvdemo finper "$ROOT_DIR/src/finper/Dockerfile"
build_with_vvdemo wsda "$ROOT_DIR/src/wsda/Dockerfile"
build_with_vvdemo fragmento "$INFRA_DIR/docker/fragmento.Dockerfile"
