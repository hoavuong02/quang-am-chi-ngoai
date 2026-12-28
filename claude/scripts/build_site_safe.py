#!/usr/bin/env python3
"""Bản an toàn của build_site.py: kiểm dữ liệu trước, dựng ở thư mục tạm, rồi mới thay docs/data.

build_site.py gốc xóa docs/data/chapters trước khi đọc bản dịch, nên một file hỏng để docs/ dở dang.
Script này gọi lại chính build_site.main() với đường dẫn tạm, không sao chép logic của nó.

    python3 claude/scripts/build_site_safe.py           # chỉ kiểm và dựng thử, không đổi docs/
    python3 claude/scripts/build_site_safe.py --write   # thay docs/data nếu mọi thứ đạt
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = ("sequence", "title_vi", "title_zh", "paragraphs", "paragraph_count", "content")


def load_build(root: Path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.RAW_INDEX_PATH = root / "index.json"
    mod.TRANSLATED_DIR = root / "translated" / "chapters"
    return mod


def validate(translated: Path) -> list[str]:
    problems, seen = [], {}
    files = sorted(translated.glob("*.json"))
    if not files:
        return [f"{translated}: không có chương nào"]
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            problems.append(f"{f.name}: JSON hỏng ({e})")
            continue
        missing = [k for k in REQUIRED if k not in d]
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


def build(root: Path, write: bool) -> list[str]:
    """Trả về danh sách vấn đề; rỗng nghĩa là đạt. docs/data chỉ đổi khi write=True và không có vấn đề."""
    problems = validate(root / "translated" / "chapters")
    if problems:
        return problems
    tmp = Path(tempfile.mkdtemp(prefix=".build-", dir=root))
    try:
        mod = load_build(root)
        mod.DOCS_DIR = tmp
        mod.DATA_DIR = tmp / "data"
        mod.OUT_CHAPTERS_DIR = tmp / "data" / "chapters"
        mod.main()
        manifest = json.loads((tmp / "data" / "manifest.json").read_text(encoding="utf-8"))
        absent = [c["file"] for c in manifest["chapters"] if not (tmp / c["file"]).is_file()]
        if absent:
            return [f"manifest trỏ tới file không có: {absent[:3]}"]
        if write:
            live, old = root / "docs" / "data", tmp / "old-data"
            if live.exists():
                live.rename(old)
            try:
                (tmp / "data").rename(live)
            except OSError:
                if old.exists():
                    old.rename(live)
                raise
            (root / "docs" / ".nojekyll").touch()
        return []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="thay docs/data; không có cờ này thì chỉ dựng thử")
    a = ap.parse_args()
    problems = build(ROOT, a.write)
    for p in problems:
        print(f"[LỖI] {p}")
    if problems:
        print(f"Dừng: {len(problems)} vấn đề, docs/ giữ nguyên.")
        return 1
    print("Đã thay docs/data." if a.write else "Đạt. Dựng thử xong, docs/ giữ nguyên. Thêm --write để ghi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
