#!/usr/bin/env bash
# 启动 Django 开发服务器
# 用法: ./run.sh [workspace|solution]   默认 workspace
set -euo pipefail

TARGET="${1:-workspace}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/$TARGET"

# 优先使用仓库根目录的 .venv
if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then
  PYTHON="$ROOT/.venv/Scripts/python.exe"
elif [ -x "$ROOT/.venv/bin/python" ]; then
  PYTHON="$ROOT/.venv/bin/python"
else
  PYTHON="python"
fi

echo "[run] starting $TARGET dev server on http://0.0.0.0:8000 ..."
exec "$PYTHON" manage.py runserver 0.0.0.0:8000 --noreload
