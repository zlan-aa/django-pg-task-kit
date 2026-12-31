#!/usr/bin/env bash
# 一键初始化：等待 Postgres 就绪 -> migrate -> 灌种子数据
# 用法: ./setup.sh [workspace|solution]   默认 workspace
# 依赖: docker compose 已在本仓库根目录启动 (docker compose up -d)
#       Python 环境已安装 <目标目录>/requirements.txt
set -euo pipefail

TARGET="${1:-workspace}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/$TARGET"

# 优先使用仓库根目录的 .venv（Git Bash on Windows 用 Scripts/，其余用 bin/）
if [ -z "${PYTHON:-}" ]; then
  if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then
    PYTHON="$ROOT/.venv/Scripts/python.exe"
  elif [ -x "$ROOT/.venv/bin/python" ]; then
    PYTHON="$ROOT/.venv/bin/python"
  else
    PYTHON="python"
  fi
fi
echo "[setup] python: $PYTHON"

echo "[setup] target project: $TARGET"
echo "[setup] waiting for postgres on 127.0.0.1:5433 ..."

for i in $(seq 1 60); do
  if "$PYTHON" - <<'EOF' 2>/dev/null
import os, sys
import psycopg2
try:
    conn = psycopg2.connect(
        host=os.environ.get('POSTGRES_HOST', '127.0.0.1'),
        port=os.environ.get('POSTGRES_PORT', '5433'),
        dbname=os.environ.get('POSTGRES_DB', 'tickets'),
        user=os.environ.get('POSTGRES_USER', 'postgres'),
        password=os.environ.get('POSTGRES_PASSWORD', 'postgres'),
        connect_timeout=2,
    )
    conn.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
EOF
  then
    echo "[setup] postgres is ready"
    break
  fi
  if [ "$i" = 60 ]; then
    echo "[setup] postgres not reachable after 60s, abort." >&2
    exit 1
  fi
  sleep 1
done

"$PYTHON" manage.py migrate --noinput
"$PYTHON" manage.py seed_demo
echo "[setup] done. start dev server with: ./run.sh $TARGET"
