#!/usr/bin/env python3
"""Build human-centered 3-tier editorial site (site/index.html), board.html, cases/*.md, and INDEX.md."""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BJ_TZ = ZoneInfo("Asia/Shanghai")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = PROJECT_ROOT / "cases"
DAILY_DIR = PROJECT_ROOT / "daily"
DAILY_LATEST_PATH = DAILY_DIR / "latest.json"
SUMMARY_PATH = PROJECT_ROOT / "summary.json"
SITE_DIR = PROJECT_ROOT / "site"
SITE_INDEX_PATH = SITE_DIR / "index.html"
SITE_DATA_PATH = SITE_DIR / "data.json"
INDEX_PATH = PROJECT_ROOT / "INDEX.md"
BOARD_PATH = PROJECT_ROOT / "board.html"

REQUIRED_KEYS = {
    "id",
    "title",
    "source_title",
    "source_url",
    "platform",
    "market",
    "industry",
    "captured_at",
    "published_at",
    "core_logic",
    "mental_models",
    "business_essence",
    "traffic_logic",
    "conversion_logic",
    "critical_thinking",
    "b2b_reference_angles",
    "tags",
}


def estimate_read_minutes(case_obj: dict) -> int:
    """Estimate reading time in minutes at ~420 Chinese chars/min."""
    text = json.dumps(case_obj, ensure_ascii=False)
    zh_len = len(re.findall(r"[\u4e00-\u9fff]", text))
    return max(1, math.ceil(zh_len / 420))


def load_cases(cases_dir: Path = CASES_DIR) -> list[dict]:
    """Load and validate all deep-logic case JSON files sorted by date desc."""
    cases_dir.mkdir(parents=True, exist_ok=True)
    cases: list[dict] = []
    for path in sorted(cases_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = REQUIRED_KEYS - set(data.keys())
        if missing:
            raise ValueError(f"{path.name} 缺少必需字段: {sorted(missing)}")
        data["read_minutes"] = estimate_read_minutes(data)
        cases.append(data)
    cases.sort(key=lambda c: (c.get("captured_at", ""), c.get("id", "")), reverse=True)
    return cases


def load_daily_archives(daily_dir: Path = DAILY_DIR, max_days: int = 30) -> list[dict]:
    """Load recent daily/YYYY-MM-DD.json archives (capped at max_days) sorted by date descending."""
    daily_dir.mkdir(parents=True, exist_ok=True)
    archives: list[dict] = []
    for path in sorted(daily_dir.glob("????-??-??.json"), reverse=True)[:max_days]:
        try:
            archives.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            pass
    return archives


def load_json_or_default(path: Path, default: dict) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def _fmt_list(items: list[str] | str, prefix: str = "- ") -> str:
    if isinstance(items, str):
        return f"{prefix}{items}"
    return "\n".join(f"{prefix}{item}" for item in items) if items else f"{prefix}（暂无）"


def render_case_markdown(c: dict) -> str:
    """Render one structured deep-logic case dict into Markdown."""
    be = c["business_essence"]
    tl = c["traffic_logic"]
    cl = c["conversion_logic"]
    ct = c["critical_thinking"]
    b2b = c["b2b_reference_angles"]

    models = " / ".join(c.get("mental_models", []))
    tags = " ".join(f"`{t}`" for t in c.get("tags", []))

    return f"""# {c['title']}

> **核心底层逻辑**：{c['core_logic']}

- **思维模型**：{models}
- **来源平台**：{c['platform']}（{c['market']}）｜**行业**：{c['industry']}
- **发布/收录**：{c['published_at']} / {c['captured_at']}
- **原文链接**：[{c['source_title']}]({c['source_url']})
- **标签**：{tags}

---

## 一、生意本质与成本利润账

- **真实变现业务**：{be['revenue_source']}
- **真实业绩/交付证据**：
{_fmt_list(be['real_evidence'], '  - ')}
- **底层经济账**：{be['underlying_economics']}

---

## 二、流量底层机制

- **注意力抓手**：{tl['attention_mechanism']}
- **平台机制契合**：{tl['platform_dynamics']}
- **消费/采购心理驱动**：
{_fmt_list(tl['psychological_drivers'], '  - ')}

---

## 三、信任架构与复利闭环

- **信任如何层层建立**：
{_fmt_list(cl['trust_architecture'], '  - ')}
- **真实决策路径**：
{_fmt_list(cl['decision_path'], '  1. ')}
- **复利循环机制**：{cl['compounding_loop']}

---

## 四、反面思考与边界条件

- **成立前提**：
{_fmt_list(ct['prerequisites'], '  - ')}
- **常见失效与踩坑点**：
{_fmt_list(ct['failure_modes'], '  - ')}

---

## 五、球衣源头工厂 · 多维思路参考（仅作启发）

- **产品与供给视角**：{b2b['product_supply']}
- **流量与信任视角**：{b2b['traffic_trust']}
- **渠道与复利视角**：{b2b['channel_compounding']}
"""


def render_index_markdown(cases: list[dict], daily: dict) -> str:
    """Render INDEX.md summarizing daily intelligence and deep-logic cases."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    platform_counts = Counter(c["platform"] for c in cases)
    rows = [
        f"| [{c['title']}](cases/{c['id']}.md) | {c['platform']} | {', '.join(c.get('mental_models', []))} | {c['core_logic']} |"
        for c in cases
    ]
    table_body = "\n".join(rows) if rows else "| （暂无案例） | - | - | - |"
    plat_summary = "、".join(f"{k} ({v})" for k, v in platform_counts.most_common()) or "暂无"

    daily_lines = [
        f"{idx}. **[{item['source']}]** [{item['title']}]({item['url']})（{item.get('published_at', '')}）"
        for idx, item in enumerate(daily.get("items", []), 1)
    ]
    daily_block = "\n".join(daily_lines) if daily_lines else "（今日尚未运行实时抓取）"

    return f"""# 锋速 · 商业思维内参

> 更新时间：{now}｜深度逻辑拆解：**{len(cases)}** 篇｜今日实时情报：**{len(daily.get('items', []))}** 条｜轻量化阅读站：[site/index.html](site/index.html)

## 今日实时抓取的 5 条商业情报（{daily.get('date', '今日')}）

{daily_block}

## 深度案例逻辑总表（{plat_summary}）

| 案例标题 | 平台 | 核心思维模型 | 底层逻辑概括 |
|---|---|---|---|
{table_body}
"""


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>锋速 · 商业思维内参</title>
  <link rel="stylesheet" href="https://hub.gdzuqiufu.com/shared/fengsu-ui-kit.css" />
  <script src="https://hub.gdzuqiufu.com/shared/hub-bridge.js"></script>
  <meta name="description" content="每天 08:30 自动抓取跨平台高转化商业案例，提炼底层流量、信任与成交逻辑参考。" />
  <meta property="og:title" content="锋速 · 商业思维内参" />
  <meta property="og:description" content="每天 08:30 自动抓取 5 条商业营销情报，手机/电脑舒适阅读。" />
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%231E3A5F'/%3E%3Ctext x='50%25' y='54%25' dominant-baseline='middle' text-anchor='middle' font-size='32' font-family='serif' fill='%23F7F6F2'%3E锋%3C/text%3E%3C/svg%3E" />
  <style>
    :root {
      --bg: var(--fs-bg-canvas, #FAFAFA);
      --nav-bg: var(--fs-glass-bg, rgba(250, 250, 250, 0.88));
      --sticky-bg: var(--fs-glass-popover, rgba(255, 255, 255, 0.94));
      --surface: var(--fs-bg-card, #FFFFFF);
      --surface-warm: var(--fs-bg-soft, #F4F4F5);
      --surface-tea: var(--fs-bg-soft, #F4F4F5);
      --tea-text: var(--fs-text-sec, #3F3F46);
      --text: var(--fs-text-main, #09090B);
      --text-2: var(--fs-text-sec, #3F3F46);
      --muted: var(--fs-text-muted, #71717A);
      --border: var(--fs-border, rgba(9, 9, 11, 0.08));
      --ink-blue: var(--fs-brand, #18181B);
      --ink-blue-soft: var(--fs-bg-soft, #F4F4F5);
      --sage: #2E6B62;
      --star: #D97706;
      --star-bg: #FFFBEB;
      --radius: 16px;
      --shadow: 0 6px 24px rgba(28, 25, 23, 0.045);
      --body-size: 15px;
      --body-lh: 1.9;
      --serif: "Songti SC", "Noto Serif SC", "STSong", Georgia, serif;
    }
    body.dark-mode, html[data-theme="obsidian"] body, html[data-theme="dark"] body {
      --bg: #171614;
      --nav-bg: rgba(23, 22, 20, 0.88);
      --sticky-bg: rgba(33, 32, 29, 0.94);
      --surface: #21201D;
      --surface-warm: #2A2824;
      --surface-tea: #2B251B;
      --tea-text: #E2C693;
      --text: #E7E3DA;
      --text-2: #C9C3B8;
      --muted: #989286;
      --border: rgba(231, 227, 218, 0.1);
      --ink-blue: #8AB4E8;
      --ink-blue-soft: rgba(138, 180, 232, 0.14);
      --sage: #6CC4B5;
      --star: #FBBF24;
      --star-bg: rgba(251, 191, 36, 0.14);
      --shadow: 0 6px 24px rgba(0, 0, 0, 0.25);
    }
    body.large-text { --body-size: 17px; --body-lh: 1.96; }
    * { box-sizing: border-box; }
    html.in-hub-embed .glass-nav .brand,
    html.in-hub-embed #themeDay,
    html.in-hub-embed #themeNight { display: none !important; }
    html.in-hub-embed main, html.in-hub-embed .container, html.in-hub-embed .wrap { padding-top: 12px !important; }
    html.in-hub-embed h1, html.in-hub-embed h2 { letter-spacing: -0.01em; }
    html.in-hub-embed body.dark-mode { background: #141416 !important; color: #e7e3da !important; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      font-size: var(--body-size);
      line-height: var(--body-lh);
      letter-spacing: 0.024em;
      -webkit-font-smoothing: antialiased;
      transition: background 0.2s ease, color 0.2s ease;
    }
    .prose-p { margin: 0 0 14px; color: var(--text-2); }
    .prose-p:last-child { margin-bottom: 0; }
    .glass-nav {
      position: sticky; top: 0; z-index: 20;
      background: var(--nav-bg); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
      border-bottom: 1px solid var(--border); padding: 0 20px;
    }
    .nav-inner {
      max-width: 960px; margin: 0 auto;
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 12px; min-height: 60px; padding: 6px 0;
    }
    .brand { display: flex; align-items: baseline; gap: 10px; }
    .brand-title { font-family: var(--serif); font-size: 17px; font-weight: 700; color: var(--text); }
    .brand-sub { font-size: 12px; color: var(--muted); }
    .nav-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .tabs { display: flex; gap: 4px; background: rgba(128,128,128,0.09); padding: 3px; border-radius: 10px; }
    .tab-btn {
      border: none; background: transparent; padding: 6px 13px; border-radius: 8px;
      font-size: 14px; font-weight: 600; color: var(--muted); cursor: pointer;
    }
    .tab-btn.active { background: var(--surface); color: var(--ink-blue); box-shadow: 0 1px 4px rgba(0,0,0,0.08); }
    .pill-toggle { display: flex; border: 1px solid var(--border); background: var(--surface); border-radius: 8px; overflow: hidden; }
    .pill-btn { border: none; background: transparent; padding: 5px 9px; font-size: 12px; color: var(--muted); cursor: pointer; }
    .pill-btn.active { background: var(--ink-blue-soft); color: var(--ink-blue); font-weight: 600; }

    .main { max-width: 960px; margin: 24px auto 76px; padding: 0 20px; }
    .panel { display: none; }
    .panel.active { display: block; }

    .today-bar {
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
      margin-bottom: 18px;
    }
    .date-picker-wrap, .progress-wrap { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); }
    .progress-track { width: 96px; height: 6px; background: rgba(128,128,128,0.16); border-radius: 999px; overflow: hidden; }
    .progress-fill { height: 100%; background: var(--sage); border-radius: 999px; transition: width 0.25s ease; }

    .thesis-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 28px 32px; box-shadow: var(--shadow); margin-bottom: 36px;
    }
    .eyebrow { font-size: 12px; font-weight: 600; color: var(--sage); letter-spacing: 0.06em; margin-bottom: 8px; }
    .thesis-card h1 { font-family: var(--serif); margin: 0 0 12px; font-size: 22px; line-height: 1.48; }
    .thesis-card p { margin: 0; color: var(--text-2); max-width: 42em; }

    .sec-head {
      margin: 36px 0 14px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 10px;
    }
    .sec-head h2 { font-family: var(--serif); margin: 0; font-size: 18px; font-weight: 700; }
    .sec-head span { font-size: 13px; color: var(--muted); }

    /* 独立呼吸卡片列表 */
    .daily-list {
      display: flex; flex-direction: column; gap: 14px;
    }
    .daily-item {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      box-shadow: var(--shadow); padding: 20px 24px; cursor: pointer;
      transition: transform 0.14s ease, background 0.14s ease;
    }
    .daily-item:hover { background: var(--surface-warm); transform: translateY(-1px); }
    .daily-item.is-read { opacity: 0.68; }
    .daily-row { display: flex; align-items: flex-start; gap: 12px; }
    .unread-dot { width: 8px; height: 8px; border-radius: 50%; margin-top: 8px; flex-shrink: 0; background: var(--ink-blue); }
    .daily-item.is-read .unread-dot { background: rgba(128,128,128,0.28); }
    .daily-content { flex: 1; min-width: 0; }
    .daily-top {
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      font-size: 12.5px; color: var(--muted); margin-bottom: 8px;
    }
    .daily-right-meta { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
    .daily-item h4 { margin: 0 0 8px; font-size: 16.5px; line-height: 1.55; color: var(--text); font-weight: 600; }
    .daily-item p {
      margin: 0; font-size: 14px; line-height: 1.8; color: var(--muted); max-width: 44em;
      display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
    }
    .note-badge {
      display: inline-block; font-size: 11.5px; padding: 1px 7px; border-radius: 999px;
      background: var(--ink-blue-soft); color: var(--ink-blue); margin-left: 6px; font-weight: 500;
    }
    .icon-star {
      border: none; background: transparent; color: var(--muted); font-size: 15px; cursor: pointer; padding: 2px 6px; border-radius: 6px;
    }
    .icon-star:hover { background: rgba(128,128,128,0.1); }
    .icon-star.starred { color: var(--star); }

    .angles-shell {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 22px 26px; box-shadow: var(--shadow);
    }
    .angle-tabs-row {
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
      padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 18px;
    }
    .angle-pills { display: flex; flex-wrap: wrap; gap: 8px; }
    .angle-pill {
      border: 1px solid var(--border); background: var(--surface-warm); color: var(--muted);
      padding: 6px 13px; border-radius: 999px; font-size: 13px; font-weight: 500; cursor: pointer;
    }
    .angle-pill.active { background: var(--ink-blue); color: var(--bg); border-color: var(--ink-blue); }
    .angle-block + .angle-block { margin-top: 22px; padding-top: 22px; border-top: 1px solid var(--border); }
    .angle-block h3 { margin: 0 0 8px; font-size: 16.5px; color: var(--ink-blue); }
    .angle-block p { margin: 0 0 12px; color: var(--text-2); max-width: 44em; }
    .tradeoff-quote {
      background: var(--surface-tea); border-left: 3px solid #D4A359; border-radius: 0 10px 10px 0;
      padding: 10px 14px; font-size: 13.5px; color: var(--tea-text); max-width: 44em;
    }

    /* 思维模型书架 */
    .shelf-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 20px 24px; box-shadow: var(--shadow); margin-bottom: 24px;
    }
    .shelf-pills { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
    .shelf-pill {
      border: 1px solid var(--border); background: var(--surface-warm); color: var(--ink-blue);
      padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 500; cursor: pointer;
    }
    .shelf-pill:hover { background: var(--ink-blue-soft); }

    .dim-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
    .dim-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 24px; box-shadow: var(--shadow); display: flex; flex-direction: column; gap: 10px;
    }
    .dim-num { font-size: 12px; font-weight: 700; color: var(--ink-blue); letter-spacing: 0.08em; }
    .dim-card h3 { font-family: var(--serif); margin: 0; font-size: 17px; line-height: 1.45; }
    .dim-q { font-size: 13.5px; color: var(--muted); font-weight: 500; }
    .mech-list { margin: 4px 0 0; padding: 12px 14px 12px 28px; background: var(--surface-warm); border-radius: 10px; }
    .mech-list li { font-size: 13.5px; color: var(--text-2); margin-bottom: 5px; }
    .deep-box { display: none; font-size: 14px; color: var(--text-2); padding-top: 10px; border-top: 1px dashed var(--border); }
    .deep-box.open { display: block; }
    .rel-cases { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
    .rel-pill {
      border: 1px solid var(--border); background: var(--ink-blue-soft); color: var(--ink-blue);
      font-size: 12px; padding: 3px 10px; border-radius: 999px; cursor: pointer;
    }
    .evo-list { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 20px 26px; box-shadow: var(--shadow); }
    .evo-item { padding-left: 16px; border-left: 2px solid var(--ink-blue-soft); }
    .evo-item + .evo-item { margin-top: 16px; }
    .evo-meta { font-size: 13px; font-weight: 600; color: var(--ink-blue); margin-bottom: 4px; }
    .evo-item p { margin: 0; color: var(--text-2); font-size: 14px; }

    /* 归档页 */
    .archive-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }
    .status-pills { display: flex; gap: 6px; flex-wrap: wrap; }
    .status-pill {
      border: 1px solid var(--border); background: var(--surface); color: var(--muted);
      padding: 6px 13px; border-radius: 999px; font-size: 13px; font-weight: 500; cursor: pointer;
    }
    .status-pill.active { background: var(--ink-blue); color: var(--bg); border-color: var(--ink-blue); }
    .controls { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; }
    .search-box {
      flex: 1 1 220px; padding: 9px 14px; border: 1px solid var(--border); border-radius: 10px;
      font-size: 14px; background: var(--surface); color: var(--text); outline: none;
    }
    select { padding: 8px 12px; border: 1px solid var(--border); border-radius: 10px; font-size: 13.5px; background: var(--surface); color: var(--text); }
    .date-group-title { font-size: 13px; font-weight: 700; color: var(--muted); margin: 22px 0 8px; }
    .compact-list { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow); overflow: hidden; }
    .compact-row { padding: 15px 20px; display: flex; align-items: flex-start; gap: 12px; cursor: pointer; }
    .compact-row + .compact-row { border-top: 1px solid var(--border); }
    .compact-row:hover { background: var(--surface-warm); }
    .compact-row.is-read { opacity: 0.68; }
    .compact-main { flex: 1; min-width: 0; }
    .compact-title { font-size: 15.5px; font-weight: 600; color: var(--text); margin-bottom: 4px; }
    .compact-sub { font-size: 13.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .compact-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 6px; font-size: 12px; color: var(--muted); }
    .cases-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
    .card {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 22px; box-shadow: var(--shadow); cursor: pointer; display: flex; flex-direction: column; gap: 10px;
    }
    .card.is-read { opacity: 0.72; }
    .badges { display: flex; flex-wrap: wrap; gap: 6px; }
    .badge { font-size: 12px; padding: 2px 9px; border-radius: 999px; font-weight: 500; }
    .badge-model { background: var(--ink-blue-soft); color: var(--ink-blue); }
    .badge-plat { background: var(--surface-warm); color: var(--muted); }
    .card h3 { margin: 0; font-size: 16.5px; line-height: 1.45; }
    .logic-quote { background: var(--surface-warm); border-radius: 10px; padding: 11px 13px; font-size: 13.5px; color: var(--text-2); }
    .card-foot { margin-top: auto; padding-top: 10px; border-top: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; color: var(--muted); }
    .load-more-wrap { text-align: center; margin-top: 20px; }

    /* 阅读器抽屉 */
    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(20, 18, 16, 0.42); backdrop-filter: blur(4px);
      display: none; justify-content: flex-end; z-index: 50;
    }
    .modal-backdrop.open { display: flex; }
    .drawer { width: min(760px, 100vw); height: 100vh; background: var(--surface); overflow-y: auto; box-shadow: -12px 0 40px rgba(0,0,0,0.22); }
    .drawer-sticky {
      position: sticky; top: 0; z-index: 5; background: var(--sticky-bg); backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border); padding: 12px 24px;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
    }
    .read-progress { position: sticky; top: 53px; z-index: 5; height: 2px; background: transparent; }
    .read-progress-bar { height: 100%; width: 0%; background: var(--sage); transition: width 0.08s linear; }
    .anchor-bar { display: flex; flex-wrap: wrap; gap: 6px; padding: 10px 24px; background: var(--surface-warm); border-bottom: 1px solid var(--border); }
    .anchor-btn {
      border: 1px solid var(--border); background: var(--surface); color: var(--muted);
      padding: 4px 10px; border-radius: 999px; font-size: 12px; cursor: pointer;
    }
    .anchor-btn:hover { color: var(--ink-blue); border-color: var(--ink-blue); }
    .drawer-body { max-width: 42em; margin: 0 auto; padding: 24px 24px 64px; }
    .drawer-body h2 { font-family: var(--serif); margin: 10px 0 12px; font-size: 21px; line-height: 1.45; }
    .reader-sec { margin-top: 26px; padding-top: 20px; border-top: 1px solid var(--border); }
    .reader-sec h4 { margin: 0 0 10px; font-size: 15px; color: var(--ink-blue); }
    .kv { margin-bottom: 9px; color: var(--text-2); }
    .kv strong { color: var(--text); }
    ul, ol { margin: 6px 0 0; padding-left: 20px; }
    li { margin-bottom: 5px; color: var(--text-2); }
    .note-box {
      width: 100%; min-height: 82px; padding: 12px 14px; border-radius: 10px;
      border: 1px solid var(--border); background: var(--surface-warm); color: var(--text);
      font-family: inherit; font-size: 14px; line-height: 1.6; resize: vertical; outline: none;
    }
    .note-box:focus { border-color: var(--ink-blue); }
    .drawer-pager {
      margin-top: 28px; padding-top: 20px; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap;
    }
    .ghost-btn {
      border: 1px solid var(--border); background: var(--surface-warm); color: var(--ink-blue);
      padding: 5px 12px; border-radius: 8px; font-size: 12.5px; font-weight: 600; cursor: pointer;
    }
    .btn {
      border: 1px solid var(--border); background: var(--surface); color: var(--text);
      padding: 6px 13px; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 600;
    }
    .btn-primary { background: var(--ink-blue); color: var(--bg); border-color: var(--ink-blue); }
    a { color: var(--ink-blue); text-decoration: none; }
    a:hover { text-decoration: underline; }
    @media (max-width: 720px) {
      .dim-grid, .cases-grid { grid-template-columns: 1fr; }
      .main { padding: 0 14px; margin-top: 18px; }
      .glass-nav { padding: 0 14px; }
      .nav-inner { flex-direction: column; align-items: stretch; gap: 8px; padding: 10px 0; min-height: auto; }
      .brand { justify-content: space-between; }
      .brand-sub { display: none; }
      .nav-right { width: 100%; justify-content: space-between; gap: 8px; }
      .nav-right .tabs { flex: 1; display: grid; grid-template-columns: repeat(3, 1fr); }
      .nav-right .tab-btn { padding: 7px 4px; font-size: 13px; text-align: center; }
      .thesis-card, .dim-card, .angles-shell, .evo-list, .shelf-card { padding: 20px 18px; }
      .thesis-card h1 { font-size: 19px; }
      .daily-item { padding: 18px 16px; }
      .compact-row { padding: 15px 16px; }
      .drawer-sticky { padding: 10px 16px; }
      .anchor-bar { flex-wrap: nowrap; overflow-x: auto; -webkit-overflow-scrolling: touch; padding: 8px 16px; }
      .anchor-btn { flex-shrink: 0; }
      .drawer-body { padding: 20px 16px 56px; }
    }
  </style>
</head>
<body>
  <header class="glass-nav">
    <div class="nav-inner">
      <div class="brand">
        <span class="brand-title">锋速 · 商业思维内参</span>
        <span class="brand-sub" id="navDate"></span>
      </div>
      <div class="nav-right">
        <div class="tabs">
          <button class="tab-btn active" data-tab="today">今日复盘</button>
          <button class="tab-btn" data-tab="logic">逻辑体系</button>
          <button class="tab-btn" data-tab="archive">案例归档</button>
        </div>
        <div class="pill-toggle" title="切换日间/柔暗模式">
          <button class="pill-btn active" id="themeDay" aria-label="日间模式"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg></button>
          <button class="pill-btn" id="themeNight" aria-label="夜间模式"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg></button>
        </div>
        <div class="pill-toggle" title="切换阅读字号">
          <button class="pill-btn active" id="fontStd">A</button>
          <button class="pill-btn" id="fontLg">A+</button>
        </div>
      </div>
    </div>
  </header>

  <main class="main">
    <section class="panel active" id="panel-today"></section>
    <section class="panel" id="panel-logic"></section>
    <section class="panel" id="panel-archive">
      <div class="archive-top">
        <div class="status-pills" id="statusPills">
          <button class="status-pill active" data-status="all">全部</button>
          <button class="status-pill" data-status="unread">未读</button>
          <button class="status-pill" data-status="starred">★ 收藏</button>
          <button class="status-pill" data-status="noted">✎ 有笔记</button>
        </div>
        <div style="display:flex;gap:8px;align-items:center;">
          <button class="ghost-btn" id="exportNotesBtn">导出我的笔记</button>
          <div class="tabs">
            <button class="tab-btn active" id="viewCompactBtn">目录</button>
            <button class="tab-btn" id="viewCardBtn">卡片</button>
          </div>
        </div>
      </div>
      <div class="controls">
        <input id="search" class="search-box" type="search" placeholder="按 / 快速搜索：标题、思维模型、逻辑或边界条件..." />
        <select id="modelFilter"><option value="">全部思维模型</option></select>
        <select id="platFilter"><option value="">全部平台</option></select>
        <select id="indFilter"><option value="">全部行业</option></select>
      </div>
      <div id="archiveListWrap"></div>
    </section>
  </main>

  <footer style="max-width:960px;margin:0 auto 36px;padding:0 20px;font-size:12px;color:var(--muted);text-align:center;">
    每天 08:30 云端自动更新 · 最近构建：__BUILT_AT__（北京时间）
  </footer>

  <div class="modal-backdrop" id="backdrop">
    <div class="drawer" id="drawer"></div>
  </div>

  <script>
    const DATA = __SITE_DATA__;
    const { summary, cases, daily, daily_archives } = DATA;
    const archives = (daily_archives && daily_archives.length) ? daily_archives : [daily];

    const todayEl = document.getElementById("panel-today");
    const logicEl = document.getElementById("panel-logic");
    const archiveWrapEl = document.getElementById("archiveListWrap");
    const searchEl = document.getElementById("search");
    const modelEl = document.getElementById("modelFilter");
    const platEl = document.getElementById("platFilter");
    const indEl = document.getElementById("indFilter");
    const backdropEl = document.getElementById("backdrop");
    const drawerEl = document.getElementById("drawer");
    const fontStdBtn = document.getElementById("fontStd");
    const fontLgBtn = document.getElementById("fontLg");
    const themeDayBtn = document.getElementById("themeDay");
    const themeNightBtn = document.getElementById("themeNight");

    let activeDate = (archives[0] && archives[0].date) || daily.date || "";
    let activeAngleIdx = 0;
    let showAllAngles = false;
    let archiveStatus = "all";
    let archiveView = "compact";
    let archiveLimit = 12;
    let currentFilteredIds = cases.map(c => c.id);

    const STORE_READ = "fengsu_read_ids_v1";
    const STORE_STAR = "fengsu_star_ids_v1";
    const STORE_NOTES = "fengsu_notes_v1";

    function loadSet(key) { try { return new Set(JSON.parse(localStorage.getItem(key) || "[]")); } catch { return new Set(); } }
    function saveSet(key, set) { try { localStorage.setItem(key, JSON.stringify([...set])); } catch {} }
    function loadNotes() { try { return JSON.parse(localStorage.getItem(STORE_NOTES) || "{}"); } catch { return {}; } }
    function saveNotes(obj) { try { localStorage.setItem(STORE_NOTES, JSON.stringify(obj)); } catch {} }

    const readIds = loadSet(STORE_READ);
    const starIds = loadSet(STORE_STAR);
    const notesMap = loadNotes();

    function esc(s) {
      return String(s ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function formatParagraphs(text) {
      const raw = String(text ?? "").trim();
      if (!raw) return "";
      const blocks = raw.split(/\n{2,}/);
      const out = [];
      blocks.forEach(b => {
        const clean = b.trim();
        if (!clean) return;
        if (clean.length <= 95) { out.push(clean); return; }
        const sents = clean.split(/(?<=[。！？])/);
        let buf = "";
        sents.forEach(s => {
          if (!s.trim()) return;
          buf += s;
          if (buf.length >= 85) { out.push(buf.trim()); buf = ""; }
        });
        if (buf.trim()) out.push(buf.trim());
      });
      return out.map(p => `<p class="prose-p">${esc(p)}</p>`).join("");
    }

    function applyFontSize(large) {
      document.body.classList.toggle("large-text", large);
      fontStdBtn.classList.toggle("active", !large);
      fontLgBtn.classList.toggle("active", large);
      try { localStorage.setItem("fengsu_font_large", large ? "1" : "0"); } catch {}
    }
    function applyTheme(dark) {
      document.body.classList.toggle("dark-mode", dark);
      themeDayBtn.classList.toggle("active", !dark);
      themeNightBtn.classList.toggle("active", dark);
      try { localStorage.setItem("fengsu_dark_mode", dark ? "1" : "0"); } catch {}
    }
    fontStdBtn.onclick = () => applyFontSize(false);
    fontLgBtn.onclick = () => applyFontSize(true);
    themeDayBtn.onclick = () => applyTheme(false);
    themeNightBtn.onclick = () => applyTheme(true);
    try {
      applyFontSize(localStorage.getItem("fengsu_font_large") === "1");
      applyTheme(localStorage.getItem("fengsu_dark_mode") === "1");
    } catch {}

    function switchTab(tabName) {
      document.querySelectorAll(".glass-nav .tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tabName));
      document.querySelectorAll(".panel").forEach(p => p.classList.toggle("active", p.id === "panel-" + tabName));
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    document.querySelectorAll(".glass-nav .tab-btn").forEach(btn => {
      btn.onclick = () => switchTab(btn.dataset.tab);
    });

    function toggleStar(key, e) {
      if (e) e.stopPropagation();
      if (starIds.has(key)) starIds.delete(key); else starIds.add(key);
      saveSet(STORE_STAR, starIds);
      renderToday();
      renderArchive();
    }

    function renderAnglesInner(angles) {
      if (!angles.length) return "";
      const visible = showAllAngles ? angles : [angles[activeAngleIdx] || angles[0]];
      return `
        <div class="angle-tabs-row">
          <div class="angle-pills">
            ${angles.map((a, idx) => `
              <button class="angle-pill ${!showAllAngles && idx === activeAngleIdx ? "active" : ""}" data-idx="${idx}">
                视角 ${idx + 1}
              </button>
            `).join("")}
          </div>
          <button class="ghost-btn" id="toggleAllAngles">${showAllAngles ? "收起为单视角" : "展开全部视角"}</button>
        </div>
        <div>
          ${visible.map(a => `
            <div class="angle-block">
              <h3>${esc(a.angle_name)}</h3>
              ${formatParagraphs(a.reasoning)}
              <div class="tradeoff-quote">${esc(a.trade_offs)}</div>
            </div>
          `).join("")}
        </div>
      `;
    }

    function renderToday() {
      const thesis = summary.core_thesis || {};
      const angles = summary.b2b_thinking_angles || [];
      const curDaily = archives.find(a => a.date === activeDate) || daily || { items: [] };
      const items = curDaily.items || [];

      let readCount = 0;
      items.forEach(d => {
        const mc = cases.find(c => c.source_url === d.url);
        const key = mc ? mc.id : d.url;
        if (readIds.has(key)) readCount++;
      });
      const pct = items.length ? Math.round((readCount / items.length) * 100) : 0;

      document.getElementById("navDate").textContent = curDaily.date || summary.updated_at || "";

      const viewDate = curDaily.date || "";
      const sumDate = summary.updated_at || "";
      const thesisEyebrow = (sumDate && viewDate && viewDate > sumDate)
        ? `近期核心底层判断 · 沉淀于 ${sumDate}`
        : `今日核心底层判断 · ${sumDate || viewDate}`;

      const tagFreq = {};
      items.forEach(d => (d.matched_tags || []).forEach(t => { tagFreq[t] = (tagFreq[t] || 0) + 1; }));
      const topTags = Object.entries(tagFreq).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([t]) => t);
      const focusLine = topTags.length ? `今日聚焦：${topTags.join(" · ")}` : "点击卡片阅读摘要或逻辑拆解";

      todayEl.innerHTML = `
        <div class="today-bar">
          <div class="date-picker-wrap">
            <span>归档日期：</span>
            <select id="dailyDateSelect">
              ${archives.map(a => `<option value="${esc(a.date)}" ${a.date === activeDate ? "selected" : ""}>${esc(a.date)}（${(a.items || []).length} 条）</option>`).join("")}
            </select>
          </div>
          <div class="progress-wrap">
            <span>今日已读 <strong>${readCount} / ${items.length}</strong></span>
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
          </div>
        </div>

        <article class="thesis-card">
          <div class="eyebrow">${esc(thesisEyebrow)}</div>
          <h1>${esc(thesis.title || "")}</h1>
          ${formatParagraphs(thesis.body || "")}
        </article>

        <div class="sec-head">
          <h2>今日 5 条实时商业情报</h2>
          <span>${esc(focusLine)}</span>
        </div>
        <div class="daily-list">
          ${items.length ? items.map((d, idx) => {
            const mc = cases.find(c => c.source_url === d.url);
            const key = mc ? mc.id : d.url;
            const isRead = readIds.has(key);
            const isStar = starIds.has(key);
            const hasNote = Boolean((notesMap[key] || "").trim());
            return `
              <div class="daily-item ${isRead ? "is-read" : ""}" data-case-id="${mc ? esc(mc.id) : ""}" data-url="${esc(d.url)}">
                <div class="daily-row">
                  <span class="unread-dot" title="${isRead ? "已读" : "未读"}"></span>
                  <div class="daily-content">
                    <div class="daily-top">
                      <span><strong>0${idx + 1} · ${esc(d.source)}</strong></span>
                      <span class="daily-right-meta">
                        <span class="note-badge">${mc ? `深度拆解 · ${mc.read_minutes || 2}分` : "实时速览"}</span>
                        <button class="icon-star ${isStar ? "starred" : ""}" data-star="${esc(key)}" title="收藏">${isStar ? "★" : "☆"}</button>
                      </span>
                    </div>
                    <h4>${esc(d.title)}${hasNote ? `<span class="note-badge">✎</span>` : ""}</h4>
                    <p>${esc(d.snippet || "")}</p>
                  </div>
                </div>
              </div>
            `;
          }).join("") : `<div class="daily-item">该日期暂无抓取记录。</div>`}
        </div>

        <div class="sec-head">
          <h2>球衣源头工厂 · 今日思路参考</h2>
          <span>单视角聚焦阅读，按需切换</span>
        </div>
        <div class="angles-shell" id="anglesShell">${renderAnglesInner(angles)}</div>
      `;

      const dateSel = document.getElementById("dailyDateSelect");
      if (dateSel) dateSel.onchange = () => { activeDate = dateSel.value; renderToday(); };

      todayEl.querySelectorAll(".daily-item").forEach(row => {
        row.onclick = () => {
          const cid = row.dataset.caseId;
          const item = cid ? cases.find(c => c.id === cid) : null;
          if (item) {
            openDrawer(item);
          } else if (row.dataset.url) {
            const dItem = items.find(x => x.url === row.dataset.url);
            if (dItem) openDailyDrawer(dItem);
          }
        };
      });
      todayEl.querySelectorAll(".icon-star").forEach(btn => {
        btn.onclick = (e) => toggleStar(btn.dataset.star, e);
      });

      const bindAngles = () => {
        const shell = document.getElementById("anglesShell");
        shell.querySelectorAll(".angle-pill").forEach(btn => {
          btn.onclick = () => {
            showAllAngles = false;
            activeAngleIdx = Number(btn.dataset.idx);
            shell.innerHTML = renderAnglesInner(angles);
            bindAngles();
          };
        });
        const tg = document.getElementById("toggleAllAngles");
        if (tg) tg.onclick = () => { showAllAngles = !showAllAngles; shell.innerHTML = renderAnglesInner(angles); bindAngles(); };
      };
      bindAngles();
    }

    function renderLogicSystem() {
      const dims = summary.logic_dimensions || [];
      const evo = summary.evolution_log || [];

      const modelCounts = {};
      cases.forEach(c => (c.mental_models || []).forEach(m => { modelCounts[m] = (modelCounts[m] || 0) + 1; }));
      const modelEntries = Object.entries(modelCounts).sort((a, b) => b[1] - a[1]);

      logicEl.innerHTML = `
        <div class="shelf-card">
          <div class="eyebrow" style="margin-bottom:4px;">思维模型书架 · 按模型调取实证案例</div>
          <div class="shelf-pills">
            ${modelEntries.map(([m, cnt]) => `<button class="shelf-pill" data-model="${esc(m)}">${esc(m)} (${cnt})</button>`).join("")}
          </div>
        </div>

        <div class="sec-head" style="margin-top:8px;">
          <h2>四大底层商业逻辑支柱</h2>
          <span>默认只看核心结论与要点，需要深究再点开推演</span>
        </div>
        <div class="dim-grid">
          ${dims.map((d, i) => `
            <article class="dim-card">
              <div class="dim-num">PILLAR 0${i + 1}</div>
              <h3>${esc(d.dimension)}</h3>
              <div class="dim-q">${esc(d.core_question)}</div>
              <ul class="mech-list">${(d.key_mechanisms || []).map(m => `<li>${esc(m)}</li>`).join("")}</ul>
              <div>
                <button class="ghost-btn toggle-deep-btn" data-idx="${i}">展开深度推演 ▾</button>
              </div>
              <div class="deep-box" id="deepBox-${i}">${formatParagraphs(d.deep_analysis)}</div>
              <div class="rel-cases">
                ${(d.related_cases || []).map(title => {
                  const found = cases.find(c => c.title === title || c.title.includes(title.slice(0, 8)));
                  return found ? `<button class="rel-pill" data-id="${esc(found.id)}">实证：${esc(found.title.slice(0, 14))}…</button>` : "";
                }).join("")}
              </div>
            </article>
          `).join("")}
        </div>

        <div class="sec-head">
          <h2>每日思维演进日志</h2>
          <span>文章会随时间变多，认知体系持续沉淀</span>
        </div>
        <div class="evo-list">
          ${evo.map(e => `
            <div class="evo-item">
              <div class="evo-meta">${esc(e.date)} · ${esc(e.milestone)}</div>
              <p>${esc(e.takeaway)}</p>
            </div>
          `).join("")}
        </div>
      `;

      logicEl.querySelectorAll(".shelf-pill").forEach(btn => {
        btn.onclick = () => {
          modelEl.value = btn.dataset.model;
          archiveStatus = "all";
          document.querySelectorAll("#statusPills .status-pill").forEach(p => p.classList.toggle("active", p.dataset.status === "all"));
          renderArchive();
          switchTab("archive");
        };
      });
      logicEl.querySelectorAll(".toggle-deep-btn").forEach(btn => {
        btn.onclick = () => {
          const box = document.getElementById("deepBox-" + btn.dataset.idx);
          const open = box.classList.toggle("open");
          btn.textContent = open ? "收起深度推演 ▴" : "展开深度推演 ▾";
        };
      });
      logicEl.querySelectorAll(".rel-pill").forEach(btn => {
        btn.onclick = () => {
          const item = cases.find(c => c.id === btn.dataset.id);
          if (item) openDrawer(item);
        };
      });
    }

    function initFilters() {
      const models = [...new Set(cases.flatMap(c => c.mental_models || []))];
      const plats = [...new Set(cases.map(c => c.platform))];
      const inds = [...new Set(cases.map(c => c.industry))];
      models.forEach(x => modelEl.add(new Option(x, x)));
      plats.forEach(x => platEl.add(new Option(x, x)));
      inds.forEach(x => indEl.add(new Option(x, x)));
    }

    function renderArchive() {
      const q = searchEl.value.trim().toLowerCase();
      const md = modelEl.value;
      const pl = platEl.value;
      const ind = indEl.value;

      const filtered = cases.filter(c => {
        if (archiveStatus === "unread" && readIds.has(c.id)) return false;
        if (archiveStatus === "starred" && !starIds.has(c.id)) return false;
        if (archiveStatus === "noted" && !(notesMap[c.id] || "").trim()) return false;
        if (md && !(c.mental_models || []).includes(md)) return false;
        if (pl && c.platform !== pl) return false;
        if (ind && c.industry !== ind) return false;
        if (q && !JSON.stringify(c).toLowerCase().includes(q)) return false;
        return true;
      });

      currentFilteredIds = filtered.map(c => c.id);
      const visible = filtered.slice(0, archiveLimit);

      if (!visible.length) {
        archiveWrapEl.innerHTML = `<div class="daily-list"><div class="daily-item" style="cursor:default;">暂无符合当前筛选条件的案例。</div></div>`;
        return;
      }

      let html = "";
      if (archiveView === "compact") {
        const groups = {};
        visible.forEach(c => {
          const g = c.captured_at || "其他";
          if (!groups[g]) groups[g] = [];
          groups[g].push(c);
        });
        html = Object.keys(groups).sort().reverse().map(dateKey => `
          <div class="date-group-title">${esc(dateKey)} · ${groups[dateKey].length} 篇</div>
          <div class="compact-list">
            ${groups[dateKey].map(c => {
              const isRead = readIds.has(c.id);
              const isStar = starIds.has(c.id);
              const hasNote = Boolean((notesMap[c.id] || "").trim());
              return `
                <div class="compact-row ${isRead ? "is-read" : ""}" data-id="${esc(c.id)}">
                  <span class="unread-dot"></span>
                  <div class="compact-main">
                    <div class="compact-title">${esc(c.title)}${hasNote ? `<span class="note-badge">✎ 有笔记</span>` : ""}</div>
                    <div class="compact-sub">${esc(c.core_logic)}</div>
                    <div class="compact-meta">
                      <span>${esc(c.platform)}</span>
                      <span>· ${esc((c.mental_models || []).slice(0, 2).join(" / "))}</span>
                      <span>· 约 ${c.read_minutes || 2} 分钟</span>
                    </div>
                  </div>
                  <button class="icon-star ${isStar ? "starred" : ""}" data-star="${esc(c.id)}">${isStar ? "★" : "☆"}</button>
                </div>
              `;
            }).join("")}
          </div>
        `).join("");
      } else {
        html = `<div class="cases-grid">
          ${visible.map(c => {
            const isRead = readIds.has(c.id);
            const isStar = starIds.has(c.id);
            const hasNote = Boolean((notesMap[c.id] || "").trim());
            return `
              <article class="card ${isRead ? "is-read" : ""}" data-id="${esc(c.id)}">
                <div class="badges">
                  ${(c.mental_models || []).slice(0, 2).map(m => `<span class="badge badge-model">${esc(m)}</span>`).join("")}
                  <span class="badge badge-plat">${esc(c.platform)}</span>
                </div>
                <h3>${esc(c.title)}${hasNote ? `<span class="note-badge">✎ 有笔记</span>` : ""}</h3>
                <div class="logic-quote">${esc(c.core_logic)}</div>
                <div class="card-foot">
                  <span>约 ${c.read_minutes || 2} 分钟 · ${esc(c.published_at)}</span>
                  <button class="icon-star ${isStar ? "starred" : ""}" data-star="${esc(c.id)}">${isStar ? "★" : "☆"}</button>
                </div>
              </article>
            `;
          }).join("")}
        </div>`;
      }

      if (filtered.length > archiveLimit) {
        html += `<div class="load-more-wrap"><button class="ghost-btn" id="loadMoreBtn">加载更多（剩余 ${filtered.length - archiveLimit} 篇）</button></div>`;
      }

      archiveWrapEl.innerHTML = html;

      archiveWrapEl.querySelectorAll(".compact-row, .card").forEach(el => {
        el.onclick = () => {
          const item = cases.find(x => x.id === el.dataset.id);
          if (item) openDrawer(item);
        };
      });
      archiveWrapEl.querySelectorAll(".icon-star").forEach(btn => {
        btn.onclick = (e) => toggleStar(btn.dataset.star, e);
      });
      const lm = document.getElementById("loadMoreBtn");
      if (lm) lm.onclick = () => { archiveLimit += 12; renderArchive(); };
    }

    function toCopyText(c) {
      const b2b = c.b2b_reference_angles;
      const note = (notesMap[c.id] || "").trim();
      return [
        `# ${c.title}`,
        `核心逻辑：${c.core_logic}`,
        `思维模型：${(c.mental_models || []).join(" / ")}`,
        `\n【反面思考与前提】\n- ${(c.critical_thinking.prerequisites || []).join("\n- ")}`,
        `\n【球衣源头工厂多维思路参考】`,
        `产品供给视角：${b2b.product_supply}`,
        `流量信任视角：${b2b.traffic_trust}`,
        `渠道复利视角：${b2b.channel_compounding}`,
        note ? `\n【我的随手启发】\n${note}` : ""
      ].filter(Boolean).join("\n");
    }

    function openDailyDrawer(d) {
      const key = d.url;
      readIds.add(key);
      saveSet(STORE_READ, readIds);
      renderToday();

      const isStar = starIds.has(key);
      const savedNote = notesMap[key] || "";
      const bodyText = d.excerpt || d.snippet || "暂无正文节选，请点击右上角「阅读原文」。";

      drawerEl.innerHTML = `
        <div class="drawer-sticky">
          <span style="font-size:13px;color:var(--muted);">实时速览 · ${esc(d.source)}</span>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <button class="icon-star ${isStar ? "starred" : ""}" id="drawerStarBtn" title="收藏">${isStar ? "★ 已收藏" : "☆ 收藏"}</button>
            <button class="btn" id="dailySendIpBtn">送去 IP 口播</button>
            <button class="btn" id="dailySendViralBtn">送去爆款图文</button>
            <button class="btn" id="dailySendGeoBtn">送去 GEO</button>
            <button class="btn" id="dailyCopyBtn">复制思路</button>
            <a class="btn btn-primary" href="${esc(d.url)}" target="_blank" rel="noopener">阅读原文 ↗</a>
            <button class="btn" id="closeBtn">关闭</button>
          </div>
        </div>
        <div class="read-progress"><div class="read-progress-bar" id="readProgressBar"></div></div>
        <div class="drawer-body">
          <div class="badges" style="margin-bottom:8px;">
            ${(d.matched_tags || []).map(t => `<span class="badge badge-model">${esc(t)}</span>`).join("")}
            <span class="badge badge-plat">${esc(d.source)}</span>
          </div>
          <h2>${esc(d.title)}</h2>
          <div style="font-size:13px;color:var(--muted);margin-bottom:18px;">发布/抓取：${esc(d.published_at || d.fetched_at || "")} · 约 ${d.char_count || 0} 字</div>
          <div class="reader-sec" style="margin-top:0;">
            <h4>实时正文核心节选</h4>
            ${formatParagraphs(String(bodyText).replace(/\s*·\s*(?=\d+\.\s)/g, "\n"))}
          </div>
          <div class="reader-sec">
            <h4>✎ 我的随手启发 <span id="noteSavedHint" style="font-weight:400;font-size:12px;color:var(--muted);">（自动保存至本机）</span></h4>
            <textarea class="note-box" id="caseNoteInput" placeholder="记一句给自己的思考备忘…">${esc(savedNote)}</textarea>
          </div>
        </div>
      `;

      drawerEl.scrollTop = 0;
      const bar = document.getElementById("readProgressBar");
      drawerEl.onscroll = () => {
        const maxScroll = drawerEl.scrollHeight - drawerEl.clientHeight;
        if (bar) bar.style.width = maxScroll > 0 ? `${Math.min(100, Math.round((drawerEl.scrollTop / maxScroll) * 100))}%` : "0%";
      };
      document.getElementById("closeBtn").onclick = () => backdropEl.classList.remove("open");
      document.getElementById("drawerStarBtn").onclick = () => {
        toggleStar(key);
        const nowStar = starIds.has(key);
        const sb = document.getElementById("drawerStarBtn");
        sb.classList.toggle("starred", nowStar);
        sb.textContent = nowStar ? "★ 已收藏" : "☆ 收藏";
      };
      const dailyPrompt = `${d.title}\n${bodyText.slice(0, 260)}`;
      document.getElementById("dailySendIpBtn").onclick = () => window.FengsuHubBridge && window.FengsuHubBridge.dispatchTo("ip-writer", { prompt: dailyPrompt, title: d.title, body: bodyText.slice(0, 360), sourceApp: "biz-radar" });
      document.getElementById("dailySendViralBtn").onclick = () => window.FengsuHubBridge && window.FengsuHubBridge.dispatchTo("viral-workbench", { prompt: dailyPrompt, title: d.title, body: bodyText.slice(0, 360), sourceApp: "biz-radar" });
      document.getElementById("dailySendGeoBtn").onclick = () => window.FengsuHubBridge && window.FengsuHubBridge.dispatchTo("geo-dispatch", { prompt: d.title, title: d.title, body: bodyText.slice(0, 360), sourceApp: "biz-radar" });
      document.getElementById("dailyCopyBtn").onclick = async () => {
        const txt = `# ${d.title}\n来源：${d.source}\n\n${bodyText}`;
        try { await navigator.clipboard.writeText(txt); } catch {
          const ta = document.createElement("textarea"); ta.value = txt; ta.style.cssText = "position:fixed;opacity:0;";
          document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); } catch {} document.body.removeChild(ta);
        }
        document.getElementById("dailyCopyBtn").textContent = "已复制";
      };
      const noteInput = document.getElementById("caseNoteInput");
      const noteHint = document.getElementById("noteSavedHint");
      noteInput.oninput = () => {
        const val = noteInput.value;
        if (val.trim()) notesMap[key] = val; else delete notesMap[key];
        saveNotes(notesMap);
        noteHint.textContent = "（已自动保存）";
        renderToday();
      };
      backdropEl.dataset.activeId = key;
      backdropEl.classList.add("open");
    }

    function openDrawer(c) {
      readIds.add(c.id);
      saveSet(STORE_READ, readIds);
      renderToday();
      renderArchive();

      const be = c.business_essence;
      const tl = c.traffic_logic;
      const cl = c.conversion_logic;
      const ct = c.critical_thinking;
      const b2b = c.b2b_reference_angles;
      const isStar = starIds.has(c.id);
      const savedNote = notesMap[c.id] || "";

      const idx = currentFilteredIds.indexOf(c.id);
      const prevId = idx > 0 ? currentFilteredIds[idx - 1] : null;
      const nextId = (idx >= 0 && idx < currentFilteredIds.length - 1) ? currentFilteredIds[idx + 1] : null;

      drawerEl.innerHTML = `
        <div class="drawer-sticky">
          <span style="font-size:13px;color:var(--muted);">约 ${c.read_minutes || 2} 分钟 · ${esc(c.platform)}</span>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <button class="icon-star ${isStar ? "starred" : ""}" id="drawerStarBtn" title="收藏">${isStar ? "★ 已收藏" : "☆ 收藏"}</button>
            <button class="btn" id="sendToIpBtn" title="带入球衣厂思路生成 IP 口播/软文">送去 IP 口播</button>
            <button class="btn" id="sendToViralBtn" title="带入球衣厂思路生成爆款图文">送去爆款图文</button>
            <button class="btn" id="sendToGeoBtn" title="带入球衣厂思路生成 GEO 问答">送去 GEO</button>
            <button class="btn btn-primary" id="copyBtn">复制思路</button>
            <button class="btn" id="closeBtn">关闭</button>
          </div>
        </div>
        <div class="read-progress"><div class="read-progress-bar" id="readProgressBar"></div></div>
        <div class="drawer-body">
          <div class="badges" style="margin-bottom:8px;">
            ${(c.mental_models || []).map(m => `<span class="badge badge-model">${esc(m)}</span>`).join("")}
          </div>
          <h2>${esc(c.title)}</h2>
          <div class="logic-quote" style="margin-bottom:12px;"><strong>一句话核心逻辑：</strong>${esc(c.core_logic)}</div>

          <div class="reader-sec" id="sec5" style="background:rgba(24,24,27,0.02);padding:14px;border-radius:10px;border:1px solid var(--border);">
            <h4>⚡ 怎么用到锋速卖货 / 拍视频（直接可借鉴）</h4>
            <div class="kv"><strong>产品与供给：</strong>${esc(b2b.product_supply)}</div>
            <div class="kv"><strong>流量与信任：</strong>${esc(b2b.traffic_trust)}</div>
            <div class="kv"><strong>渠道与复利：</strong>${esc(b2b.channel_compounding)}</div>
          </div>

          <details class="reader-sec" style="margin-top:14px;">
            <summary style="cursor:pointer;font-weight:600;font-size:13.5px;color:var(--muted);">查看原案例深度拆解（本质 / 流量 / 信任 / 边界）</summary>
            <div style="font-size:12.5px;color:var(--muted);margin:8px 0;">原文：<a href="${esc(c.source_url)}" target="_blank" rel="noopener">${esc(c.source_title)}</a>（${esc(c.published_at)}）</div>
            <div class="reader-sec" id="sec1">
              <h4>01 / 生意本质与成本利润账</h4>
              <div class="kv"><strong>真实变现业务：</strong>${esc(be.revenue_source)}</div>
              <div class="kv"><strong>业绩/交付证据：</strong><ul>${(be.real_evidence || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
              <div class="kv"><strong>底层经济账：</strong>${esc(be.underlying_economics)}</div>
            </div>
            <div class="reader-sec" id="sec2">
              <h4>02 / 流量底层机制</h4>
              <div class="kv"><strong>注意力抓手：</strong>${esc(tl.attention_mechanism)}</div>
              <div class="kv"><strong>平台机制契合：</strong>${esc(tl.platform_dynamics)}</div>
              <div class="kv"><strong>心理驱动因素：</strong><ul>${(tl.psychological_drivers || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
            </div>
            <div class="reader-sec" id="sec3">
              <h4>03 / 信任架构与复利闭环</h4>
              <div class="kv"><strong>信任如何层层建立：</strong><ul>${(cl.trust_architecture || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
              <div class="kv"><strong>真实决策路径：</strong><ol>${(cl.decision_path || []).map(x => `<li>${esc(String(x).replace(/^\d+\.\s*/, ""))}</li>`).join("")}</ol></div>
              <div class="kv"><strong>复利循环机制：</strong>${esc(cl.compounding_loop)}</div>
            </div>
            <div class="reader-sec" id="sec4">
              <h4>04 / 反面思考与边界条件</h4>
              <div class="kv"><strong>成立前提：</strong><ul>${(ct.prerequisites || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
              <div class="kv"><strong>常见失效与踩坑点：</strong><ul>${(ct.failure_modes || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
            </div>
          </details>

          <div class="reader-sec" id="sec6">
            <h4>✎ 我的随手启发 <span id="noteSavedHint" style="font-weight:400;font-size:12px;color:var(--muted);">（自动保存至本机）</span></h4>
            <textarea class="note-box" id="caseNoteInput" placeholder="读完这篇有什么联想？记一句给自己的思路备忘…">${esc(savedNote)}</textarea>
          </div>

          <div class="drawer-pager">
            ${prevId ? `<button class="ghost-btn" id="prevCaseBtn">← 上一篇</button>` : `<span></span>`}
            ${nextId ? `<button class="ghost-btn" id="nextCaseBtn">下一篇 →</button>` : `<span></span>`}
          </div>
        </div>
      `;

      drawerEl.scrollTop = 0;
      const bar = document.getElementById("readProgressBar");
      drawerEl.onscroll = () => {
        const maxScroll = drawerEl.scrollHeight - drawerEl.clientHeight;
        bar.style.width = maxScroll > 0 ? `${Math.min(100, Math.round((drawerEl.scrollTop / maxScroll) * 100))}%` : "0%";
      };

      drawerEl.querySelectorAll(".anchor-btn").forEach(b => {
        b.onclick = () => {
          const target = document.getElementById(b.dataset.sec);
          if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
        };
      });
      document.getElementById("closeBtn").onclick = () => backdropEl.classList.remove("open");
      document.getElementById("drawerStarBtn").onclick = () => {
        toggleStar(c.id);
        const nowStar = starIds.has(c.id);
        const sb = document.getElementById("drawerStarBtn");
        sb.classList.toggle("starred", nowStar);
        sb.textContent = nowStar ? "★ 已收藏" : "☆ 收藏";
      };
      const markUnreadBtn = document.getElementById("markUnreadBtn");
      if (markUnreadBtn) markUnreadBtn.onclick = () => {
        readIds.delete(c.id);
        saveSet(STORE_READ, readIds);
        renderToday();
        renderArchive();
        backdropEl.classList.remove("open");
      };
      document.getElementById("copyBtn").onclick = async () => {
        const txt = toCopyText(c);
        try { await navigator.clipboard.writeText(txt); } catch {
          const ta = document.createElement("textarea"); ta.value = txt; ta.style.cssText = "position:fixed;opacity:0;";
          document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); } catch {} document.body.removeChild(ta);
        }
        document.getElementById("copyBtn").textContent = "已复制";
      };
      const noteInput = document.getElementById("caseNoteInput");
      const noteHint = document.getElementById("noteSavedHint");
      noteInput.oninput = () => {
        const val = noteInput.value;
        if (val.trim()) notesMap[c.id] = val; else delete notesMap[c.id];
        saveNotes(notesMap);
        noteHint.textContent = "（已自动保存）";
        renderToday();
        renderArchive();
      };
      const prevBtn = document.getElementById("prevCaseBtn");
      if (prevBtn) prevBtn.onclick = () => { const item = cases.find(x => x.id === prevId); if (item) openDrawer(item); };
      const nextBtn = document.getElementById("nextCaseBtn");
      if (nextBtn) nextBtn.onclick = () => { const item = cases.find(x => x.id === nextId); if (item) openDrawer(item); };
      const b2bBrief = `${c.title}\n核心逻辑：${c.core_logic || ''}\n球衣厂落地思路：${b2b.traffic_trust || ''}；${b2b.product_supply || ''}`;
      const sendIpBtn = document.getElementById("sendToIpBtn");
      if (sendIpBtn) sendIpBtn.onclick = () => {
        if (window.FengsuHubBridge && window.FengsuHubBridge.dispatchTo) window.FengsuHubBridge.dispatchTo("ip-writer", { prompt: b2bBrief, title: c.title, body: b2bBrief, sourceApp: "biz-radar" });
      };
      const sendViralBtn = document.getElementById("sendToViralBtn");
      if (sendViralBtn) sendViralBtn.onclick = () => {
        if (window.FengsuHubBridge && window.FengsuHubBridge.dispatchTo) window.FengsuHubBridge.dispatchTo("viral-workbench", { prompt: b2bBrief, title: c.title, body: b2bBrief, sourceApp: "biz-radar" });
      };
      const sendGeoBtn = document.getElementById("sendToGeoBtn");
      if (sendGeoBtn) sendGeoBtn.onclick = () => {
        if (window.FengsuHubBridge && window.FengsuHubBridge.dispatchTo) window.FengsuHubBridge.dispatchTo("geo-dispatch", { prompt: c.title, title: c.title, body: b2bBrief, sourceApp: "biz-radar" });
      };

      backdropEl.dataset.activeId = c.id;
      backdropEl.classList.add("open");
    }

    backdropEl.addEventListener("click", (e) => {
      if (e.target === backdropEl) backdropEl.classList.remove("open");
    });
    document.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) || "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        if (e.key === "Escape") e.target.blur();
        return;
      }
      if (e.key === "Escape") { backdropEl.classList.remove("open"); return; }
      if (e.key === "/" && document.getElementById("panel-archive").classList.contains("active")) {
        e.preventDefault(); searchEl.focus(); return;
      }
      if (backdropEl.classList.contains("open")) {
        const curId = backdropEl.dataset.activeId;
        const idx = currentFilteredIds.indexOf(curId);
        if (e.key === "ArrowLeft" && idx > 0) {
          const item = cases.find(x => x.id === currentFilteredIds[idx - 1]);
          if (item) openDrawer(item);
        } else if (e.key === "ArrowRight" && idx >= 0 && idx < currentFilteredIds.length - 1) {
          const item = cases.find(x => x.id === currentFilteredIds[idx + 1]);
          if (item) openDrawer(item);
        }
      }
    });

    document.getElementById("exportNotesBtn").onclick = async () => {
      const entries = Object.entries(notesMap).filter(([, v]) => (v || "").trim());
      if (!entries.length) { alert("你还没有写过随手启发笔记，点开任意案例滑到底部即可记录。"); return; }
      const md = entries.map(([cid, text]) => {
        const c = cases.find(x => x.id === cid);
        const d = !c ? dailyItems.find(x => x.url === cid) : null;
        const heading = c ? c.title : (d ? d.title : cid);
        return `## ${heading}\n\n${text.trim()}\n`;
      }).join("\n---\n\n");
      try {
        await navigator.clipboard.writeText(md);
        document.getElementById("exportNotesBtn").textContent = `已复制 ${entries.length} 条笔记`;
        setTimeout(() => { document.getElementById("exportNotesBtn").textContent = "导出我的笔记"; }, 2000);
      } catch {
        const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "我的商业逻辑启发笔记.md";
        a.click();
      }
    };

    document.querySelectorAll("#statusPills .status-pill").forEach(btn => {
      btn.onclick = () => {
        document.querySelectorAll("#statusPills .status-pill").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        archiveStatus = btn.dataset.status;
        archiveLimit = 12;
        renderArchive();
      };
    });
    document.getElementById("viewCompactBtn").onclick = () => {
      archiveView = "compact";
      document.getElementById("viewCompactBtn").classList.add("active");
      document.getElementById("viewCardBtn").classList.remove("active");
      renderArchive();
    };
    document.getElementById("viewCardBtn").onclick = () => {
      archiveView = "card";
      document.getElementById("viewCardBtn").classList.add("active");
      document.getElementById("viewCompactBtn").classList.remove("active");
      renderArchive();
    };

    [searchEl, modelEl, platEl, indEl].forEach(el => {
      el.addEventListener("input", () => { archiveLimit = 12; renderArchive(); });
      el.addEventListener("change", () => { archiveLimit = 12; renderArchive(); });
    });

    renderToday();
    renderLogicSystem();
    initFilters();
    renderArchive();
    window.addEventListener("message", ev => {
      if (ev.data && ev.data.type === "fengsu:theme") applyTheme(ev.data.theme === "dark");
    });
  </script>
</body>
</html>
"""


def build_all() -> tuple[int, Path, Path]:
    """Generate site/index.html, site/data.json, board.html, cases/*.md, and INDEX.md."""
    cases = load_cases(CASES_DIR)
    daily = load_json_or_default(DAILY_LATEST_PATH, {"date": "", "items": []})
    daily_archives = load_daily_archives(DAILY_DIR)
    summary = load_json_or_default(
        SUMMARY_PATH,
        {"updated_at": "", "core_thesis": {}, "logic_dimensions": [], "b2b_thinking_angles": [], "evolution_log": []},
    )

    for c in cases:
        (CASES_DIR / f"{c['id']}.md").write_text(render_case_markdown(c), encoding="utf-8")

    INDEX_PATH.write_text(render_index_markdown(cases, daily), encoding="utf-8")

    site_data = {"summary": summary, "cases": cases, "daily": daily, "daily_archives": daily_archives}
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    SITE_DATA_PATH.write_text(json.dumps(site_data, ensure_ascii=False, indent=2), encoding="utf-8")

    safe_json = json.dumps(site_data, ensure_ascii=False).replace("</", "<\\/")
    built_at = datetime.now(BJ_TZ).strftime("%Y-%m-%d %H:%M")
    html = HTML_TEMPLATE.replace("__SITE_DATA__", safe_json).replace("__BUILT_AT__", built_at)
    SITE_INDEX_PATH.write_text(html, encoding="utf-8")
    BOARD_PATH.write_text(html, encoding="utf-8")
    return len(cases), SITE_INDEX_PATH, BOARD_PATH


def main() -> int:
    count, site_path, board_path = build_all()
    print(f"已构建 {count} 篇深度逻辑拆解 -> site/{site_path.name}, {board_path.name}, INDEX.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
