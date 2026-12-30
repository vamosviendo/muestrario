#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-local}"

case "$MODE" in
  local|public) ;;
  *)
    echo "Uso: $0 [local|public]" >&2
    exit 2
    ;;
esac

HOSTS=(
  hernandotejedor.com.ar
  www.hernandotejedor.com.ar
  finper.hernandotejedor.com.ar
  wsda.hernandotejedor.com.ar
  fragmento.hernandotejedor.com.ar
)

IMAGES=(
  muestrario:local
  finper:local
  wsda:local
  fragmento:local
)

LOCAL_URL="http://127.0.0.1:8080/"

cleanup() {
  bash "$INFRA_DIR/scripts/cleanup_local.sh" || true
}

if [ "$MODE" = "local" ]; then
  trap cleanup EXIT

  if [ ! -f "$INFRA_DIR/.env" ]; then
    echo "Falta $INFRA_DIR/.env; no se puede levantar Compose." >&2
    exit 1
  fi

  for image in "${IMAGES[@]}"; do
    if ! docker image inspect "$image" >/dev/null 2>&1; then
      echo "Falta $image; ejecutar: bash infra/scripts/build.sh" >&2
      exit 1
    fi
  done

  cd "$INFRA_DIR"
  docker compose config -q
  docker compose down --remove-orphans || true
  docker compose up -d
fi

url_para_host() {
  local host="$1"
  local path="${2:-}"
  if [ "$MODE" = "local" ]; then
    printf '%s%s' "$LOCAL_URL" "$path"
  else
    printf 'https://%s/%s' "$host" "$path"
  fi
}

curl_host() {
  local host="$1"
  local path="$2"
  shift 2
  local -a headers=()
  if [ "$MODE" = "local" ]; then
    headers=(-H "Host: $host")
  fi
  curl "$@" "${headers[@]}" "$(url_para_host "$host" "$path")"
}

ok=0
for _ in $(seq 1 30); do
  ok=1
  for host in "${HOSTS[@]}"; do
    code="$(curl_host "$host" "" -sS -o /dev/null -w '%{http_code}' --max-time 3 || true)"
    if [ "$code" != "200" ]; then
      ok=0
      break
    fi
  done
  if [ "$ok" -eq 1 ]; then
    break
  fi
  sleep 2
done

if [ "$ok" -ne 1 ]; then
  echo "Smoke test $MODE falló." >&2
  if [ "$MODE" = "local" ]; then
    (cd "$INFRA_DIR" && docker compose ps -a >&2) || true
    (cd "$INFRA_DIR" && docker compose logs --no-color --tail=80 >&2) || true
  fi
  exit 1
fi

code="$(curl_host hernandotejedor.com.ar "muestrario/" \
  -sS -o /dev/null -w '%{http_code}' --max-time 3 || true)"
[ "$code" = "200" ] || { echo "Muestrario devolvió $code" >&2; exit 1; }

code="$(curl_host wsda.hernandotejedor.com.ar "" \
  -sS -o /dev/null -w '%{http_code}' --max-time 3 -X POST || true)"
if [ "$code" != "405" ]; then
  echo "POST a wsda devolvió $code; se esperaba 405." >&2
  exit 1
fi

finper_html="$(curl_host finper.hernandotejedor.com.ar "" -fsS --max-time 5)"
for marca in id_link_mon_p id_link_mon_usd class_div_cuenta class_row_mov; do
  grep -q "$marca" <<<"$finper_html" || {
    echo "finper no contiene $marca" >&2
    exit 1
  }
done

fragmento_html="$(curl_host fragmento.hernandotejedor.com.ar "" -fsS --max-time 5)"
posts="$(grep -o 'data-testid="post"' <<<"$fragmento_html" | wc -l || true)"
[ "$posts" -ge 3 ] || {
  echo "fragmento devolvió $posts posts; se esperaban al menos 3" >&2
  exit 1
}

code="$(curl_host finper.hernandotejedor.com.ar "__seed/login/" \
  -sS -o /dev/null -w '%{http_code}' --max-time 3 || true)"
[ "$code" = "200" ] || {
  echo "Login de seed devolvió $code" >&2
  exit 1
}

echo "Smoke test $MODE OK."
