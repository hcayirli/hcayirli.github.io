#!/usr/bin/env python3
"""Static site validation script for Huseyin Cayirli's portfolio."""

from __future__ import annotations

import argparse
import ast
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET


EXCLUDED_TOP_DIRS = frozenset({".git", ".github", "_work", ".agents", "tools", "__pycache__"})
TEMPLATE_DIR = "_template"
TOKENS_REL_PATH = "assets/css/tokens.css"
COLOR_CHECK_EXCLUDED_PATHS = frozenset({
    TOKENS_REL_PATH,
    "assets/css/bootstrap.min.css",
    "assets/css/bootstrap-icons.css",
    "assets/js/bootstrap.bundle.min.js",
})
VENDOR_BOOTSTRAP_PATHS = frozenset({
    "assets/css/bootstrap.min.css",
    "assets/css/bootstrap-icons.css",
    "assets/js/bootstrap.bundle.min.js",
})
LEGACY_TEMPLATE_COLORS = ("#13547a", "#80d0c7", "#7fffd4", "#f0f8ff")
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
SKILLS_SOURCE_REL_PATH = "_work/source/skills.md"
VOID_HTML_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\U0001F1E0-\U0001F1FF\U00002600-\U000027BF\uFE0F]")
FORBIDDEN_TR_PATTERNS = (
    ("tutkulu", re.compile(r"\btutkulu\b")),
    ("meraklı", re.compile(r"\bmeraklı\b")),
    ("yenilikçi", re.compile(r"\byenilikçi\b")),
    ("son teknoloji", re.compile(r"\bson\s+teknoloji\b")),
    ("çözüm odaklı", re.compile(r"\bçözüm\s+odaklı\b")),
    ("takım oyuncusu", re.compile(r"\btakım\s+oyuncusu\b")),
    ("merhaba, ben", re.compile(r"\bmerhaba\s*,\s*ben\b")),
    ("hoş geldiniz", re.compile(r"\bhoş\s+geldiniz\b")),
    ("aşağıda ... bulabilirsiniz", re.compile(r"\başağıda\b[^.?!\n]{0,80}\bbulabilirsiniz\b")),
)
FORBIDDEN_EN_PATTERNS = (
    ("passionate", re.compile(r"\bpassionate\b")),
    ("innovative", re.compile(r"(?<!visea\s)\binnovative\b")),
    ("cutting-edge", re.compile(r"\bcutting-edge\b")),
    ("state-of-the-art", re.compile(r"\bstate-of-the-art\b")),
    ("results-driven", re.compile(r"\bresults-driven\b")),
    ("welcome to my website", re.compile(r"\bwelcome\s+to\s+my\s+website\b")),
)

EXTERNAL_SCHEMES = frozenset({"http", "https", "mailto", "tel", "javascript", "data"})
EXTERNAL_URL_RE = re.compile(r"^(?:https?:)?//", re.IGNORECASE)
CSS_EXTERNAL_URL_RE = re.compile(r"(?:@import|url\s*\()\s*['\"]?\s*(?:https?:)?//", re.IGNORECASE)
JQUERY_RE = re.compile(r"\b(?:window\.)?jQuery\b|jquery", re.IGNORECASE)

HEX_COLOR_RE = re.compile(
    r"(?<![A-Za-z0-9_-])#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![A-Za-z0-9_-])"
)
FUNC_COLOR_RE = re.compile(
    r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\s*\(",
    re.IGNORECASE,
)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
JS_STRING_RE = re.compile(r"('(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`)", re.DOTALL)


def load_site_url(root: Path) -> str:
    """Read SITE_URL constant from tools/build_feeds.py via AST without importing it."""
    feeds_script = root / "tools" / "build_feeds.py"
    if not feeds_script.is_file():
        return "https://hcayirli97.github.io"
    tree = ast.parse(feeds_script.read_text(encoding="utf-8"), filename=str(feeds_script))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "SITE_URL":
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str) and value.strip():
                        return value.strip().rstrip("/")
    return "https://hcayirli97.github.io"


def is_excluded(rel_path: Path, include_template: bool = False) -> bool:
    """Return True if rel_path is inside an excluded top-level directory."""
    if not rel_path.parts:
        return False
    top = rel_path.parts[0]
    if top in EXCLUDED_TOP_DIRS:
        return True
    if not include_template and top == TEMPLATE_DIR:
        return True
    return False


def collect_files(root: Path, suffix: str, include_template: bool = False) -> list[Path]:
    """Collect sorted files matching suffix under root, respecting exclusions."""
    results: list[Path] = []
    for path in root.rglob(f"*{suffix}"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if is_excluded(rel, include_template=include_template):
            continue
        results.append(path)
    results.sort(key=lambda p: p.relative_to(root).as_posix())
    return results


def file_to_canonical_url(rel_path: Path) -> str:
    """Convert a relative HTML path to its canonical URL path."""
    posix = rel_path.as_posix()
    if posix == "index.html":
        return "/"
    if posix.endswith("/index.html"):
        return "/" + posix[: -len("index.html")]
    return "/" + posix


def resolve_internal_target(
    raw_url: str, source_file: Path, root: Path, site_url: str | None = None
) -> tuple[Path | None, str | None]:
    """Resolve an internal URL to an existing file path and canonical URL.

    Returns (None, None) for external links or same-page fragments.
    Raises ValueError if the internal link escapes root or does not resolve to an existing file.
    """
    stripped = raw_url.strip()
    if not stripped or stripped.startswith("//"):
        return None, None

    if site_url:
        base = site_url.rstrip("/")
        if stripped == base:
            stripped = "/"
        elif stripped.startswith(base + "/"):
            stripped = stripped[len(base) :]

    parsed = urlsplit(stripped)
    if parsed.scheme and parsed.scheme.lower() in EXTERNAL_SCHEMES:
        return None, None
    if parsed.scheme:
        return None, None

    path_part = unquote(parsed.path)
    if not path_part:
        return None, None

    root_resolved = root.resolve()
    if path_part.startswith("/"):
        candidate = (root_resolved / path_part.lstrip("/")).resolve()
    else:
        candidate = (source_file.parent / path_part).resolve()

    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"path escapes site root: {raw_url}") from exc

    if path_part.endswith("/") or candidate.is_dir():
        target_file = candidate / "index.html"
    elif candidate.is_file():
        target_file = candidate
    else:
        index_fallback = candidate / "index.html"
        if index_fallback.is_file():
            target_file = index_fallback
        else:
            raise ValueError(f"target does not exist: {raw_url}")

    if not target_file.is_file():
        raise ValueError(f"target file does not exist: {raw_url}")

    rel_target = target_file.relative_to(root_resolved)
    canonical = (
        file_to_canonical_url(rel_target)
        if target_file.suffix.lower() == ".html"
        else "/" + rel_target.as_posix()
    )
    return target_file, canonical


class PageInspector(HTMLParser):
    """HTMLParser that collects links, SEO/hreflang metadata, JSON-LD, inline styles, and color attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.links_to_check: list[tuple[int, str]] = []
        self.hreflangs: list[tuple[int, str, str]] = []
        self.canonicals: list[tuple[int, str]] = []
        self.title: str | None = None
        self.title_line: int = 1
        self.meta_by_name: dict[str, tuple[int, str]] = {}
        self.meta_by_property: dict[str, tuple[int, str]] = {}
        self.json_ld_blocks: list[tuple[int, str]] = []
        self.style_violations: list[tuple[int, str]] = []
        self.attr_colors: list[tuple[int, str]] = []
        self.style_text_blocks: list[tuple[int, str]] = []
        self.iframes: list[tuple[int, str]] = []
        self.script_srcs: list[tuple[int, str]] = []
        self.img_srcs: list[tuple[int, str]] = []
        self.navbar_imgs: list[tuple[int, str]] = []
        self.link_tags: list[tuple[int, set[str], str]] = []
        self.inline_scripts: list[tuple[int, str]] = []
        self.element_ids: set[str] = set()
        self.all_a_hrefs: list[tuple[int, str]] = []
        self.navbar_hash_links: list[tuple[int, str]] = []
        self.navbar_icons: list[tuple[int, str]] = []
        self.hero_github_links: list[tuple[int, str]] = []
        self.hero_texts: list[tuple[int, str]] = []
        self.hero_links: list[dict[str, object]] = []
        self.section_heading_icons: dict[str, tuple[str, bool] | None] = {}
        self.tab_icons: dict[str, tuple[str, bool] | None] = {}
        self.timeline_icons: list[str] = []
        self.skill_groups: list[list[str]] = []
        self.skill_tag_icons: list[tuple[str, tuple[str, str, bool] | None]] = []
        self.visible_text_chunks: list[tuple[int, str]] = []
        self._article_depth = 0
        self.article_tag_counts: dict[str, int] = {
            "h2": 0,
            "figure": 0,
            "table": 0,
            "blockquote": 0,
            "pre": 0,
        }
        self._all_tag_counts: dict[str, int] = {
            "h2": 0,
            "figure": 0,
            "table": 0,
            "blockquote": 0,
            "pre": 0,
        }
        self._has_article = False
        self._nav_stack: list[bool] = []
        self._navbar_depth = 0
        self._hero_depth = 0
        self._hero_links_depth = 0
        self._in_hero_item = False
        self._hero_item_data: dict[str, object] | None = None
        self._hero_item_chunks: list[str] = []
        self._current_section_id: str | None = None
        self._section_depth = 0
        self._in_section_h2 = False
        self._section_h2_icon: tuple[str, bool] | None = None
        self._skills_tab_depth = 0
        self._current_tab_id: str | None = None
        self._tab_button_depth = 0
        self._tab_button_icon: tuple[str, bool] | None = None
        self._icon_holder_depth = 0
        self._skills_content_depth = 0
        self._skills_pane_depth = 0
        self._in_skill_tag = False
        self._skill_tag_chunks: list[str] = []
        self._current_skill_icon: tuple[str, str, bool] | None = None
        self._in_style = False
        self._style_start_line = 0
        self._style_chunks: list[str] = []
        self._in_title = False
        self._title_chunks: list[str] = []
        self._in_json_ld = False
        self._json_ld_start_line = 0
        self._json_ld_chunks: list[str] = []
        self._in_inline_script = False
        self._inline_script_start_line = 0
        self._inline_script_chunks: list[str] = []

    def _inspect_tag(self, tag: str, attrs: list[tuple[str, str | None]], is_self_closing: bool) -> None:
        line, _ = self.getpos()
        attr_map: dict[str, str] = {}
        for name, value in attrs:
            lname = name.lower()
            val = value or ""
            attr_map[lname] = val

            if lname == "style":
                self.style_violations.append((line, "inline style attribute"))

            if lname not in {"href", "xlink:href"}:
                for match in HEX_COLOR_RE.finditer(val):
                    self.attr_colors.append((line, match.group(0)))
                for match in FUNC_COLOR_RE.finditer(val):
                    self.attr_colors.append((line, match.group(0).rstrip("(").strip()))

        ltag = tag.lower()
        is_void = is_self_closing or ltag in VOID_HTML_TAGS

        element_id = attr_map.get("id", "").strip()
        if element_id:
            self.element_ids.add(element_id)

        if ltag == "a":
            raw_href = attr_map.get("href", "").strip()
            if raw_href:
                self.all_a_hrefs.append((line, raw_href))
            if self._navbar_depth > 0 and raw_href.startswith("#"):
                self.navbar_hash_links.append((line, raw_href))
            if self._hero_depth > 0 and "github.com" in raw_href.lower():
                self.hero_github_links.append((line, raw_href))

        if ltag == "i" and self._navbar_depth > 0:
            self.navbar_icons.append((line, attr_map.get("class", "")))

        if not is_void:
            class_tokens = attr_map.get("class", "").split()
            if self._hero_depth > 0:
                self._hero_depth += 1
            elif ltag == "section" and element_id in {"giris", "intro"}:
                self._hero_depth = 1

            if self._hero_links_depth > 0:
                self._hero_links_depth += 1
            elif self._hero_depth > 0 and ltag == "ul" and "hero-links" in class_tokens:
                self._hero_links_depth = 1

            if self._hero_links_depth > 0 and ltag in {"a", "button"} and not self._in_hero_item:
                self._in_hero_item = True
                self._hero_item_chunks = []
                self._hero_item_data = {
                    "line": line,
                    "tag": ltag,
                    "href": attr_map.get("href", "").strip(),
                    "target": attr_map.get("target", "").strip(),
                    "rel": set(attr_map.get("rel", "").lower().split()),
                    "icon": None,
                }

            if self._section_depth > 0:
                self._section_depth += 1
            elif ltag == "section" and element_id in {
                "hakkimda", "about", "yetenekler", "skills",
                "deneyim", "experience", "projeler", "projects",
                "yazilar", "posts",
            }:
                self._section_depth = 1
                self._current_section_id = element_id

            if (
                self._section_depth > 0
                and self._current_section_id is not None
                and ltag == "h2"
                and self._current_section_id not in self.section_heading_icons
                and not self._in_section_h2
            ):
                self._in_section_h2 = True
                self._section_h2_icon = None

            if self._skills_tab_depth > 0:
                self._skills_tab_depth += 1
            elif element_id == "skillsTab":
                self._skills_tab_depth = 1

            if self._tab_button_depth > 0:
                self._tab_button_depth += 1
            elif self._skills_tab_depth > 0 and ltag == "button" and attr_map.get("role", "").strip() == "tab" and element_id:
                self._tab_button_depth = 1
                self._current_tab_id = element_id
                self._tab_button_icon = None

            if self._icon_holder_depth > 0:
                self._icon_holder_depth += 1
            elif "icon-holder" in class_tokens:
                self._icon_holder_depth = 1

            if self._skills_content_depth > 0:
                self._skills_content_depth += 1
            elif element_id == "skillsTabContent":
                self._skills_content_depth = 1

            if self._skills_pane_depth > 0:
                self._skills_pane_depth += 1
            elif self._skills_content_depth > 0 and "tab-pane" in attr_map.get("class", "").split():
                self._skills_pane_depth = 1
                self.skill_groups.append([])

            if (
                self._skills_pane_depth > 0
                and ltag == "li"
                and "tag" in attr_map.get("class", "").split()
                and not self._in_skill_tag
            ):
                self._in_skill_tag = True
                self._skill_tag_chunks = []
                self._current_skill_icon = None

        if ltag == "i":
            class_tokens = attr_map.get("class", "").split()
            bi_cls = next((c for c in class_tokens if c.startswith("bi-") and c != "bi"), "")
            is_aria_hidden = attr_map.get("aria-hidden", "").strip().lower() == "true"
            if self._in_hero_item and self._hero_item_data is not None and self._hero_item_data.get("icon") is None and bi_cls:
                self._hero_item_data["icon"] = (bi_cls, is_aria_hidden)
            if self._in_section_h2 and self._section_h2_icon is None and bi_cls:
                self._section_h2_icon = (bi_cls, is_aria_hidden)
            if self._tab_button_depth > 0 and self._tab_button_icon is None and bi_cls:
                self._tab_button_icon = (bi_cls, is_aria_hidden)
            if self._icon_holder_depth > 0 and bi_cls:
                self.timeline_icons.append(bi_cls)

        if self._in_skill_tag:
            class_tokens = attr_map.get("class", "").split()
            is_aria_hidden = attr_map.get("aria-hidden", "").strip().lower() == "true"
            if ltag == "span" and "tag__icon--svg" in class_tokens:
                slug = attr_map.get("data-skill-icon", "").strip()
                self._current_skill_icon = ("svg", slug, is_aria_hidden)
            elif ltag == "i" and "tag__icon" in class_tokens:
                bi_cls = next((c for c in class_tokens if c.startswith("bi-") and c != "bi"), "")
                self._current_skill_icon = ("bi", bi_cls, is_aria_hidden)

        if ltag == "article" and not is_self_closing:
            self._has_article = True
            self._article_depth += 1

        if ltag in self.article_tag_counts:
            self._all_tag_counts[ltag] += 1
            if self._article_depth > 0:
                self.article_tag_counts[ltag] += 1

        if ltag == "html" and "lang" in attr_map and self.html_lang is None:
            self.html_lang = attr_map["lang"].strip()

        if ltag == "title" and not is_self_closing:
            self._in_title = True
            self.title_line = line
            self._title_chunks = []

        if ltag == "meta":
            meta_name = attr_map.get("name", "").strip().lower()
            meta_prop = attr_map.get("property", "").strip().lower()
            content = attr_map.get("content", "").strip()
            if meta_name and meta_name not in self.meta_by_name:
                self.meta_by_name[meta_name] = (line, content)
            if meta_prop and meta_prop not in self.meta_by_property:
                self.meta_by_property[meta_prop] = (line, content)

        if ltag == "style":
            self.style_violations.append((line, "<style> element"))
            if not is_self_closing:
                self._in_style = True
                self._style_start_line = line
                self._style_chunks = []

        if ltag == "script":
            script_type = attr_map.get("type", "").strip().lower()
            if script_type == "application/ld+json":
                if not is_self_closing:
                    self._in_json_ld = True
                    self._json_ld_start_line = line
                    self._json_ld_chunks = []
            elif "src" in attr_map:
                self.script_srcs.append((line, attr_map["src"]))
            elif not is_self_closing:
                self._in_inline_script = True
                self._inline_script_start_line = line
                self._inline_script_chunks = []

        if ltag == "iframe":
            self.iframes.append((line, attr_map.get("src", "")))

        if ltag == "nav" and not is_self_closing:
            nav_classes = set(attr_map.get("class", "").split())
            is_navbar = "navbar" in nav_classes
            self._nav_stack.append(is_navbar)
            if is_navbar:
                self._navbar_depth += 1

        if ltag == "img":
            if "src" in attr_map:
                self.img_srcs.append((line, attr_map["src"]))
            if self._navbar_depth > 0:
                self.navbar_imgs.append((line, attr_map.get("src", "").strip()))

        if ltag in {"a", "link"} and "href" in attr_map:
            self.links_to_check.append((line, attr_map["href"]))
        elif ltag in {"script", "img"} and "src" in attr_map:
            self.links_to_check.append((line, attr_map["src"]))

        if ltag == "link":
            rel_tokens = set(attr_map.get("rel", "").lower().split())
            hreflang = attr_map.get("hreflang", "").strip()
            href = attr_map.get("href", "").strip()
            self.link_tags.append((line, rel_tokens, href))
            if "alternate" in rel_tokens and hreflang:
                self.hreflangs.append((line, hreflang, href))
            if "canonical" in rel_tokens:
                self.canonicals.append((line, href))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inspect_tag(tag, attrs, is_self_closing=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inspect_tag(tag, attrs, is_self_closing=True)

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_chunks.append(data)
        if self._in_title:
            self._title_chunks.append(data)
        if self._in_json_ld:
            self._json_ld_chunks.append(data)
        if self._in_inline_script:
            self._inline_script_chunks.append(data)
        if self._in_skill_tag:
            self._skill_tag_chunks.append(data)
        if self._in_hero_item:
            self._hero_item_chunks.append(data)
        if self._hero_depth > 0 and data.strip():
            line, _ = self.getpos()
            self.hero_texts.append((line, data))
        if not self._in_style and not self._in_title and not self._in_json_ld and not self._in_inline_script:
            if data.strip():
                line, _ = self.getpos()
                self.visible_text_chunks.append((line, data))

    def handle_endtag(self, tag: str) -> None:
        ltag = tag.lower()
        if ltag not in VOID_HTML_TAGS:
            if ltag == "li" and self._in_skill_tag:
                tag_text = " ".join("".join(self._skill_tag_chunks).split())
                if tag_text and self.skill_groups:
                    self.skill_groups[-1].append(tag_text)
                    self.skill_tag_icons.append((tag_text, self._current_skill_icon))
                self._in_skill_tag = False
                self._skill_tag_chunks = []
                self._current_skill_icon = None
            if self._skills_pane_depth > 0:
                self._skills_pane_depth -= 1
            if self._skills_content_depth > 0:
                self._skills_content_depth -= 1
            if self._icon_holder_depth > 0:
                self._icon_holder_depth -= 1
            if self._tab_button_depth > 0:
                self._tab_button_depth -= 1
                if self._tab_button_depth == 0 and self._current_tab_id is not None:
                    self.tab_icons[self._current_tab_id] = self._tab_button_icon
                    self._current_tab_id = None
                    self._tab_button_icon = None
            if self._skills_tab_depth > 0:
                self._skills_tab_depth -= 1
            if ltag == "h2" and self._in_section_h2 and self._current_section_id is not None:
                self.section_heading_icons[self._current_section_id] = self._section_h2_icon
                self._in_section_h2 = False
                self._section_h2_icon = None
            if self._section_depth > 0:
                self._section_depth -= 1
                if self._section_depth == 0:
                    self._current_section_id = None
            if self._in_hero_item and ltag in {"a", "button"} and self._hero_item_data is not None:
                self._hero_item_data["text"] = " ".join("".join(self._hero_item_chunks).split())
                self.hero_links.append(self._hero_item_data)
                self._in_hero_item = False
                self._hero_item_data = None
                self._hero_item_chunks = []
            if self._hero_links_depth > 0:
                self._hero_links_depth -= 1
            if self._hero_depth > 0:
                self._hero_depth -= 1
        if ltag == "article" and self._article_depth > 0:
            self._article_depth -= 1
        if ltag == "nav" and self._nav_stack:
            if self._nav_stack.pop():
                self._navbar_depth = max(0, self._navbar_depth - 1)
        if ltag == "style" and self._in_style:
            self.style_text_blocks.append((self._style_start_line, "".join(self._style_chunks)))
            self._in_style = False
            self._style_chunks = []
        elif ltag == "title" and self._in_title:
            if self.title is None:
                self.title = "".join(self._title_chunks).strip()
            self._in_title = False
            self._title_chunks = []
        elif ltag == "script" and self._in_json_ld:
            self.json_ld_blocks.append((self._json_ld_start_line, "".join(self._json_ld_chunks)))
            self._in_json_ld = False
            self._json_ld_chunks = []
        elif ltag == "script" and self._in_inline_script:
            self.inline_scripts.append((self._inline_script_start_line, "".join(self._inline_script_chunks)))
            self._in_inline_script = False
            self._inline_script_chunks = []


def parse_html_files(html_files: list[Path]) -> dict[Path, PageInspector]:
    """Parse all given HTML files into PageInspector instances."""
    parsed: dict[Path, PageInspector] = {}
    for path in html_files:
        inspector = PageInspector()
        inspector.feed(path.read_text(encoding="utf-8"))
        inspector.close()
        parsed[path] = inspector
    return parsed


def check_internal_links(
    parsed_pages: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Verify every internal link/src points to an existing file inside root."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_pages.items():
        rel_path = path.relative_to(root).as_posix()
        for line, raw_url in inspector.links_to_check:
            try:
                resolve_internal_target(raw_url, path, root, site_url=site_url)
            except ValueError:
                errors.append((rel_path, line, f"broken internal link '{raw_url}'"))
    return errors


def lang_matches(declared: str, target: str) -> bool:
    """Return True if two language tags match (case-insensitive exact or primary subtag)."""
    d = declared.lower()
    t = target.lower()
    return d == t or d.startswith(f"{t}-") or t.startswith(f"{d}-")


def check_hreflang(
    parsed_pages: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Verify hreflang targets exist, match target <html lang>, and are reciprocal."""
    errors: list[tuple[str, int, str]] = []
    resolved_by_path: dict[Path, dict[str, str]] = {}

    for path, inspector in parsed_pages.items():
        rel_path = path.relative_to(root)
        rel_posix = rel_path.as_posix()
        seen_langs: set[str] = set()
        page_targets: dict[str, str] = {}

        if rel_path.parts and rel_path.parts[0] in {"tr", "en"}:
            expected_lang = rel_path.parts[0]
            if not inspector.html_lang or not lang_matches(inspector.html_lang, expected_lang):
                errors.append(
                    (
                        rel_posix,
                        1,
                        f"<html lang> must match '{expected_lang}' (found '{inspector.html_lang or ''}')",
                    )
                )

        for line, hreflang, href in inspector.hreflangs:
            norm_lang = hreflang.lower()
            if norm_lang in seen_langs:
                errors.append((rel_posix, line, f"duplicate hreflang '{hreflang}'"))
            seen_langs.add(norm_lang)

            if not href:
                errors.append((rel_posix, line, f"hreflang '{hreflang}' has empty href"))
                continue

            if not (href == site_url or href.startswith(f"{site_url}/")):
                errors.append(
                    (
                        rel_posix,
                        line,
                        f"hreflang '{hreflang}' href '{href}' must start with '{site_url}/'",
                    )
                )

            try:
                target_file, target_canonical = resolve_internal_target(
                    href, path, root, site_url=site_url
                )
            except ValueError:
                errors.append((rel_posix, line, f"hreflang '{hreflang}' target does not exist: '{href}'"))
                continue

            if target_file is None or target_canonical is None or target_file not in parsed_pages:
                errors.append((rel_posix, line, f"hreflang '{hreflang}' must point to a site HTML file: '{href}'"))
                continue

            page_targets[norm_lang] = target_canonical

            if norm_lang != "x-default":
                target_lang = parsed_pages[target_file].html_lang or ""
                if not target_lang or not lang_matches(target_lang, norm_lang):
                    errors.append(
                        (
                            rel_posix,
                            line,
                            f"hreflang '{hreflang}' points to '{href}' whose <html lang> is '{target_lang}'",
                        )
                    )

        if rel_path.parts and rel_path.parts[0] in {"tr", "en"}:
            expected_lang = rel_path.parts[0]
            own_canonical = file_to_canonical_url(rel_path)
            if page_targets.get(expected_lang) != own_canonical:
                errors.append(
                    (
                        rel_posix,
                        1,
                        f"missing or non-self hreflang='{expected_lang}' pointing to '{own_canonical}'",
                    )
                )

        resolved_by_path[path] = page_targets

    canonical_to_path = {
        file_to_canonical_url(path.relative_to(root)): path for path in parsed_pages
    }

    for path, inspector in parsed_pages.items():
        rel_path = path.relative_to(root)
        rel_posix = rel_path.as_posix()
        own_canonical = file_to_canonical_url(rel_path)
        for line, hreflang, href in inspector.hreflangs:
            norm_lang = hreflang.lower()
            target_canonical = resolved_by_path.get(path, {}).get(norm_lang)
            if not target_canonical:
                continue
            target_path = canonical_to_path.get(target_canonical)
            if target_path is None:
                continue
            target_hreflangs = resolved_by_path.get(target_path, {})
            if own_canonical not in target_hreflangs.values():
                errors.append(
                    (
                        rel_posix,
                        line,
                        f"non-reciprocal hreflang '{hreflang}' -> '{href}' (missing link back to '{own_canonical}')",
                    )
                )

    return errors


def _validate_json_ld_blocks(
    rel_posix: str, inspector: PageInspector, errors: list[tuple[str, int, str]]
) -> set[str]:
    """Parse JSON-LD blocks on a page and return the set of declared @type values."""
    types: set[str] = set()
    for line, raw_json in inspector.json_ld_blocks:
        try:
            payload = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            errors.append((rel_posix, line + exc.lineno - 1, f"invalid JSON-LD: {exc.msg}"))
            continue
        if isinstance(payload, dict) and isinstance(payload.get("@type"), str):
            types.add(payload["@type"])
    return types


def check_seo_metadata(
    parsed_site_html: dict[Path, PageInspector],
    parsed_all_html: dict[Path, PageInspector],
    root: Path,
    site_url: str,
) -> list[tuple[str, int, str]]:
    """Verify title uniqueness, descriptions, canonicals, OG/Twitter tags, and JSON-LD."""
    errors: list[tuple[str, int, str]] = []
    seen_titles: dict[str, str] = {}

    for path, inspector in parsed_site_html.items():
        rel_path = path.relative_to(root)
        rel_posix = rel_path.as_posix()

        if not inspector.title:
            errors.append((rel_posix, inspector.title_line, "missing or empty <title>"))
        else:
            prev_file = seen_titles.get(inspector.title)
            if prev_file is not None:
                errors.append(
                    (
                        rel_posix,
                        inspector.title_line,
                        f"duplicate <title> '{inspector.title}' (already used in {prev_file})",
                    )
                )
            else:
                seen_titles[inspector.title] = rel_posix

        desc = inspector.meta_by_name.get("description")
        if not desc or not desc[1]:
            errors.append((rel_posix, 1, "missing or empty <meta name=\"description\">"))

        expected_canonical = f"{site_url}{file_to_canonical_url(rel_path)}"
        if len(inspector.canonicals) != 1:
            errors.append(
                (
                    rel_posix,
                    1,
                    f"expected exactly 1 <link rel=\"canonical\">, found {len(inspector.canonicals)}",
                )
            )
        else:
            canon_line, canon_href = inspector.canonicals[0]
            if canon_href != expected_canonical:
                errors.append(
                    (
                        rel_posix,
                        canon_line,
                        f"canonical href '{canon_href}' must equal '{expected_canonical}'",
                    )
                )

        og_title = inspector.meta_by_property.get("og:title")
        if not og_title or not og_title[1]:
            errors.append((rel_posix, 1, "missing or empty <meta property=\"og:title\">"))

        og_desc = inspector.meta_by_property.get("og:description")
        if not og_desc or not og_desc[1]:
            errors.append((rel_posix, 1, "missing or empty <meta property=\"og:description\">"))

        og_url = inspector.meta_by_property.get("og:url")
        if not og_url or not og_url[1]:
            errors.append((rel_posix, 1, "missing or empty <meta property=\"og:url\">"))
        elif og_url[1] != expected_canonical:
            errors.append(
                (
                    rel_posix,
                    og_url[0],
                    f"og:url content '{og_url[1]}' must equal '{expected_canonical}'",
                )
            )

        og_image = inspector.meta_by_property.get("og:image")
        if not og_image or not og_image[1]:
            errors.append((rel_posix, 1, "missing or empty <meta property=\"og:image\">"))
        else:
            img_line, img_url = og_image
            if img_url.startswith(site_url) or img_url.startswith("/"):
                try:
                    resolve_internal_target(img_url, path, root, site_url=site_url)
                except ValueError:
                    errors.append((rel_posix, img_line, f"og:image target does not exist: '{img_url}'"))

        tw_card = inspector.meta_by_name.get("twitter:card")
        if not tw_card or not tw_card[1]:
            errors.append((rel_posix, 1, "missing or empty <meta name=\"twitter:card\">"))

        ld_types = _validate_json_ld_blocks(rel_posix, inspector, errors)
        if rel_posix in {"tr/index.html", "en/index.html"} and "Person" not in ld_types:
            errors.append((rel_posix, 1, "home page missing JSON-LD @type \"Person\""))

        parts = rel_path.parts
        if len(parts) == 4 and parts[0] in {"tr", "en"} and parts[1] == "blog" and parts[3] == "index.html":
            if "BlogPosting" not in ld_types:
                errors.append((rel_posix, 1, "blog post page missing JSON-LD @type \"BlogPosting\""))

    for path, inspector in parsed_all_html.items():
        rel_path = path.relative_to(root)
        if not rel_path.parts or rel_path.parts[0] != TEMPLATE_DIR:
            continue
        rel_posix = rel_path.as_posix()
        if not inspector.title:
            errors.append((rel_posix, inspector.title_line, "template missing or empty <title>"))
        desc = inspector.meta_by_name.get("description")
        if not desc or not desc[1]:
            errors.append((rel_posix, 1, "template missing or empty <meta name=\"description\">"))
        if not inspector.canonicals or not inspector.canonicals[0][1]:
            errors.append((rel_posix, 1, "template missing <link rel=\"canonical\">"))
        og_title = inspector.meta_by_property.get("og:title")
        if not og_title or not og_title[1]:
            errors.append((rel_posix, 1, "template missing or empty <meta property=\"og:title\">"))
        og_image = inspector.meta_by_property.get("og:image")
        if not og_image or not og_image[1]:
            errors.append((rel_posix, 1, "template missing or empty <meta property=\"og:image\">"))
        _validate_json_ld_blocks(rel_posix, inspector, errors)

    return errors


def check_feeds_and_sitemap(
    parsed_site_html: dict[Path, PageInspector], root: Path, site_url: str
) -> tuple[list[tuple[str, int, str]], int]:
    """Validate tr/feed.xml, en/feed.xml, sitemap.xml, and robots.txt against posts.json."""
    errors: list[tuple[str, int, str]] = []
    xml_count = 0

    posts_path = root / "data" / "posts.json"
    posts: list[dict] = []
    if posts_path.is_file():
        try:
            loaded = json.loads(posts_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                posts = loaded
        except (json.JSONDecodeError, OSError):
            posts = []

    for lang in ("tr", "en"):
        rel_feed = f"{lang}/feed.xml"
        feed_path = root / lang / "feed.xml"
        if not feed_path.is_file():
            errors.append((rel_feed, 1, "missing RSS feed file"))
            continue
        xml_count += 1
        try:
            rss_root = ET.fromstring(feed_path.read_text(encoding="utf-8"))
        except ET.ParseError as exc:
            errors.append((rel_feed, exc.position[0], f"invalid XML: {exc}"))
            continue

        if rss_root.tag != "rss" or rss_root.attrib.get("version") != "2.0":
            errors.append((rel_feed, 1, "expected <rss version=\"2.0\"> root element"))
            continue

        channel = rss_root.find("channel")
        if channel is None:
            errors.append((rel_feed, 1, "missing <channel> element"))
            continue

        for req_tag in ("title", "link", "description"):
            elem = channel.find(req_tag)
            if elem is None or not (elem.text or "").strip():
                errors.append((rel_feed, 1, f"channel missing non-empty <{req_tag}>"))

        expected_posts = {
            f"{site_url}/{lang}/blog/{str(p.get('slug', '')).strip()}/": str(p.get("title", "")).strip()
            for p in posts
            if p.get("lang") == lang and str(p.get("slug", "")).strip()
        }

        actual_posts: dict[str, str] = {}
        for item in channel.findall("item"):
            link_elem = item.find("link")
            title_elem = item.find("title")
            link_val = (link_elem.text or "").strip() if link_elem is not None else ""
            title_val = (title_elem.text or "").strip() if title_elem is not None else ""
            if not link_val:
                errors.append((rel_feed, 1, "feed <item> missing <link>"))
                continue
            actual_posts[link_val] = title_val

        for url, title in sorted(expected_posts.items()):
            if url not in actual_posts:
                errors.append((rel_feed, 1, f"missing post in feed: '{url}'"))
            elif actual_posts[url] != title:
                errors.append((rel_feed, 1, f"post title mismatch for '{url}'"))

        for url in sorted(actual_posts):
            if url not in expected_posts:
                errors.append((rel_feed, 1, f"stale item in feed not in posts.json: '{url}'"))

    sitemap_path = root / "sitemap.xml"
    if not sitemap_path.is_file():
        errors.append(("sitemap.xml", 1, "missing sitemap.xml"))
    else:
        xml_count += 1
        try:
            sm_root = ET.fromstring(sitemap_path.read_text(encoding="utf-8"))
        except ET.ParseError as exc:
            errors.append(("sitemap.xml", exc.position[0], f"invalid XML: {exc}"))
        else:
            if sm_root.tag != f"{{{SITEMAP_NS}}}urlset":
                errors.append(("sitemap.xml", 1, "expected <urlset> root element with sitemap namespace"))
            else:
                locs: set[str] = set()
                for url_elem in sm_root.findall(f"{{{SITEMAP_NS}}}url"):
                    loc_elem = url_elem.find(f"{{{SITEMAP_NS}}}loc")
                    loc = (loc_elem.text or "").strip() if loc_elem is not None else ""
                    if not loc:
                        errors.append(("sitemap.xml", 1, "<url> entry missing <loc>"))
                        continue
                    locs.add(loc)
                    try:
                        target_file, _ = resolve_internal_target(
                            loc, sitemap_path, root, site_url=site_url
                        )
                    except ValueError:
                        errors.append(("sitemap.xml", 1, f"<loc> target does not exist: '{loc}'"))
                        continue
                    if target_file is None or target_file.suffix.lower() != ".html":
                        errors.append(("sitemap.xml", 1, f"<loc> must resolve to a site HTML page: '{loc}'"))

                for forbidden in (f"{site_url}/styleguide.html", f"{site_url}/404.html"):
                    if forbidden in locs:
                        errors.append(("sitemap.xml", 1, f"forbidden URL in sitemap.xml: '{forbidden}'"))

                for path in parsed_site_html:
                    rel = path.relative_to(root)
                    if rel.parts and rel.parts[0] in {"tr", "en"}:
                        expected_loc = f"{site_url}{file_to_canonical_url(rel)}"
                        if expected_loc not in locs:
                            errors.append(("sitemap.xml", 1, f"missing public page in sitemap.xml: '{expected_loc}'"))

                for post in posts:
                    lang = str(post.get("lang", "")).strip()
                    slug = str(post.get("slug", "")).strip()
                    if lang in {"tr", "en"} and slug:
                        post_loc = f"{site_url}/{lang}/blog/{slug}/"
                        if post_loc not in locs:
                            errors.append(("sitemap.xml", 1, f"missing post from posts.json in sitemap.xml: '{post_loc}'"))

    robots_path = root / "robots.txt"
    if not robots_path.is_file():
        errors.append(("robots.txt", 1, "missing robots.txt"))
    else:
        robots_text = robots_path.read_text(encoding="utf-8")
        if "Disallow: /styleguide.html" not in robots_text:
            errors.append(("robots.txt", 1, "robots.txt must disallow /styleguide.html"))
        expected_sitemap_line = f"Sitemap: {site_url}/sitemap.xml"
        if expected_sitemap_line not in robots_text:
            errors.append(("robots.txt", 1, f"robots.txt must include '{expected_sitemap_line}'"))

    return errors, xml_count


def check_json_files(root: Path) -> tuple[list[tuple[str, int, str]], int]:
    """Validate all JSON files and ensure required data arrays exist."""
    errors: list[tuple[str, int, str]] = []
    json_files = collect_files(root, ".json", include_template=False)
    required_arrays = {"data/posts.json", "data/projects.json"}
    found_rel: set[str] = set()

    for path in json_files:
        rel_posix = path.relative_to(root).as_posix()
        found_rel.add(rel_posix)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append((rel_posix, exc.lineno, f"invalid JSON: {exc.msg}"))
            continue
        except OSError as exc:
            errors.append((rel_posix, 1, f"cannot read JSON file: {exc}"))
            continue

        if rel_posix in required_arrays and not isinstance(data, list):
            errors.append((rel_posix, 1, "expected top-level JSON array"))

    for req in sorted(required_arrays):
        if req not in found_rel:
            errors.append((req, 1, "required JSON file is missing"))

    return errors, len(json_files)


def check_no_inline_styles(
    parsed_pages: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if any HTML file contains <style> elements or style='' attributes."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_pages.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, kind in inspector.style_violations:
            errors.append((rel_posix, line, f"forbidden {kind}"))
    return errors


def strip_css_comments_preserve_lines(text: str) -> str:
    """Replace CSS comments with spaces while keeping line numbers intact."""
    return CSS_COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def scan_css_colors(text: str, rel_posix: str, base_line: int = 1) -> list[tuple[str, int, str]]:
    """Find hardcoded hex or functional colors in CSS text."""
    errors: list[tuple[str, int, str]] = []
    cleaned = strip_css_comments_preserve_lines(text)

    for match in FUNC_COLOR_RE.finditer(cleaned):
        line = base_line + cleaned.count("\n", 0, match.start())
        token = match.group(0).rstrip("(").strip()
        errors.append((rel_posix, line, f"hardcoded color code '{token}' outside {TOKENS_REL_PATH}"))

    in_value = False
    line = base_line
    idx = 0
    length = len(cleaned)
    while idx < length:
        ch = cleaned[idx]
        if ch == "\n":
            line += 1
            idx += 1
            continue
        if ch == ":":
            in_value = True
            idx += 1
            continue
        if ch in {";", "}"}:
            in_value = False
            idx += 1
            continue
        if in_value and ch == "#":
            hex_match = HEX_COLOR_RE.match(cleaned, idx)
            if hex_match:
                errors.append(
                    (
                        rel_posix,
                        line,
                        f"hardcoded color code '{hex_match.group(0)}' outside {TOKENS_REL_PATH}",
                    )
                )
                idx = hex_match.end()
                continue
        idx += 1

    return errors


def check_no_hardcoded_colors(
    parsed_pages: dict[Path, PageInspector], root: Path
) -> tuple[list[tuple[str, int, str]], int, int]:
    """Ensure no hardcoded color codes exist outside assets/css/tokens.css."""
    errors: list[tuple[str, int, str]] = []

    css_files = collect_files(root, ".css", include_template=True)
    for path in css_files:
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix in COLOR_CHECK_EXCLUDED_PATHS:
            continue
        errors.extend(scan_css_colors(path.read_text(encoding="utf-8"), rel_posix))

    js_files = collect_files(root, ".js", include_template=True)
    for path in js_files:
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix in COLOR_CHECK_EXCLUDED_PATHS:
            continue
        text = path.read_text(encoding="utf-8")
        for str_match in JS_STRING_RE.finditer(text):
            literal = str_match.group(0)
            base_offset = str_match.start()
            for color_match in HEX_COLOR_RE.finditer(literal):
                line = 1 + text.count("\n", 0, base_offset + color_match.start())
                errors.append(
                    (
                        rel_posix,
                        line,
                        f"hardcoded color code '{color_match.group(0)}' outside {TOKENS_REL_PATH}",
                    )
                )
        for func_match in FUNC_COLOR_RE.finditer(text):
            line = 1 + text.count("\n", 0, func_match.start())
            token = func_match.group(0).rstrip("(").strip()
            errors.append(
                (
                    rel_posix,
                    line,
                    f"hardcoded color code '{token}' outside {TOKENS_REL_PATH}",
                )
            )

    for path, inspector in parsed_pages.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, token in inspector.attr_colors:
            errors.append(
                (rel_posix, line, f"hardcoded color code '{token}' outside {TOKENS_REL_PATH}")
            )
        for start_line, css_text in inspector.style_text_blocks:
            errors.extend(scan_css_colors(css_text, rel_posix, base_line=start_line))

    return errors, len(css_files), len(js_files)


def check_no_jquery(
    parsed_pages: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if jQuery files or references exist anywhere in the site."""
    errors: list[tuple[str, int, str]] = []

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if is_excluded(rel, include_template=True):
            continue
        if "jquery" in path.name.lower():
            errors.append((rel.as_posix(), 1, "forbidden jQuery file in repository"))

    for path, inspector in parsed_pages.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, src in inspector.script_srcs:
            if "jquery" in src.lower():
                errors.append((rel_posix, line, f"forbidden jQuery script '{src}'"))
        for start_line, code in inspector.inline_scripts:
            match = JQUERY_RE.search(code)
            if match:
                line = start_line + code.count("\n", 0, match.start())
                errors.append((rel_posix, line, "forbidden jQuery reference in inline script"))

    for path in collect_files(root, ".js", include_template=True):
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix in VENDOR_BOOTSTRAP_PATHS:
            continue
        text = path.read_text(encoding="utf-8")
        match = JQUERY_RE.search(text)
        if match:
            line = 1 + text.count("\n", 0, match.start())
            errors.append((rel_posix, line, "forbidden jQuery reference in JS file"))

    return errors


def check_no_external_resources(
    parsed_pages: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Fail if any page or CSS loads external scripts, stylesheets, fonts, images, or iframes."""
    errors: list[tuple[str, int, str]] = []
    site_base = site_url.rstrip("/")

    for path, inspector in parsed_pages.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, src in inspector.iframes:
            errors.append((rel_posix, line, f"forbidden <iframe> element (src='{src}')"))
        for line, src in inspector.script_srcs:
            if EXTERNAL_URL_RE.match(src.strip()):
                errors.append((rel_posix, line, f"forbidden external script '{src}'"))
        for line, src in inspector.img_srcs:
            if EXTERNAL_URL_RE.match(src.strip()):
                errors.append((rel_posix, line, f"forbidden external image '{src}'"))
        for line, rel_tokens, href in inspector.link_tags:
            stripped = href.strip()
            if not EXTERNAL_URL_RE.match(stripped):
                continue
            is_seo_link = bool(rel_tokens & {"canonical", "alternate"}) and (
                stripped == site_base or stripped.startswith(site_base + "/")
            )
            if not is_seo_link:
                errors.append((rel_posix, line, f"forbidden external <link> '{href}'"))

    for path in collect_files(root, ".css", include_template=True):
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix in VENDOR_BOOTSTRAP_PATHS:
            continue
        text = strip_css_comments_preserve_lines(path.read_text(encoding="utf-8"))
        for match in CSS_EXTERNAL_URL_RE.finditer(text):
            line = 1 + text.count("\n", 0, match.start())
            errors.append((rel_posix, line, "forbidden external URL in CSS"))

    return errors


def check_favicons(
    parsed_all_html: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Verify every HTML page declares rel='icon' and all icon/apple-touch-icon targets exist."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_all_html.items():
        rel_posix = path.relative_to(root).as_posix()
        has_icon = False
        for line, rel_tokens, href in inspector.link_tags:
            if "icon" in rel_tokens:
                has_icon = True
            if rel_tokens & {"icon", "apple-touch-icon"}:
                if not href:
                    errors.append((rel_posix, line, "icon <link> has empty href"))
                    continue
                try:
                    resolve_internal_target(href, path, root, site_url=site_url)
                except ValueError:
                    errors.append((rel_posix, line, f"icon target does not exist: '{href}'"))
        if not has_icon:
            errors.append((rel_posix, 1, "missing <link rel=\"icon\">"))
    return errors


def check_navbar_logos(
    parsed_all_html: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Verify every HTML page has a navbar logo <img> pointing to an existing file."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_all_html.items():
        rel_posix = path.relative_to(root).as_posix()
        if not inspector.navbar_imgs:
            errors.append((rel_posix, 1, "missing logo <img> inside .navbar"))
            continue
        for line, src in inspector.navbar_imgs:
            if not src:
                errors.append((rel_posix, line, "navbar logo <img> has empty src"))
                continue
            try:
                resolve_internal_target(src, path, root, site_url=site_url)
            except ValueError:
                errors.append((rel_posix, line, f"navbar logo target does not exist: '{src}'"))
    return errors


def check_no_legacy_template_colors(
    all_html_files: list[Path], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if old TemplateMo 590 palette colors remain in HTML or custom CSS."""
    errors: list[tuple[str, int, str]] = []
    files_to_scan = list(all_html_files) + [
        p for p in collect_files(root, ".css", include_template=True)
        if p.relative_to(root).as_posix() not in VENDOR_BOOTSTRAP_PATHS
    ]

    for path in files_to_scan:
        rel_posix = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        lower_text = text.lower()
        for legacy in LEGACY_TEMPLATE_COLORS:
            start = 0
            while True:
                idx = lower_text.find(legacy, start)
                if idx == -1:
                    break
                line = 1 + text.count("\n", 0, idx)
                errors.append((rel_posix, line, f"forbidden legacy template color '{legacy}'"))
                start = idx + len(legacy)

    return errors


def check_blog_translations(
    parsed_site_html: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Verify every post in posts.json has TR and EN pages with matching structural tag counts."""
    errors: list[tuple[str, int, str]] = []
    posts_path = root / "data" / "posts.json"
    if not posts_path.is_file():
        return errors

    try:
        posts = json.loads(posts_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return errors

    if not isinstance(posts, list):
        return errors

    by_canonical: dict[str, dict] = {}
    for post in posts:
        if not isinstance(post, dict):
            continue
        lang = str(post.get("lang", "")).strip()
        slug = str(post.get("slug", "")).strip()
        if lang not in {"tr", "en"} or not slug:
            errors.append(("data/posts.json", 1, f"invalid post entry lang='{lang}' slug='{slug}'"))
            continue
        canonical = f"/{lang}/blog/{slug}/"
        by_canonical[canonical] = post

        post_file = (root / lang / "blog" / slug / "index.html").resolve()
        if post_file not in parsed_site_html:
            errors.append(("data/posts.json", 1, f"missing HTML page for '{canonical}'"))

    checked_pairs: set[tuple[str, str]] = set()
    for canonical, post in sorted(by_canonical.items()):
        lang = str(post.get("lang", "")).strip()
        expected_other = "en" if lang == "tr" else "tr"
        translation = str(post.get("translation", "")).strip()
        if not translation:
            errors.append(("data/posts.json", 1, f"post '{canonical}' missing 'translation' field"))
            continue

        try:
            target_file, target_canonical = resolve_internal_target(
                translation, posts_path, root, site_url=site_url
            )
        except ValueError:
            errors.append(("data/posts.json", 1, f"post '{canonical}' translation target does not exist: '{translation}'"))
            continue

        if target_file is None or target_canonical is None or target_file not in parsed_site_html:
            errors.append(("data/posts.json", 1, f"post '{canonical}' translation '{translation}' is not a site HTML page"))
            continue

        other_post = by_canonical.get(target_canonical)
        if not other_post or other_post.get("lang") != expected_other:
            errors.append(("data/posts.json", 1, f"post '{canonical}' translation '{target_canonical}' missing or wrong language in posts.json"))
            continue

        if str(other_post.get("translation", "")).strip().rstrip("/") + "/" != canonical:
            errors.append(("data/posts.json", 1, f"non-reciprocal translation between '{canonical}' and '{target_canonical}'"))
            continue

        pair_key = tuple(sorted((canonical, target_canonical)))
        if pair_key in checked_pairs:
            continue
        checked_pairs.add(pair_key)

        own_file = (root / lang / "blog" / str(post.get("slug", "")).strip() / "index.html").resolve()
        own_insp = parsed_site_html.get(own_file)
        other_insp = parsed_site_html.get(target_file)
        if own_insp and other_insp:
            own_counts = own_insp.article_tag_counts if own_insp._has_article else own_insp._all_tag_counts
            other_counts = other_insp.article_tag_counts if other_insp._has_article else other_insp._all_tag_counts
            for tag_name in ("h2", "figure", "table", "blockquote", "pre"):
                if own_counts[tag_name] != other_counts[tag_name]:
                    errors.append((
                        own_file.relative_to(root).as_posix(),
                        1,
                        f"<{tag_name}> count mismatch with '{target_file.relative_to(root).as_posix()}': {own_counts[tag_name]} vs {other_counts[tag_name]}",
                    ))

    return errors


def check_navbar_fragment_targets(
    parsed_all_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify every in-page #fragment link inside .navbar resolves to an id on the same page."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_all_html.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, href in inspector.navbar_hash_links:
            target_id = href[1:].strip()
            if not target_id or target_id not in inspector.element_ids:
                errors.append((rel_posix, line, f"navbar link '{href}' has no matching element id on page"))
    return errors


def load_skills_from_source(root: Path) -> list[list[str]]:
    """Parse skill groups and tags from _work/source/skills.md."""
    skills_path = root / SKILLS_SOURCE_REL_PATH
    if not skills_path.is_file():
        return []
    groups: list[list[str]] = []
    for raw_line in skills_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            groups.append([])
        elif line.startswith("- ") and groups:
            skill = line[2:].strip()
            if skill:
                groups[-1].append(skill)
    return groups


def check_skills_match_source(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify skill tags on TR and EN homepages match _work/source/skills.md."""
    errors: list[tuple[str, int, str]] = []
    expected_groups = load_skills_from_source(root)
    if not expected_groups:
        errors.append((SKILLS_SOURCE_REL_PATH, 1, "missing or empty skills source file"))
        return errors

    for rel_posix in ("tr/index.html", "en/index.html"):
        page_path = (root / rel_posix).resolve()
        inspector = parsed_site_html.get(page_path)
        if inspector is None:
            continue
        actual_groups = inspector.skill_groups
        if len(actual_groups) != len(expected_groups):
            errors.append((
                rel_posix,
                1,
                f"expected {len(expected_groups)} skill groups from {SKILLS_SOURCE_REL_PATH}, found {len(actual_groups)}",
            ))
            continue
        for idx, (expected, actual) in enumerate(zip(expected_groups, actual_groups), start=1):
            if actual != expected:
                errors.append((
                    rel_posix,
                    1,
                    f"skill group {idx} tags do not match {SKILLS_SOURCE_REL_PATH} (expected {len(expected)}, found {len(actual)})",
                ))
    return errors


def check_skill_icons(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify skill icon mapping, local SVG/CSS assets, and TR/EN homepage consistency."""
    errors: list[tuple[str, int, str]] = []
    expected_groups = load_skills_from_source(root)
    expected_skills = [skill for group in expected_groups for skill in group]

    icons_path = root / "data" / "skill-icons.json"
    if not icons_path.is_file():
        errors.append(("data/skill-icons.json", 1, "missing data/skill-icons.json"))
        return errors

    try:
        mapping = json.loads(icons_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        errors.append(("data/skill-icons.json", 1, f"cannot parse JSON: {exc}"))
        return errors

    if not isinstance(mapping, dict):
        errors.append(("data/skill-icons.json", 1, "expected top-level JSON object"))
        return errors

    theme_css_path = root / "assets" / "css" / "theme.css"
    theme_css_text = theme_css_path.read_text(encoding="utf-8") if theme_css_path.is_file() else ""
    bi_css_path = root / "assets" / "css" / "bootstrap-icons.css"
    bi_css_text = bi_css_path.read_text(encoding="utf-8") if bi_css_path.is_file() else ""

    used_icons: dict[str, str] = {}
    for skill in expected_skills:
        entry = mapping.get(skill)
        if not isinstance(entry, dict):
            errors.append(("data/skill-icons.json", 1, f"missing icon mapping for skill '{skill}'"))
            continue

        kind = str(entry.get("type", "")).strip()
        if kind == "svg":
            slug = str(entry.get("slug", "")).strip()
            src = str(entry.get("src", "")).strip()
            if not slug or not src.startswith("/assets/img/skills/") or not src.endswith(".svg"):
                errors.append(("data/skill-icons.json", 1, f"invalid svg entry for skill '{skill}'"))
                continue
            icon_key = f"svg:{src}"
            if icon_key in used_icons:
                errors.append(("data/skill-icons.json", 1, f"duplicate icon '{src}' for '{skill}' and '{used_icons[icon_key]}'"))
            else:
                used_icons[icon_key] = skill
            svg_file = root / src.lstrip("/")
            if not svg_file.is_file():
                errors.append((src.lstrip("/"), 1, f"missing SVG file for skill '{skill}'"))
            else:
                svg_text = svg_file.read_text(encoding="utf-8-sig").strip()
                if "<svg" not in svg_text:
                    errors.append((src.lstrip("/"), 1, f"invalid SVG file for skill '{skill}'"))
            if f'[data-skill-icon="{slug}"]' not in theme_css_text:
                errors.append(("assets/css/theme.css", 1, f"missing CSS mask rule for '[data-skill-icon=\"{slug}\"]'"))
        elif kind == "bi":
            bi_cls = str(entry.get("icon", "")).strip()
            if not bi_cls.startswith("bi-"):
                errors.append(("data/skill-icons.json", 1, f"invalid Bootstrap Icon '{bi_cls}' for skill '{skill}'"))
                continue
            icon_key = f"bi:{bi_cls}"
            if icon_key in used_icons:
                errors.append(("data/skill-icons.json", 1, f"duplicate icon '{bi_cls}' for '{skill}' and '{used_icons[icon_key]}'"))
            else:
                used_icons[icon_key] = skill
            if f".{bi_cls}::before" not in bi_css_text:
                errors.append(("assets/css/bootstrap-icons.css", 1, f"Bootstrap Icon '{bi_cls}' not found in CSS"))
        else:
            errors.append(("data/skill-icons.json", 1, f"unknown icon type '{kind}' for skill '{skill}'"))

    page_icons: dict[str, dict[str, tuple[str, str, bool] | None]] = {}
    for rel_posix in ("tr/index.html", "en/index.html"):
        page_path = (root / rel_posix).resolve()
        inspector = parsed_site_html.get(page_path)
        if inspector is None:
            continue
        page_map: dict[str, tuple[str, str, bool] | None] = {}
        for skill, icon_info in inspector.skill_tag_icons:
            page_map[skill] = icon_info
            if icon_info is None:
                errors.append((rel_posix, 1, f"skill '{skill}' is missing an icon element"))
                continue
            icon_type, icon_val, is_hidden = icon_info
            if not is_hidden:
                errors.append((rel_posix, 1, f"skill '{skill}' icon must have aria-hidden=\"true\""))
            expected = mapping.get(skill)
            if isinstance(expected, dict):
                if expected.get("type") == "svg":
                    if icon_type != "svg" or icon_val != expected.get("slug"):
                        errors.append((rel_posix, 1, f"skill '{skill}' icon mismatch (expected svg '{expected.get('slug')}', got {icon_type} '{icon_val}')"))
                elif expected.get("type") == "bi":
                    if icon_type != "bi" or icon_val != expected.get("icon"):
                        errors.append((rel_posix, 1, f"skill '{skill}' icon mismatch (expected bi '{expected.get('icon')}', got {icon_type} '{icon_val}')"))
        page_icons[rel_posix] = page_map

    if "tr/index.html" in page_icons and "en/index.html" in page_icons:
        tr_map = page_icons["tr/index.html"]
        en_map = page_icons["en/index.html"]
        for skill in expected_skills:
            if tr_map.get(skill) != en_map.get(skill):
                errors.append(("en/index.html", 1, f"skill '{skill}' icon differs from tr/index.html"))

    return errors


def _turkish_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _is_blog_post_path(rel_path: Path) -> bool:
    parts = rel_path.parts
    return len(parts) == 4 and parts[0] in {"tr", "en"} and parts[1] == "blog" and parts[3] == "index.html"


def check_no_forbidden_copy(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if forbidden phrases, exclamation marks, or emojis appear in non-blog HTML pages."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_site_html.items():
        rel_path = path.relative_to(root)
        if _is_blog_post_path(rel_path):
            continue
        rel_posix = rel_path.as_posix()

        chunks: list[tuple[int, str]] = list(inspector.visible_text_chunks)
        if inspector.title:
            chunks.append((inspector.title_line, inspector.title))
        for meta_name in ("description", "twitter:title", "twitter:description"):
            entry = inspector.meta_by_name.get(meta_name)
            if entry and entry[1]:
                chunks.append(entry)
        for meta_prop in ("og:title", "og:description"):
            entry = inspector.meta_by_property.get(meta_prop)
            if entry and entry[1]:
                chunks.append(entry)

        for line, text in chunks:
            if "!" in text:
                errors.append((rel_posix, line, "forbidden '!' in non-blog page copy"))
            if EMOJI_RE.search(text):
                errors.append((rel_posix, line, "forbidden emoji in non-blog page copy"))
            tr_lower = _turkish_lower(text)
            for label, pattern in FORBIDDEN_TR_PATTERNS:
                if pattern.search(tr_lower):
                    errors.append((rel_posix, line, f"forbidden phrase '{label}' in non-blog page copy"))
            en_lower = text.lower()
            for label, pattern in FORBIDDEN_EN_PATTERNS:
                if pattern.search(en_lower):
                    errors.append((rel_posix, line, f"forbidden phrase '{label}' in non-blog page copy"))
    return errors


def check_no_contact_section_or_links(
    parsed_all_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if contact.js, #iletisim/#contact sections, or links to them remain."""
    errors: list[tuple[str, int, str]] = []
    contact_js = root / "assets" / "js" / "contact.js"
    if contact_js.exists():
        errors.append(("assets/js/contact.js", 1, "forbidden contact.js file still exists"))

    for path, inspector in parsed_all_html.items():
        rel_posix = path.relative_to(root).as_posix()
        for forbidden_id in ("iletisim", "contact"):
            if forbidden_id in inspector.element_ids:
                errors.append((rel_posix, 1, f"forbidden contact section id='{forbidden_id}'"))
        for line, href in inspector.all_a_hrefs:
            lower_href = href.strip().lower()
            if lower_href in {"#iletisim", "#contact"} or lower_href.endswith("#iletisim") or lower_href.endswith("#contact"):
                errors.append((rel_posix, line, f"forbidden link targeting contact section '{href}'"))
    return errors


def check_no_legacy_github_url(root: Path) -> list[tuple[str, int, str]]:
    """Fail if legacy github.com/hcayirli97 profile URL or handle remains in site or source docs."""
    errors: list[tuple[str, int, str]] = []
    files_to_scan: list[Path] = []
    for suffix in (".html", ".js", ".css", ".json", ".xml"):
        files_to_scan.extend(collect_files(root, suffix, include_template=True))
    for doc_rel in ("_work/source/cv.md", "_work/PLAN.md", "AGENTS.md", "README.md"):
        doc_path = root / doc_rel
        if doc_path.is_file():
            files_to_scan.append(doc_path)

    for path in files_to_scan:
        rel_posix = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        lower_text = text.lower()
        start = 0
        while True:
            idx = lower_text.find("github.com/hcayirli97", start)
            if idx == -1:
                break
            line = 1 + text.count("\n", 0, idx)
            errors.append((rel_posix, line, "legacy GitHub URL 'github.com/hcayirli97' must be 'github.com/hcayirli'"))
            start = idx + 1

    cv_path = root / "_work" / "source" / "cv.md"
    if cv_path.is_file():
        for line_no, raw_line in enumerate(cv_path.read_text(encoding="utf-8").splitlines(), start=1):
            if "github:" in raw_line.lower() and "hcayirli97" in raw_line.lower():
                errors.append(("_work/source/cv.md", line_no, "legacy GitHub handle 'hcayirli97' in cv.md"))

    return errors


def check_hero_links(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify the single-row 4 hero links on TR and EN homepages."""
    errors: list[tuple[str, int, str]] = []
    bi_css_path = root / "assets" / "css" / "bootstrap-icons.css"
    bi_css_text = bi_css_path.read_text(encoding="utf-8") if bi_css_path.is_file() else ""

    expected_specs = {
        "tr/index.html": [
            ("CV", None),
            ("LinkedIn", "https://www.linkedin.com/in/huseyin-cayirli"),
            ("Medium", "https://medium.com/@hcayirli97"),
            ("İletişim", "mailto:hcayirli97@gmail.com"),
        ],
        "en/index.html": [
            ("CV", None),
            ("LinkedIn", "https://www.linkedin.com/in/huseyin-cayirli"),
            ("Medium", "https://medium.com/@hcayirli97"),
            ("Contact", "mailto:hcayirli97@gmail.com"),
        ],
    }

    forbidden_hero_labels = ("cv indir", "download cv", "iletişime geç", "get in touch")
    icons_by_lang: dict[str, list[str]] = {}

    for rel_posix, specs in expected_specs.items():
        inspector = parsed_site_html.get((root / rel_posix).resolve())
        if inspector is None:
            continue

        for line, href in inspector.hero_github_links:
            errors.append((rel_posix, line, f"forbidden GitHub link in hero section '{href}'"))

        for line, chunk in inspector.hero_texts:
            lower_chunk = _turkish_lower(chunk)
            for forbidden in forbidden_hero_labels:
                if forbidden in lower_chunk:
                    errors.append((rel_posix, line, f"forbidden legacy hero label '{forbidden}'"))

        if len(inspector.hero_links) != len(specs):
            errors.append((rel_posix, 1, f"expected {len(specs)} hero links, found {len(inspector.hero_links)}"))
            continue

        lang_icons: list[str] = []
        for idx, (item, (expected_label, expected_href)) in enumerate(zip(inspector.hero_links, specs), start=1):
            line = int(item["line"])  # type: ignore[arg-type]
            actual_label = str(item.get("text", ""))
            if actual_label != expected_label:
                errors.append((rel_posix, line, f"hero link {idx} label '{actual_label}' must be '{expected_label}'"))

            icon_info = item.get("icon")
            if not isinstance(icon_info, tuple):
                errors.append((rel_posix, line, f"hero link '{expected_label}' missing Bootstrap Icon"))
            else:
                bi_cls, is_hidden = icon_info
                lang_icons.append(bi_cls)
                if not is_hidden:
                    errors.append((rel_posix, line, f"hero link '{expected_label}' icon must have aria-hidden=\"true\""))
                if f".{bi_cls}::before" not in bi_css_text:
                    errors.append((rel_posix, line, f"hero link '{expected_label}' icon '{bi_cls}' not found in CSS"))

            if expected_href is not None:
                actual_href = str(item.get("href", ""))
                if actual_href != expected_href:
                    errors.append((rel_posix, line, f"hero link '{expected_label}' href '{actual_href}' must be '{expected_href}'"))
                if expected_href.startswith("https://"):
                    if item.get("target") != "_blank":
                        errors.append((rel_posix, line, f"hero link '{expected_label}' must have target=\"_blank\""))
                    rel_tokens = item.get("rel", set())
                    if not isinstance(rel_tokens, set) or "noopener" not in rel_tokens:
                        errors.append((rel_posix, line, f"hero link '{expected_label}' must include rel=\"noopener\""))

        icons_by_lang[rel_posix] = lang_icons

    if "tr/index.html" in icons_by_lang and "en/index.html" in icons_by_lang:
        if icons_by_lang["tr/index.html"] != icons_by_lang["en/index.html"]:
            errors.append(("en/index.html", 1, "hero link icons differ from tr/index.html"))

    return errors


def check_homepage_icons(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify homepage section/tab icons exist, are unique, match across TR/EN, and navbar has no icons."""
    errors: list[tuple[str, int, str]] = []
    bi_css_path = root / "assets" / "css" / "bootstrap-icons.css"
    bi_css_text = bi_css_path.read_text(encoding="utf-8") if bi_css_path.is_file() else ""

    skill_bi_icons: set[str] = set()
    icons_path = root / "data" / "skill-icons.json"
    if icons_path.is_file():
        try:
            mapping = json.loads(icons_path.read_text(encoding="utf-8"))
            if isinstance(mapping, dict):
                for entry in mapping.values():
                    if isinstance(entry, dict) and entry.get("type") == "bi":
                        skill_bi_icons.add(str(entry.get("icon", "")).strip())
        except (json.JSONDecodeError, OSError):
            pass

    section_pairs = [
        ("hakkimda", "about"),
        ("yetenekler", "skills"),
        ("deneyim", "experience"),
        ("projeler", "projects"),
        ("yazilar", "posts"),
    ]
    tab_ids = ("llm-tab", "dl-tab", "infra-tab")

    page_configs = {
        "tr/index.html": [pair[0] for pair in section_pairs],
        "en/index.html": [pair[1] for pair in section_pairs],
    }

    collected_by_lang: dict[str, list[str]] = {}
    for rel_posix, sec_ids in page_configs.items():
        inspector = parsed_site_html.get((root / rel_posix).resolve())
        if inspector is None:
            continue

        for line, cls in inspector.navbar_icons:
            errors.append((rel_posix, line, f"forbidden icon in navbar '{cls}'"))

        timeline_set = set(inspector.timeline_icons)
        seen_heading_icons: dict[str, str] = {}
        lang_list: list[str] = []

        for sec_id in sec_ids:
            info = inspector.section_heading_icons.get(sec_id)
            if not info:
                errors.append((rel_posix, 1, f"section '#{sec_id}' heading missing Bootstrap Icon"))
                lang_list.append("")
                continue
            bi_cls, is_hidden = info
            lang_list.append(bi_cls)
            if not is_hidden:
                errors.append((rel_posix, 1, f"section '#{sec_id}' heading icon must have aria-hidden=\"true\""))
            if f".{bi_cls}::before" not in bi_css_text:
                errors.append((rel_posix, 1, f"section '#{sec_id}' icon '{bi_cls}' not found in CSS"))
            if bi_cls in skill_bi_icons:
                errors.append((rel_posix, 1, f"section '#{sec_id}' icon '{bi_cls}' duplicates a skill tag icon"))
            if bi_cls in timeline_set:
                errors.append((rel_posix, 1, f"section '#{sec_id}' icon '{bi_cls}' duplicates an Experience timeline icon"))
            if bi_cls in seen_heading_icons:
                errors.append((rel_posix, 1, f"duplicate heading icon '{bi_cls}' in '#{sec_id}' and '{seen_heading_icons[bi_cls]}'"))
            else:
                seen_heading_icons[bi_cls] = f"#{sec_id}"

        for tab_id in tab_ids:
            info = inspector.tab_icons.get(tab_id)
            if not info:
                errors.append((rel_posix, 1, f"skills tab '#{tab_id}' missing Bootstrap Icon"))
                lang_list.append("")
                continue
            bi_cls, is_hidden = info
            lang_list.append(bi_cls)
            if not is_hidden:
                errors.append((rel_posix, 1, f"skills tab '#{tab_id}' icon must have aria-hidden=\"true\""))
            if f".{bi_cls}::before" not in bi_css_text:
                errors.append((rel_posix, 1, f"skills tab '#{tab_id}' icon '{bi_cls}' not found in CSS"))
            if bi_cls in skill_bi_icons:
                errors.append((rel_posix, 1, f"skills tab '#{tab_id}' icon '{bi_cls}' duplicates a skill tag icon"))
            if bi_cls in timeline_set:
                errors.append((rel_posix, 1, f"skills tab '#{tab_id}' icon '{bi_cls}' duplicates an Experience timeline icon"))
            if bi_cls in seen_heading_icons:
                errors.append((rel_posix, 1, f"duplicate heading icon '{bi_cls}' in '#{tab_id}' and '{seen_heading_icons[bi_cls]}'"))
            else:
                seen_heading_icons[bi_cls] = f"#{tab_id}"

        collected_by_lang[rel_posix] = lang_list

    if "tr/index.html" in collected_by_lang and "en/index.html" in collected_by_lang:
        if collected_by_lang["tr/index.html"] != collected_by_lang["en/index.html"]:
            errors.append(("en/index.html", 1, "section/tab icons differ from tr/index.html"))

    return errors


def run_checks(root: Path) -> int:
    """Run all validation checks against root and print results."""
    site_url = load_site_url(root)
    site_html_files = collect_files(root, ".html", include_template=False)
    all_html_files = collect_files(root, ".html", include_template=True)

    parsed_site_html = parse_html_files(site_html_files)
    parsed_all_html = dict(parsed_site_html)
    for path in all_html_files:
        if path not in parsed_all_html:
            inspector = PageInspector()
            inspector.feed(path.read_text(encoding="utf-8"))
            inspector.close()
            parsed_all_html[path] = inspector

    errors: list[tuple[str, int, str]] = []
    errors.extend(check_internal_links(parsed_site_html, root, site_url))
    errors.extend(check_hreflang(parsed_site_html, root, site_url))
    errors.extend(check_seo_metadata(parsed_site_html, parsed_all_html, root, site_url))
    json_errors, json_count = check_json_files(root)
    errors.extend(json_errors)
    xml_errors, xml_count = check_feeds_and_sitemap(parsed_site_html, root, site_url)
    errors.extend(xml_errors)
    errors.extend(check_no_inline_styles(parsed_all_html, root))
    color_errors, css_count, js_count = check_no_hardcoded_colors(parsed_all_html, root)
    errors.extend(color_errors)
    errors.extend(check_no_jquery(parsed_all_html, root))
    errors.extend(check_no_external_resources(parsed_all_html, root, site_url))
    errors.extend(check_favicons(parsed_all_html, root, site_url))
    errors.extend(check_navbar_logos(parsed_all_html, root, site_url))
    errors.extend(check_no_legacy_template_colors(all_html_files, root))
    errors.extend(check_blog_translations(parsed_site_html, root, site_url))
    errors.extend(check_navbar_fragment_targets(parsed_all_html, root))
    errors.extend(check_skills_match_source(parsed_site_html, root))
    errors.extend(check_skill_icons(parsed_site_html, root))
    errors.extend(check_no_forbidden_copy(parsed_site_html, root))
    errors.extend(check_no_contact_section_or_links(parsed_all_html, root))
    errors.extend(check_no_legacy_github_url(root))
    errors.extend(check_hero_links(parsed_site_html, root))
    errors.extend(check_homepage_icons(parsed_site_html, root))

    if errors:
        errors.sort(key=lambda item: (item[0], item[1], item[2]))
        for rel_posix, line, message in errors:
            print(f"{rel_posix}:{line}: {message}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    print(
        f"OK: checked {len(all_html_files)} HTML, {json_count} JSON, {xml_count} XML, "
        f"{css_count} CSS, and {js_count} JS file(s) with 0 errors."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate portfolio static site.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Site root directory (defaults to repository root).",
    )
    args = parser.parse_args()
    return run_checks(args.root.resolve())


if __name__ == "__main__":
    sys.exit(main())
