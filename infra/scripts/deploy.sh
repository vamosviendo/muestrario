#!/usr/bin/env bash
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT_DIR="$(cd "$INFRA_DIR/.." && pwd)"
ANSIBLE_PLAYBOOK="${ANSIBLE_PLAYBOOK:-$ROOT_DIR/.venv/bin/ansible-playbook}"

cleanup() {
  bash "$INFRA_DIR/scripts/cleanup_local.sh" || true
}
trap cleanup EXIT

if [ ! -f "$INFRA_DIR/.env" ]; then
  echo "Falta $INFRA_DIR/.env." >&2
  exit 1
fi

if [ ! -x "$ANSIBLE_PLAYBOOK" ]; then
  ANSIBLE_PLAYBOOK="$(command -v ansible-playbook || true)"
fi
if [ -z "$ANSIBLE_PLAYBOOK" ]; then
  echo "No se encontró ansible-playbook." >&2
  exit 1
fi

bash "$INFRA_DIR/scripts/build.sh"

cd "$INFRA_DIR/ansible"
"$ANSIBLE_PLAYBOOK" deploy.yml "$@"
