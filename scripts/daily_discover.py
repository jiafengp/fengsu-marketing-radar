#!/usr/bin/env python3
"""Daily real-time marketing & business case discovery powered by Scrapling."""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

BJ_TZ = ZoneInfo("Asia/Shanghai")


def now_bj() -> datetime:
    """Return current Beijing time (Asia/Shanghai)."""
    return datetime.now(BJ_TZ)

from bs4 import BeautifulSoup
from scrapling.fetchers import Fetcher

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import fetch as fetch_mod

DAILY_DIR = PROJECT_ROOT / "daily"
RAW_DIR = PROJECT_ROOT / "raw"
CASES_DIR = PROJECT_ROOT / "cases"
HISTORY_PATH = RAW_DIR / "daily_history.json"

SOURCES = [
    {"name": "亿邦动力·零售", "url": "https://m.ebrun.com/retail/", "kind": "html", "pattern": r"m\.ebrun\.com/\d+\.html"},
    {"name": "亿邦动力", "url": "https://m.ebrun.com/", "kind": "html", "pattern": r"m\.ebrun\.com/\d+\.html"},
    {"name": "人人都是产品经理·运营", "url": "https://www.woshipm.com/category/operate", "kind": "html", "pattern": r"woshipm\.com/(operate|kol|share|pmd)/\d+\.html"},
    {"name": "36氪出海", "url": "https://letschuhai.com/", "kind": "html", "pattern": r"letschuhai\.com/[0-9a-f]{6,}"},
    {"name": "SocialBeta", "url": "https://socialbeta.com/", "kind": "html", "pattern": r"socialbeta\.com/t/|socialbeta\.com/article/"},
    {"name": "梅花网", "url": "https://www.meihua.info/", "kind": "html", "pattern": r"meihua\.info/article/\d+"},
    {"name": "钛媒体", "url": "https://www.tmtpost.com/rss.xml", "kind": "rss", "pattern": r"tmtpost\.com/\d+\.html"},
]

POSITIVE_WEIGHTS = {
    "获客": 5, "转化": 5, "爆款": 5, "爆品": 5, "私域": 5, "抖音": 4, "小红书": 4,
    "视频号": 4, "TikTok": 4, "工厂": 5, "源头": 5, "产业带": 5, "B端": 5, "代理": 4,
    "经销商": 4, "加盟": 4, "团购": 4, "复购": 4, "留存": 4, "转介绍": 4, "直播": 3,
    "带货": 4, "种草": 4, "IP": 3, "定制": 4, "服饰": 4, "服装": 4, "运动": 3,
    "增长": 3, "成交": 5, "出海": 3, "独立站": 3, "1688": 4, "店播": 4, "买手": 4,
    "门店": 3, "连锁": 3, "品牌": 2, "营销": 3, "零售": 2, "电商": 3, "生意": 3,
    "案例": 3, "拆解": 4, "复盘": 4, "底层逻辑": 5, "商业模式": 4, "方法论": 4, "实操": 3,
}

NEGATIVE_WEIGHTS = {
    "送会员": -8, "免费领": -8, "补贴": -6, "股价": -7, "IPO": -7, "融资": -6,
    "裁员": -7, "港口": -7, "电池": -6, "芯片": -7, "光刻机": -8, "自动驾驶": -7,
    "航天": -7, "火箭": -7, "临床": -7, "财报电话会": -7, "人事": -7, "任命": -7,
    "大模型参数": -7, "晶圆": -7,
}


def score_candidate(title: str) -> tuple[int, list[str]]:
    """Score title relevance for business/marketing/conversion value."""
    score = 0
    hits: list[str] = []
    lower = title.lower()
    for kw, w in POSITIVE_WEIGHTS.items():
        if kw.lower() in lower:
            score += w
            hits.append(kw)
    for kw, w in NEGATIVE_WEIGHTS.items():
        if kw.lower() in lower:
            score += w
    return score, hits


def _clean_title(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def discover_from_source(src: dict) -> list[dict]:
    """Extract article candidates from an RSS or HTML source page."""
    try:
        resp = Fetcher.get(src["url"], stealthy_headers=True, timeout=15)
        body = (resp.body or b"").decode("utf-8", errors="ignore")
    except Exception:
        return []

    candidates: list[dict] = []
    seen_urls: set[str] = set()
    pat = re.compile(src["pattern"], re.I)

    if src["kind"] == "rss":
        try:
            root = ET.fromstring(body)
            for item in root.findall(".//item")[:25]:
                title = _clean_title(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                if len(title) >= 8 and link and pat.search(link) and link not in seen_urls:
                    seen_urls.add(link)
                    sc, hits = score_candidate(title)
                    candidates.append({
                        "title": title,
                        "url": link,
                        "source": src["name"],
                        "published_at": pub[:25],
                        "score": sc,
                        "matched_tags": hits,
                    })
        except ET.ParseError:
            pass
        return candidates

    soup = BeautifulSoup(body, "lxml")
    for a in soup.find_all("a", href=True):
        href = urljoin(src["url"], a["href"].split("#")[0].strip())
        if not pat.search(href) or href in seen_urls:
            continue
        title = _clean_title(a.get_text(" "))
        if len(title) < 9 or len(title) > 90:
            continue
        seen_urls.add(href)
        sc, hits = score_candidate(title)
        candidates.append({
            "title": title,
            "url": href,
            "source": src["name"],
            "published_at": "",
            "score": sc,
            "matched_tags": hits,
        })
    return candidates[:20]


def load_seen_urls(reset_today: bool = False) -> set[str]:
    """Load previously captured URLs from history and existing cases."""
    seen: set[str] = set()
    today_str = now_bj().strftime("%Y-%m-%d")
    if HISTORY_PATH.exists() and not reset_today:
        data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        seen.update(data.get("urls", []))
    elif HISTORY_PATH.exists() and reset_today:
        data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        today_file = DAILY_DIR / f"{today_str}.json"
        today_urls = set()
        if today_file.exists():
            today_urls = {x["url"] for x in json.loads(today_file.read_text(encoding="utf-8")).get("items", [])}
        seen.update(u for u in data.get("urls", []) if u not in today_urls)

    for p in CASES_DIR.glob("*.json"):
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            if c.get("source_url"):
                seen.add(c["source_url"])
        except Exception:
            pass
    for p in DAILY_DIR.glob("????-??-??.json"):
        if reset_today and p.stem == today_str:
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            for item in d.get("items", []):
                if item.get("url"):
                    seen.add(item["url"])
        except Exception:
            pass
    return seen


def rank_diverse_candidates(all_candidates: list[dict], seen_urls: set[str]) -> list[dict]:
    """Deduplicate and interleave top candidates across different sources."""
    deduped: dict[str, dict] = {}
    for c in all_candidates:
        u = c["url"]
        if u in seen_urls:
            continue
        if u not in deduped or c["score"] > deduped[u]["score"]:
            deduped[u] = c

    by_source: dict[str, list[dict]] = {}
    for c in sorted(deduped.values(), key=lambda x: x["score"], reverse=True):
        if c["score"] < 3:
            continue
        by_source.setdefault(c["source"], []).append(c)

    ordered: list[dict] = []
    while any(by_source.values()):
        for src_name in list(by_source.keys()):
            if by_source[src_name]:
                ordered.append(by_source[src_name].pop(0))
    return ordered


def clean_article_title(title: str) -> str:
    """Strip common site suffixes from scraped article titles."""
    for sep in (" – 人人都是产品经理", " - 人人都是产品经理", " - 零售 - 亿邦动力", " - AI - 亿邦动力", " - 亿邦动力", "｜SocialBeta", " | SocialBeta"):
        if sep in title:
            title = title.split(sep)[0]
    return re.sub(r"\s+", " ", title).strip()


def make_summary_snippet(content: str, title: str = "", limit: int = 120) -> str:
    """Extract a concise 1-2 sentence summary skipping template/nav noise."""
    joined = " ".join(_clean_paragraphs(content, title)[:3])
    return (joined[:limit] + "…") if len(joined) > limit else joined


def make_clean_excerpt(content: str, title: str = "", max_chars: int = 900) -> str:
    """Extract multi-paragraph readable excerpt separated by blank lines."""
    paras = _clean_paragraphs(content, title)
    out: list[str] = []
    total = 0
    for p in paras:
        if total + len(p) > max_chars and out:
            break
        out.append(p)
        total += len(p)
    return "\n\n".join(out)


def _clean_paragraphs(content: str, title: str = "") -> list[str]:
    noise_tokens = (
        "{{", "}}", "开通会员", "立即登录", "点我注册", "查看权益", "分享:",
        "邦小白快读", "欢迎公众号后台留言", "精选每周值得关注", "总1：", "总：", "全文速览",
    )
    clean_title = re.sub(r"\s+", "", clean_article_title(title))
    paras: list[str] = []
    for raw_line in content.splitlines():
        p = raw_line.strip()
        if len(p) < 22 or any(tok in p for tok in noise_tokens):
            continue
        if clean_title and re.sub(r"\s+", "", p).startswith(clean_title[:12]):
            continue
        paras.append(p)
    return paras


def run_daily(
    limit: int = 5,
    dry_run: bool = False,
    reset_today: bool = False,
    fast_only: bool = False,
    skip_if_today_exists: bool = False,
) -> dict:
    """Discover and fetch up to `limit` fresh real-time articles."""
    today_str = now_bj().strftime("%Y-%m-%d")
    today_path = DAILY_DIR / f"{today_str}.json"
    if skip_if_today_exists and not reset_today and not dry_run and today_path.exists():
        try:
            existing = json.loads(today_path.read_text(encoding="utf-8"))
            if existing.get("actual_count", 0) >= limit:
                print(f"今日 ({today_str}) 已有 {existing['actual_count']} 条抓取记录，跳过重复抓取。")
                return existing
        except (OSError, json.JSONDecodeError):
            pass

    all_candidates: list[dict] = []
    for src in SOURCES:
        found = discover_from_source(src)
        all_candidates.extend(found)
        print(f"信源 [{src['name']}] 发现候选 {len(found)} 条")

    seen_urls = load_seen_urls(reset_today=reset_today)
    ranked = rank_diverse_candidates(all_candidates, seen_urls)
    print(f"过滤去重与相关性打分后可用候选：{len(ranked)} 条")

    if dry_run:
        for idx, c in enumerate(ranked[:15], 1):
            print(f"  {idx:2d}. [{c['score']:2d}分|{c['source']}] {c['title']} -> {c['url']}")
        return {"items": ranked[:limit], "dry_run": True}

    picked: list[dict] = []
    new_urls: list[str] = []
    for cand in ranked:
        if len(picked) >= limit:
            break
        print(f"抓取 ({len(picked)+1}/{limit}): [{cand['source']}] {cand['title']}")
        rec = fetch_mod.fetch_url(cand["url"], mode="fast" if fast_only else "auto")
        if rec["status"] != "ok" or rec["char_count"] < 400:
            print(f"  -> 跳过 (status={rec['status']}, chars={rec['char_count']})")
            continue
        _, md_path = fetch_mod.save_raw(rec, RAW_DIR)
        clean_t = clean_article_title(rec["title"])
        picked.append({
            "title": clean_t,
            "source": cand["source"],
            "platform": rec["platform"],
            "url": cand["url"],
            "published_at": cand["published_at"] or now_bj().strftime("%Y-%m-%d"),
            "fetched_at": rec["fetched_at"],
            "score": cand["score"],
            "matched_tags": cand["matched_tags"][:6],
            "char_count": rec["char_count"],
            "status": rec["status"],
            "snippet": make_summary_snippet(rec["content"], clean_t, limit=120),
            "excerpt": make_clean_excerpt(rec["content"], clean_t, max_chars=900),
            "raw_md": f"raw/{md_path.name}",
        })
        new_urls.append(cand["url"])
        print(f"  -> 入选 ({rec['char_count']} 字) saved={md_path.name}")

    today_str = now_bj().strftime("%Y-%m-%d")
    if not picked:
        print("\n本次未抓到符合条件的新文章，保留既有 daily/latest.json，跳过空写。")
        return {"date": today_str, "actual_count": 0, "items": []}

    payload = {
        "date": today_str,
        "generated_at": now_bj().isoformat(timespec="seconds"),
        "target_count": limit,
        "actual_count": len(picked),
        "items": picked,
    }
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    (DAILY_DIR / f"{today_str}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (DAILY_DIR / "latest.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    history_urls = sorted(seen_urls | set(new_urls))
    HISTORY_PATH.write_text(
        json.dumps({"updated_at": payload["generated_at"], "urls": history_urls}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n今日实时抓取完成：{len(picked)}/{limit} 条 -> daily/{today_str}.json & daily/latest.json")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="每日 5 条实时商业营销情报抓取")
    parser.add_argument("--limit", type=int, default=5, help="每天抓取条数（默认 5）")
    parser.add_argument("--dry-run", action="store_true", help="只预览候选打分，不落盘抓取")
    parser.add_argument("--reset-today", action="store_true", help="忽略今日已抓记录重新抓取")
    parser.add_argument("--fast-only", action="store_true", help="仅使用 HTTP 快速抓取（适用于 CI 云端环境）")
    parser.add_argument("--skip-if-today-exists", action="store_true", help="今日已满额抓取时跳过重复执行")
    args = parser.parse_args()
    run_daily(
        limit=args.limit,
        dry_run=args.dry_run,
        reset_today=args.reset_today,
        fast_only=args.fast_only,
        skip_if_today_exists=args.skip_if_today_exists,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
