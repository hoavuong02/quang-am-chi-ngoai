#!/usr/bin/env python3
"""
Build static data bundle for the GitHub Pages novel reader (docs/).

Validates all translated chapter JSON files in translated/chapters/*.json first,
builds compact chapter payloads and manifest.json in a temporary directory,
verifies manifest integrity, and atomically replaces docs/data/.

Run anytime after translating new chapters:
    python3 build_site.py            # validate and atomically rebuild docs/data
    python3 build_site.py --dry-run  # validate and test-build without modifying docs/
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED_KEYS = ("sequence", "title_vi", "title_zh", "paragraphs", "paragraph_count", "content")


def estimate_reading_minutes(paragraphs: list[str]) -> int:
    words = sum(len(p.split()) for p in paragraphs)
    return max(1, math.ceil(words / 240))


def validate(translated_dir: Path) -> list[str]:
    problems: list[str] = []
    seen: dict[int, str] = {}
    files = sorted(translated_dir.glob("*.json"))
    if not files:
        return [f"{translated_dir}: không có chương nào"]
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            problems.append(f"{f.name}: JSON hỏng ({e})")
            continue
        missing = [k for k in REQUIRED_KEYS if k not in d]
        if missing:
            problems.append(f"{f.name}: thiếu {', '.join(missing)}")
            continue
        paras = d["paragraphs"]
        if not paras or not all(isinstance(p, str) and p.strip() for p in paras):
            problems.append(f"{f.name}: paragraphs rỗng hoặc có đoạn trống")
            continue
        if d["paragraph_count"] != len(paras):
            problems.append(f"{f.name}: paragraph_count={d['paragraph_count']}, thực tế {len(paras)}")
        if d["content"] != "\n\n".join(paras):
            problems.append(f"{f.name}: content không khớp paragraphs")
        if not f.name.startswith(f"{int(d['sequence']):03d}_"):
            problems.append(f"{f.name}: sequence={d['sequence']} không khớp tên file")
        if d["sequence"] in seen:
            problems.append(f"{f.name}: trùng sequence với {seen[d['sequence']]}")
        seen[d["sequence"]] = f.name
        if not d.get("is_extra") and not d.get("qidian_chapter_number"):
            problems.append(f"{f.name}: thiếu qidian_chapter_number")
    return problems


def _generate_bundle(root: Path, out_docs_dir: Path) -> dict:
    raw_index = json.loads((root / "index.json").read_text(encoding="utf-8"))
    data_dir = out_docs_dir / "data"
    out_chapters_dir = data_dir / "chapters"
    out_chapters_dir.mkdir(parents=True, exist_ok=True)

    translated_files = sorted((root / "translated" / "chapters").glob("*.json"))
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
        out_path = out_docs_dir / out_rel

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

    (data_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def build(root: Path = ROOT, write: bool = True) -> list[str]:
    """Validate and build into temp dir; replace docs/data atomically only when write=True and 0 problems."""
    problems = validate(root / "translated" / "chapters")
    if problems:
        return problems
    tmp = Path(tempfile.mkdtemp(prefix=".build-", dir=root))
    try:
        manifest = _generate_bundle(root, tmp)
        absent = [c["file"] for c in manifest["chapters"] if not (tmp / c["file"]).is_file()]
        if absent:
            return [f"manifest trỏ tới file không có: {absent[:3]}"]
        if write:
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            live, old = docs_dir / "data", tmp / "old-data"
            if live.exists():
                live.rename(old)
            try:
                (tmp / "data").rename(live)
            except OSError:
                if old.exists():
                    old.rename(live)
                raise
            (docs_dir / ".nojekyll").touch()
        return []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Safely build docs/data for the novel reader.")
    ap.add_argument("--dry-run", action="store_true", help="validate and test-build without modifying docs/")
    args = ap.parse_args()

    problems = build(ROOT, write=not args.dry_run)
    if problems:
        for p in problems:
            print(f"[ERROR] {p}")
        print(f"Stopped: {len(problems)} issue(s); docs/ left untouched.")
        return 1

    manifest_path = ROOT / "docs" / "data" / "manifest.json"
    if args.dry_run:
        print("Dry-run PASSED (docs/ untouched).")
    else:
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        print(f"Built docs/data: {m['translated_count']}/{m['total_raw_chapters']} chapters -> {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
