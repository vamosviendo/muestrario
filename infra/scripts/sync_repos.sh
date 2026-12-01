#!/usr/bin/env bash
set -euo pipefail

BRANCH="${DEPLOY_BRANCH:-main}"
REMOTE="${DEPLOY_REMOTE:-origin}"

cd "$(git rev-parse --show-toplevel)"

git fetch --prune "$REMOTE"
git checkout --detach "$REMOTE/$BRANCH"
git submodule sync --recursive
git submodule update --init --recursive
