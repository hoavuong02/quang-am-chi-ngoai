#!/usr/bin/env python3
"""
Post-crawl repair & watermark cleaning for 光阴之外 (Quang Âm Chi Ngoại).

Fixes upstream source defects discovered during verification of piaotia.com:
1. Replaces 3 corrupted/duplicated slots on piaotia.com with complete chapters
   from czbooks.net:
   - Qidian ch. 1039 (第一千零三十六章 陛下，我需要一個秘境資格)
   - Qidian ch. 1333 (第1333章 煌天)
   - Qidian ch. 1334 (第1334章 煌天神族)
2. Removes 4 redundant duplicate slots on piaotia.com (old seq 391-394).
3. Strips verified third-party scraper watermark lines injected into piaotia.com
   chapters (preserving 100% of story text and authentic author notes).
4. Re-indexes all 418 unique chapters (416 main: Qidian 942..1357 + 2 extras)
   with clean, deterministically sortable filenames and updated index.json.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
CHAPTERS_DIR = PROJECT_DIR / "chapters"
INDEX_PATH = PROJECT_DIR / "index.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

# Verified standalone watermark lines (never matches genuine story prose)
WATERMARK_EXACT = {
    "()",
    "正文完",
    "网址：",
    "为防止采集和被举报，请使用手机浏览器打开本站继续阅读。谢谢您的支持！",
    "83中文网最新地址",
    "无一错一首一发一内一容一在一一看！",
    "在一一看无一错版本！",
    "无错版本在69书吧读！6=9+书_吧首发本小说。",
    "无错版本在读！首发本小说。",
    "本小说最新章节在首发，请您到去看！",
    "最⊥新⊥小⊥说⊥在⊥六⊥9⊥⊥书⊥⊥吧⊥⊥首⊥发！",
    "最⊥新⊥小⊥说⊥在⊥⊥⊥首⊥发！",
    "（有时更新快点在这个站，知阅阁 https:///）",
}

WATERMARK_REGEXES = [
    re.compile(r"^[s?0-9a-zA-Z]+\.[?a-zA-Z]+$"),
    re.compile(r"yetianlian\.net", re.IGNORECASE),
    re.compile(r"^最⊥新⊥小⊥说⊥"),
]


def is_watermark_line(line: str) -> bool:
    if line in WATERMARK_EXACT:
        return True
    return any(rx.search(line) for rx in WATERMARK_REGEXES)


def fetch_czbooks_paragraphs(url: str) -> list[str]:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    m = re.search(r'<div\s+class\s*=\s*"content"[^>]*>(.*?)</div>', raw, flags=re.S)
    if not m:
        raise RuntimeError(f"Could not find content div in {url}")
    body = re.sub(r"<br\s*/?>", "\n", m.group(1), flags=re.I)
    body = re.sub(r"<[^>]+>", "", body)
    body = html.unescape(body)
    lines = [
        l.replace("\xa0", " ").replace("\u3000", " ").strip()
        for l in body.splitlines()
        if l.replace("\xa0", " ").replace("\u3000", " ").strip()
    ]
    return lines


def load_czbooks_patches() -> dict[int, dict[str, Any]]:
    """Fetch the 3 chapters missing on piaotia.com from czbooks.net."""
    # 1. Qidian 1039 (第一千零三十六章 陛下，我需要一個秘境資格)
    url_1039 = "https://czbooks.net/n/s6pcc1/z5ka1hd"
    p_1039 = fetch_czbooks_paragraphs(url_1039)
    if p_1039 and p_1039[0] in ("耳根：", "耳根:"):
        p_1039 = p_1039[1:]

    # 2. Qidian 1333 (第1333章 煌天) — second half of merged 1332~1333 page
    url_1333 = "https://czbooks.net/n/s6pcc1/s6oba9i1"
    p_1332_1333 = fetch_czbooks_paragraphs(url_1333)
    split_1333 = next(
        i for i, line in enumerate(p_1332_1333) if line.startswith("第1333章")
    )
    p_1333 = p_1332_1333[split_1333:]

    # 3. Qidian 1334 (第1334章 煌天神族) — first half of merged 1334~1335 page
    url_1334 = "https://czbooks.net/n/s6pcc1/s6obaf12"
    p_1334_1335 = fetch_czbooks_paragraphs(url_1334)
    split_1335 = next(
        i for i, line in enumerate(p_1334_1335) if line.startswith("第1335章")
    )
    p_1334 = p_1334_1335[:split_1335]

    return {
        98: {
            "toc_index": 1036,
            "title": "第一千零三十六章 陛下，我需要一個秘境資格",
            "qidian_header": "第1039章 陛下，我需要一個秘境資格",
            "qidian_chapter_number": 1039,
            "is_extra": False,
            "source": "czbooks.net",
            "source_chapter_id": "z5ka1hd",
            "source_url": url_1039,
            "language": "zh-Hant",
            "paragraphs": p_1039,
            "patch_reason": "piaotia.com duplicated Qidian ch. 1038 here and omitted ch. 1039",
        },
        396: {
            "toc_index": 1334,
            "title": "第1333章 煌天",
            "qidian_header": p_1333[0],
            "qidian_chapter_number": 1333,
            "is_extra": False,
            "source": "czbooks.net",
            "source_chapter_id": "s6oba9i1_part2",
            "source_url": url_1333,
            "language": "zh-Hant",
            "paragraphs": p_1333,
            "patch_reason": "piaotia.com duplicated Qidian ch. 1329 here and omitted ch. 1333",
        },
        397: {
            "toc_index": 1335,
            "title": "第1334章 煌天神族",
            "qidian_header": p_1334[0],
            "qidian_chapter_number": 1334,
            "is_extra": False,
            "source": "czbooks.net",
            "source_chapter_id": "s6obaf12_part1",
            "source_url": url_1334,
            "language": "zh-Hant",
            "paragraphs": p_1334,
            "patch_reason": "piaotia.com duplicated Qidian ch. 1330 here and omitted ch. 1334",
        },
    }


def main() -> None:
    old_manifest = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    old_entries = old_manifest["chapters"]
    if len(old_entries) != 422:
        raise RuntimeError(f"Expected 422 raw entries before repair, found {len(old_entries)}")

    print("Fetching 3 missing chapters from czbooks.net...")
    patches = load_czbooks_patches()

    # Redundant duplicate sequence IDs from piaotia.com to drop completely
    drop_old_seqs = {391, 392, 393, 394}

    cleaned_records: list[tuple[dict[str, Any], int | None]] = []
    watermarks_removed_total = 0
    chapters_cleaned = 0

    for entry in old_entries:
        old_seq = entry["sequence"]
        if old_seq in drop_old_seqs:
            continue

        if old_seq in patches:
            rec = dict(patches[old_seq])
            raw_br = None
        else:
            rec = json.loads((PROJECT_DIR / entry["filename"]).read_text(encoding="utf-8"))
            raw_br = entry.get("raw_br_count")

        orig_paras = rec["paragraphs"]
        clean_paras = [line for line in orig_paras if not is_watermark_line(line)]
        removed = len(orig_paras) - len(clean_paras)
        if removed > 0:
            watermarks_removed_total += removed
            chapters_cleaned += 1

        rec["paragraphs"] = clean_paras
        content = "\n\n".join(clean_paras)
        rec["content"] = content
        rec["paragraph_count"] = len(clean_paras)
        rec["char_count"] = len(content)
        rec["content_sha256"] = hashlib.sha256(content.encode("utf-8")).hexdigest()
        cleaned_records.append((rec, raw_br))

    # Wipe old chapter JSON files and write clean renumbered files
    for old_file in CHAPTERS_DIR.glob("*.json"):
        old_file.unlink()

    manifest_chapters: list[dict[str, Any]] = []
    extra_idx = 0
    for new_seq, (rec, raw_br) in enumerate(cleaned_records, start=1):
        rec["sequence"] = new_seq
        if rec["is_extra"]:
            extra_idx += 1
            rec["qidian_chapter_number"] = None
            filename = f"{new_seq:03d}_extra{extra_idx:02d}_{rec['source_chapter_id']}.json"
        else:
            expected_q = 941 + new_seq  # seq 1 = Qidian 942 (第九百三十九章 圣威典仪) .. seq 416 = Qidian 1357
            if rec.get("qidian_chapter_number") is not None and rec["qidian_chapter_number"] != expected_q:
                raise RuntimeError(
                    f"Qidian number mismatch at new_seq={new_seq}: "
                    f"expected {expected_q}, got {rec['qidian_chapter_number']} ({rec['title']})"
                )
            rec["qidian_chapter_number"] = expected_q
            filename = f"{new_seq:03d}_ch{expected_q:04d}_{rec['source_chapter_id']}.json"

        out_path = CHAPTERS_DIR / filename
        out_path.write_text(
            json.dumps(rec, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest_chapters.append(
            {
                "sequence": new_seq,
                "filename": f"chapters/{filename}",
                "toc_index": rec["toc_index"],
                "title": rec["title"],
                "qidian_header": rec.get("qidian_header"),
                "qidian_chapter_number": rec["qidian_chapter_number"],
                "is_extra": rec["is_extra"],
                "source": rec["source"],
                "source_chapter_id": rec["source_chapter_id"],
                "source_url": rec["source_url"],
                "language": rec["language"],
                "paragraph_count": rec["paragraph_count"],
                "char_count": rec["char_count"],
                "content_sha256": rec["content_sha256"],
                "raw_br_count": raw_br,
            }
        )

    new_manifest = {
        "book_title_zh": "光阴之外",
        "book_title_vi": "Quang Âm Chi Ngoại",
        "author": "耳根 (Nhĩ Căn)",
        "primary_source": "piaotia.com",
        "fallback_source": "czbooks.net (3 chapters missing/duplicated on piaotia.com)",
        "toc_url": old_manifest["toc_url"],
        "alignment": {
            "reference_vi_url": "https://truyenhoan.com/quang-am-chi-ngoai/chuong-2141.html",
            "reference_vi_title": "Chương 2141: Thánh uy điển nghi (2)",
            "matched_zh_title": "第九百三十九章 圣威典仪",
            "matched_qidian_chapter_number": 942,
            "matched_sequence": 1,
            "note": (
                "TruyenHoan ch. 2141 stops at paragraph 123 of 130 (cleaned) in 第九百三十九章 圣威典仪, "
                "missing the final 7 paragraphs (124-130). The full chapter is saved as sequence 1 "
                "(chapters/001_ch0942_11265256.json) so zero story text is lost."
            ),
        },
        "cleaning_summary": {
            "raw_piaotia_entries": 422,
            "duplicates_removed": 4,
            "missing_chapters_patched_from_czbooks": [
                {"sequence": 98, "qidian_chapter_number": 1039, "title": "第一千零三十六章 陛下，我需要一個秘境資格"},
                {"sequence": 392, "qidian_chapter_number": 1333, "title": "第1333章 煌天"},
                {"sequence": 393, "qidian_chapter_number": 1334, "title": "第1334章 煌天神族"},
            ],
            "watermark_lines_stripped": watermarks_removed_total,
            "chapters_with_watermarks_cleaned": chapters_cleaned,
        },
        "total_chapters": len(manifest_chapters),
        "main_chapters": sum(1 for c in manifest_chapters if not c["is_extra"]),
        "extra_chapters": sum(1 for c in manifest_chapters if c["is_extra"]),
        "chapters": manifest_chapters,
    }
    INDEX_PATH.write_text(
        json.dumps(new_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Repair complete: {len(manifest_chapters)} unique chapters "
        f"({new_manifest['main_chapters']} main + {new_manifest['extra_chapters']} extras), "
        f"stripped {watermarks_removed_total} watermark lines across {chapters_cleaned} chapters."
    )


if __name__ == "__main__":
    main()
