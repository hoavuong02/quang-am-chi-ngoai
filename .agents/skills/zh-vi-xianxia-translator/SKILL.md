---
name: zh-vi-xianxia-translator
description: >-
  Translates Chinese xianxia/cultivation web-novel chapters (specifically Nhĩ Căn's
  Quang Âm Chi Ngoại / 光阴之外 and similar xianxia works) from raw Chinese JSON into
  fluent, publication-grade Vietnamese matching TruyenHoan/TruyenNova prose quality.
  Use when translating raw Chinese novel chapters, reviewing Vietnamese novel
  translations, or maintaining terminology consistency across multi-chapter runs.
---

# Chinese-to-Vietnamese Xianxia Novel Translator

A structured workflow for an AI agent to translate raw Chinese xianxia chapters
into natural, rhythmic Vietnamese prose without convert-ese (VietPhrase calques),
AI slop, missing paragraphs, or terminology drift.

## When to Activate

- Translating one or more JSON chapters from `chapters/*.json` (`zh-Hans` or `zh-Hant`) into Vietnamese.
- Continuing a Vietnamese novel seamlessly from an existing human translation (e.g., TruyenHoan / TruyenNova).
- Auditing or polishing Vietnamese xianxia translations against a canonical glossary.

## Required Reference Files (Load On-Demand)

Read these before translating your first chapter in a session:
1. [Style Guide & Xưng Hô Matrix](./references/style-guide.md) — Nhĩ Căn pacing, Hán-Việt density, pronoun rules (`hắn`, `nàng`, `Ngài`, `ta–ngươi`), and banned convert/AI-slop patterns.
2. [Canonical Glossary](./references/glossary.json) — Authoritative Vietnamese renderings for characters, realms, locations, factions, artifacts, and idioms across chapters 942–1357 + extras.
3. [Parallel Few-Shot Examples](./references/parallel-examples.md) — Real source → bad convert → publication-grade Vietnamese comparisons.

## Agent Translation Workflow (Per Chapter)

### Step 1: Context & Entity Pre-Pass
1. Read the source chapter JSON (`title`, `qidian_chapter_number`, `paragraphs`).
2. If translating sequentially, skim the last 3 paragraphs of the **previous translated chapter** to preserve scene continuity, speaker pronouns, and tension.
3. Scan the source chapter against `references/glossary.json`:
   - Lock every matching glossary term to its exact canonical Vietnamese form.
   - **Single-chapter mode:** If a new recurring proper noun appears that is not yet in `glossary.json`, choose a standard Hán-Việt rendering (following the capitalization rules in `style-guide.md`) and append it to `glossary.json` immediately.
   - **Parallel multi-agent batch mode:** Do **NOT** edit `glossary.json` directly inside parallel workers (avoids write races). Instead, the coordinator locks any shared batch terms upfront, each worker records newly coined recurring terms in `"new_glossary_terms"`, and the coordinator merges & cross-lints all chapters once the batch finishes.
   - **OCR Ghost-Name & Character-Confusion Watchlist:** Upstream `piaotia.com` scans contain recurring OCR misreads.
     - **CRITICAL BOUNDARY RULE (Anti-Overcorrection):** Only normalize a character/word as an OCR typo when it clearly makes NO lexical or lore sense in context (e.g., `宁昌` when Thập Nhất hoàng tử speaks as `宁炎`, or broken glyphs like `苌`, `自已`, `苍育`, `II牛`). **NEVER** "correct" a recurring or domain-plausible xianxia proper noun from *Quang Âm Chi Ngoại* into a more generic xianxia cliché (e.g., `夏仙` = **Hạ Tiên** is canonical — NEVER change to `Chân Tiên`; `神灵试体` = **Thần Linh thí thể** is canonical — NEVER change to `thi thể Thần Linh`).
     - Known corpus OCR typos to silently normalize:
       - Character & place names: `宁昌` / `宇炎` → `宁炎` (Ninh Viêm), `许着` / `许清` / `许情` / `许意` → `许青` (Hứa Thanh), `陈ii牛` / `II牛` / `二生` → `陈二牛` / `二牛` (Trần Nhị Ngưu), `王琉尘` / `玉琉坐` → `玉琉尘` (Ngọc Lưu Trần), `风临涛` → `风林涛` (Phong Lâm Đào), `明冬` → `玥冬` (Nguyệt Đông), `小亚巴` → `小哑巴` (Tiểu Câm), `热剑大帝` / `热剑宫` → `执剑大帝` / `执剑宫`, `七血曈` → `七血瞳` (Thất Huyết Đồng), `金鸟` → `金乌` (Kim Ô), `望克` → `望古` (Vọng Cổ), `南凤洲` / `喃凤洲` → `南凰洲` (Nam Hoàng Châu), `北冥王族` / `本命王族` → `北命王族` (Bắc Mệnh Vương tộc), `海熬族` → `海鳌族` (Hải Ngao tộc)
       - Pronouns & numerals: `袍` / `施` / `袖` (when referring to gods) → `祂` (`Ngài`), `伱` → `你` (`ngươi`), `II` / `Ⅱ` (U+2161) / `ii` (in `第II位`, `II面`, `II尊`, `II师姐`, `ii天`, `ii个字`) → `二` / `两`, `百!` / `三十!` → `百丈` / `三十丈`, `联` → `朕` (`trẫm`)
       - High-frequency words: `苌` → `长` (278× in corpus), `自已` → `自己`, `苍育`/`苍言`/`茶穹`/`昌琼` → `苍穹`, `毕竞`/`毕意` → `毕竟`, `脆幽` → `诡幽`, `老大监` → `老太监`, `神显` → `神灵`, `基至` → `甚至`, `刹哪` → `刹那`, `颤料` → `颤抖`, `予头` → `矛头`, `户骸` → `尸骸`, `普升` → `晋升`, `忌禅` → `忌惮`, `哪` vs `那`, broken `[` / `]` or `【` / `】` quotes.
     - **Leading duplicate Qidian header (`p[0]`):** Starting around Ch.1012 (`seq 71`), raw `paragraphs[0]` often repeats the chapter title (`qidian_header`, e.g., `第1012章 打造最强大翼`). Always **omit** that duplicate `p[0]` header from translated `paragraphs` (since the web reader already renders `title_vi` as `<h1>`) and increment `merged_ocr_splits` by `1`.
     - **Inline scraper pagination, `()` splits, & duplicate chapter headers:** Occasionally raw chapters contain embedded pagination tails (`这章没有结束，请点击下一页继续！`, `本小章还未完...`), mid-word `()` line splits (`邪()\n生圣地`, `多()\n少`), or duplicate mid-chapter/trailing chapter-title lines (`第九百八十章 主宰权柄.`). Strip embedded junk cleanly, merge split sentences, omit duplicate title lines from `paragraphs`, and increment `merged_ocr_splits` accordingly.

### Step 2: Faithful Literary Draft (Paragraph Alignment)
Translate **every paragraph** in `paragraphs` in exact order (`len(vi_paragraphs) == len(zh_paragraphs) - merged_ocr_splits`).
- **Merging broken OCR splits:** If the raw Chinese source accidentally splits a single word/clause across two consecutive paragraphs (e.g., `冷冷\n的凝望人皇!`), merge them into one natural Vietnamese paragraph and record the exact count in `"merged_ocr_splits"`. Never merge genuine separate paragraphs.
- **Preserve Nhĩ Căn's signature rhythm**: keep 1-line dramatic beats as 1-line paragraphs; do not merge punchy short lines into bloated walls of text.
- **Keep author postscripts** (e.g., `明天三更！`, `本章4000字`) translated naturally in a separate trailing paragraph or tagged cleanly — never silently drop story text.
- **Use Vietnamese quotation marks** `“...”` (curly double quotes) for speech and internal monologue; never leave Chinese `「」`, `『』`, or broken `[` / `]`.

### Step 3: 5D Literary Self-Reflection Pass
Before saving, audit your draft across 5 dimensions and revise inline:
1. **Accuracy (Chính xác):** Zero omitted clauses, zero hallucinated details, correct causality/negation/subject tracking, and verified Hán-Việt readings for titles & 4-char idioms (e.g., `溃` = `hội` [tan vỡ], NOT `khuếch`).
2. **Fluency (Trôi chảy):** Natural Vietnamese word order — invert Chinese `A 的 B` chains, eliminate `này + danh từ`, `tại ... bên trong`, `bởi vì ... cho nên` stiffness.
3. **Style & Register (Văn phong tiên hiệp):** Maintain solemn/epic tone for cultivation & rituals, sharp/dry wit for Nhị Ngưu (Trần Nhị Ngưu), restrained coldness for Hứa Thanh. Zero modern slang unless Nhị Ngưu is joking in character.
4. **Terminology & Xưng Hô (Nhất quán):** 100% match with `glossary.json`; consistent pronouns per relationship (`hắn`/`nàng`/`Ngài`, `ta–ngươi`, `tiểu sư đệ–đại sư huynh`).
5. **Literariness & Rhythm (Nhịp điệu văn chương):** Vary sentence openings (never repeat `Giờ phút này`, `Trong khoảnh khắc này`, `Ngay lập tức` across consecutive paragraphs); read dialogue aloud mentally to ensure natural cadence.

### Step 4: Output Format
Write the translated chapter JSON to the target output directory (e.g., `translated/chapters/<same_filename>.json`):

```json
{
  "sequence": 1,
  "qidian_chapter_number": 942,
  "is_extra": false,
  "source_file": "chapters/001_ch0942_11265256.json",
  "title_zh": "第九百三十九章 圣威典仪",
  "title_vi": "Chương 942: Thánh Uy Điển Nghi",
  "paragraph_count": 130,
  "paragraphs": ["..."],
  "content": "...",
  "new_glossary_terms": []
}
```

### Step 5: Deterministic QA Verification
Run the deterministic linter on every translated file before marking it done:

```bash
python3 <skill_dir>/scripts/lint_translation.py <source_json> <translated_json> --glossary <skill_dir>/references/glossary.json
```

Fix **every** reported error (untranslated Hanzi/CJK characters, paragraph count mismatch, broken quotes, glossary violations, convert-ese calques) and re-run until exit code is `0`.
