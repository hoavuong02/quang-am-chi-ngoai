#!/usr/bin/env python3
"""
Build static data bundle for the GitHub Pages novel reader (docs/).

Reads all translated chapter JSON files in translated/chapters/*.json,
copies compact chapter payloads into docs/data/chapters/, and generates
docs/data/manifest.json + docs/.nojekyll.

Run anytime after translating new chapters:
    python3 build_site.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_INDEX_PATH = ROOT / "index.json"
TRANSLATED_DIR = ROOT / "translated" / "chapters"
DOCS_DIR = ROOT / "docs"
DATA_DIR = DOCS_DIR / "data"
OUT_CHAPTERS_DIR = DATA_DIR / "chapters"


def estimate_reading_minutes(paragraphs: list[str]) -> int:
    words = sum(len(p.split()) for p in paragraphs)
    return max(1, math.ceil(words / 240))


def main() -> None:
    raw_index = json.loads(RAW_INDEX_PATH.read_text(encoding="utf-8"))
    OUT_CHAPTERS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Remove stale built chapter files before regenerating
    for stale in OUT_CHAPTERS_DIR.glob("*.json"):
        stale.unlink()

    translated_files = sorted(TRANSLATED_DIR.glob("*.json"))
    chapters_meta: list[dict] = []

    for fpath in translated_files:
        data = json.loads(fpath.read_text(encoding="utf-8"))
        seq = int(data["sequence"])
        qnum = data.get("qidian_chapter_number")
        is_extra = bool(data.get("is_extra", False))
        paragraphs = data["paragraphs"]
        words = sum(len(p.split()) for p in paragraphs)
        read_min = estimate_reading_minutes(paragraphs)

        slug = f"extra-{seq}" if is_extra else f"ch-{qnum}"
        out_rel = f"data/chapters/{seq:03d}_{slug}.json"
        out_path = DOCS_DIR / out_rel

        chapter_payload = {
            "sequence": seq,
            "slug": slug,
            "qidian_chapter_number": qnum,
            "is_extra": is_extra,
            "title_vi": data["title_vi"],
            "title_zh": data["title_zh"],
            "paragraph_count": len(paragraphs),
            "word_count": words,
            "reading_minutes": read_min,
            "paragraphs": paragraphs,
        }
        out_path.write_text(
            json.dumps(chapter_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

        chapters_meta.append(
            {
                "sequence": seq,
                "slug": slug,
                "qidian_chapter_number": qnum,
                "is_extra": is_extra,
                "title_vi": data["title_vi"],
                "title_zh": data["title_zh"],
                "paragraph_count": len(paragraphs),
                "word_count": words,
                "reading_minutes": read_min,
                "file": out_rel,
            }
        )

    chapters_meta.sort(key=lambda item: item["sequence"])

    manifest = {
        "book_title_vi": raw_index.get("book_title_vi", "Quang Âm Chi Ngoại"),
        "book_title_zh": raw_index.get("book_title_zh", "光阴之外"),
        "author": "Nhĩ Căn",
        "author_zh": "耳根",
        "total_raw_chapters": raw_index.get("total_chapters", len(chapters_meta)),
        "translated_count": len(chapters_meta),
        "chapters": chapters_meta,
    }

    (DATA_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Built docs/data: {len(chapters_meta)}/{manifest['total_raw_chapters']} chapters "
        f"-> {DATA_DIR / 'manifest.json'}"
    )


if __name__ == "__main__":
    main()
