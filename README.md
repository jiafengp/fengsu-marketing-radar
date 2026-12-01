# 锋速体育 · 每日商业逻辑复盘内参

基于 **Scrapling** 搭建的跨平台商业逻辑采集与思维演进系统：每天北京时间 08:30 由云端 GitHub Actions 自动抓取 5 条最新真实商业案例并更新公网站点，供老板与团队在手机微信/电脑浏览器随时查看。

## 在线访问

- **公网 HTTPS 网址**：https://jiafengp.github.io/fengsu-marketing-radar/
- **GitHub 仓库**：https://github.com/jiafengp/fengsu-marketing-radar
- **云端自动更新**：[.github/workflows/deploy-pages.yml](.github/workflows/deploy-pages.yml)（每天 UTC 00:30 = 北京时间 08:30 自动抓取 5 条新情报、重建网站并发布；也可在仓库 Actions 页手动点击 `Run workflow` 立即刷新）

## 核心文件说明

- `site/index.html`：轻量化静态阅读网站（「今日复盘」+「逻辑体系」+「案例归档」，零后端依赖）
- `summary.json`：每日思维复盘真源（核心判断、四大维度逻辑拆解、球衣源头工厂多角度思路参考、每日演进日志）
- `daily/latest.json`：每日自动抓取的 5 条最新实时商业情报
- `cases/*.json` & `cases/*.md`：单案例多维逻辑拆解
- `scripts/daily_discover.py`：每日 5 条实时发现与抓取引擎（支持 `--fast-only` 云端轻量模式）
- `scripts/build_site.py`：生成 `site/index.html`、`site/data.json`、`board.html`、`INDEX.md` 与 `cases/*.md`
