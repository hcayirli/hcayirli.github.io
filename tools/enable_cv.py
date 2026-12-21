#!/usr/bin/env python3
"""Enable CV links for each language using available phone-redacted PDFs.

Falls back to the other language's PDF when only one language version exists
(e.g. TR pages serve the EN CV until a dedicated TR CV PDF is added).
Safe to run repeatedly.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = {
    "tr": ROOT / "assets/cv/huseyin-cayirli-cv-tr.pdf",
    "en": ROOT / "assets/cv/huseyin-cayirli-cv-en.pdf",
}
BLOCK = re.compile(r"<!--CV:BEGIN (tr|en) (.*?) CV:END-->", re.S)


def resolve_pdfs() -> dict[str, Path]:
    """Return the active PDF path for each language, falling back across languages if needed."""
    available = {lang: path for lang, path in PDF.items() if path.is_file()}
    resolved: dict[str, Path] = {}
    for lang, fallback in (("tr", "en"), ("en", "tr")):
        if lang in available:
            resolved[lang] = available[lang]
        elif fallback in available:
            resolved[lang] = available[fallback]
    return resolved


def main() -> int:
    resolved = resolve_pdfs()
    for lang in ("tr", "en"):
        if not PDF[lang].is_file():
            if lang in resolved:
                print(f"fallback {lang}: {PDF[lang].name} is missing, using {resolved[lang].name}")
            else:
                print(f"skip {lang}: {PDF[lang].name} is missing")

    if not resolved:
        return 0

    files = [p for folder in ("tr", "en", "_template") for p in sorted((ROOT / folder).rglob("*.html"))]
    for path in files:
        # Bytes in, bytes out: keep each file's line endings exactly as they are.
        source = path.read_bytes().decode("utf-8")

        def _replace_block(match: re.Match[str]) -> str:
            lang = match.group(1)
            if lang not in resolved:
                return match.group(0)
            target_name = resolved[lang].name
            default_name = PDF[lang].name
            return match.group(2).replace(default_name, target_name)

        result = BLOCK.sub(_replace_block, source)

        # If a language-specific PDF was added later, switch previously enabled fallback links to it.
        rel_top = path.relative_to(ROOT).parts[0]
        page_lang = "en" if rel_top == "en" else "tr"
        other_lang = "tr" if page_lang == "en" else "en"
        if PDF[page_lang].is_file():
            result = result.replace(PDF[other_lang].name, PDF[page_lang].name)

        if result != source:
            path.write_bytes(result.encode("utf-8"))
            print(f"enabled {path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
