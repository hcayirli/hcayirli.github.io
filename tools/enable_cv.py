#!/usr/bin/env python3
"""Uncomment CV links for each language whose phone-redacted PDF exists. Safe to run repeatedly."""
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


def main() -> int:
    ready = {lang for lang, path in PDF.items() if path.is_file()}
    for lang in sorted(set(PDF) - ready):
        print(f"skip {lang}: {PDF[lang].name} is missing")
    files = [p for folder in ("tr", "en", "_template") for p in sorted((ROOT / folder).rglob("*.html"))]
    for path in files:
        # Bytes in, bytes out: keep each file's line endings exactly as they are.
        source = path.read_bytes().decode("utf-8")
        result = BLOCK.sub(lambda m: m.group(2) if m.group(1) in ready else m.group(0), source)
        if result != source:
            path.write_bytes(result.encode("utf-8"))
            print(f"enabled {path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
