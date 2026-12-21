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
import zlib


EXCLUDED_TOP_DIRS = frozenset({".git", ".github", "_work", ".agents", ".claude", "scripts", "tools", "__pycache__"})
TEMPLATE_DIR = "_template"
TOKENS_REL_PATH = "assets/css/tokens.css"
COLOR_CHECK_EXCLUDED_PATHS = frozenset({TOKENS_REL_PATH})
LEGACY_TEMPLATE_COLORS = ("#13547a", "#80d0c7", "#7fffd4", "#f0f8ff")
PUBLISHED = frozenset({"yayında", "published"})
POST_STATUSES = frozenset({"taslak", "yayında"})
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
        return "https://hcayirli.github.io"
    tree = ast.parse(feeds_script.read_text(encoding="utf-8"), filename=str(feeds_script))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "SITE_URL":
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str) and value.strip():
                        return value.strip().rstrip("/")
    return "https://hcayirli.github.io"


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
        self.theme_color_metas: list[tuple[int, str, str]] = []
        self.style_text_blocks: list[tuple[int, str]] = []
        self.iframes: list[tuple[int, str]] = []
        self.script_srcs: list[tuple[int, str]] = []
        self.img_srcs: list[tuple[int, str]] = []
        self.img_details: list[tuple[int, str, bool, str, str, str]] = []
        self.navbar_imgs: list[tuple[int, str]] = []
        self.link_tags: list[tuple[int, set[str], str]] = []
        self.inline_scripts: list[tuple[int, str]] = []
        self.element_ids: set[str] = set()
        self.all_a_hrefs: list[tuple[int, str]] = []
        self.navbar_hash_links: list[tuple[int, str]] = []
        self.navbar_nav_links: list[tuple[int, str, str]] = []
        self.navbar_brand_hrefs: list[tuple[int, str]] = []
        self.navbar_icons: list[tuple[int, str]] = []
        self.legacy_bi_icons: list[tuple[int, str]] = []
        self.svg_uses: list[tuple[int, str]] = []
        self.icon_only_links: list[tuple[int, str, str]] = []
        self.homepage_sections: list[tuple[str, bool]] = []
        self.hero_github_links: list[tuple[int, str]] = []
        self.hero_texts: list[tuple[int, str]] = []
        self.hero_links: list[dict[str, object]] = []
        self.section_heading_icons: dict[str, tuple[str, bool] | None] = {}
        self.skill_group_heading_icons: list[tuple[str, bool] | None] = []
        self.timeline_icons: list[str] = []
        self.skill_groups: list[list[str]] = []
        self.skill_tag_icons: list[tuple[str, tuple[str, str, bool] | None]] = []
        self.all_tag_texts: list[tuple[int, str]] = []
        self.timeline_periods: list[tuple[int, bool]] = []
        self.timeline_active_items: list[int] = []
        self.timeline_has_list_progress = False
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
        self._navbar_nav_depth = 0
        self._in_nav_link = False
        self._nav_link_data: tuple[int, str] | None = None
        self._nav_link_chunks: list[str] = []
        self._in_a = False
        self._a_line = 0
        self._a_aria_label = ""
        self._a_href = ""
        self._a_chunks: list[str] = []
        self.icon_only_buttons: list[tuple[int, str]] = []
        self._in_button = False
        self._button_line = 0
        self._button_aria_label = ""
        self._button_chunks: list[str] = []
        self.hero_ctas: list[dict[str, object]] = []
        self._open_hero_cta: dict[str, object] | None = None
        self.orbit_count = 0
        self.orbit_label = ""
        self.orbit_images: list[tuple[int, str, str]] = []
        self.orbit_icons: list[str] = []
        self.orbit_links: list[int] = []
        self._orbit_depth = 0
        self._in_svg = False
        self._svg_aria_hidden = False
        self._svg_symbol_id: str | None = None
        self._hero_depth = 0
        self._hero_links_depth = 0
        self._in_hero_item = False
        self._hero_item_data: dict[str, object] | None = None
        self._hero_item_chunks: list[str] = []
        self._current_section_id: str | None = None
        self._section_depth = 0
        self._in_section_h2 = False
        self._section_h2_icon: tuple[str, bool] | None = None
        self._icon_holder_depth = 0
        self._timeline_depth = 0
        self._in_timeline_period = False
        self._timeline_period_line = 0
        self._timeline_period_has_time = False
        self._in_generic_tag = False
        self._generic_tag_line = 0
        self._generic_tag_chunks: list[str] = []
        self._skills_section_depth = 0
        self._skill_card_depth = 0
        self._in_skill_group_h3 = False
        self._skill_group_h3_icon: tuple[str, bool] | None = None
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
        # <meta name="theme-color"> cannot use CSS variables, so its content is a literal color.
        is_theme_color_meta = tag.lower() == "meta" and any(
            name.lower() == "name" and (value or "").strip().lower() == "theme-color"
            for name, value in attrs
        )
        for name, value in attrs:
            lname = name.lower()
            val = value or ""
            attr_map[lname] = val

            if lname == "style":
                self.style_violations.append((line, "inline style attribute"))

            if is_theme_color_meta and lname == "content":
                continue

            if lname not in {"href", "xlink:href"}:
                for match in HEX_COLOR_RE.finditer(val):
                    self.attr_colors.append((line, match.group(0)))
                for match in FUNC_COLOR_RE.finditer(val):
                    self.attr_colors.append((line, match.group(0).rstrip("(").strip()))

        ltag = tag.lower()
        is_void = is_self_closing or ltag in VOID_HTML_TAGS

        if is_theme_color_meta:
            self.theme_color_metas.append(
                (line, attr_map.get("content", "").strip(), attr_map.get("media", "").strip())
            )

        element_id = attr_map.get("id", "").strip()
        if element_id:
            self.element_ids.add(element_id)

        if ltag == "a":
            raw_href = attr_map.get("href", "").strip()
            if raw_href:
                self.all_a_hrefs.append((line, raw_href))
            if self._navbar_depth > 0 and raw_href.startswith("#"):
                self.navbar_hash_links.append((line, raw_href))
            if self._navbar_depth > 0 and "navbar-brand" in attr_map.get("class", "").split():
                self.navbar_brand_hrefs.append((line, raw_href))
            if not is_void:
                self._in_a = True
                self._a_line = line
                self._a_aria_label = attr_map.get("aria-label", "").strip()
                self._a_href = raw_href
                self._a_chunks = []
            if self._navbar_nav_depth > 0 and "nav-link" in attr_map.get("class", "").split() and not is_void:
                self._in_nav_link = True
                self._nav_link_data = (line, raw_href)
                self._nav_link_chunks = []
            if self._hero_depth > 0 and "github.com" in raw_href.lower():
                self.hero_github_links.append((line, raw_href))

        if ltag == "i":
            i_classes = attr_map.get("class", "")
            if any(c.startswith("bi-") or c == "bi" for c in i_classes.split()):
                self.legacy_bi_icons.append((line, i_classes))
            if self._navbar_nav_depth > 0:
                self.navbar_icons.append((line, i_classes))

        if ltag == "button" and not is_self_closing:
            self._in_button = True
            self._button_line = line
            self._button_aria_label = attr_map.get("aria-label", "").strip()
            self._button_chunks = []

        if ltag == "a" and "hero-cta" in attr_map.get("class", "").split():
            cta: dict[str, object] = {"line": line, "href": attr_map.get("href", "").strip(), "chunks": []}
            self.hero_ctas.append(cta)
            self._open_hero_cta = cta

        if self._orbit_depth > 0:
            if ltag == "img":
                self.orbit_images.append((line, attr_map.get("src", "").strip(), attr_map.get("alt", "")))
            if ltag in {"a", "button"}:
                self.orbit_links.append(line)
            if "data-skill-icon" in attr_map:
                self.orbit_icons.append(attr_map["data-skill-icon"].strip())

        if ltag == "svg" and not is_void:
            self._in_svg = True
            self._svg_aria_hidden = attr_map.get("aria-hidden", "").strip().lower() == "true"
            self._svg_symbol_id = None
            if self._navbar_nav_depth > 0:
                self.navbar_icons.append((line, attr_map.get("class", "")))

        if ltag == "use" and self._in_svg:
            use_href = attr_map.get("href", "").strip()
            if use_href.startswith("/assets/img/icons.svg#"):
                sym_id = use_href.split("#", 1)[1]
                self.svg_uses.append((line, sym_id))
                self._svg_symbol_id = sym_id
                if self._in_hero_item and self._hero_item_data is not None and self._hero_item_data.get("icon") is None:
                    self._hero_item_data["icon"] = (sym_id, self._svg_aria_hidden)
                if self._in_section_h2 and self._section_h2_icon is None:
                    self._section_h2_icon = (sym_id, self._svg_aria_hidden)
                if self._in_skill_group_h3 and self._skill_group_h3_icon is None:
                    self._skill_group_h3_icon = (sym_id, self._svg_aria_hidden)
                if self._icon_holder_depth > 0:
                    self.timeline_icons.append(sym_id)
                if self._in_skill_tag:
                    self._current_skill_icon = ("bi", sym_id, self._svg_aria_hidden)

        if not is_void:
            class_tokens = attr_map.get("class", "").split()
            if self._navbar_nav_depth > 0:
                self._navbar_nav_depth += 1
            elif self._navbar_depth > 0 and ltag == "ul" and "navbar-nav" in class_tokens:
                self._navbar_nav_depth = 1

            if self._orbit_depth > 0:
                self._orbit_depth += 1
            elif "hero-orbit" in class_tokens:
                self._orbit_depth = 1
                self.orbit_count += 1
                self.orbit_label = attr_map.get("aria-label", "").strip()

            if self._hero_depth > 0:
                self._hero_depth += 1
            elif ltag == "section" and element_id in {"giris", "intro"}:
                self._hero_depth = 1
                self.homepage_sections.append((element_id, "hidden" in attr_map))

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
                    "has_email_attr": "data-email-link" in attr_map,
                    "email_mode": attr_map.get("data-email-mode", "").strip(),
                    "download": attr_map.get("download", "").strip(),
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
                self.homepage_sections.append((element_id, "hidden" in attr_map))

            if (
                self._section_depth > 0
                and self._current_section_id is not None
                and ltag == "h2"
                and self._current_section_id not in self.section_heading_icons
                and not self._in_section_h2
            ):
                self._in_section_h2 = True
                self._section_h2_icon = None

            if self._skills_section_depth > 0:
                self._skills_section_depth += 1
            elif ltag == "section" and element_id in {"yetenekler", "skills"}:
                self._skills_section_depth = 1

            if self._skill_card_depth > 0:
                self._skill_card_depth += 1
            elif self._skills_section_depth > 0 and "skill-group-card" in class_tokens:
                self._skill_card_depth = 1
                self.skill_groups.append([])

            if self._skill_card_depth > 0 and ltag == "h3" and "skill-group-heading" in class_tokens and not self._in_skill_group_h3:
                self._in_skill_group_h3 = True
                self._skill_group_h3_icon = None

            if self._icon_holder_depth > 0:
                self._icon_holder_depth += 1
            elif "icon-holder" in class_tokens:
                self._icon_holder_depth = 1

            if self._timeline_depth > 0:
                self._timeline_depth += 1
                if ltag == "div" and "list-progress" in class_tokens:
                    self.timeline_has_list_progress = True
                if self._timeline_depth == 2 and ltag == "li" and "active" in class_tokens:
                    self.timeline_active_items.append(line)
            elif ltag == "ul" and element_id == "vertical-scrollable-timeline":
                self._timeline_depth = 1

            if self._timeline_depth > 0 and ltag == "span" and "timeline-period" in class_tokens and not self._in_timeline_period:
                self._in_timeline_period = True
                self._timeline_period_line = line
                self._timeline_period_has_time = False
            elif self._in_timeline_period and ltag == "time":
                dt_val = attr_map.get("datetime", "").strip()
                if re.match(r"^\d{4}-\d{2}(?:-\d{2})?$", dt_val):
                    self._timeline_period_has_time = True

            if "tag" in class_tokens and ltag in {"li", "a", "button"} and not self._in_generic_tag:
                self._in_generic_tag = True
                self._generic_tag_line = line
                self._generic_tag_chunks = []

            if (
                self._skill_card_depth > 0
                and ltag == "li"
                and "tag" in class_tokens
                and not self._in_skill_tag
            ):
                self._in_skill_tag = True
                self._skill_tag_chunks = []
                self._current_skill_icon = None

        if self._in_skill_tag:
            class_tokens = attr_map.get("class", "").split()
            is_aria_hidden = attr_map.get("aria-hidden", "").strip().lower() == "true"
            if ltag == "span" and "tag__icon--svg" in class_tokens:
                slug = attr_map.get("data-skill-icon", "").strip()
                self._current_skill_icon = ("svg", slug, is_aria_hidden)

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
            src_val = attr_map.get("src", "").strip()
            if "src" in attr_map:
                self.img_srcs.append((line, attr_map["src"]))
            self.img_details.append((
                line,
                src_val,
                "alt" in attr_map,
                attr_map.get("alt", "").strip(),
                attr_map.get("width", "").strip(),
                attr_map.get("height", "").strip(),
            ))
            if self._navbar_depth > 0:
                self.navbar_imgs.append((line, src_val))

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
        if self._in_generic_tag:
            self._generic_tag_chunks.append(data)
        if self._in_hero_item:
            self._hero_item_chunks.append(data)
        if self._in_nav_link:
            self._nav_link_chunks.append(data)
        if self._in_a:
            self._a_chunks.append(data)
        if self._in_button:
            self._button_chunks.append(data)
        if self._open_hero_cta is not None:
            self._open_hero_cta["chunks"].append(data)  # type: ignore[union-attr]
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
            if ltag == "svg" and self._in_svg:
                self._in_svg = False
                self._svg_aria_hidden = False
                self._svg_symbol_id = None
            if ltag == "a" and self._in_a:
                visible_a_text = " ".join("".join(self._a_chunks).split())
                if not visible_a_text:
                    self.icon_only_links.append((self._a_line, self._a_aria_label, self._a_href))
                self._in_a = False
                self._a_chunks = []
            if ltag == "button" and self._in_button:
                if not " ".join("".join(self._button_chunks).split()):
                    self.icon_only_buttons.append((self._button_line, self._button_aria_label))
                self._in_button = False
                self._button_chunks = []
            if ltag == "a" and self._open_hero_cta is not None:
                self._open_hero_cta = None
            if self._orbit_depth > 0:
                self._orbit_depth -= 1
            if ltag == "a" and self._in_nav_link and self._nav_link_data is not None:
                nav_text = " ".join("".join(self._nav_link_chunks).split())
                self.navbar_nav_links.append((self._nav_link_data[0], self._nav_link_data[1], nav_text))
                self._in_nav_link = False
                self._nav_link_data = None
                self._nav_link_chunks = []
            if self._navbar_nav_depth > 0:
                self._navbar_nav_depth -= 1
            if ltag == "li" and self._in_skill_tag:
                tag_text = " ".join("".join(self._skill_tag_chunks).split())
                if tag_text and self.skill_groups:
                    self.skill_groups[-1].append(tag_text)
                    self.skill_tag_icons.append((tag_text, self._current_skill_icon))
                self._in_skill_tag = False
                self._skill_tag_chunks = []
                self._current_skill_icon = None
            if ltag == "h3" and self._in_skill_group_h3:
                self.skill_group_heading_icons.append(self._skill_group_h3_icon)
                self._in_skill_group_h3 = False
                self._skill_group_h3_icon = None
            if self._skill_card_depth > 0:
                self._skill_card_depth -= 1
            if self._skills_section_depth > 0:
                self._skills_section_depth -= 1
            if self._icon_holder_depth > 0:
                self._icon_holder_depth -= 1
            if ltag == "span" and self._in_timeline_period:
                self.timeline_periods.append((self._timeline_period_line, self._timeline_period_has_time))
                self._in_timeline_period = False
            if self._timeline_depth > 0:
                self._timeline_depth -= 1
            if self._in_generic_tag and ltag in {"li", "a", "button"}:
                tag_txt = " ".join("".join(self._generic_tag_chunks).split())
                if tag_txt:
                    self.all_tag_texts.append((self._generic_tag_line, tag_txt))
                self._in_generic_tag = False
                self._generic_tag_chunks = []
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


def load_svg_sprite_symbols(root: Path) -> set[str]:
    """Return the set of symbol IDs defined in assets/img/icons.svg."""
    sprite_path = root / "assets" / "img" / "icons.svg"
    if not sprite_path.is_file():
        return set()
    return set(re.findall(r'<symbol\s+id="([^"]+)"', sprite_path.read_text(encoding="utf-8")))


def load_published_projects(root: Path) -> tuple[bool, set[str], list[tuple[str, int, str]]]:
    """Read data/projects.json, validate status field, and return (has_published, slugs, errors)."""
    errors: list[tuple[str, int, str]] = []
    projects_path = root / "data" / "projects.json"
    if not projects_path.is_file():
        return False, set(), errors
    try:
        items = json.loads(projects_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False, set(), errors
    if not isinstance(items, list):
        return False, set(), errors

    published_slugs: set[str] = set()
    has_published = False
    valid_statuses = {"taslak", "draft", "yayında", "published"}
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        status = str(item.get("status", "")).strip().lower()
        if status not in valid_statuses:
            errors.append(("data/projects.json", 1, f"project #{idx} missing valid 'status' ('taslak' or 'yayında')"))
        if status in {"yayında", "published"}:
            has_published = True
            slug = str(item.get("slug", "")).strip()
            if slug:
                published_slugs.add(slug)
    return has_published, published_slugs, errors


def check_hreflang(
    parsed_pages: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Verify hreflang targets exist, match target <html lang>, include x-default, and are reciprocal."""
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

        if rel_posix == "index.html":
            en_home = f"{site_url}/en/"
            if page_targets.get("x-default") != "/en/":
                errors.append((rel_posix, 1, f"missing or wrong hreflang='x-default' (expected '{en_home}')"))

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
            en_target = page_targets.get("en")
            if en_target and page_targets.get("x-default") != en_target:
                errors.append(
                    (
                        rel_posix,
                        1,
                        f"missing or wrong hreflang='x-default' (expected '{site_url}{en_target}')",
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
        if own_canonical == "/":
            continue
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


def is_published_post(item: object) -> bool:
    """Return True when a data/posts.json record is published (drafts stay off the site)."""
    return isinstance(item, dict) and str(item.get("status", "")).strip().lower() in PUBLISHED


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
            if is_published_post(p) and p.get("lang") == lang and str(p.get("slug", "")).strip()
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

    has_published_projects, published_slugs, _ = load_published_projects(root)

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
                    parts = rel.parts
                    if parts and parts[0] in {"tr", "en"}:
                        is_proj = len(parts) >= 2 and parts[1] in {"projeler", "projects"}
                        if is_proj:
                            is_pub_proj = has_published_projects and (
                                len(parts) < 4 or parts[2] in published_slugs
                            )
                            expected_loc = f"{site_url}{file_to_canonical_url(rel)}"
                            if is_pub_proj and expected_loc not in locs:
                                errors.append(("sitemap.xml", 1, f"missing published project page in sitemap.xml: '{expected_loc}'"))
                            elif not is_pub_proj and expected_loc in locs:
                                errors.append(("sitemap.xml", 1, f"unpublished project page must not be in sitemap.xml: '{expected_loc}'"))
                            continue
                        expected_loc = f"{site_url}{file_to_canonical_url(rel)}"
                        if expected_loc not in locs:
                            errors.append(("sitemap.xml", 1, f"missing public page in sitemap.xml: '{expected_loc}'"))

                for post in posts:
                    lang = str(post.get("lang", "")).strip()
                    slug = str(post.get("slug", "")).strip()
                    if lang in {"tr", "en"} and slug:
                        post_loc = f"{site_url}/{lang}/blog/{slug}/"
                        if not is_published_post(post):
                            if post_loc in locs:
                                errors.append(("sitemap.xml", 1, f"draft post must not be in sitemap.xml: '{post_loc}'"))
                        elif post_loc not in locs:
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
        elif rel_posix == "data/posts.json":
            for index, post in enumerate(data):
                status = post.get("status") if isinstance(post, dict) else None
                if status not in POST_STATUSES:
                    errors.append((rel_posix, 1, f"post {index + 1} needs 'status' of 'taslak' or 'yayında', found {status!r}"))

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
    files_to_scan = list(all_html_files) + collect_files(root, ".css", include_template=True)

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
    """Verify every published post has TR and EN pages with matching structural tag counts."""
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
        if is_published_post(post) and post_file not in parsed_site_html:
            errors.append(("data/posts.json", 1, f"missing HTML page for '{canonical}'"))

    checked_pairs: set[tuple[str, str]] = set()
    for canonical, post in sorted(by_canonical.items()):
        lang = str(post.get("lang", "")).strip()
        expected_other = "en" if lang == "tr" else "tr"
        translation = str(post.get("translation", "")).strip()

        paired = by_canonical.get(translation.rstrip("/") + "/")
        if paired is not None and paired.get("status") != post.get("status"):
            errors.append(("data/posts.json", 1, f"post '{canonical}' and its translation must share the same 'status'"))
        if not is_published_post(post):
            continue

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
    """Parse displayed skill groups and tags from _work/source/skills.md."""
    skills_path = root / SKILLS_SOURCE_REL_PATH
    if not skills_path.is_file():
        return []
    groups: list[list[str]] = []
    ignoring = False
    for raw_line in skills_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            heading = line[3:].strip().lower()
            if "sitede gösterilmeyenler" in heading:
                ignoring = True
            else:
                ignoring = False
                groups.append([])
        elif not ignoring and line.startswith("- ") and groups:
            skill = line[2:].strip()
            if skill:
                groups[-1].append(skill)
    return groups


def check_skills_match_source(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify skill tags on TR and EN homepages match _work/source/skills.md (8-14 per group)."""
    errors: list[tuple[str, int, str]] = []
    skills_path = root / SKILLS_SOURCE_REL_PATH
    if not skills_path.is_file():
        # _work/ is local-only and excluded from the public repo (CI); still verify TR/EN parity and group sizes.
        tr_insp = parsed_site_html.get((root / "tr/index.html").resolve())
        en_insp = parsed_site_html.get((root / "en/index.html").resolve())
        if tr_insp and en_insp:
            if tr_insp.skill_groups != en_insp.skill_groups:
                errors.append(("en/index.html", 1, "skill groups do not match tr/index.html"))
            for idx, grp in enumerate(tr_insp.skill_groups, start=1):
                if len(grp) < 8 or len(grp) > 14:
                    errors.append(("tr/index.html", 1, f"skill group {idx} has {len(grp)} tags (must be 8-14)"))
        return errors

    expected_groups = load_skills_from_source(root)
    if not expected_groups:
        errors.append((SKILLS_SOURCE_REL_PATH, 1, "missing or empty skills source file"))
        return errors

    for idx, grp in enumerate(expected_groups, start=1):
        if len(grp) < 8 or len(grp) > 14:
            errors.append((
                SKILLS_SOURCE_REL_PATH,
                1,
                f"skill group {idx} has {len(grp)} tags (must be 8-14)",
            ))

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
    if not expected_groups:
        tr_insp = parsed_site_html.get((root / "tr/index.html").resolve())
        expected_groups = tr_insp.skill_groups if tr_insp else []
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

    mask_css_path = root / "assets" / "css" / "components.css"
    mask_css_text = mask_css_path.read_text(encoding="utf-8") if mask_css_path.is_file() else ""
    sprite_symbols = load_svg_sprite_symbols(root)
    if not sprite_symbols:
        errors.append(("assets/img/icons.svg", 1, "missing or empty SVG icon sprite"))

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
            if f'[data-skill-icon="{slug}"]' not in mask_css_text:
                errors.append(("assets/css/components.css", 1, f"missing CSS mask rule for '[data-skill-icon=\"{slug}\"]'"))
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
            if bi_cls not in sprite_symbols:
                errors.append(("assets/img/icons.svg", 1, f"Bootstrap Icon '{bi_cls}' not found in SVG sprite"))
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
) -> tuple[list[tuple[str, int, str]], list[str]]:
    """Verify hero links order and attributes on TR and EN homepages; warn if CV PDFs are missing."""
    errors: list[tuple[str, int, str]] = []
    warnings: list[str] = []
    sprite_symbols = load_svg_sprite_symbols(root)
    cv_dir = root / "assets" / "cv"
    cv_pdfs = sorted(cv_dir.glob("*.pdf")) if cv_dir.is_dir() else []

    tr_cv = next((p for p in cv_pdfs if p.stem.lower().endswith("-tr")), None)
    en_cv = next((p for p in cv_pdfs if p.stem.lower().endswith("-en")), None)

    if tr_cv is None and en_cv is None:
        warnings.append("WARNING: TR CV PDF is missing under assets/cv/ (CV button is hidden).")
        warnings.append("WARNING: EN CV PDF is missing under assets/cv/ (CV button is hidden).")
    elif tr_cv is None:
        warnings.append("WARNING: TR CV PDF is missing under assets/cv/ (TR pages fall back to EN CV).")
    elif en_cv is None:
        warnings.append("WARNING: EN CV PDF is missing under assets/cv/ (EN pages fall back to TR CV).")

    has_tr_cv = (tr_cv or en_cv) is not None
    has_en_cv = (en_cv or tr_cv) is not None

    def build_specs(lang: str, has_cv: bool) -> list[tuple[str, str | None, str]]:
        specs: list[tuple[str, str | None, str]] = []
        if has_cv:
            specs.append(("CV", "cv", "bi-file-earmark-arrow-down"))
        specs.extend([
            ("GitHub", "https://github.com/hcayirli", "bi-github"),
            ("LinkedIn", "https://www.linkedin.com/in/huseyin-cayirli", "bi-linkedin"),
            ("Medium", "https://medium.com/@hcayirli97", "bi-medium"),
            ("İletişim" if lang == "tr" else "Contact", "email", "bi-envelope"),
        ])
        return specs

    expected_specs = {
        "tr/index.html": build_specs("tr", has_tr_cv),
        "en/index.html": build_specs("en", has_en_cv),
    }

    forbidden_hero_labels = ("cv indir", "download cv", "iletişime geç", "get in touch")
    icons_by_lang: dict[str, list[str]] = {}

    for rel_posix, specs in expected_specs.items():
        inspector = parsed_site_html.get((root / rel_posix).resolve())
        if inspector is None:
            continue

        for line, chunk in inspector.hero_texts:
            lower_chunk = _turkish_lower(chunk)
            for forbidden in forbidden_hero_labels:
                if forbidden in lower_chunk:
                    errors.append((rel_posix, line, f"forbidden legacy hero label '{forbidden}'"))

        for item in inspector.hero_links:
            if item.get("tag") == "button":
                errors.append((rel_posix, int(item["line"]), "forbidden disabled/button element in .hero-links (hide CV when missing)"))  # type: ignore[arg-type]

        if len(inspector.hero_links) != len(specs):
            errors.append((rel_posix, 1, f"expected {len(specs)} hero links, found {len(inspector.hero_links)}"))
            continue

        lang_icons: list[str] = []
        for idx, (item, (expected_label, expected_href, expected_icon)) in enumerate(zip(inspector.hero_links, specs), start=1):
            line = int(item["line"])  # type: ignore[arg-type]
            actual_label = str(item.get("text", ""))
            if actual_label != expected_label:
                errors.append((rel_posix, line, f"hero link {idx} label '{actual_label}' must be '{expected_label}'"))

            icon_info = item.get("icon")
            if not isinstance(icon_info, tuple):
                errors.append((rel_posix, line, f"hero link '{expected_label}' missing SVG icon"))
            else:
                sym_id, is_hidden = icon_info
                lang_icons.append(sym_id)
                if sym_id != expected_icon:
                    errors.append((rel_posix, line, f"hero link '{expected_label}' icon '{sym_id}' must be '{expected_icon}'"))
                if not is_hidden:
                    errors.append((rel_posix, line, f"hero link '{expected_label}' icon must have aria-hidden=\"true\""))
                if sym_id not in sprite_symbols:
                    errors.append((rel_posix, line, f"hero link '{expected_label}' icon '{sym_id}' not found in assets/img/icons.svg"))

            if expected_href == "email":
                if not item.get("has_email_attr") or item.get("email_mode") != "label":
                    errors.append((rel_posix, line, f"hero link '{expected_label}' must use data-email-link data-email-mode=\"label\""))
            elif expected_href == "cv":
                actual_href = str(item.get("href", ""))
                if not actual_href.startswith("/assets/cv/") or not actual_href.endswith(".pdf"):
                    errors.append((rel_posix, line, f"CV hero link href '{actual_href}' must point to /assets/cv/*.pdf"))
                if not str(item.get("download", "")).strip():
                    errors.append((rel_posix, line, "CV hero link must include a non-empty download filename attribute"))
            elif expected_href is not None:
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

    return errors, warnings


def check_homepage_icons(
    parsed_site_html: dict[Path, PageInspector],
    parsed_all_html: dict[Path, PageInspector],
    root: Path,
) -> list[tuple[str, int, str]]:
    """Verify SVG icon sprite usage, uniqueness across sections/skills/timeline, and no legacy <i> icons."""
    errors: list[tuple[str, int, str]] = []
    sprite_symbols = load_svg_sprite_symbols(root)

    for legacy_rel in (
        "assets/css/bootstrap-icons.css",
        "assets/fonts/bootstrap-icons.woff",
        "assets/fonts/bootstrap-icons.woff2",
    ):
        if (root / legacy_rel).exists():
            errors.append((legacy_rel, 1, "legacy Bootstrap Icons font/CSS file must be removed"))

    for path, inspector in parsed_all_html.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, cls in inspector.legacy_bi_icons:
            errors.append((rel_posix, line, f"legacy <i class=\"{cls}\"> must use SVG sprite icons.svg"))
        for line, sym_id in inspector.svg_uses:
            if sym_id not in sprite_symbols:
                errors.append((rel_posix, line, f"SVG <use> symbol '#{sym_id}' not found in assets/img/icons.svg"))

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
        ("projeler", "projects"),
        ("deneyim", "experience"),
        ("yazilar", "posts"),
        ("yetenekler", "skills"),
    ]
    expected_group_icons = ["bi-chat-dots", "bi-graph-up-arrow", "bi-server"]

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
                errors.append((rel_posix, 1, f"section '#{sec_id}' heading missing SVG icon"))
                lang_list.append("")
                continue
            sym_id, is_hidden = info
            lang_list.append(sym_id)
            if not is_hidden:
                errors.append((rel_posix, 1, f"section '#{sec_id}' heading icon must have aria-hidden=\"true\""))
            if sym_id not in sprite_symbols:
                errors.append((rel_posix, 1, f"section '#{sec_id}' icon '{sym_id}' not found in icons.svg"))
            if sym_id in skill_bi_icons:
                errors.append((rel_posix, 1, f"section '#{sec_id}' icon '{sym_id}' duplicates a skill tag icon"))
            if sym_id in timeline_set:
                errors.append((rel_posix, 1, f"section '#{sec_id}' icon '{sym_id}' duplicates an Experience timeline icon"))
            if sym_id in seen_heading_icons:
                errors.append((rel_posix, 1, f"duplicate heading icon '{sym_id}' in '#{sec_id}' and '{seen_heading_icons[sym_id]}'"))
            else:
                seen_heading_icons[sym_id] = f"#{sec_id}"

        if len(inspector.skill_group_heading_icons) != len(expected_group_icons):
            errors.append((rel_posix, 1, f"expected {len(expected_group_icons)} skill group heading icons, found {len(inspector.skill_group_heading_icons)}"))
        else:
            for idx, (info, expected_sym) in enumerate(zip(inspector.skill_group_heading_icons, expected_group_icons), start=1):
                if not info:
                    errors.append((rel_posix, 1, f"skill group {idx} heading missing SVG icon"))
                    lang_list.append("")
                    continue
                sym_id, is_hidden = info
                lang_list.append(sym_id)
                if sym_id != expected_sym:
                    errors.append((rel_posix, 1, f"skill group {idx} icon '{sym_id}' must be '{expected_sym}'"))
                if not is_hidden:
                    errors.append((rel_posix, 1, f"skill group {idx} icon must have aria-hidden=\"true\""))
                if sym_id in skill_bi_icons:
                    errors.append((rel_posix, 1, f"skill group {idx} icon '{sym_id}' duplicates a skill tag icon"))
                if sym_id in timeline_set:
                    errors.append((rel_posix, 1, f"skill group {idx} icon '{sym_id}' duplicates an Experience timeline icon"))
                if sym_id in seen_heading_icons:
                    errors.append((rel_posix, 1, f"duplicate heading icon '{sym_id}' in skill group {idx} and '{seen_heading_icons[sym_id]}'"))
                else:
                    seen_heading_icons[sym_id] = f"skill-group-{idx}"

        collected_by_lang[rel_posix] = lang_list

    if "tr/index.html" in collected_by_lang and "en/index.html" in collected_by_lang:
        if collected_by_lang["tr/index.html"] != collected_by_lang["en/index.html"]:
            errors.append(("en/index.html", 1, "section/skill-group icons differ from tr/index.html"))

    return errors


def check_projects_visibility_and_placeholders(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify project status field, hide projects when none published, and forbid placeholders."""
    has_published, _, errors = load_published_projects(root)

    projects_path = root / "data" / "projects.json"
    if projects_path.is_file():
        proj_text = projects_path.read_text(encoding="utf-8")
        if "Örnek Proje" in proj_text or "Example Project" in proj_text or re.search(r"\bYYYY\b", proj_text):
            errors.append(("data/projects.json", 1, "forbidden placeholder text ('Örnek Proje', 'Example Project', or 'YYYY')"))

    for path, inspector in parsed_site_html.items():
        rel = path.relative_to(root)
        rel_posix = rel.as_posix()
        parts = rel.parts
        is_project_page = len(parts) >= 2 and parts[1] in {"projeler", "projects"}

        for line, text in inspector.visible_text_chunks:
            if "Örnek Proje" in text or "Example Project" in text or re.search(r"\bYYYY\b", text):
                errors.append((rel_posix, line, "forbidden placeholder text ('Örnek Proje', 'Example Project', or 'YYYY') in public page"))

        if has_published:
            continue

        if is_project_page:
            robots = inspector.meta_by_name.get("robots")
            if not robots or "noindex" not in robots[1].lower():
                errors.append((rel_posix, 1, "project page must have <meta name=\"robots\" content=\"noindex, nofollow\"> while no project is published"))
        else:
            for line, href in inspector.all_a_hrefs:
                if "/tr/projeler/" in href or "/en/projects/" in href:
                    errors.append((rel_posix, line, f"forbidden link to '{href}' while no project is published"))

        if rel_posix in {"tr/index.html", "en/index.html"}:
            proj_id = "projeler" if rel_posix == "tr/index.html" else "projects"
            proj_entry = next((entry for entry in inspector.homepage_sections if entry[0] == proj_id), None)
            if proj_entry is None or not proj_entry[1]:
                errors.append((rel_posix, 1, f"section '#{proj_id}' must have hidden attribute while no project is published"))

    return errors


def _extract_confidential_terms(root: Path) -> dict[str, list[str]]:
    """Dynamically extract forbidden confidential terms from _work/projects/<slug>/ drafts and manifests."""
    work_projects = root / "_work" / "projects"
    if not work_projects.is_dir():
        return {}
    terms_by_slug: dict[str, list[str]] = {}
    for proj_dir in sorted(work_projects.iterdir()):
        if not proj_dir.is_dir():
            continue
        draft_path = proj_dir / "project-draft.md"
        manifest_path = proj_dir / "manifest.md"
        if not draft_path.is_file():
            continue
        draft_text = draft_path.read_text(encoding="utf-8")
        lower_draft = _turkish_lower(draft_text)
        if not ("gizli iş" in lower_draft or "isimsiz vaka" in lower_draft):
            continue
        terms: set[str] = set()
        if manifest_path.is_file():
            manifest_text = manifest_path.read_text(encoding="utf-8")
            for m in re.finditer(r"docs/plan/([a-z0-9-]+)-plan\.md", manifest_text, re.IGNORECASE):
                slug_part = m.group(1).strip("-")
                if slug_part:
                    terms.add(slug_part)
                    for piece in slug_part.split("-"):
                        if len(piece) >= 4:
                            terms.add(piece)
            for m in re.finditer(r"`([a-z0-9]+)_dev`", manifest_text, re.IGNORECASE):
                if len(m.group(1)) >= 4:
                    terms.add(m.group(1))
        for m in re.finditer(r"[\"']([^\"']+)[\"']\s*geçmeyecek", draft_text, re.IGNORECASE):
            val = m.group(1).strip()
            if len(val) >= 3:
                terms.add(val)
        if terms:
            terms_by_slug[proj_dir.name] = sorted(terms)
    return terms_by_slug


def check_projects_assets_and_pages(
    parsed_site_html: dict[Path, PageInspector], root: Path, site_url: str
) -> list[tuple[str, int, str]]:
    """Validate published/draft project pages, images, attributes, SVG safety, sizes, and confidentiality."""
    errors: list[tuple[str, int, str]] = []
    projects_path = root / "data" / "projects.json"
    items: list[dict] = []
    if projects_path.is_file():
        try:
            loaded = json.loads(projects_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                items = loaded
        except (json.JSONDecodeError, OSError):
            pass

    has_published, published_slugs, _ = load_published_projects(root)
    draft_slugs: set[str] = set()
    referenced_project_assets: set[str] = set()

    for item in items:
        if not isinstance(item, dict):
            continue
        slug = str(item.get("slug", "")).strip()
        status = str(item.get("status", "")).strip().lower()
        if not slug:
            continue
        if status in {"taslak", "draft"}:
            draft_slugs.add(slug)

        img_field = item.get("image")
        img_srcs: list[str] = []
        if isinstance(img_field, dict):
            raw_src = img_field.get("src")
            if isinstance(raw_src, dict):
                for v in raw_src.values():
                    s_val = str(v or "").strip()
                    if s_val:
                        img_srcs.append(s_val)
            else:
                s_val = str(raw_src or "").strip()
                if s_val:
                    img_srcs.append(s_val)
        for img_src in img_srcs:
            if img_src.startswith("/assets/img/projects/"):
                referenced_project_assets.add(img_src.lstrip("/"))
                if not (root / img_src.lstrip("/")).is_file():
                    errors.append(("data/projects.json", 1, f"project '{slug}' image does not exist: '{img_src}'"))

        category = str(item.get("category", "")).strip().lower()
        if category not in {"ai", "side"}:
            errors.append(("data/projects.json", 1, f"project '{slug}' missing valid 'category' ('ai' or 'side')"))

        if status in {"yayında", "published"}:
            summary_obj = item.get("resultSummary")
            process_metric_re = re.compile(
                r"\b\d+(?:[.,]\d+)?\s*MB\b|\b\d+(?:/\d+)?\s*tests?\b|\bbulgu\w*\b|\bfindings?\b|\baudit\b|\bRTF\b|kör çözücü|blind-solver",
                re.IGNORECASE,
            )
            if isinstance(summary_obj, dict):
                for s_lang in ("tr", "en"):
                    s_txt = str(summary_obj.get(s_lang, "")).strip()
                    if s_txt:
                        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", s_txt) if part.strip()]
                        if len(sentences) > 2:
                            errors.append(("data/projects.json", 1, f"project '{slug}' resultSummary.{s_lang} exceeds 2 sentences ({len(sentences)})"))
                        m = process_metric_re.search(s_txt)
                        if m:
                            errors.append(("data/projects.json", 1, f"project '{slug}' resultSummary.{s_lang} contains forbidden process metric '{m.group(0)}'"))

            cover_tr = root / f"assets/img/projects/{slug}/{slug}-cover-tr.webp"
            cover_en = root / f"assets/img/projects/{slug}/{slug}-cover-en.webp"
            cover_default = root / f"assets/img/projects/{slug}/{slug}-cover.webp"
            has_bilingual_covers = cover_tr.is_file() and cover_en.is_file()
            if not has_bilingual_covers and not cover_default.is_file():
                errors.append(("data/projects.json", 1, f"published project '{slug}' missing cover image"))
            for req_img in (
                f"assets/img/projects/{slug}/{slug}-og-tr.webp",
                f"assets/img/projects/{slug}/{slug}-og-en.webp",
            ):
                if not (root / req_img).is_file():
                    errors.append(("data/projects.json", 1, f"published project '{slug}' missing required image '{req_img}'"))

            if has_bilingual_covers and isinstance(img_field, dict) and isinstance(img_field.get("src"), dict):
                tr_src = str(img_field["src"].get("tr", ""))
                en_src = str(img_field["src"].get("en", ""))
                if f"{slug}-cover-en.webp" in tr_src:
                    errors.append(("data/projects.json", 1, f"project '{slug}' TR cover uses EN image '{tr_src}'"))
                if f"{slug}-cover-tr.webp" in en_src:
                    errors.append(("data/projects.json", 1, f"project '{slug}' EN cover uses TR image '{en_src}'"))

            lang_pages = {
                "tr": (root / "tr" / "projeler" / slug / "index.html").resolve(),
                "en": (root / "en" / "projects" / slug / "index.html").resolve(),
            }
            for lang, page_path in lang_pages.items():
                rel_posix = page_path.relative_to(root).as_posix()
                insp = parsed_site_html.get(page_path)
                if insp is None:
                    errors.append(("data/projects.json", 1, f"published project '{slug}' missing page '{rel_posix}'"))
                    continue
                robots = insp.meta_by_name.get("robots")
                if robots and "noindex" in robots[1].lower():
                    errors.append((rel_posix, robots[0], "published project page must not have noindex"))
                desc = insp.meta_by_name.get("description")
                if desc:
                    dlen = len(desc[1])
                    if dlen < 150 or dlen > 160:
                        errors.append((rel_posix, desc[0], f"project description length {dlen} must be 150-160 characters"))
                expected_og = f"{site_url}/assets/img/projects/{slug}/{slug}-og-{lang}.webp"
                og_img = insp.meta_by_property.get("og:image")
                if not og_img or og_img[1] != expected_og:
                    errors.append((rel_posix, og_img[0] if og_img else 1, f"og:image must be '{expected_og}'"))
                tw_img = insp.meta_by_name.get("twitter:image")
                if not tw_img or tw_img[1] != expected_og:
                    errors.append((rel_posix, tw_img[0] if tw_img else 1, f"twitter:image must be '{expected_og}'"))
                if has_bilingual_covers:
                    wrong_cover = f"{slug}-cover-en.webp" if lang == "tr" else f"{slug}-cover-tr.webp"
                    for img_line, img_src in insp.img_srcs:
                        if wrong_cover in img_src:
                            errors.append((rel_posix, img_line, f"{lang.upper()} project page must not use '{wrong_cover}'"))

    if has_published:
        for listing_rel in ("tr/projeler/index.html", "en/projects/index.html"):
            listing_path = (root / listing_rel).resolve()
            insp = parsed_site_html.get(listing_path)
            if insp:
                robots = insp.meta_by_name.get("robots")
                if robots and "noindex" in robots[1].lower():
                    errors.append((listing_rel, robots[0], "projects listing page must not have noindex when published projects exist"))

    for path, insp in parsed_site_html.items():
        rel = path.relative_to(root)
        rel_posix = rel.as_posix()
        parts = rel.parts
        is_proj_detail = len(parts) == 4 and parts[0] in {"tr", "en"} and parts[1] in {"projeler", "projects"} and parts[3] == "index.html"

        for line, href in insp.all_a_hrefs:
            if href.startswith("/assets/img/projects/"):
                referenced_project_assets.add(href.split("?", 1)[0].split("#", 1)[0].lstrip("/"))
            for dslug in draft_slugs:
                if f"/projeler/{dslug}" in href or f"/projects/{dslug}" in href:
                    errors.append((rel_posix, line, f"forbidden link to draft project '{dslug}'"))

        for meta_val in (
            insp.meta_by_property.get("og:image"),
            insp.meta_by_name.get("twitter:image"),
        ):
            if meta_val and meta_val[1]:
                m_url = meta_val[1]
                if m_url.startswith(site_url + "/assets/img/projects/"):
                    referenced_project_assets.add(m_url[len(site_url) + 1:].split("?", 1)[0])
                elif m_url.startswith("/assets/img/projects/"):
                    referenced_project_assets.add(m_url.lstrip("/").split("?", 1)[0])

        if is_proj_detail and parts[2] in draft_slugs:
            robots = insp.meta_by_name.get("robots")
            if not robots or "noindex" not in robots[1].lower():
                errors.append((rel_posix, 1, "draft project page must have noindex"))

        page_img_bytes = 0
        seen_page_imgs: set[str] = set()
        for line, src, alt_present, alt_val, width_val, height_val in insp.img_details:
            if not alt_present:
                errors.append((rel_posix, line, f"<img> '{src}' missing alt attribute"))
            elif src.startswith("/assets/img/projects/") and not alt_val:
                errors.append((rel_posix, line, f"project <img> '{src}' must have non-empty alt text"))
            if not width_val.isdigit() or int(width_val) <= 0:
                errors.append((rel_posix, line, f"<img> '{src}' missing positive integer width"))
            if not height_val.isdigit() or int(height_val) <= 0:
                errors.append((rel_posix, line, f"<img> '{src}' missing positive integer height"))
            if src.startswith("/assets/img/projects/"):
                clean_rel = src.split("?", 1)[0].split("#", 1)[0].lstrip("/")
                referenced_project_assets.add(clean_rel)
                if clean_rel not in seen_page_imgs:
                    seen_page_imgs.add(clean_rel)
                    img_file = root / clean_rel
                    if img_file.is_file():
                        page_img_bytes += img_file.stat().st_size

        if is_proj_detail and page_img_bytes > 1_500_000:
            errors.append((rel_posix, 1, f"project page total image size {page_img_bytes} bytes exceeds 1.5 MB"))

    proj_img_dir = root / "assets" / "img" / "projects"
    if proj_img_dir.is_dir():
        allowed_ext_url_re = re.compile(r"(?:https?:)?//[^\s\"'<>)]+", re.IGNORECASE)
        for asset in sorted(proj_img_dir.rglob("*")):
            if not asset.is_file():
                continue
            rel_asset = asset.relative_to(root).as_posix()
            if rel_asset not in referenced_project_assets:
                errors.append((rel_asset, 1, "unused orphan image under assets/img/projects/"))
            if asset.suffix.lower() == ".webp" and asset.stat().st_size > 300 * 1024:
                errors.append((rel_asset, 1, f"WebP image size {asset.stat().st_size} bytes exceeds 300 KB"))
            if asset.suffix.lower() == ".svg":
                svg_text = asset.read_text(encoding="utf-8")
                if re.search(r"<script\b", svg_text, re.IGNORECASE):
                    errors.append((rel_asset, 1, "forbidden <script> in project SVG"))
                if re.search(r"<foreignObject\b", svg_text, re.IGNORECASE):
                    errors.append((rel_asset, 1, "forbidden <foreignObject> in project SVG"))
                if re.search(r"\bon[a-z]+\s*=", svg_text, re.IGNORECASE):
                    errors.append((rel_asset, 1, "forbidden on* event attribute in project SVG"))
                for ext_url in allowed_ext_url_re.findall(svg_text):
                    if not (ext_url.startswith("http://www.w3.org/") or ext_url.startswith("https://www.w3.org/")):
                        errors.append((rel_asset, 1, f"forbidden external URL '{ext_url}' in project SVG"))

    confidential_terms = _extract_confidential_terms(root)
    if confidential_terms:
        scan_files: list[Path] = list(parsed_site_html.keys())
        for extra_rel in ("data/projects.json", "sitemap.xml"):
            p = root / extra_rel
            if p.is_file():
                scan_files.append(p)
        for slug, terms in confidential_terms.items():
            slug_assets_dir = proj_img_dir / slug
            if slug_assets_dir.is_dir():
                for asset in sorted(slug_assets_dir.rglob("*")):
                    if asset.is_file():
                        for term in terms:
                            if term.lower() in asset.name.lower():
                                errors.append((asset.relative_to(root).as_posix(), 1, "confidential term in project asset filename"))
            for path in scan_files:
                rel_posix = path.relative_to(root).as_posix()
                if path == projects_path or path.name == "sitemap.xml" or slug in rel_posix:
                    content = path.read_text(encoding="utf-8")
                    lower_content = _turkish_lower(content)
                    for term in terms:
                        if re.search(r"\b" + re.escape(_turkish_lower(term)) + r"\b", lower_content):
                            errors.append((rel_posix, 1, f"confidential term leaked in '{rel_posix}'"))

    return errors


def check_no_plaintext_email(root: Path) -> list[tuple[str, int, str]]:
    """Fail if any plaintext email address or static mailto: appears in HTML, XML, JSON, JS, or CSS files."""
    errors: list[tuple[str, int, str]] = []
    email_re = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
    files: list[Path] = []
    for suffix in (".html", ".xml", ".json", ".js", ".css"):
        for path in collect_files(root, suffix, include_template=True):
            rel_posix = path.relative_to(root).as_posix()
            files.append(path)

    for path in files:
        rel_posix = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        for line_no, raw_line in enumerate(text.splitlines(), start=1):
            lower = raw_line.lower()
            if "mailto:" in lower or email_re.search(raw_line):
                errors.append((rel_posix, line_no, "forbidden plaintext email or static 'mailto:' in site file"))
    return errors


def _parse_pdf_tounicode_cmaps(streams: list[str]) -> dict[str, str]:
    """Build a best-effort glyph-hex -> Unicode lookup table from PDF ToUnicode CMaps."""
    cmap: dict[str, str] = {}
    bfchar_re = re.compile(r"beginbfchar\s*(.*?)\s*endbfchar", re.DOTALL)
    bfrange_re = re.compile(r"beginbfrange\s*(.*?)\s*endbfrange", re.DOTALL)
    pair_re = re.compile(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
    range_re = re.compile(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")

    def _hex_to_str(hex_val: str) -> str:
        try:
            raw = bytes.fromhex(hex_val if len(hex_val) % 2 == 0 else "0" + hex_val)
            return raw.decode("utf-16-be", errors="ignore")
        except ValueError:
            return ""

    for stream in streams:
        if "beginbfchar" not in stream and "beginbfrange" not in stream:
            continue
        for block in bfchar_re.findall(stream):
            for src, dst in pair_re.findall(block):
                decoded = _hex_to_str(dst)
                if decoded:
                    cmap[src.upper()] = decoded
        for block in bfrange_re.findall(stream):
            for start_hex, end_hex, dst_hex in range_re.findall(block):
                start_i = int(start_hex, 16)
                end_i = int(end_hex, 16)
                dst_i = int(dst_hex, 16)
                width = len(start_hex)
                if end_i - start_i > 2048:
                    continue
                for offset in range(end_i - start_i + 1):
                    code = f"{start_i + offset:0{width}X}"
                    try:
                        cmap[code] = chr(dst_i + offset)
                    except ValueError:
                        pass
    return cmap


def _decode_pdf_literal(raw: str) -> str:
    """Unescape common PDF literal string escapes inside parentheses."""
    return (
        raw.replace(r"\(", "(")
        .replace(r"\)", ")")
        .replace(r"\\", "\\")
        .replace(r"\n", "\n")
        .replace(r"\r", "\r")
        .replace(r"\t", "\t")
    )


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract PDF link URIs, text metadata, and BT..ET text blocks using stdlib only."""
    raw_latin1 = pdf_bytes.decode("latin-1", errors="ignore")
    extracted: list[str] = []

    # 1. Link annotations (/URI) and string metadata (/Title, /Author, /Subject, /Keywords)
    for m in re.finditer(r"/URI\s*\(((?:\\.|[^\\)])*)\)", raw_latin1):
        extracted.append(_decode_pdf_literal(m.group(1)))
    for m in re.finditer(r"/URI\s*<([0-9A-Fa-f\s]+)>", raw_latin1):
        hex_str = re.sub(r"\s+", "", m.group(1))
        try:
            raw = bytes.fromhex(hex_str)
            extracted.append(raw.decode("utf-16-be" if raw.startswith(b"\xfe\xff") else "latin-1", errors="ignore"))
        except ValueError:
            pass
    for field in ("Title", "Author", "Subject", "Keywords"):
        for m in re.finditer(rf"/{field}\s*\(((?:\\.|[^\\)])*)\)", raw_latin1):
            extracted.append(_decode_pdf_literal(m.group(1)))
        for m in re.finditer(rf"/{field}\s*<FEFF([0-9A-Fa-f\s]+)>", raw_latin1, re.IGNORECASE):
            hex_str = re.sub(r"\s+", "", m.group(1))
            try:
                extracted.append(bytes.fromhex(hex_str).decode("utf-16-be", errors="ignore"))
            except ValueError:
                pass

    # 2. Decompress FlateDecode streams (excluding binary font/image streams)
    text_streams: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        stream_data = match.group(1)
        try:
            decompressed = zlib.decompress(stream_data)
        except zlib.error:
            decompressed = stream_data
        # Skip binary TrueType/CFF/image streams that are not PDF text/CMap streams
        if decompressed.startswith((b"\x00\x01\x00\x00", b"OTTO", b"\xff\xd8\xff", b"\x89PNG")):
            continue
        decoded = decompressed.decode("latin-1", errors="ignore")
        if "BT" in decoded or "beginbfchar" in decoded or "beginbfrange" in decoded:
            text_streams.append(decoded)

    cmap = _parse_pdf_tounicode_cmaps(text_streams)
    bt_et_re = re.compile(r"\bBT\b(.*?)\bET\b", re.DOTALL)
    token_re = re.compile(r"\(((?:\\.|[^\\)])*)\)|<([0-9A-Fa-f]+)>")

    for stream in text_streams:
        for block in bt_et_re.findall(stream):
            parts: list[str] = []
            for lit, hex_tok in token_re.findall(block):
                if lit:
                    parts.append(_decode_pdf_literal(lit))
                elif hex_tok:
                    upper = hex_tok.upper()
                    if upper in cmap:
                        parts.append(cmap[upper])
                    elif len(upper) % 4 == 0:
                        for i in range(0, len(upper), 4):
                            glyph = upper[i : i + 4]
                            if glyph in cmap:
                                parts.append(cmap[glyph])
                    elif len(upper) % 2 == 0:
                        for i in range(0, len(upper), 2):
                            glyph = upper[i : i + 2]
                            if glyph in cmap:
                                parts.append(cmap[glyph])
            if parts:
                extracted.append("".join(parts))

    return "\n".join(extracted)


def check_cv_pdfs_no_phone(root: Path) -> list[tuple[str, int, str]]:
    """Fail if any PDF under assets/cv/ contains a phone number or tel: link."""
    errors: list[tuple[str, int, str]] = []
    cv_dir = root / "assets" / "cv"
    if not cv_dir.is_dir():
        return errors
    phone_re = re.compile(
        r"(?i:\btel:\s*\+?\d)|(?<![\d.])(?:\+?90[\s.-]?)?\(?0?5\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\d)|(?<![\d.])\+\d{1,3}[\s.-]?\(?\d{2,4}\)?[\s.-]?\d{3}[\s.-]?\d{2,4}(?!\d)"
    )
    for pdf_path in sorted(cv_dir.glob("*.pdf")):
        rel_posix = pdf_path.relative_to(root).as_posix()
        try:
            text = _extract_pdf_text(pdf_path.read_bytes())
        except OSError as exc:
            errors.append((rel_posix, 1, f"cannot read CV PDF: {exc}"))
            continue
        if phone_re.search(text):
            errors.append((rel_posix, 1, "forbidden phone number detected in CV PDF"))
    return errors


def check_no_dev_tool_tags(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if coding/dev tools (Claude Code, Cursor, Copilot, etc.) are listed as technology/skill tags."""
    errors: list[tuple[str, int, str]] = []
    forbidden_tools = {
        "claude code", "cursor", "copilot", "github copilot",
        "antigravity", "windsurf", "aider", "cline", "vs code", "vscode",
    }

    projects_path = root / "data" / "projects.json"
    if projects_path.is_file():
        try:
            items = json.loads(projects_path.read_text(encoding="utf-8"))
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    slug = str(item.get("slug", ""))
                    for tech in item.get("technologies", []):
                        if str(tech).strip().lower() in forbidden_tools:
                            errors.append(("data/projects.json", 1, f"forbidden dev tool '{tech}' in project '{slug}' technologies"))
        except (json.JSONDecodeError, OSError):
            pass

    for grp in load_skills_from_source(root):
        for skill in grp:
            if skill.strip().lower() in forbidden_tools:
                errors.append((SKILLS_SOURCE_REL_PATH, 1, f"forbidden dev tool '{skill}' in displayed skills"))

    for path, insp in parsed_site_html.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, tag_txt in insp.all_tag_texts:
            if tag_txt.strip().lower() in forbidden_tools:
                errors.append((rel_posix, line, f"forbidden dev tool '{tag_txt}' in .tag-list"))

    return errors


def check_timeline_dates_and_icons(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify timeline uses <time datetime='YYYY-MM'>, no YYYY/MM format, no .list-progress, and no active state."""
    errors: list[tuple[str, int, str]] = []
    for rel_posix in ("tr/index.html", "en/index.html"):
        page_path = (root / rel_posix).resolve()
        insp = parsed_site_html.get(page_path)
        if insp is None:
            continue
        if insp.timeline_has_list_progress:
            errors.append((rel_posix, 1, "forbidden .list-progress element inside timeline"))
        for line in insp.timeline_active_items:
            errors.append((rel_posix, line, "forbidden .active class on timeline item"))
        for line, has_time in insp.timeline_periods:
            if not has_time:
                errors.append((rel_posix, line, "timeline-period must contain <time datetime='YYYY-MM'>"))
        raw_text = page_path.read_text(encoding="utf-8")
        for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
            if "timeline-period" in raw_line and re.search(r"\b\d{4}/\d{2}\b", raw_line):
                errors.append((rel_posix, line_no, "forbidden YYYY/MM date format in timeline-period"))
    return errors


def check_menu_and_section_order(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify homepage section order and that navbar has no Home item and matches section order."""
    errors: list[tuple[str, int, str]] = []
    has_published, _, _ = load_published_projects(root)

    expected_sections = {
        "tr/index.html": ["giris", "hakkimda", "projeler", "deneyim", "yazilar", "yetenekler"],
        "en/index.html": ["intro", "about", "projects", "experience", "posts", "skills"],
    }
    expected_nav = {
        "tr/index.html": (
            [("#hakkimda", "Hakkımda"), ("#projeler", "Projeler"), ("#deneyim", "Deneyim"), ("#yazilar", "Yazılar"), ("#yetenekler", "Yetenekler")]
            if has_published else
            [("#hakkimda", "Hakkımda"), ("#deneyim", "Deneyim"), ("#yazilar", "Yazılar"), ("#yetenekler", "Yetenekler")]
        ),
        "en/index.html": (
            [("#about", "About"), ("#projects", "Projects"), ("#experience", "Experience"), ("#posts", "Posts"), ("#skills", "Skills")]
            if has_published else
            [("#about", "About"), ("#experience", "Experience"), ("#posts", "Posts"), ("#skills", "Skills")]
        ),
    }

    for rel_posix, exp_secs in expected_sections.items():
        insp = parsed_site_html.get((root / rel_posix).resolve())
        if insp is None:
            continue
        actual_secs = [sec_id for sec_id, _ in insp.homepage_sections]
        if actual_secs != exp_secs:
            errors.append((rel_posix, 1, f"homepage section order {actual_secs} must equal {exp_secs}"))

        for line, href in insp.navbar_brand_hrefs:
            if href != "#top":
                errors.append((rel_posix, line, f"homepage .navbar-brand href '{href}' must be '#top'"))

        actual_nav = [(href, text) for _, href, text in insp.navbar_nav_links]
        if actual_nav != expected_nav[rel_posix]:
            errors.append((rel_posix, 1, f"homepage navbar links {actual_nav} must equal {expected_nav[rel_posix]}"))

    for path, insp in parsed_site_html.items():
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix in {"index.html", "404.html", "styleguide.html"}:
            continue
        for line, _, text in insp.navbar_nav_links:
            if text in {"Ana Sayfa", "Home"}:
                errors.append((rel_posix, line, f"forbidden '{text}' item in navbar"))

    return errors


def check_icon_only_links_aria_label(
    parsed_all_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if any icon-only <a> link or <button> lacks a non-empty aria-label."""
    errors: list[tuple[str, int, str]] = []
    for path, insp in parsed_all_html.items():
        rel_posix = path.relative_to(root).as_posix()
        for line, aria_label, href in insp.icon_only_links:
            if not aria_label:
                errors.append((rel_posix, line, f"icon-only link '{href}' missing non-empty aria-label"))
        for line, aria_label in insp.icon_only_buttons:
            if not aria_label:
                errors.append((rel_posix, line, "icon-only button missing non-empty aria-label"))
    return errors


def check_primary_cta(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Each home page has exactly one a.hero-cta with the expected label and target."""
    errors: list[tuple[str, int, str]] = []
    expected = {
        "tr/index.html": ("Öne Çıkan Projeleri İncele", "#projeler"),
        "en/index.html": ("Explore Featured Projects", "#projects"),
    }
    for rel_posix, (label, href) in expected.items():
        insp = parsed_site_html.get((root / rel_posix).resolve())
        if insp is None:
            continue
        if len(insp.hero_ctas) != 1:
            errors.append((rel_posix, 1, f"expected exactly one a.hero-cta, found {len(insp.hero_ctas)}"))
            continue
        cta = insp.hero_ctas[0]
        line = int(cta["line"])  # type: ignore[arg-type]
        actual = " ".join("".join(cta["chunks"]).split())  # type: ignore[arg-type]
        if actual != label:
            errors.append((rel_posix, line, f"hero CTA label '{actual}' must be '{label}'"))
        if cta["href"] != href:
            errors.append((rel_posix, line, f"hero CTA href '{cta['href']}' must be '{href}'"))
    return errors


ORBIT_PORTRAIT_SRC = "/assets/img/avatar-portrait.webp"
ORBIT_ICONS = ["python", "pytorch", "langgraph", "huggingface", "fastapi", "docker"]


def check_hero_orbit(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """The hero holds one .hero-orbit: a labelled portrait with six Skills-section icons orbiting it."""
    errors: list[tuple[str, int, str]] = []
    if not (root / ORBIT_PORTRAIT_SRC.lstrip("/")).is_file():
        errors.append((ORBIT_PORTRAIT_SRC.lstrip("/"), 1, "hero portrait image is missing"))
    for rel_posix in ("tr/index.html", "en/index.html"):
        insp = parsed_site_html.get((root / rel_posix).resolve())
        if insp is None:
            continue
        if insp.orbit_count != 1:
            errors.append((rel_posix, 1, f"expected exactly one .hero-orbit, found {insp.orbit_count}"))
            continue
        if not insp.orbit_label:
            errors.append((rel_posix, 1, ".hero-orbit needs one descriptive aria-label"))
        if [src for _, src, _ in insp.orbit_images] != [ORBIT_PORTRAIT_SRC]:
            errors.append((rel_posix, 1, f".hero-orbit must contain exactly one portrait image {ORBIT_PORTRAIT_SRC}"))
        for line, _, alt in insp.orbit_images:
            if alt != "":
                errors.append((rel_posix, line, ".hero-orbit portrait alt must be empty (the group has the aria-label)"))
        if insp.orbit_icons != ORBIT_ICONS:
            errors.append((rel_posix, 1, f".hero-orbit skill icons {insp.orbit_icons} must be {ORBIT_ICONS}"))
        for line in insp.orbit_links:
            errors.append((rel_posix, line, ".hero-orbit is decorative and must not contain links or buttons"))
    return errors


def check_section8_terminology(
    parsed_site_html: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Fail if Section 8 forbidden terminology or TR 'Blog' label appears outside blog post bodies."""
    errors: list[tuple[str, int, str]] = []
    forbidden_terms = (
        ("büyük dil modeli/modelleri", re.compile(r"büyük\s+dil\s+model\w*", re.IGNORECASE)),
        ("gömme", re.compile(r"\bgömme\w*", re.IGNORECASE)),
        ("ince ayar", re.compile(r"\bince\s+ayar\w*", re.IGNORECASE)),
        ("large language model", re.compile(r"large\s+language\s+model\w*", re.IGNORECASE)),
    )

    for path, insp in parsed_site_html.items():
        rel = path.relative_to(root)
        if _is_blog_post_path(rel):
            continue
        rel_posix = rel.as_posix()

        chunks: list[tuple[int, str]] = []
        for line, text in insp.visible_text_chunks:
            if text.strip() == "Large Language Models (LLM)":
                continue
            chunks.append((line, text))
        if insp.title:
            chunks.append((insp.title_line, insp.title))
        for meta_name in ("description", "twitter:title", "twitter:description"):
            entry = insp.meta_by_name.get(meta_name)
            if entry and entry[1]:
                chunks.append(entry)
        for meta_prop in ("og:title", "og:description"):
            entry = insp.meta_by_property.get(meta_prop)
            if entry and entry[1]:
                chunks.append(entry)

        is_tr = rel.parts and rel.parts[0] == "tr"
        for line, text in chunks:
            for label, pat in forbidden_terms:
                if pat.search(text):
                    errors.append((rel_posix, line, f"forbidden Section 8 term '{label}' outside blog posts"))
            if is_tr and re.search(r"\bBlog\b", text):
                errors.append((rel_posix, line, "forbidden TR label 'Blog' (use 'Yazılar')"))

    for lang in ("tr", "en"):
        feed_path = root / lang / "feed.xml"
        if not feed_path.is_file():
            continue
        feed_text = feed_path.read_text(encoding="utf-8")
        for line_no, raw_line in enumerate(feed_text.splitlines(), start=1):
            if "<item>" in raw_line:
                break
            for label, pat in forbidden_terms:
                if pat.search(raw_line):
                    errors.append((f"{lang}/feed.xml", line_no, f"forbidden Section 8 term '{label}' in feed metadata"))
            if lang == "tr" and re.search(r"\bBlog\b", raw_line):
                errors.append((f"{lang}/feed.xml", line_no, "forbidden TR label 'Blog' in feed metadata"))

    return errors


def check_theme_tokens_contrast(root: Path) -> list[tuple[str, int, str]]:
    """Verify WCAG contrast of the theme tokens in both color schemes."""
    errors: list[tuple[str, int, str]] = []
    rel = TOKENS_REL_PATH
    path = root / TOKENS_REL_PATH
    if not path.is_file():
        errors.append((rel, 1, "missing design tokens file"))
        return errors

    css = strip_css_comments_preserve_lines(path.read_text(encoding="utf-8"))
    first_root = re.search(r":root\s*\{([^}]*)\}", css)
    if not first_root:
        errors.append((rel, 1, "missing :root token block"))
        return errors

    light: dict[str, str] = {}
    dark: dict[str, str] = {}
    hex6 = r"#[0-9a-fA-F]{6}"
    for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", first_root.group(1)):
        value = value.strip()
        pair = re.fullmatch(rf"light-dark\(\s*({hex6})\s*,\s*({hex6})\s*\)", value)
        if pair:
            light[name], dark[name] = pair.group(1), pair.group(2)
        elif re.fullmatch(hex6, value):
            light[name] = dark[name] = value

    def luminance(color: str) -> float:
        channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def ratio(first: str, second: str) -> float:
        high, low = sorted((luminance(first), luminance(second)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    surfaces = ("--bg", "--surface", "--surface-sunken")
    pairs: list[tuple[str, str, float]] = []
    for name in ("--text", "--text-muted", "--text-subtle", "--accent", "--accent-hover"):
        pairs.extend((name, surface, 4.5) for surface in surfaces)
    pairs.extend(("--border-strong", surface, 3.0) for surface in surfaces)
    pairs.extend(
        (fg, bg, 4.5)
        for fg, bg in (
            ("--on-accent", "--accent"),
            ("--on-accent", "--accent-hover"),
            ("--on-accent-subtle", "--accent-subtle"),
            ("--text", "--accent-subtle"),
            ("--text-muted", "--accent-subtle"),
            ("--error", "--error-bg"),
            ("--error", "--surface"),
            ("--success", "--success-bg"),
            ("--success", "--surface"),
            ("--code-text", "--code-bg"),
            ("--code-muted", "--code-bg"),
        )
    )

    for theme, tokens in (("light", light), ("dark", dark)):
        for fg, bg, minimum in pairs:
            if fg not in tokens or bg not in tokens:
                errors.append((rel, 1, f"missing color token for contrast pair {fg} on {bg} ({theme})"))
                continue
            actual = ratio(tokens[fg], tokens[bg])
            if actual < minimum:
                errors.append((rel, 1, f"contrast {actual:.2f} < {minimum} for {fg} on {bg} ({theme})"))

    fallback = re.search(r"@supports\s+not\s*\(color:\s*light-dark\([^)]*\)\)\s*\{\s*:root\s*\{([^}]*)\}", css)
    if not fallback:
        errors.append((rel, 1, "missing @supports fallback block for light-dark()"))
        return errors
    for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", fallback.group(1)):
        if light.get(name, "").lower() != value.strip().lower():
            errors.append((rel, 1, f"fallback value of {name} differs from the light theme value"))
    return errors


class TagCollector(HTMLParser):
    """Flat list of (line, tag, attributes) for the structural checks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[int, str, dict[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((self.getpos()[0], tag, {name: value or "" for name, value in attrs}))


def collect_tags(all_html_files: list[Path], root: Path) -> dict[str, list[tuple[int, str, dict[str, str]]]]:
    pages: dict[str, list[tuple[int, str, dict[str, str]]]] = {}
    for path in all_html_files:
        collector = TagCollector()
        collector.feed(path.read_text(encoding="utf-8"))
        collector.close()
        pages[path.relative_to(root).as_posix()] = collector.tags
    return pages


def check_theme_contract(
    pages: dict[str, list[tuple[int, str, dict[str, str]]]], root: Path
) -> list[tuple[str, int, str]]:
    """theme-init.js before the first stylesheet, one theme toggle per navbar, theme-color equals --bg."""
    errors: list[tuple[str, int, str]] = []
    tokens_path = root / TOKENS_REL_PATH
    bg_pair: tuple[str, str] | None = None
    if tokens_path.is_file():
        match = re.search(
            r"--bg:\s*light-dark\(\s*(#[0-9a-fA-F]{6})\s*,\s*(#[0-9a-fA-F]{6})\s*\)",
            tokens_path.read_text(encoding="utf-8"),
        )
        if match:
            bg_pair = (match.group(1).lower(), match.group(2).lower())
    if bg_pair is None:
        errors.append((TOKENS_REL_PATH, 1, "missing --bg light-dark() pair"))

    for rel_posix, tags in pages.items():
        init_line = None
        sheet_line = None
        navbars = 0
        toggles = 0
        colors: dict[str, str] = {}
        for index, (line, tag, attrs) in enumerate(tags):
            if tag == "script" and attrs.get("src") == "/assets/js/theme-init.js" and init_line is None:
                init_line = index
                if "defer" in attrs or "async" in attrs:
                    errors.append((rel_posix, line, "theme-init.js must not be deferred or async"))
            if tag == "link" and "stylesheet" in attrs.get("rel", "").split() and sheet_line is None:
                sheet_line = index
            if "navbar" in attrs.get("class", "").split():
                navbars += 1
            if "data-theme-toggle" in attrs:
                toggles += 1
            if tag == "meta" and attrs.get("name") == "theme-color":
                colors[attrs.get("media", "")] = attrs.get("content", "").lower()
        if init_line is None or (sheet_line is not None and init_line > sheet_line):
            errors.append((rel_posix, 1, "theme-init.js must load before the first stylesheet"))
        if toggles != navbars:
            errors.append((rel_posix, 1, f"expected one [data-theme-toggle] per navbar ({navbars}), found {toggles}"))
        if bg_pair is not None:
            expected = {
                "(prefers-color-scheme: light)": bg_pair[0],
                "(prefers-color-scheme: dark)": bg_pair[1],
            }
            if colors != expected:
                errors.append((rel_posix, 1, "theme-color metas must equal the --bg light and dark values"))
    return errors


def check_font_preloads(
    pages: dict[str, list[tuple[int, str, dict[str, str]]]], root: Path
) -> list[tuple[str, int, str]]:
    """Latin preloads on every page, latin-ext preloads on Turkish pages."""
    errors: list[tuple[str, int, str]] = []
    families = ("schibsted-grotesk", "ibm-plex-sans")
    for rel_posix, tags in pages.items():
        lang = next((attrs.get("lang", "") for _, tag, attrs in tags if tag == "html"), "")
        subsets = ("latin", "latin-ext") if lang == "tr" else ("latin",)
        expected = {
            f"/assets/fonts/{family}-{subset}-wght-normal.woff2" for family in families for subset in subsets
        }
        found: set[str] = set()
        for line, tag, attrs in tags:
            if tag != "link" or attrs.get("rel") != "preload":
                continue
            href = attrs.get("href", "")
            if not href.endswith(".woff2"):
                continue
            found.add(href)
            if attrs.get("as") != "font" or attrs.get("type") != "font/woff2" or "crossorigin" not in attrs:
                errors.append((rel_posix, line, f"font preload '{href}' needs as=font, type=font/woff2 and crossorigin"))
            if not (root / href.lstrip("/")).is_file():
                errors.append((rel_posix, line, f"font preload target does not exist: '{href}'"))
        for href in sorted(expected - found):
            errors.append((rel_posix, 1, f"missing font preload '{href}'"))
        for href in sorted(found - expected):
            errors.append((rel_posix, 1, f"unexpected font preload '{href}'"))
    return errors


OLD_BOOTSTRAP_CLASS_RE = re.compile(
    r"row|col(?:-(?:sm|md|lg|xl|xxl))?(?:-(?:\d+|auto))?|mx-auto|d-(?:flex|none|block)|d-(?:sm|md|lg|xl)-\w+|"
    r"flex-(?:wrap|column)|gap-\d|[mp][tbxyse]?-(?:(?:sm|md|lg|xl)-)?(?:\d|auto)|justify-content-[\w-]+|"
    r"align-items-[\w-]+|btn|btn-[\w-]+|custom-btn|form-control|input-group[\w-]*|h[2-6]|fs-\d|fw-[\w-]+|"
    r"text-white|bg-white|text-center|shadow-lg|collapse|show"
)
OLD_BOOTSTRAP_JS_RE = re.compile(
    r"data-bs-|\bcol-(?:sm|md|lg|xl)-\d+\b|\bcol-12\b|\bcustom-btn\b|\bbtn-sm\b|\bd-flex\b|\bform-control\b|window\.bootstrap"
)


def check_no_bootstrap(
    pages: dict[str, list[tuple[int, str, dict[str, str]]]], root: Path
) -> list[tuple[str, int, str]]:
    """No bootstrap files, data-bs- attributes or old utility and grid class names."""
    errors: list[tuple[str, int, str]] = []
    assets = root / "assets"
    if assets.is_dir():
        for path in assets.rglob("*"):
            if path.is_file() and path.name.lower().startswith("bootstrap"):
                errors.append((path.relative_to(root).as_posix(), 1, "Bootstrap file must be removed"))
    for rel_posix, tags in pages.items():
        for line, _, attrs in tags:
            if any(name.startswith("data-bs-") for name in attrs):
                errors.append((rel_posix, line, "forbidden data-bs- attribute"))
            for name in attrs.get("class", "").split():
                if OLD_BOOTSTRAP_CLASS_RE.fullmatch(name):
                    errors.append((rel_posix, line, f"forbidden old Bootstrap class '{name}'"))
    for path in collect_files(root, ".js", include_template=True):
        source = path.read_text(encoding="utf-8")
        for match in OLD_BOOTSTRAP_JS_RE.finditer(source):
            line = 1 + source.count("\n", 0, match.start())
            errors.append((path.relative_to(root).as_posix(), line, f"forbidden Bootstrap reference '{match.group(0)}'"))
    return errors


def check_css_quality(root: Path) -> list[tuple[str, int, str]]:
    """No transition: all, hidden horizontal overflow on html/body, or case-changing text-transform."""
    errors: list[tuple[str, int, str]] = []
    for path in collect_files(root, ".css", include_template=True):
        rel_posix = path.relative_to(root).as_posix()
        css = strip_css_comments_preserve_lines(path.read_text(encoding="utf-8"))
        for pattern, message in (
            (r"transition(?:-property)?\s*:\s*[^;{}]*\ball\b", "forbidden 'transition: all'"),
            (r"text-transform\s*:\s*(?:uppercase|capitalize)", "forbidden case-changing text-transform"),
        ):
            for match in re.finditer(pattern, css):
                errors.append((rel_posix, 1 + css.count("\n", 0, match.start()), message))
        for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
            if not re.search(r"overflow(?:-x)?\s*:\s*hidden", match.group(2)):
                continue
            selectors = [item.strip().split() for item in match.group(1).split(",")]
            if any(parts and re.fullmatch(r"(?:html|body)(?:[.#\[][\w\-=\"\]]*)?", parts[-1]) for parts in selectors):
                line = 1 + css.count("\n", 0, match.start(2))
                errors.append((rel_posix, line, "forbidden hidden horizontal overflow on html or body"))
    return errors


def check_heading_order(
    pages: dict[str, list[tuple[int, str, dict[str, str]]]]
) -> list[tuple[str, int, str]]:
    """Headings start at h1, never skip a level and never reach h6."""
    errors: list[tuple[str, int, str]] = []
    for rel_posix, tags in pages.items():
        previous = 0
        for line, tag, _ in tags:
            if not re.fullmatch(r"h[1-6]", tag):
                continue
            level = int(tag[1])
            if level == 6:
                errors.append((rel_posix, line, "forbidden <h6> heading"))
            if level > previous + 1:
                errors.append((rel_posix, line, f"heading level skips from h{previous} to h{level}"))
            previous = level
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
    hero_errors, warnings = check_hero_links(parsed_site_html, root)
    errors.extend(hero_errors)
    errors.extend(check_homepage_icons(parsed_site_html, parsed_all_html, root))
    errors.extend(check_projects_visibility_and_placeholders(parsed_site_html, root))
    errors.extend(check_projects_assets_and_pages(parsed_site_html, root, site_url))
    errors.extend(check_no_plaintext_email(root))
    errors.extend(check_cv_pdfs_no_phone(root))
    errors.extend(check_no_dev_tool_tags(parsed_site_html, root))
    errors.extend(check_timeline_dates_and_icons(parsed_site_html, root))
    errors.extend(check_menu_and_section_order(parsed_site_html, root))
    errors.extend(check_icon_only_links_aria_label(parsed_all_html, root))
    errors.extend(check_section8_terminology(parsed_site_html, root))
    errors.extend(check_theme_tokens_contrast(root))
    errors.extend(check_primary_cta(parsed_site_html, root))
    errors.extend(check_hero_orbit(parsed_site_html, root))
    pages = collect_tags(all_html_files, root)
    errors.extend(check_theme_contract(pages, root))
    errors.extend(check_font_preloads(pages, root))
    errors.extend(check_no_bootstrap(pages, root))
    errors.extend(check_css_quality(root))
    errors.extend(check_heading_order(pages))

    for warn in warnings:
        print(warn, file=sys.stderr)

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
