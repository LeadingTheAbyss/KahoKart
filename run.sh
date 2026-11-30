#!/usr/bin/env bash
# Run BoloMangao locally (no Docker): backend on :8000, frontend (production build, fast) on :3000
set -e
cd "$(dirname "$0")"
[ -d frontend/.next ] || npm --prefix frontend run build
backend/.venv/bin/uvicorn app.main:app --app-dir backend --port 8000 &
BACK=$!
trap 'kill $BACK 2>/dev/null' EXIT
npm --prefix frontend run start
