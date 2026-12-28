#!/usr/bin/env python3
"""
Exhaustive verification suite for crawled 光阴之外 JSON chapters.
Checks:
1. JSON validity, schema completeness, UTF-8 encoding, filename/sequence integrity.
2. Exact AND near-duplicate content detection (SHA-256 + 120-char story-body fingerprint).
3. Strict Qidian chapter continuity (942..1357 with zero gaps/jumps + 2 extras).
4. Truncation & spacing-cutoff audit:
   - Flags unusually short chapters (< 1500 chars or < 20 paragraphs).
   - Compares paragraph_count against raw <br> density (raw_br_count).
   - Verifies chapter ending completeness (distinguishing real author notes from truncation).
5. HTML tag and obfuscated third-party scraper watermark scan across every paragraph.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
INDEX_PATH = PROJECT_DIR / "index.json"

REQUIRED_KEYS = {
    "sequence",
    "toc_index",
    "title",
    "qidian_header",
    "qidian_chapter_number",
    "is_extra",
    "source",
    "source_chapter_id",
    "source_url",
    "language",
    "paragraph_count",
    "char_count",
    "content_sha256",
    "paragraphs",
    "content",
}

HTML_LEAK_RE = re.compile(
    r"(<br\b|<div\b|</div|<script\b|<table\b|&nbsp;|&lt;|&gt;|style\d+\.js)",
    re.IGNORECASE,
)

WATERMARK_RE = re.compile(
    r"(https?://|www\.|\.net\b|\.com\b|网址|中文网|小说网|69书吧|6=9|首发本小说|知阅阁|"
    r"yetianlian|piaotia|最⊥新⊥|无一错一|看无一错|防止采集|手机浏览器打开|"
    r"^[s?0-9a-zA-Z]+\.[?a-zA-Z]+$|^\(\)$|^[\(（]本章完[\)）]$)",
    re.IGNORECASE,
)

BROKEN_TITLE_RE = re.compile(r"^第[零一二三四五六七八九十百千万0-9]+章\s*(的|（终）|千冥域)")

VALID_ENDINGS = set("。！？!?…\"”’」』）)》】~—-·.字")
# Authentic author postscripts by 耳根 at the end of chapters
AUTHOR_NOTE_RE = re.compile(r"(还有|补更|更新恢复|请假|明天|后记|月票)")


def main() -> int:
    manifest = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    entries = manifest["chapters"]
    chapters_on_disk = sorted((PROJECT_DIR / "chapters").glob("*.json"))

    print(
        f"Manifest chapters: {len(entries)} "
        f"(main={manifest.get('main_chapters')}, extras={manifest.get('extra_chapters')})"
    )
    print(f"JSON files on disk: {len(chapters_on_disk)}")

    issues: dict[str, list[str]] = defaultdict(list)
    sha_map: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    fp_map: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    qidian_nums: list[tuple[int, int, str]] = []
    lengths: list[tuple[int, int, int, str]] = []

    if len(chapters_on_disk) != len(entries):
        issues["file_count_mismatch"].append(
            f"disk={len(chapters_on_disk)} vs manifest={len(entries)}"
        )

    for idx, entry in enumerate(entries, start=1):
        fpath = PROJECT_DIR / entry["filename"]
        if not fpath.exists():
            issues["missing_file"].append(entry["filename"])
            continue

        data = json.loads(fpath.read_text(encoding="utf-8"))
        missing_keys = REQUIRED_KEYS - set(data.keys())
        if missing_keys:
            issues["missing_keys"].append(f"{entry['filename']}: {sorted(missing_keys)}")

        if data["sequence"] != idx:
            issues["sequence_gap"].append(f"expected {idx}, got {data['sequence']} in {entry['filename']}")

        paras = data["paragraphs"]
        content = data["content"]

        if data["paragraph_count"] != len(paras):
            issues["para_count_mismatch"].append(entry["filename"])
        if data["char_count"] != len(content):
            issues["char_count_mismatch"].append(entry["filename"])
        if "\n\n".join(paras) != content:
            issues["content_join_mismatch"].append(entry["filename"])
        if any(not p.strip() for p in paras):
            issues["empty_paragraph"].append(entry["filename"])
        if (
            entry["paragraph_count"] != data["paragraph_count"]
            or entry["char_count"] != data["char_count"]
            or entry["content_sha256"] != data["content_sha256"]
        ):
            issues["manifest_file_drift"].append(entry["filename"])

        sha_map[data["content_sha256"]].append((idx, entry["filename"], data["title"]))
        start_p = 1 if data.get("qidian_header") and paras and paras[0] == data["qidian_header"] else 0
        body_fp = "".join(paras[start_p : start_p + 4])[:120]
        fp_map[body_fp].append((idx, entry["filename"], data["title"]))

        lengths.append((len(content), len(paras), idx, entry["filename"]))
        if len(content) < 1500 or len(paras) < 20:
            issues["short_chapter"].append(
                f"seq={idx:03d} {entry['filename']} chars={len(content)} paras={len(paras)} title={data['title']!r}"
            )

        raw_br = entry.get("raw_br_count")
        if raw_br is not None and raw_br > 0:
            expected_min = max(10, raw_br // 3)
            if len(paras) < expected_min:
                issues["br_ratio_low"].append(
                    f"seq={idx:03d} {entry['filename']} paras={len(paras)} raw_br={raw_br}"
                )

        if paras:
            last_line = paras[-1]
            if last_line[-1] not in VALID_ENDINGS and not AUTHOR_NOTE_RE.search(last_line):
                issues["unusual_ending"].append(
                    f"seq={idx:03d} {entry['filename']} tail={last_line[-40:]!r}"
                )

        if HTML_LEAK_RE.search(content):
            m = HTML_LEAK_RE.search(content)
            issues["html_leak"].append(
                f"seq={idx:03d} {entry['filename']} match={m.group(0)!r}"
            )

        for pi, line in enumerate(paras):
            if WATERMARK_RE.search(line):
                issues["watermark"].append(
                    f"seq={idx:03d} {entry['filename']} p[{pi}]={line[:80]!r}"
                )

        # Internal duplicate paragraph block check (catches source copy-paste corruption)
        seen_para: dict[str, int] = {}
        internal_dupes = 0
        for pi, line in enumerate(paras):
            if len(line) >= 15:
                if line in seen_para:
                    internal_dupes += 1
                else:
                    seen_para[line] = pi
        if internal_dupes >= 2:
            issues["internal_duplicate_block"].append(
                f"seq={idx:03d} {entry['filename']} dup_long_paras={internal_dupes}"
            )

        if BROKEN_TITLE_RE.match(data["title"]):
            issues["broken_title"].append(
                f"seq={idx:03d} {entry['filename']} title={data['title']!r}"
            )

        qn = data.get("qidian_chapter_number")
        if not data["is_extra"]:
            if qn is None:
                issues["missing_qidian_num"].append(entry["filename"])
            else:
                qidian_nums.append((idx, qn, data["title"]))

    for sha, hits in sha_map.items():
        if len(hits) > 1:
            issues["duplicate_sha256"].append(f"sha={sha[:12]} hits={hits}")

    for fp, hits in fp_map.items():
        if len(hits) > 1:
            issues["near_duplicate"].append(f"hits={hits}")

    # Strict Qidian continuity check: 942 -> 1357 (+1 every step)
    if qidian_nums:
        if qidian_nums[0][1] != 942 or qidian_nums[-1][1] != 1357:
            issues["qidian_range"].append(
                f"expected 942..1357, got {qidian_nums[0][1]}..{qidian_nums[-1][1]}"
            )
        for i in range(1, len(qidian_nums)):
            if qidian_nums[i][1] != qidian_nums[i - 1][1] + 1:
                issues["qidian_number_jump"].append(
                    f"seq {qidian_nums[i-1][0]}->{qidian_nums[i][0]}: "
                    f"Qidian {qidian_nums[i-1][1]} -> {qidian_nums[i][1]}"
                )

    lengths.sort()
    total_chars = sum(x[0] for x in lengths)
    total_paras = sum(x[1] for x in lengths)
    print(f"Total chars: {total_chars:,} | Total paragraphs: {total_paras:,}")
    print(f"Qidian main range: {qidian_nums[0][1]}..{qidian_nums[-1][1]} ({len(qidian_nums)} chapters)")
    print("Shortest 3 chapters:")
    for ch, pa, sq, fn in lengths[:3]:
        print(f"  seq={sq:03d} {fn}: {ch} chars, {pa} paras")
    print("Longest 3 chapters:")
    for ch, pa, sq, fn in lengths[-3:]:
        print(f"  seq={sq:03d} {fn}: {ch} chars, {pa} paras")

    print("\n=== AUDIT FINDINGS ===")
    if not issues:
        print("ZERO ISSUES FOUND! ALL CHECKS PASSED.")
        return 0
    for cat, items in sorted(issues.items()):
        print(f"[{cat}] ({len(items)}):")
        for item in items[:30]:
            print(f"  - {item}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
