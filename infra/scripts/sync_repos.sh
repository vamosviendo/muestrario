#!/usr/bin/env bash
# sync_repos.sh — prepara un checkout local en el commit exacto de la rama de deploy
# Uso:
#   ./infra/scripts/sync_repos.sh
#   DEPLOY_BRANCH=main DEPLOY_REMOTE=origin ./infra/scripts/sync_repos.sh
# Advertencia:
#   Deja HEAD detached. Es intencional para construir exactamente el commit
#   remoto. No commitear desde ese estado; volver con `git switch main`.

set -euo pipefail

BRANCH="${DEPLOY_BRANCH:-main}"
REMOTE="${DEPLOY_REMOTE:-origin}"

cd "$(git rev-parse --show-toplevel)"

git fetch --prune "$REMOTE"
git checkout --detach "$REMOTE/$BRANCH"
git submodule sync --recursive
git submodule update --init --recursive
