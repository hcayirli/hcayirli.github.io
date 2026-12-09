#!/usr/bin/env python3
"""Static site validation script for Huseyin Cayirli's portfolio."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


EXCLUDED_TOP_DIRS = frozenset({".git", "_work", ".agents", "tools", "__pycache__"})
TEMPLATE_DIR = "_template"
TOKENS_REL_PATH = "assets/css/tokens.css"

EXTERNAL_SCHEMES = frozenset({"http", "https", "mailto", "tel", "javascript", "data"})

HEX_COLOR_RE = re.compile(
    r"(?<![A-Za-z0-9_-])#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![A-Za-z0-9_-])"
)
FUNC_COLOR_RE = re.compile(
    r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\s*\(",
    re.IGNORECASE,
)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
JS_STRING_RE = re.compile(r"('(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`)", re.DOTALL)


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


def resolve_internal_target(raw_url: str, source_file: Path, root: Path) -> tuple[Path | None, str | None]:
    """Resolve an internal URL to an existing file path and canonical URL.

    Returns (None, None) for external links or same-page fragments.
    Raises ValueError if the internal link escapes root or does not resolve to an existing file.
    """
    stripped = raw_url.strip()
    if not stripped or stripped.startswith("//"):
        return None, None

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
        rel_candidate = candidate.relative_to(root_resolved)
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
    canonical = file_to_canonical_url(rel_target) if target_file.suffix.lower() == ".html" else "/" + rel_target.as_posix()
    return target_file, canonical


class PageInspector(HTMLParser):
    """HTMLParser that collects links, hreflang metadata, inline styles, and color attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.links_to_check: list[tuple[int, str]] = []
        self.hreflangs: list[tuple[int, str, str]] = []
        self.style_violations: list[tuple[int, str]] = []
        self.attr_colors: list[tuple[int, str]] = []
        self.style_text_blocks: list[tuple[int, str]] = []
        self._in_style = False
        self._style_start_line = 0
        self._style_chunks: list[str] = []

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
        if ltag == "html" and "lang" in attr_map and self.html_lang is None:
            self.html_lang = attr_map["lang"].strip()

        if ltag == "style":
            self.style_violations.append((line, "<style> element"))
            if not is_self_closing:
                self._in_style = True
                self._style_start_line = line
                self._style_chunks = []

        if ltag in {"a", "link"} and "href" in attr_map:
            self.links_to_check.append((line, attr_map["href"]))
        elif ltag in {"script", "img"} and "src" in attr_map:
            self.links_to_check.append((line, attr_map["src"]))

        if ltag == "link":
            rel_tokens = set(attr_map.get("rel", "").lower().split())
            hreflang = attr_map.get("hreflang", "").strip()
            href = attr_map.get("href", "").strip()
            if "alternate" in rel_tokens and hreflang:
                self.hreflangs.append((line, hreflang, href))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inspect_tag(tag, attrs, is_self_closing=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inspect_tag(tag, attrs, is_self_closing=True)

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style" and self._in_style:
            self.style_text_blocks.append((self._style_start_line, "".join(self._style_chunks)))
            self._in_style = False
            self._style_chunks = []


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
    parsed_pages: dict[Path, PageInspector], root: Path
) -> list[tuple[str, int, str]]:
    """Verify every internal link/src points to an existing file inside root."""
    errors: list[tuple[str, int, str]] = []
    for path, inspector in parsed_pages.items():
        rel_path = path.relative_to(root).as_posix()
        for line, raw_url in inspector.links_to_check:
            try:
                resolve_internal_target(raw_url, path, root)
            except ValueError:
                errors.append((rel_path, line, f"broken internal link '{raw_url}'"))
    return errors


def lang_matches(declared: str, target: str) -> bool:
    """Return True if two language tags match (case-insensitive exact or primary subtag)."""
    d = declared.lower()
    t = target.lower()
    return d == t or d.startswith(f"{t}-") or t.startswith(f"{d}-")


def check_hreflang(
    parsed_pages: dict[Path, PageInspector], root: Path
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

            try:
                target_file, target_canonical = resolve_internal_target(href, path, root)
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
        if rel_posix == TOKENS_REL_PATH:
            continue
        errors.extend(scan_css_colors(path.read_text(encoding="utf-8"), rel_posix))

    js_files = collect_files(root, ".js", include_template=True)
    for path in js_files:
        rel_posix = path.relative_to(root).as_posix()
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


def run_checks(root: Path) -> int:
    """Run all validation checks against root and print results."""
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
    errors.extend(check_internal_links(parsed_site_html, root))
    errors.extend(check_hreflang(parsed_site_html, root))
    json_errors, json_count = check_json_files(root)
    errors.extend(json_errors)
    errors.extend(check_no_inline_styles(parsed_all_html, root))
    color_errors, css_count, js_count = check_no_hardcoded_colors(parsed_all_html, root)
    errors.extend(color_errors)

    if errors:
        errors.sort(key=lambda item: (item[0], item[1], item[2]))
        for rel_posix, line, message in errors:
            print(f"{rel_posix}:{line}: {message}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    print(
        f"OK: checked {len(all_html_files)} HTML, {json_count} JSON, "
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
