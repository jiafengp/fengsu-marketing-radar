#!/usr/bin/env python3
"""Scrapling CLI for capturing cross-platform marketing case articles/pages."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from scrapling.fetchers import Fetcher, StealthyFetcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "raw"
DEFAULT_PROFILES_DIR = PROJECT_ROOT / "browser_profiles"

BLOCK_MARKERS = (
    "请先登录",
    "扫码登录",
    "访问过于频繁",
    "环境异常",
    "安全验证",
    "拖动滑块",
    "人机验证",
    "Verify you are human",
    "Access Denied",
)


def detect_platform(url: str) -> str:
    """Detect source platform name from URL host."""
    host = urlparse(url).netloc.lower()
    mapping = [
        ("mp.weixin.qq.com", "微信公众号"),
        ("zhihu.com", "知乎"),
        ("xiaohongshu.com", "小红书"),
        ("xhslink.com", "小红书"),
        ("douyin.com", "抖音"),
        ("bilibili.com", "B站"),
        ("1688.com", "1688"),
        ("36kr.com", "36氪"),
        ("woshipm.com", "人人都是产品经理"),
        ("digitaling.com", "数英"),
        ("huxiu.com", "虎嗅"),
        ("iyiou.com", "亿欧"),
        ("youtube.com", "YouTube"),
        ("youtu.be", "YouTube"),
        ("tiktok.com", "TikTok"),
        ("instagram.com", "Instagram"),
        ("reddit.com", "Reddit"),
    ]
    for domain, label in mapping:
        if domain in host:
            return label
    return host or "行业网站"


def make_slug(url: str, title: str = "") -> str:
    """Create a deterministic filesystem-safe slug for a URL."""
    date_prefix = datetime.now().strftime("%Y%m%d")
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    clean_title = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", title).strip("-")[:32]
    return f"{date_prefix}-{clean_title}-{digest}" if clean_title else f"{date_prefix}-{digest}"


def extract_clean_content(html: str, url: str) -> dict:
    """Extract title, description, and clean main text from HTML."""
    soup = BeautifulSoup(html, "lxml")

    title = ""
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()
    elif soup.title and soup.title.string:
        title = soup.title.string.strip()

    description = ""
    for attrs in ({"name": "description"}, {"property": "og:description"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            description = tag["content"].strip()
            break

    for noise in soup(["script", "style", "noscript", "svg", "nav", "footer", "aside"]):
        noise.decompose()

    selectors = [
        "#js_content",
        "article",
        "main",
        ".RichText",
        ".Post-RichText",
        ".article-content",
        ".post-content",
        ".entry-content",
        ".content",
    ]
    main_node = None
    for sel in selectors:
        node = soup.select_one(sel)
        if node and len(node.get_text(strip=True)) > 120:
            main_node = node
            break
    if main_node is None:
        main_node = soup.body or soup

    raw_text = main_node.get_text("\n")
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw_text.splitlines()]
    lines = [line for line in lines if line]
    content = "\n\n".join(lines)

    return {
        "title": title or url,
        "description": description,
        "content": content,
        "char_count": len(content),
    }


def is_blocked(content: str, status_code: int | None) -> bool:
    """Return True if page appears blocked, gated by login, or empty."""
    if status_code and status_code >= 400:
        return True
    if len(content) < 150:
        return True
    head = content[:600]
    return any(marker in head for marker in BLOCK_MARKERS) and len(content) < 600


def fetch_url(url: str, mode: str = "auto", profile_dir: Path | None = None) -> dict:
    """Fetch a single URL using Scrapling Fetcher and/or StealthyFetcher."""
    resp = None
    used_mode = mode

    if mode in ("auto", "fast"):
        try:
            resp = Fetcher.get(url, stealthy_headers=True, timeout=25)
            used_mode = "fast"
        except Exception:
            resp = None

    need_browser = mode == "stealth" or resp is None
    if not need_browser and mode == "auto" and resp is not None:
        html_preview = getattr(resp, "html_content", "") or resp.body.decode("utf-8", errors="ignore")
        parsed_preview = extract_clean_content(html_preview, url)
        if is_blocked(parsed_preview["content"], getattr(resp, "status", None)):
            need_browser = True

    if need_browser and mode != "fast":
        kwargs: dict = {
            "headless": True,
            "network_idle": True,
            "timeout": 45000,
            "wait": 1500,
        }
        if profile_dir is not None:
            profile_dir.mkdir(parents=True, exist_ok=True)
            kwargs["user_data_dir"] = str(profile_dir)
        resp = StealthyFetcher.fetch(url, **kwargs)
        used_mode = "stealth"

    if resp is None:
        return {
            "url": url,
            "platform": detect_platform(url),
            "mode": used_mode,
            "status": "error",
            "http_status": None,
            "title": url,
            "description": "",
            "content": "",
            "char_count": 0,
            "fetched_at": datetime.now().isoformat(timespec="seconds"),
        }

    html = getattr(resp, "html_content", "") or resp.body.decode("utf-8", errors="ignore")
    extracted = extract_clean_content(html, url)
    http_status = getattr(resp, "status", None)
    blocked = is_blocked(extracted["content"], http_status)

    return {
        "url": url,
        "platform": detect_platform(url),
        "mode": used_mode,
        "status": "blocked_or_login_required" if blocked else "ok",
        "http_status": http_status,
        "title": extracted["title"],
        "description": extracted["description"],
        "content": extracted["content"],
        "char_count": extracted["char_count"],
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
    }


def save_raw(record: dict, out_dir: Path) -> tuple[Path, Path]:
    """Save fetched record as JSON and Markdown under raw directory."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = make_slug(record["url"], record["title"])
    json_path = out_dir / f"{slug}.json"
    md_path = out_dir / f"{slug}.md"

    json_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    md_text = (
        f"# {record['title']}\n\n"
        f"- **来源平台**: {record['platform']}\n"
        f"- **原始链接**: {record['url']}\n"
        f"- **抓取状态**: {record['status']} (HTTP {record['http_status']}, 模式 `{record['mode']}`)\n"
        f"- **抓取时间**: {record['fetched_at']}\n"
        f"- **正文字数**: {record['char_count']}\n\n"
        f"## 摘要\n\n{record['description'] or '（无）'}\n\n"
        f"## 正文原文\n\n{record['content']}\n"
    )
    md_path.write_text(md_text, encoding="utf-8")
    return json_path, md_path


def run_manual_login(profile_name: str, url: str) -> None:
    """Open a visible browser session so the user can sign in manually and persist profile."""
    profile_dir = DEFAULT_PROFILES_DIR / profile_name
    profile_dir.mkdir(parents=True, exist_ok=True)
    print(f"正在打开浏览器（Profile: {profile_name}）访问: {url}")
    print("请在浏览器窗口中手动完成登录/扫码，完成后关闭浏览器标签或等待超时保存。")
    StealthyFetcher.fetch(
        url,
        headless=False,
        user_data_dir=str(profile_dir),
        wait=60000,
        timeout=120000,
    )
    print(f"登录态目录已保存至: {profile_dir}")


def load_urls(args_urls: list[str], file_path: Path | None) -> list[str]:
    """Combine positional URLs and URLs from file, preserving order."""
    urls = list(args_urls)
    if file_path and file_path.exists():
        for line in file_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                urls.append(stripped)
    seen: set[str] = set()
    unique: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            unique.append(u)
    return unique


def main() -> int:
    parser = argparse.ArgumentParser(description="Scrapling 营销案例抓取工具")
    parser.add_argument("urls", nargs="*", help="待抓取的页面 URL")
    parser.add_argument("--file", type=Path, help="包含 URL 列表的文件（每行一个，# 开头为注释）")
    parser.add_argument("--mode", choices=["auto", "fast", "stealth"], default="auto", help="抓取模式")
    parser.add_argument("--profile", type=str, default=None, help="复用 browser_profiles/<name> 登录态")
    parser.add_argument("--login", nargs=2, metavar=("PROFILE", "URL"), help="打开可见浏览器手动登录并保存 profile")
    parser.add_argument("--out", type=Path, default=DEFAULT_RAW_DIR, help="原始输出目录")
    args = parser.parse_args()

    if args.login:
        run_manual_login(args.login[0], args.login[1])
        return 0

    urls = load_urls(args.urls, args.file)
    if not urls:
        parser.print_help()
        return 1

    profile_dir = (DEFAULT_PROFILES_DIR / args.profile) if args.profile else None
    ok_count = 0
    for idx, url in enumerate(urls, 1):
        print(f"[{idx}/{len(urls)}] 抓取中 ({args.mode}): {url}")
        record = fetch_url(url, mode=args.mode, profile_dir=profile_dir)
        json_path, md_path = save_raw(record, args.out)
        if record["status"] == "ok":
            ok_count += 1
        print(
            f"  -> status={record['status']} | platform={record['platform']} | "
            f"chars={record['char_count']} | saved={md_path.name}"
        )
        if record["status"] == "blocked_or_login_required":
            print("  ! 提示：该页面可能受登录墙或反爬限制，可使用 --login 手动扫码后配合 --profile 重抓，或更换公开来源。")

    print(f"\n完成：成功 {ok_count}/{len(urls)}，原始文件位于 {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
