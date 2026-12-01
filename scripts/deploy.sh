#!/usr/bin/env bash
set -euo pipefail

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ_DIR"

if [[ ! -f site/index.html ]]; then
  .venv/bin/python scripts/build_site.py
fi

if [[ -n "${CLOUDFLARE_PROJECT:-}" ]]; then
  echo "正在发布到 Cloudflare Pages (${CLOUDFLARE_PROJECT})..."
  npx --yes wrangler pages deploy site --project-name "$CLOUDFLARE_PROJECT"
elif [[ -n "${NETLIFY_SITE_ID:-}" ]]; then
  echo "正在发布到 Netlify (${NETLIFY_SITE_ID})..."
  npx --yes netlify-cli deploy --prod --dir=site --site "$NETLIFY_SITE_ID"
else
  echo "未配置 CLOUDFLARE_PROJECT 或 NETLIFY_SITE_ID，提供两种 1 分钟发布方式："
  echo "  1) Cloudflare Pages: npx wrangler login && CLOUDFLARE_PROJECT=fengsu-radar bash scripts/deploy.sh"
  echo "  2) Netlify:          npx netlify-cli login && NETLIFY_SITE_ID=<你的站点ID> bash scripts/deploy.sh"
  exit 0
fi
