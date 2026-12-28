#!/usr/bin/env python3
"""Quét lỗi OCR trong chapters/*.json theo references/ocr-errors.json.

Chỉ đọc và báo cáo, không sửa file nguồn.

    python3 .agents/skills/zh-vi-xianxia-translator/scripts/ocr_scan.py
    python3 .agents/skills/zh-vi-xianxia-translator/scripts/ocr_scan.py --from 101 --to 130
    python3 .agents/skills/zh-vi-xianxia-translator/scripts/ocr_scan.py --md ocr-report.md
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
RULES = SKILL_DIR / "references" / "ocr-errors.json"
CONTEXT = 8        # số chữ lấy mỗi bên
LIST_LIMIT = 12    # quá số này thì chỉ liệt kê số lần theo chương


def load_rules(path: Path = RULES) -> list[dict]:
    rules = json.loads(path.read_text(encoding="utf-8"))["rules"]
    for r in rules:
        r["rx"] = re.compile(r["pattern"])
    return rules


def scan_paragraphs(paragraphs: list[str], rules: list[dict]) -> list[tuple[str, int, str]]:
    """Trả về (rule id, chỉ số đoạn, ngữ cảnh) cho mọi ca khớp, bỏ qua status legit."""
    hits = []
    for r in rules:
        if r["status"] == "legit":
            continue
        for i, p in enumerate(paragraphs):
            for m in r["rx"].finditer(p):
                hits.append((r["id"], i, p[max(0, m.start() - CONTEXT): m.end() + CONTEXT]))
    return hits


def scan(lo: int, hi: int, rules: list[dict], chapters_dir: Path | None = None) -> dict[str, list[tuple[str, int, str]]]:
    found = defaultdict(list)
    cdir = chapters_dir or (ROOT / "chapters")
    for f in sorted(cdir.glob("*.json")):
        seq = f.name[:3]
        if not lo <= int(seq) <= hi:
            continue
        for rid, i, ctx in scan_paragraphs(json.loads(f.read_text(encoding="utf-8"))["paragraphs"], rules):
            found[rid].append((seq, i, ctx))
    return found


def to_markdown(found: dict, rules: list[dict], lo: int, hi: int) -> str:
    total = sum(map(len, found.values()))
    out = [
        "# Báo cáo quét OCR",
        "",
        f"Phạm vi: seq {lo:03d}–{hi:03d}. Tổng: {total} ca. File này do `ocr_scan.py` sinh ra; "
        "sửa quy tắc trong `references/ocr-errors.json` rồi chạy lại, đừng sửa tay.",
        "",
        "Vị trí ghi dạng `seq#đoạn`, đoạn đếm từ 0 theo `paragraphs` của file raw.",
    ]
    for status, title in (("review", "Cần người đọc quyết định"), ("confirmed", "Đã xác nhận là lỗi")):
        out += ["", f"## {title}", ""]
        for r in rules:
            hits = found.get(r["id"])
            if r["status"] != status or not hits:
                continue
            tag = " (mới)" if "new" in r["origin"] else ""
            out.append(f"### {r['id']}{tag}: nên là `{r['fix']}`, {len(hits)} ca")
            if r.get("note"):
                out += ["", r["note"]]
            out.append("")
            if len(hits) <= LIST_LIMIT:
                out += [f"- `{s}#{i}` {c.strip()}".replace("*", "\\*") for s, i, c in hits]
            else:
                per = Counter(s for s, _, _ in hits)
                out.append("Theo chương: " + ", ".join(f"{s} ({n})" for s, n in sorted(per.items())))
            out.append("")
    out += ["## Trông giống lỗi nhưng đúng, không sửa", ""]
    out += [f"- `{r['pattern']}`: {r['note']}" for r in rules if r["status"] == "legit"]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="lo", type=int, default=1)
    ap.add_argument("--to", dest="hi", type=int, default=999)
    ap.add_argument("--md", type=Path, help="ghi báo cáo Markdown vào file này")
    a = ap.parse_args()
    rules = load_rules()
    found = scan(a.lo, a.hi, rules)
    for r in rules:
        if r["id"] in found:
            print(f"{r['status']:9} {r['id']:26} {len(found[r['id']]):4}  -> {r['fix']}")
    if a.md:
        a.md.write_text(to_markdown(found, rules, a.lo, min(a.hi, 418)), encoding="utf-8")
        print(f"Đã ghi {a.md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
