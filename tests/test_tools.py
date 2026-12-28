"""Run from repo root: python3 -m unittest discover -s tests"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".agents" / "skills" / "zh-vi-xianxia-translator"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import build_site  # noqa: E402
import lint_translation as linter  # noqa: E402
import ocr_scan  # noqa: E402


class OcrRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = ocr_scan.load_rules()

    def ids(self, text):
        return {h[0] for h in ocr_scan.scan_paragraphs([text], self.rules)}

    def test_ids_unique_and_status_known(self):
        ids = [r["id"] for r in self.rules]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual({r["status"] for r in self.rules}, {"confirmed", "review", "legit"})

    def test_detects(self):
        for text, rid in [
            ("那II牛来了", "name-erniu-glyph"),
            ("“联送你一程。”", "pron-zhen"),
            ("己经到了", "word-yijing"),
            ("十一星子跪拜", "name-shiyi"),
            ("本作品由整理上传~~", "junk-watermark"),
        ]:
            self.assertIn(rid, self.ids(text), text)

    def test_ignores_correct_text(self):
        for text in [
            "彼此联系密切",
            "是否存在关联。",
            "身穿帝袍",
            "自己经历了",
            "施展神术",
            "许清楚",
            "神灵的禁地",
            "夏仙",
        ]:
            self.assertEqual(self.ids(text), set(), text)


class Casing(unittest.TestCase):
    def test_drift_found(self):
        self.assertEqual(
            linter.casing_drift(["Thấy thần linh kia."], ["Thần Linh"]),
            [(0, "thần linh", "Thần Linh")],
        )

    def test_sentence_start_allowed(self):
        self.assertEqual(linter.casing_drift(["Tiên thuật nổ tung."], ["tiên thuật"]), [])

    def test_longer_term_masks_shorter(self):
        self.assertEqual(
            linter.casing_drift(["Đến Tiên Thuật điện."], ["tiên thuật", "Tiên Thuật điện"]),
            [],
        )

    def test_correct_name_not_split(self):
        self.assertEqual(
            linter.casing_drift(["Hứa Thanh thu hồi ánh mắt."], ["Thanh Thu", "Hứa Thanh"]),
            [],
        )


class GlossaryIntegrity(unittest.TestCase):
    def test_no_duplicate_keys_or_leftover_cjk(self):
        data = json.loads((SKILL_DIR / "references" / "glossary.json").read_text(encoding="utf-8"))
        seen = set()
        for sec in linter.ALL_GLOSSARY_SECTIONS:
            for zh, vi in data.get(sec, {}).items():
                self.assertNotIn(zh, seen, f"Duplicate glossary key: {zh}")
                self.assertFalse(re.search(r"[\u4e00-\u9fff]", vi), f"CJK in Vietnamese value: {zh} -> {vi}")
                seen.add(zh)


class SafeBuild(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "translated/chapters").mkdir(parents=True)
        (self.root / "docs/data/chapters").mkdir(parents=True)
        (self.root / "docs/data/chapters/old.json").write_text("cũ", encoding="utf-8")
        (self.root / "index.json").write_text('{"total_chapters": 2}', encoding="utf-8")
        self.put(1)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, seq, **over):
        d = {
            "sequence": seq,
            "qidian_chapter_number": 900 + seq,
            "is_extra": False,
            "title_vi": "Một",
            "title_zh": "一",
            "paragraphs": ["a b", "c"],
            "paragraph_count": 2,
            "content": "a b\n\nc",
            **over,
        }
        (self.root / f"translated/chapters/{seq:03d}_x.json").write_text(
            json.dumps(d), encoding="utf-8"
        )

    def names(self):
        return sorted(p.name for p in (self.root / "docs/data/chapters").iterdir())

    def test_write_replaces(self):
        self.assertEqual(build_site.build(self.root, write=True), [])
        self.assertEqual(self.names(), ["001_ch-901.json"])

    def test_dry_run_keeps_docs(self):
        self.assertEqual(build_site.build(self.root, write=False), [])
        self.assertEqual(self.names(), ["old.json"])

    def test_broken_json_keeps_docs(self):
        (self.root / "translated/chapters/002_x.json").write_text("{hỏng", encoding="utf-8")
        self.assertTrue(build_site.build(self.root, write=True))
        self.assertEqual(self.names(), ["old.json"])

    def test_bad_count_and_duplicate(self):
        self.put(2, paragraph_count=9, sequence=1)
        text = " ".join(build_site.build(self.root, write=True))
        self.assertIn("paragraph_count=9", text)
        self.assertIn("trùng sequence", text)

    def test_no_temp_left(self):
        build_site.build(self.root, write=True)
        self.assertEqual([p for p in self.root.iterdir() if p.name.startswith(".build-")], [])


if __name__ == "__main__":
    unittest.main()
