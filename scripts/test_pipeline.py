#!/usr/bin/env python3
"""Self-check tests for Scrapling, daily discovery, logic-review schema, and site build."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import build_site
import daily_discover
import fetch as fetch_mod
import scrapling
from scrapling.fetchers import Fetcher, StealthyFetcher

FORBIDDEN_TERMS = ("高斐体育", "15000㎡", "安踏授权", "鸿星尔克授权", "30万件月出货", "节省30%")
DISPATCH_PHRASES = ("一图看懂", "本周必试", "直接照抄")


def test_scrapling_and_helpers() -> None:
    assert hasattr(Fetcher, "get")
    assert hasattr(StealthyFetcher, "fetch")
    assert scrapling.__version__
    assert fetch_mod.detect_platform("https://m.ebrun.com/726148.html") == "m.ebrun.com"
    sc, hits = daily_discover.score_candidate("源头工厂抖音获客转化案例")
    assert sc >= 15 and "工厂" in hits and "获客" in hits
    promo_sc, _ = daily_discover.score_candidate("某某办公版向全国商家送会员")
    assert promo_sc < 3, f"促销软广应被过滤，当前得分: {promo_sc}"


def test_daily_and_summary() -> None:
    latest = json.loads((PROJECT_ROOT / "daily" / "latest.json").read_text(encoding="utf-8"))
    assert latest["actual_count"] >= 1 and len(latest["items"]) >= 1
    for item in latest["items"]:
        assert item["status"] == "ok" and item["char_count"] >= 400
        for noise in ("– 人人都是产品经理", "- 亿邦动力", "｜SocialBeta", "总1：", "{{"):
            assert noise not in item["title"] and noise not in item["snippet"], f"存在未清洗噪声: {noise}"

    summary = json.loads((PROJECT_ROOT / "summary.json").read_text(encoding="utf-8"))
    assert summary.get("core_thesis", {}).get("title")
    assert len(summary.get("logic_dimensions", [])) >= 4
    assert len(summary.get("b2b_thinking_angles", [])) >= 4
    assert len(summary.get("evolution_log", [])) >= 1


def test_cases_compliance_and_site() -> None:
    cases = build_site.load_cases()
    assert len(cases) >= 5, "cases/ 下应至少有 5 篇深度逻辑拆解"
    for c in cases:
        assert (PROJECT_ROOT / "cases" / f"{c['id']}.md").exists()
        raw = json.dumps(c, ensure_ascii=False)
        for bad in FORBIDDEN_TERMS:
            assert bad not in raw, f"{c['id']} 命中禁用词: {bad}"

    for rel in ("site/index.html", "site/data.json", "board.html", "INDEX.md"):
        p = PROJECT_ROOT / rel
        assert p.exists(), f"缺少输出文件: {rel}"

    site_data = json.loads((PROJECT_ROOT / "site" / "data.json").read_text(encoding="utf-8"))
    assert len(site_data.get("daily_archives", [])) >= 1, "site/data.json 应包含 daily_archives"
    assert all(c.get("read_minutes", 0) >= 1 for c in site_data.get("cases", [])), "每条案例应含 read_minutes"

    site_html = (PROJECT_ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert "__SITE_DATA__" not in site_html
    assert "{{" not in site_html, "site/index.html 存在未清洗的模板残留 {{"
    for label in ("锋速 · 商业思维内参", "今日复盘", "逻辑体系", "案例归档", "展开深度推演", "切换日间/柔暗模式", "导出我的笔记", "思维模型书架", "og:title", "rel=\"icon\"", "（北京时间）"):
        assert label in site_html, f"site/index.html 缺少交互控件: {label}"
    assert "锋速体育" in site_html
    for bad in FORBIDDEN_TERMS + DISPATCH_PHRASES:
        assert bad not in site_html, f"site/index.html 命中禁用词或派单式文案: {bad}"

    wf_text = (PROJECT_ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(encoding="utf-8")
    assert "'13 0 * * *'" in wf_text and "'47 0 * * *'" in wf_text, "workflow 缺少避峰双定时 cron"
    assert "skip_if_today_exists" in daily_discover.run_daily.__code__.co_varnames, "daily_discover.run_daily 缺少幂等参数"


def main() -> int:
    test_scrapling_and_helpers()
    test_daily_and_summary()
    test_cases_compliance_and_site()
    print(f"ALL V2.1 LOGIC-REVIEW CHECKS PASSED (scrapling={scrapling.__version__}, cases={len(list((PROJECT_ROOT / 'cases').glob('*.json')))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
