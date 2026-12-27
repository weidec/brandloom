#!/usr/bin/env sh
# BrandLoom needs Python 3.10+ and nothing else.
set -eu
cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "BrandLoom 需要 Python 3.10 或更高版本，请先安装 Python。" >&2
  exit 1
fi

exec "$PY" -m brandloom --open "$@"
