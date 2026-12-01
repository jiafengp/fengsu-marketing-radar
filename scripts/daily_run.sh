#!/usr/bin/env bash
set -euo pipefail

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ_DIR"
mkdir -p logs

echo "=== [$(date '+%Y-%m-%d %H:%M:%S')] 开始每日 5 条实时抓取与站点构建 ==="
.venv/bin/python scripts/daily_discover.py --limit 5
.venv/bin/python scripts/build_site.py

if [[ -n "${CLOUDFLARE_PROJECT:-}" ]] || [[ -n "${NETLIFY_SITE_ID:-}" ]]; then
  bash scripts/deploy.sh
fi

echo "=== [$(date '+%Y-%m-%d %H:%M:%S')] 完成 ==="
