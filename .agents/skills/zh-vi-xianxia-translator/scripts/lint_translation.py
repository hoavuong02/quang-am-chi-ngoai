#!/usr/bin/env python3
"""
Deterministic M3 Linter for Chinese-to-Vietnamese xianxia translations.

Checks:
1. Valid UTF-8 JSON & required schema fields.
2. Exact 1-to-1 paragraph alignment with source JSON (prevents accidental drops/truncations).
3. Zero leftover CJK / Hanzi characters or Chinese punctuation (「」『』《》，。！？).
4. Balanced quotation marks (“ and ”) per paragraph.
5. Banned VietPhrase / convert-ese calque patterns & modern AI-slop tokens.
6. Glossary consistency: verifies key source terms appear in canonical Vietnamese form,
   detects casing drift vs glossary, flags new_glossary_terms conflicts, and optionally
   audits cultivation_and_concepts coverage across the full corpus.

Usage:
    python3 lint_translation.py <source_json> <translated_json> [--glossary glossary.json]
    python3 lint_translation.py --all [--seq 084] [--md lint-report.md]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[4]
DEFAULT_GLOSSARY = SKILL_DIR / "references" / "glossary.json"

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
    (re.compile(r"(?<!bồ công )\banh ấy\b|\bcậu ấy\b|\bcô ấy\b", re.I), "modern pronoun in xianxia prose"),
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
    "古神": ("望古神灵", "望古神族", "远古神灵", "望古神尊"),
    "吞天皇": ("吞天皇都", "吞天皇宫"),
    "离夏": ("距离夏仙",),
    "知更": ("认知更", "感知更", "全知更"),
    "黑天": ("黑天与白昼",),
    "人族": ("类人族",),
    "千军": ("上千军团",),
    "灵皇": ("大灵皇朝",),
    "外海": ("岛屿外海浪",),
    "裂空": ("撕裂空间",),
    "青主": ("许青主干",),
    "煌天": ("煌煌天威",),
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
ALL_GLOSSARY_SECTIONS = ("characters", "locations_and_realms", "factions_and_races", "cultivation_and_concepts")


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


def load_all_terms(glossary_path: Path = DEFAULT_GLOSSARY) -> dict[str, str]:
    data = json.loads(glossary_path.read_text(encoding="utf-8"))
    return {zh: vi for sec in ALL_GLOSSARY_SECTIONS for zh, vi in data.get(sec, {}).items()}


def same_but_first_letter(a: str, b: str) -> bool:
    """Sentence-initial capitalization is allowed."""
    return a[1:] == b[1:] and a[0].lower() == b[0].lower()


def casing_drift(paragraphs: list[str], vi_terms: list[str]) -> list[tuple[int, str, str]]:
    """Find glossary terms whose capitalization differs from canonical glossary.

    Masks exact matches first so 'Hứa Thanh thu hồi' is not misread as 'Thanh Thu'.
    """
    hits: list[tuple[int, str, str]] = []
    terms = sorted({t for t in vi_terms if len(t.split()) >= 2}, key=lambda t: (-len(t), t))
    rxs = [(t, re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", re.I)) for t in terms]
    for i, p in enumerate(paragraphs):
        low = p.lower()
        present = [(t, rx) for t, rx in rxs if t.lower() in low]
        for exact in (True, False):
            for term, rx in present:
                def mask(m, term=term):
                    got = m.group(0)
                    if exact and got != term:
                        return got
                    if term == "Tinh Hoàn" and p[:m.start()].lower().endswith("thủy "):
                        return got
                    if not same_but_first_letter(got, term):
                        hits.append((i, got, term))
                    return "\0" * len(got)
                p = rx.sub(mask, p)
    return hits


def missing_concepts(src_text: str, dst_text: str, terms: dict[str, str], strict: set[str]) -> list[tuple[str, str]]:
    """Advisory check: cultivation_and_concepts terms present in raw but absent in Vietnamese."""
    low = dst_text.lower()
    out: list[tuple[str, str]] = []
    for zh, vi in terms.items():
        if zh in strict or zh not in src_text or vi.lower() in low:
            continue
        rest = src_text
        for longer in terms:
            if longer != zh and zh in longer:
                rest = rest.replace(longer, "")
        if zh in rest:
            out.append((zh, vi))
    return out


def glossary_conflicts(dst: dict, terms: dict[str, str]) -> list[tuple[str, str, str]]:
    """Return (zh, chapter_vi, glossary_vi) where new_glossary_terms conflicts with glossary."""
    return [
        (t["zh"], t["vi"], terms[t["zh"]])
        for t in dst.get("new_glossary_terms") or []
        if t.get("zh") in terms and t.get("vi") != terms[t["zh"]]
    ]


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


def lint_detailed(
    src_path: Path,
    dst_path: Path,
    glossary_path: Path,
    terms: dict[str, str],
    strict: set[str],
) -> dict:
    errors, warnings = lint(src_path, dst_path, glossary_path)
    s = json.loads(src_path.read_text(encoding="utf-8"))
    d = json.loads(dst_path.read_text(encoding="utf-8"))
    return {
        "errors": errors,
        "warnings": warnings,
        "casing": casing_drift(d["paragraphs"], list(terms.values())),
        "missing": missing_concepts("\n".join(s["paragraphs"]), d["title_vi"] + "\n" + d["content"], terms, strict),
        "conflicts": glossary_conflicts(d, terms),
    }


def run_all(only: str | None = None, glossary_path: Path = DEFAULT_GLOSSARY, root: Path = ROOT) -> dict[str, dict]:
    terms = load_all_terms(glossary_path)
    strict = {zh for zh, _ in load_strict_glossary(glossary_path)}
    results: dict[str, dict] = {}
    for dst in sorted((root / "translated" / "chapters").glob("*.json")):
        seq = dst.name[:3]
        if only and seq != only:
            continue
        try:
            results[seq] = lint_detailed(root / "chapters" / dst.name, dst, glossary_path, terms, strict)
        except (OSError, ValueError, KeyError) as e:
            results[seq] = {"errors": [f"không đọc được: {e!r}"], "warnings": [], "casing": [], "missing": [], "conflicts": []}
    return results


def to_markdown(res: dict[str, dict]) -> str:
    n = {k: sum(len(r[k]) for r in res.values()) for k in ("errors", "warnings", "casing", "missing", "conflicts")}
    out = [
        "# Báo cáo lint toàn tập",
        "",
        "File này do `lint_translation.py --all` sinh ra. Script chỉ đọc, chưa sửa chỗ nào trong bản dịch.",
        "",
        f"- Số chương: {len(res)}",
        f"- Error: {n['errors']}",
        f"- Warning: {n['warnings']}",
        f"- Lệch viết hoa so với glossary: {n['casing']}",
        f"- Thuật ngữ tu luyện vắng mặt (gợi ý, có thể báo nhầm): {n['missing']}",
        f"- `new_glossary_terms` trái với glossary: {n['conflicts']}",
        "",
        "Vị trí ghi dạng `seq#đoạn`, đoạn đếm từ 0 theo `paragraphs` của file dịch.",
        "",
        "## Lệch viết hoa",
        "",
    ]
    by = defaultdict(list)
    for seq, r in res.items():
        for i, got, want in r["casing"]:
            by[want, got].append(f"{seq}#{i}")
    for (want, got), locs in sorted(by.items(), key=lambda x: (-len(x[1]), x[0])):
        out.append(f"- Có `{got}`, glossary ghi `{want}`: {len(locs)} ca. {', '.join(locs)}")
    out += ["", "## Error và warning", ""]
    for seq, r in res.items():
        out += [f"- `{seq}` ERROR {x}" for x in r["errors"]]
        out += [f"- `{seq}` {re.sub(r': .*|matched.*', '', x) if 'suspiciously' in x else x}" for x in r["warnings"]]
    out += [
        "",
        "## Thuật ngữ tu luyện vắng mặt",
        "",
        "Từ có trong raw mà không thấy bản Việt chuẩn trong chương. Từ phổ thông có thể đã được diễn đạt cách khác, "
        "nên chỉ xem như chỗ cần đọc lại.",
        "",
    ]
    miss = defaultdict(list)
    for seq, r in res.items():
        for zh, vi in r["missing"]:
            miss[zh, vi].append(seq)
    for (zh, vi), seqs in sorted(miss.items(), key=lambda x: (-len(x[1]), x[0])):
        out.append(f"- `{zh}` = {vi}: {', '.join(seqs)}")
    out += ["", "## `new_glossary_terms` trái với glossary", ""]
    for seq, r in res.items():
        out += [f"- `{seq}` `{zh}`: file ghi {got}, glossary ghi {want}" for zh, got, want in r["conflicts"]]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Lint Vietnamese xianxia chapter translations.")
    ap.add_argument("source_json", type=Path, nargs="?")
    ap.add_argument("translated_json", type=Path, nargs="?")
    ap.add_argument("--glossary", type=Path, default=None)
    ap.add_argument("--all", action="store_true", help="lint all chapters in translated/chapters/")
    ap.add_argument("--seq", help="with --all: inspect one chapter sequence, e.g. 084")
    ap.add_argument("--md", type=Path, help="with --all: write Markdown report to this path")
    args = ap.parse_args()

    if args.all or args.seq:
        gpath = args.glossary or DEFAULT_GLOSSARY
        res = run_all(args.seq, gpath)
        if not res:
            print("Không có chương nào khớp.")
            return 1
        tot = Counter()
        for r in res.values():
            for k, v in r.items():
                tot[k] += len(v)
        if args.seq:
            for k, v in res[args.seq].items():
                for x in v:
                    print(f"{k:9} {x}")
        print(
            f"{len(res)} chương | "
            + " | ".join(f"{k}={tot[k]}" for k in ("errors", "warnings", "casing", "missing", "conflicts"))
        )
        if args.md:
            args.md.write_text(to_markdown(res), encoding="utf-8")
            print(f"Đã ghi {args.md}")
        return 1 if tot["errors"] else 0

    if not args.source_json or not args.translated_json:
        ap.error("provide source_json and translated_json, or use --all")

    errors, warnings = lint(args.source_json, args.translated_json, args.glossary)
    if args.glossary and args.glossary.exists():
        terms = load_all_terms(args.glossary)
        dst = json.loads(args.translated_json.read_text(encoding="utf-8"))
        for i, got, want in casing_drift(dst.get("paragraphs", []), list(terms.values())):
            warnings.append(f"p[{i}]: casing drift {got!r} -> glossary {want!r}")
        for zh, got, want in glossary_conflicts(dst, terms):
            warnings.append(f"new_glossary_terms conflict for {zh!r}: {got!r} != glossary {want!r}")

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
