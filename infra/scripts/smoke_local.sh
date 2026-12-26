#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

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

URL="http://127.0.0.1:8080/"

cleanup() {
  bash "$INFRA_DIR/scripts/cleanup_local.sh" || true
}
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

ok=0
for _ in $(seq 1 30); do
  ok=1
  for host in "${HOSTS[@]}"; do
    code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 3 \
      -H "Host: $host" "$URL" || true)"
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
  echo "Smoke test local falló." >&2
  docker compose ps -a >&2 || true
  docker compose logs --no-color --tail=80 >&2 || true
  exit 1
fi

code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 3 \
  -H "Host: hernandotejedor.com.ar" \
  "${URL}muestrario/" || true)"
[ "$code" = "200" ] || { echo "Muestrario devolvió $code" >&2; exit 1; }

code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 3 \
  -X POST -H "Host: wsda.hernandotejedor.com.ar" "$URL" || true)"
if [ "$code" != "405" ]; then
  echo "POST a wsda devolvió $code; se esperaba 405." >&2
  exit 1
fi

# Verificar contenido sembrado en finper.
finper_html="$(curl -fsS --max-time 5 \
  -H "Host: finper.hernandotejedor.com.ar" "$URL")"
for marca in id_link_mon_p id_link_mon_usd class_div_cuenta class_row_mov; do
  grep -q "$marca" <<<"$finper_html" || {
    echo "finper no contiene $marca" >&2
    exit 1
  }
done

# Verificar al menos tres posts sembrados en fragmento.
fragmento_html="$(curl -fsS --max-time 5 \
  -H "Host: fragmento.hernandotejedor.com.ar" "$URL")"
posts="$(grep -o 'data-testid="post"' <<<"$fragmento_html" | wc -l || true)"
[ "$posts" -ge 3 ] || {
  echo "fragmento devolvió $posts posts; se esperaban al menos 3" >&2
  exit 1
}

echo "Smoke test local OK."
