#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

PROJECT_IMAGES=(
  muestrario:local
  finper:local
  wsda:local
  fragmento:local
)

BASE_IMAGES=(
  caddy:2.10
  busybox:1.37
)

TMP_DIRS=(
  /tmp/muestrario-deploy-data
  /tmp/muestrario-deploy-images
)

REMOVE_IMAGES=1
REMOVE_BASE_IMAGES=0

for arg in "$@"; do
  case "$arg" in
    --keep-images)
      REMOVE_IMAGES=0
      ;;
    --all-images)
      REMOVE_BASE_IMAGES=1
      ;;
    -h|--help)
      echo "Uso: $0 [--keep-images] [--all-images]"
      exit 0
      ;;
    *)
      echo "Opción desconocida: $arg" >&2
      echo "Uso: $0 [--keep-images] [--all-images]" >&2
      exit 2
      ;;
  esac
done

remove_containers() {
  if [ -f "$INFRA_DIR/.env" ]; then
    (cd "$INFRA_DIR" && docker compose down --remove-orphans) || \
      echo "No se pudo bajar el stack local; se continúa." >&2
  else
    echo "Falta $INFRA_DIR/.env; omitiendo docker compose down." >&2
  fi
}

remove_images() {
  local image
  local images=("${PROJECT_IMAGES[@]}")

  if [ "$REMOVE_BASE_IMAGES" -eq 1 ]; then
    images+=("${BASE_IMAGES[@]}")
  fi

  for image in "${images[@]}"; do
    if docker image inspect "$image" >/dev/null 2>&1; then
      docker image rm "$image" >/dev/null || \
        echo "No se pudo eliminar $image; puede estar en uso." >&2
    fi
  done
}

remove_tmp() {
  rm -rf "${TMP_DIRS[@]}"
}

remove_containers
if [ "$REMOVE_IMAGES" -eq 1 ]; then
  remove_images
fi
remove_tmp
