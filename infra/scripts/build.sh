#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT_DIR="$(cd "$INFRA_DIR/.." && pwd)"
PLATFORM="linux/amd64"


build_with_vvdemo() {
  local app="$1"
  local dockerfile="$2"
  local tmp

  tmp="$(mktemp -d)"
  cp -a "$ROOT_DIR/src/$app/." "$tmp/"
  mkdir -p "$tmp/src"
  cp -a "$ROOT_DIR/src/vvdemo" "$tmp/src/vvdemo"

  docker build \
    --platform "$PLATFORM" \
    -t "$app:local" \
    -f "$dockerfile" \
    "$tmp"

  rm -rf "$tmp"
}

docker build --platform "$PLATFORM" -t muestrario:local "$ROOT_DIR"
build_with_vvdemo finper "$ROOT_DIR/src/finper/Dockerfile"
build_with_vvdemo wsda "$ROOT_DIR/src/wsda/Dockerfile"
build_with_vvdemo fragmento "$INFRA_DIR/docker/fragmento.Dockerfile"
