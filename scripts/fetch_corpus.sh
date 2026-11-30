#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/fastapi/fastapi.git"
PIN_SHA="05e6df7e906c3decba377c37548019973f40bf15"
DEST="corpus/fastapi"

if [ -d "$DEST" ]; then
  echo "corpus/fastapi already exists — remove it first to re-fetch." >&2
  exit 1
fi

mkdir -p corpus
git clone --filter=blob:none --no-checkout --sparse "$REPO_URL" "$DEST"
cd "$DEST"
# fastapi/openapi: how-to/configure-swagger-ui.md includes ../../fastapi/openapi/docs.py
git sparse-checkout set docs/en/docs docs_src fastapi/openapi
git checkout "$PIN_SHA"