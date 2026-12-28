#!/usr/bin/env python3
"""
Deterministic M3 Linter for Chinese-to-Vietnamese xianxia translations.

Checks:
1. Valid UTF-8 JSON & required schema fields.
2. Exact 1-to-1 paragraph alignment with source JSON (prevents accidental drops/truncations).
3. Zero leftover CJK / Hanzi characters or Chinese punctuation (「」『』《》，。！？).
4. Balanced quotation marks (“ and ”) per paragraph.
5. Banned VietPhrase / convert-ese calque patterns & modern AI-slop tokens.
6. Glossary consistency: verifies key source terms present in a chapter appear in
   their canonical Vietnamese form in the translation (with smart disambiguation).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED_KEYS = {
    "sequence",
    "qidian_chapter_number",
    "is_extra",
    "source_file",
    "title_zh",
    "title_vi",
    "paragraph_count",
    "paragraphs",
    "content",
}

CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
ZH_PUNCT_RE = re.compile(r"[「」『』《》【】、，。！？；：]")

CONVERT_CALQUES = [
    (re.compile(r"\bnày\s+(?:âm thanh|một khắc|một cái|một kiếm|thân ảnh|người|lời)\b", re.I), "inverted demonstrative 'này + noun'"),
    (re.compile(r"\bkia\s+(?:âm thanh|thân ảnh|một khắc|một cái|người)\b", re.I), "inverted demonstrative 'kia + noun'"),
    (re.compile(r"\bhắn\s+(?:ca ca|muội muội|sư tôn|phụ thân|mẫu thân)\b", re.I), "untranslated '他的' calque ('hắn ca ca')"),
    (re.compile(r"\bta\s+(?:ca ca|muội muội|phụ thân|mẫu thân)\b", re.I), "untranslated '我的' calque"),
    (re.compile(r"\btại\s+[^\n,.!?]{2,30}\s+bên trong\b", re.I), "convert calque 'tại ... bên trong'"),
    (re.compile(r"\banh ấy\b|\bcậu ấy\b|\bcô ấy\b", re.I), "modern pronoun in xianxia prose"),
    (re.compile(r"\b(?:đươmg|khômg|khônh)\b", re.I), "Vietnamese typo"),
]

# Known OCR ghost names / misreads from piaotia.com scans that must NEVER appear in output
OCR_GHOST_PATTERNS = [
    (re.compile(r"\bNinh Xương\b"), "OCR ghost name for 宁炎 ('Ninh Viêm')"),
    (re.compile(r"\bHứa Trứ\b|\bHứa Tình\b|\bHứa Ý\b|\bHứa Thanh\b(?=.*许着)"), "OCR ghost name for 许青 ('Hứa Thanh')"),
    (re.compile(r"\bNhị Sinh\b"), "possible OCR ghost name for 二牛 ('Nhị Ngưu')"),
    (re.compile(r"\bNam Phượng Châu\b"), "OCR misread for 南凰洲 ('Nam Hoàng Châu')"),
    (re.compile(r"\bBắc Minh Vương tộc\b|\bBản Mệnh Vương tộc\b"), "OCR misread for 北命王族 ('Bắc Mệnh Vương tộc')"),
    (re.compile(r"\bMinh Đông\b"), "OCR ghost name for 玥冬 ('Nguyệt Đông')"),
    (re.compile(r"\bThái Tư\b"), "canonical rendering of 太司 in Quang Âm Chi Ngoại is 'Thái Ti' (Thái Ti tiên môn / Thái Ti Độ Ách sơn)"),
    (re.compile(r"\bVương Lưu Trần\b|\bNgọc Lưu Tọa\b"), "OCR misread for 玉琉尘 ('Ngọc Lưu Trần')"),
    (re.compile(r"\bKim Điểu\b"), "OCR misread for 金乌 ('Kim Ô')"),
    (re.compile(r"\bTiểu Á Ba\b"), "OCR misread for 小哑巴 ('Tiểu Câm')"),
    (re.compile(r"\bLão đại giám\b|\blão đại giám\b"), "OCR misread for 老太监 ('lão thái giám')"),
    (re.compile(r"\bThần Hiển\b"), "OCR misread for 神灵 ('Thần Linh')"),
    (re.compile(r"\bthân khuếch\b", re.I), "Hán-Việt misread of 魂崩身溃 (use 'hồn băng thân hội' / 'hồn tan xác nát')"),
    (re.compile(r"\(\)"), "stray empty-paren OCR/ad artifact '()'"),
    (re.compile(r"nhấn vào trang tiếp|bấm trang tiếp|chương này chưa kết thúc|đọc tiếp nội dung đặc sắc", re.I), "leaked scraper pagination marker"),
]

# Compounds in Chinese source that legitimately contain a shorter glossary key without referring to it
GLOSSARY_SUBSTRING_EXCLUSIONS = {
    "古神": ("望古神灵", "望古神族", "远古神灵"),
    "吞天皇": ("吞天皇都", "吞天皇宫"),
    "离夏": ("距离夏仙",),
}

# Soft style warnings (capitalization drift & consecutive filler openers)
STYLE_WARN_PATTERNS = [
    (re.compile(r"\b(?:Thượng Linh Phủ|Tạo Vật Phủ|Thiên Đàn|Cổ Hoàng Tinh)\b"), "generic suffix should be lowercase (phủ/đàn/tinh)"),
    (re.compile(r"\bThần Hỏa\b"), "prefer lowercase 'thần hỏa' for consistency with glossary"),
]

TEMPORAL_OPENER_RE = re.compile(
    r"^(Giờ phút này|Khoảnh khắc này|Khoảnh khắc ấy|Ngay lúc này|Ngay lúc ấy|Lúc này|Cùng lúc đó|Trong chớp mắt|Trong nháy mắt)\b",
    re.I,
)

# High-signal proper nouns to enforce strictly whenever present in source text
STRICT_GLOSSARY_SECTIONS = ("characters", "locations_and_realms", "factions_and_races")


def load_strict_glossary(glossary_path: Path) -> list[tuple[str, str]]:
    data = json.loads(glossary_path.read_text(encoding="utf-8"))
    pairs: list[tuple[str, str]] = []
    for sec in STRICT_GLOSSARY_SECTIONS:
        for zh, vi in data.get(sec, {}).items():
            # Skip single-char or ambiguous short forms if any
            if len(zh) >= 2:
                pairs.append((zh, vi))
    # Sort longest zh first so compound terms match before sub-terms
    pairs.sort(key=lambda x: -len(x[0]))
    return pairs


def lint(src_path: Path, dst_path: Path, glossary_path: Path | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    src = json.loads(src_path.read_text(encoding="utf-8"))
    dst = json.loads(dst_path.read_text(encoding="utf-8"))

    missing = REQUIRED_KEYS - set(dst.keys())
    if missing:
        errors.append(f"Missing keys: {sorted(missing)}")
        return errors, warnings

    src_paras: list[str] = src["paragraphs"]
    dst_paras: list[str] = dst["paragraphs"]

    if dst["paragraph_count"] != len(dst_paras):
        errors.append(f"paragraph_count ({dst['paragraph_count']}) != len(paragraphs) ({len(dst_paras)})")

    if "\n\n".join(dst_paras) != dst["content"]:
        errors.append("content != '\\n\\n'.join(paragraphs)")

    merged_splits = int(dst.get("merged_ocr_splits", 0))
    expected_len = len(src_paras) - merged_splits
    if len(dst_paras) != expected_len:
        errors.append(
            f"Paragraph count mismatch: source={len(src_paras)} - merged_ocr_splits={merged_splits} "
            f"!= translated={len(dst_paras)}"
        )

    # Reject duplicate chapter-title line repeated as translated p[0]
    if dst_paras and dst_paras[0].strip() == dst["title_vi"].strip():
        errors.append("p[0]: duplicate chapter title header should be omitted (increment merged_ocr_splits by 1)")

    # Check title + every paragraph for leftover CJK, Chinese punctuation, broken quotes, calques
    full_checks = [("title_vi", dst["title_vi"])] + [
        (f"p[{i}]", p) for i, p in enumerate(dst_paras)
    ]
    for loc, text in full_checks:
        if not text.strip():
            errors.append(f"{loc}: empty text")
            continue
        if CJK_RE.search(text):
            hits = "".join(CJK_RE.findall(text))[:20]
            errors.append(f"{loc}: leftover Hanzi/CJK characters: {hits!r}")
        if ZH_PUNCT_RE.search(text):
            hits = "".join(ZH_PUNCT_RE.findall(text))[:20]
            errors.append(f"{loc}: leftover Chinese punctuation: {hits!r}")
        if "[" in text or "]" in text:
            warnings.append(f"{loc}: square bracket found (check OCR quote residue): {text[:80]!r}")
        open_q = text.count("“")
        close_q = text.count("”")
        if open_q != close_q:
            errors.append(f"{loc}: unbalanced curly quotes (open={open_q}, close={close_q}): {text[:80]!r}")
        for rx, desc in CONVERT_CALQUES:
            m = rx.search(text)
            if m:
                errors.append(f"{loc}: {desc}: matched {m.group(0)!r}")
        for rx, desc in OCR_GHOST_PATTERNS:
            m = rx.search(text)
            if m:
                errors.append(f"{loc}: {desc}: matched {m.group(0)!r}")
        for rx, desc in STYLE_WARN_PATTERNS:
            m = rx.search(text)
            if m:
                warnings.append(f"{loc}: {desc}: matched {m.group(0)!r}")

    # Consecutive identical temporal-opener check
    prev_opener: str | None = None
    for i, p in enumerate(dst_paras):
        m = TEMPORAL_OPENER_RE.match(p)
        cur = m.group(1).lower() if m else None
        if cur and cur == prev_opener:
            warnings.append(f"p[{i}]: repeated temporal opener {cur!r} in consecutive paragraphs")
        prev_opener = cur

    # OCR exclamation-mark spam check
    raw_exclam = src["content"].count("!") + src["content"].count("！")
    vi_exclam = dst["content"].count("!")
    if dst_paras and raw_exclam >= 40 and (vi_exclam / len(dst_paras)) > 0.55:
        warnings.append(
            f"High exclamation density ({vi_exclam}/{len(dst_paras)} = {vi_exclam / len(dst_paras):.2f}/para; "
            f"raw={raw_exclam}) — trim routine narrative '!' to '.'"
        )

    # Ratio sanity check (Vietnamese words/chars vs Chinese chars — catches accidental omission)
    if len(dst_paras) == len(src_paras):
        for i, (sp, dp) in enumerate(zip(src_paras, dst_paras)):
            zh_len = len(CJK_RE.findall(sp))
            vi_len = len(dp)
            if zh_len >= 20 and vi_len < zh_len * 1.4:
                warnings.append(
                    f"p[{i}]: suspiciously short translation (zh_cjk={zh_len}, vi_chars={vi_len}): {dp[:70]!r}"
                )

    # Glossary compliance check across chapter
    if glossary_path and glossary_path.exists():
        pairs = load_strict_glossary(glossary_path)
        src_blob = src["title"] + "\n" + src["content"]
        dst_blob_l = (dst["title_vi"] + "\n" + dst["content"]).lower()
        checked_zh: set[str] = set()
        for zh, vi in pairs:
            if zh in src_blob:
                # Avoid false alarms when zh only appears inside a longer already-matched compound term
                if any(zh in longer and longer in src_blob for longer in checked_zh):
                    continue
                # Avoid false alarms from unrelated compounds containing zh as a substring
                excl = GLOSSARY_SUBSTRING_EXCLUSIONS.get(zh, ())
                if excl:
                    cleaned_blob = src_blob
                    for ex in excl:
                        cleaned_blob = cleaned_blob.replace(ex, "")
                    if zh not in cleaned_blob:
                        continue
                checked_zh.add(zh)
                if vi.lower() not in dst_blob_l:
                    warnings.append(f"Glossary term {zh!r} -> {vi!r} not found in translation")

    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description="Lint a Vietnamese xianxia chapter translation JSON.")
    ap.add_argument("source_json", type=Path)
    ap.add_argument("translated_json", type=Path)
    ap.add_argument("--glossary", type=Path, default=None)
    args = ap.parse_args()

    errors, warnings = lint(args.source_json, args.translated_json, args.glossary)
    print(f"Linted: {args.translated_json.name} | errors={len(errors)} | warnings={len(warnings)}")
    for e in errors:
        print(f"  [ERROR] {e}")
    for w in warnings:
        print(f"  [WARN]  {w}")
    if not errors:
        print("PASSED (0 errors).")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
