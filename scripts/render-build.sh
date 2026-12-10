#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

echo "--- VALIDATING FRONTEND CONFIGURATION ---"

: "${VITE_SUPABASE_URL:?Missing VITE_SUPABASE_URL}"
: "${VITE_SUPABASE_PUBLISHABLE_KEY:?Missing VITE_SUPABASE_PUBLISHABLE_KEY}"

echo "--- INSTALLING BACKEND DEPENDENCIES ---"

python -m pip install -r backend/requirements.txt

echo "--- INSTALLING FRONTEND DEPENDENCIES ---"

npm --prefix frontend ci --include=dev

echo "--- BUILDING REACT APPLICATION ---"

npm --prefix frontend run build

test -f frontend/dist/index.html

echo "PASS: Production build completed"
