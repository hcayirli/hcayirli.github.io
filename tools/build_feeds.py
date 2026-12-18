#!/usr/bin/env python3
"""Generate RSS feeds (/tr/feed.xml, /en/feed.xml) and sitemap.xml from data/posts.json."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from email.utils import format_datetime
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


SITE_URL = "https://hcayirli.github.io"

ATOM_NS = "http://www.w3.org/2005/Atom"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

FEED_CONFIG = {
    "tr": {
        "title": "Hüseyin Çayırlı — Yazılar (TR)",
        "description": "Yapay zeka mühendisliği, LLM ve çok ajanlı sistemler üzerine yazılar.",
        "blog_path": "/tr/blog/",
        "feed_path": "/tr/feed.xml",
    },
    "en": {
        "title": "Hüseyin Çayırlı — Posts (EN)",
        "description": "Articles on AI engineering, LLMs, and multi-agent systems.",
        "blog_path": "/en/blog/",
        "feed_path": "/en/feed.xml",
    },
}


def parse_iso_date(value: str | None) -> datetime | None:
    """Parse a strict YYYY-MM-DD string into a UTC midnight datetime, or None."""
    if not value or not isinstance(value, str):
        return None
    stripped = value.strip()
    if not DATE_RE.match(stripped):
        return None
    try:
        dt = datetime.strptime(stripped, "%Y-%m-%d")
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc)


def html_rel_to_canonical_path(rel_path: Path) -> str:
    """Convert a relative HTML path under root to its canonical URL path."""
    posix = rel_path.as_posix()
    if posix == "index.html":
        return "/"
    if posix.endswith("/index.html"):
        return "/" + posix[: -len("index.html")]
    return "/" + posix


def is_published(item: object) -> bool:
    """Return True when a data/posts.json record is published; drafts are never listed."""
    return isinstance(item, dict) and str(item.get("status", "")).strip().lower() in {"yayında", "published"}


def sort_posts_deterministically(posts: list[dict]) -> list[dict]:
    """Sort dated posts newest-first, followed by undated posts sorted by slug."""
    dated: list[tuple[datetime, str, dict]] = []
    undated: list[tuple[str, dict]] = []
    for post in posts:
        slug = str(post.get("slug", ""))
        dt = parse_iso_date(post.get("date"))
        if dt is not None:
            dated.append((dt, slug, post))
        else:
            undated.append((slug, post))
    dated.sort(key=lambda item: (-item[0].timestamp(), item[1]))
    undated.sort(key=lambda item: item[0])
    return [item[2] for item in dated] + [item[1] for item in undated]


def write_xml(root_elem: ET.Element, out_path: Path) -> None:
    """Indent and write an ElementTree document as UTF-8 XML with declaration."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(root_elem)
    ET.indent(tree, space="  ")
    xml_bytes = ET.tostring(root_elem, encoding="utf-8", xml_declaration=True)
    text = xml_bytes.decode("utf-8")
    if not text.endswith("\n"):
        text += "\n"
    out_path.write_text(text, encoding="utf-8")


def build_rss_feed(lang: str, posts: list[dict], site_url: str) -> ET.Element:
    """Build an RSS 2.0 XML Element for the given language."""
    ET.register_namespace("atom", ATOM_NS)
    cfg = FEED_CONFIG[lang]

    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = cfg["title"]
    ET.SubElement(channel, "link").text = f"{site_url}{cfg['blog_path']}"
    ET.SubElement(channel, "description").text = cfg["description"]
    ET.SubElement(channel, "language").text = lang
    ET.SubElement(
        channel,
        f"{{{ATOM_NS}}}link",
        {
            "href": f"{site_url}{cfg['feed_path']}",
            "rel": "self",
            "type": "application/rss+xml",
        },
    )

    lang_posts = sort_posts_deterministically(
        [p for p in posts if p.get("lang") == lang]
    )
    for post in lang_posts:
        slug = str(post.get("slug", "")).strip()
        if not slug:
            continue
        post_url = f"{site_url}/{lang}/blog/{slug}/"

        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = str(post.get("title", ""))
        ET.SubElement(item, "link").text = post_url
        ET.SubElement(item, "guid", {"isPermaLink": "true"}).text = post_url
        ET.SubElement(item, "description").text = str(post.get("summary", ""))

        dt = parse_iso_date(post.get("date"))
        if dt is not None:
            ET.SubElement(item, "pubDate").text = format_datetime(dt)

        for tag in post.get("tags", []):
            tag_str = str(tag).strip()
            if tag_str:
                ET.SubElement(item, "category").text = tag_str

    return rss


def load_published_project_info(root: Path) -> tuple[bool, set[str]]:
    """Return (has_published_projects, set_of_published_slugs) from data/projects.json."""
    projects_path = root / "data" / "projects.json"
    if not projects_path.is_file():
        return False, set()
    try:
        projects = json.loads(projects_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False, set()
    if not isinstance(projects, list):
        return False, set()
    slugs: set[str] = set()
    for item in projects:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status", "")).strip().lower()
        if status in {"yayında", "published"}:
            slug = str(item.get("slug", "")).strip()
            if slug:
                slugs.add(slug)
            else:
                slugs.add("")
    return bool(slugs), {s for s in slugs if s}


def build_sitemap(root: Path, posts: list[dict], site_url: str) -> ET.Element:
    """Build sitemap.xml Element covering public /tr/ and /en/ pages and posts."""
    url_lastmod: dict[str, str | None] = {}
    has_published_projects, published_slugs = load_published_project_info(root)

    for lang in ("tr", "en"):
        lang_dir = root / lang
        if not lang_dir.is_dir():
            continue
        for html_file in sorted(lang_dir.rglob("*.html")):
            if not html_file.is_file():
                continue
            rel = html_file.relative_to(root)
            parts = rel.parts
            if len(parts) >= 2 and parts[1] in {"projeler", "projects"}:
                if not has_published_projects:
                    continue
                if len(parts) >= 4 and parts[2] not in published_slugs:
                    continue
            loc = f"{site_url}{html_rel_to_canonical_path(rel)}"
            url_lastmod.setdefault(loc, None)

    for post in posts:
        lang = str(post.get("lang", "")).strip()
        slug = str(post.get("slug", "")).strip()
        if lang not in {"tr", "en"} or not slug:
            continue
        loc = f"{site_url}/{lang}/blog/{slug}/"
        dt = parse_iso_date(post.get("date"))
        url_lastmod[loc] = str(post["date"]).strip() if dt is not None else None

    urlset = ET.Element("urlset", {"xmlns": SITEMAP_NS})
    for loc in sorted(url_lastmod):
        url_elem = ET.SubElement(urlset, "url")
        ET.SubElement(url_elem, "loc").text = loc
        lastmod = url_lastmod[loc]
        if lastmod:
            ET.SubElement(url_elem, "lastmod").text = lastmod

    return urlset


def generate_all(root: Path, site_url: str) -> None:
    """Read data/posts.json and write /tr/feed.xml, /en/feed.xml, and sitemap.xml."""
    base_url = site_url.rstrip("/")
    posts_path = root / "data" / "posts.json"
    posts = json.loads(posts_path.read_text(encoding="utf-8"))
    if not isinstance(posts, list):
        raise ValueError("data/posts.json must contain a JSON array")
    posts = [p for p in posts if is_published(p)]

    for lang in ("tr", "en"):
        feed_elem = build_rss_feed(lang, posts, base_url)
        write_xml(feed_elem, root / lang / "feed.xml")

    sitemap_elem = build_sitemap(root, posts, base_url)
    write_xml(sitemap_elem, root / "sitemap.xml")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build RSS feeds and sitemap.xml.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Site root directory (defaults to repository root).",
    )
    args = parser.parse_args()
    generate_all(args.root.resolve(), SITE_URL)
    print("Generated tr/feed.xml, en/feed.xml, and sitemap.xml.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
