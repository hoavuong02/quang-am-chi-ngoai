#!/usr/bin/env python3
"""Chạy linter gốc trên toàn bộ bản dịch và thêm các kiểm tra mà linter gốc bỏ qua.

Dùng lại .agents/.../lint_translation.py, không sửa file đó, không sửa bản dịch.

    python3 claude/scripts/lint_all.py                      # tổng hợp
    python3 claude/scripts/lint_all.py --seq 084            # chi tiết một chương
    python3 claude/scripts/lint_all.py --md claude/docs/lint-report.md

Mã thoát: 1 nếu có error (từ linter gốc hoặc file không đọc được), còn lại 0.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / ".agents" / "skills" / "zh-vi-xianxia-translator"
GLOSSARY = SKILL / "references" / "glossary.json"
SECTIONS = ("characters", "locations_and_realms", "factions_and_races", "cultivation_and_concepts")


def load_base():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("lint_translation", SKILL / "scripts" / "lint_translation.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_terms(path: Path = GLOSSARY) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {zh: vi for sec in SECTIONS for zh, vi in data.get(sec, {}).items()}


def same_but_first_letter(a: str, b: str) -> bool:
    """Đầu câu được phép viết hoa chữ cái đầu."""
    return a[1:] == b[1:] and a[0].lower() == b[0].lower()


def casing_drift(paragraphs: list[str], vi_terms: list[str]) -> list[tuple[int, str, str]]:
    """Tìm chỗ viết hoa khác glossary.

    Che chỗ viết đúng trước, để "Hứa Thanh thu hồi" không bị đọc thành "Thanh Thu"."""
    hits = []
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
                    if not same_but_first_letter(got, term):
                        hits.append((i, got, term))
                    return "\0" * len(got)
                p = rx.sub(mask, p)
    return hits


def missing_concepts(src_text: str, dst_text: str, terms: dict[str, str], strict: set[str]) -> list[tuple[str, str]]:
    """Thuật ngữ nhóm cultivation_and_concepts có trong raw mà không thấy trong bản dịch.

    Bỏ qua khi zh chỉ nằm trong một thuật ngữ dài hơn cũng xuất hiện trong chương."""
    low = dst_text.lower()
    out = []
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


def lint_one(base, src: Path, dst: Path, terms: dict[str, str], strict: set[str]) -> dict:
    errors, warnings = base.lint(src, dst, GLOSSARY)
    s = json.loads(src.read_text(encoding="utf-8"))
    d = json.loads(dst.read_text(encoding="utf-8"))
    return {
        "errors": errors,
        "warnings": warnings,
        "casing": casing_drift(d["paragraphs"], list(terms.values())),
        "missing": missing_concepts("\n".join(s["paragraphs"]), d["title_vi"] + "\n" + d["content"], terms, strict),
        "conflicts": [
            (t["zh"], t["vi"], terms[t["zh"]])
            for t in d.get("new_glossary_terms") or []
            if t.get("zh") in terms and t.get("vi") != terms[t["zh"]]
        ],
    }


def run(only: str | None = None) -> dict[str, dict]:
    base = load_base()
    terms = load_terms()
    strict = {zh for zh, _ in base.load_strict_glossary(GLOSSARY)}
    results = {}
    for dst in sorted((ROOT / "translated" / "chapters").glob("*.json")):
        seq = dst.name[:3]
        if only and seq != only:
            continue
        try:
            results[seq] = lint_one(base, ROOT / "chapters" / dst.name, dst, terms, strict)
        except (OSError, ValueError, KeyError) as e:
            results[seq] = {"errors": [f"không đọc được: {e!r}"], "warnings": [], "casing": [], "missing": [], "conflicts": []}
    return results


def to_markdown(res: dict[str, dict]) -> str:
    n = {k: sum(len(r[k]) for r in res.values()) for k in ("errors", "warnings", "casing", "missing", "conflicts")}
    out = [
        "# Báo cáo lint toàn tập",
        "",
        "File này do `claude/scripts/lint_all.py` sinh ra. Script chỉ đọc, chưa sửa chỗ nào trong bản dịch.",
        "",
        f"- Số chương: {len(res)}",
        f"- Error từ linter gốc: {n['errors']}",
        f"- Warning từ linter gốc: {n['warnings']}",
        f"- Lệch viết hoa so với glossary: {n['casing']}",
        f"- Thuật ngữ tu luyện vắng mặt (gợi ý, nhiều báo nhầm): {n['missing']}",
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
    out += ["", "## Error và warning từ linter gốc", ""]
    for seq, r in res.items():
        out += [f"- `{seq}` ERROR {x}" for x in r["errors"]]
        out += [f"- `{seq}` {re.sub(r': .*|matched.*', '', x) if 'suspiciously' in x else x}" for x in r["warnings"]]
    out += ["", "## Thuật ngữ tu luyện vắng mặt", "",
            "Từ có trong raw mà không thấy bản Việt chuẩn trong chương. Từ phổ thông có thể đã được diễn đạt cách khác, "
            "nên chỉ xem như chỗ cần đọc lại.", ""]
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
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seq", help="chỉ một chương, ví dụ 084")
    ap.add_argument("--md", type=Path)
    a = ap.parse_args()
    res = run(a.seq)
    if not res:
        print("Không có chương nào khớp.")
        return 1
    tot = Counter()
    for r in res.values():
        for k, v in r.items():
            tot[k] += len(v)
    if a.seq:
        for k, v in res[a.seq].items():
            for x in v:
                print(f"{k:9} {x}")
    print(f"{len(res)} chương | " + " | ".join(f"{k}={tot[k]}" for k in ("errors", "warnings", "casing", "missing", "conflicts")))
    if a.md:
        a.md.write_text(to_markdown(res), encoding="utf-8")
        print(f"Đã ghi {a.md}")
    return 1 if tot["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
