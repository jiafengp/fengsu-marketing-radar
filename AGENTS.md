# 锋速商业思维内参 · 协作与同步规范

1. **线上入口**：嵌入「锋速Agent」(`https://radar.hub.gdzuqiufu.com`，Caddy 静态托管 `/srv/fengsu/data/biz-radar/`)。
2. **构建与同步**：修改 `scripts/`、`cases/` 或 `daily/` 后，必须运行 `python3 scripts/build_site.py` 更新 `site/` 产物。
3. **自动同步**：可运行 `bash ../锋速内部总工作台/deploy/hk-8h8g/sync-one.sh biz-radar` 立即上线；本机 `com.fengsu.hub-autosync` 检测到变更后也会自动重跑构建并同步至香港。
