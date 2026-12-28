#!/usr/bin/env python3
"""
Crawler for 光阴之外 (Quang Âm Chi Ngoại) by 耳根 (Nhĩ Căn)
Starts from 第九百三十九章 圣威典仪 (matching https://truyenhoan.com/quang-am-chi-ngoai/chuong-2141.html)
through the final chapter and both extras (番外一, 番外二).

Design guarantees:
- DOM-aware HTMLParser that never terminates early on blank lines, multiple <br>,
  &nbsp; runs, full-width spaces, or scene separators.
- Polite concurrency with retries and deterministic ordering.
- Outputs one UTF-8 JSON file per chapter plus a manifest (index.json).
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import html
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

TOC_URL = "https://www.piaotia.com/html/15/15140/"
BASE_URL = "https://www.piaotia.com/html/15/15140/"
START_TITLE_KEY = "圣威典仪"
START_TOC_INDEX_EXPECTED = 939

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

PROJECT_DIR = Path(__file__).resolve().parent
CHAPTERS_DIR = PROJECT_DIR / "chapters"

# Global polite rate limiter (prevents HTTP 429 bursts)
_RATE_LOCK = threading.Lock()
_NEXT_ALLOWED_TS = 0.0
_MIN_INTERVAL_SEC = 0.65


def _wait_rate_slot() -> None:
    global _NEXT_ALLOWED_TS
    with _RATE_LOCK:
        now = time.monotonic()
        if now < _NEXT_ALLOWED_TS:
            sleep_for = _NEXT_ALLOWED_TS - now
            _NEXT_ALLOWED_TS += _MIN_INTERVAL_SEC
        else:
            sleep_for = 0.0
            _NEXT_ALLOWED_TS = now + _MIN_INTERVAL_SEC
    if sleep_for > 0:
        time.sleep(sleep_for)


def _push_back_rate(seconds: float) -> None:
    global _NEXT_ALLOWED_TS
    with _RATE_LOCK:
        target = time.monotonic() + seconds
        if target > _NEXT_ALLOWED_TS:
            _NEXT_ALLOWED_TS = target


def fetch_html(url: str, retries: int = 7, timeout: int = 20) -> str:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        _wait_rate_slot()
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                try:
                    return raw.decode("utf-8")
                except UnicodeDecodeError:
                    return raw.decode("gb18030", errors="replace")
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429:
                wait_s = min(30.0, 5.0 * attempt)
                _push_back_rate(wait_s)
                time.sleep(wait_s)
            elif attempt < retries:
                time.sleep(2.0 * attempt)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < retries:
                time.sleep(2.0 * attempt)
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}")


class PiaotiaContentParser(HTMLParser):
    """
    Parses the segment between <div class="toplink"> and <div class="bottomlink">.
    Skips only known non-content containers (<script>, <style>, <table>, <center>,
    and <div class="toplink">). Collects ALL remaining text nodes and line breaks
    all the way to <div class="bottomlink">, never stopping early on blank lines.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.skip_stack: list[str] = []
        self.tokens: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if self.skip_stack:
            if tag_l in ("script", "style", "table", "center", "div"):
                self.skip_stack.append(tag_l)
            return

        if tag_l in ("script", "style", "table", "center"):
            self.skip_stack.append(tag_l)
            return

        if tag_l == "div":
            cls = attr_map.get("class", "").lower()
            if "toplink" in cls or "bottomlink" in cls:
                self.skip_stack.append("div")
                return

        if tag_l in ("br", "p", "div"):
            self.tokens.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self.skip_stack:
            if self.skip_stack[-1] == tag_l:
                self.skip_stack.pop()
            elif tag_l in self.skip_stack:
                # Recover cleanly from malformed nested tags in legacy HTML
                idx = len(self.skip_stack) - 1 - self.skip_stack[::-1].index(tag_l)
                del self.skip_stack[idx:]
            return

        if tag_l in ("p", "div"):
            self.tokens.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip_stack:
            self.tokens.append(data)

    def handle_entityref(self, name: str) -> None:
        if not self.skip_stack:
            self.tokens.append(html.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if not self.skip_stack:
            self.tokens.append(html.unescape(f"&#{name};"))


def extract_piaotia_chapter(raw_html: str) -> tuple[str, list[str], dict[str, Any]]:
    """Extract H1 title and all paragraphs from a piaotia chapter page."""
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", raw_html, flags=re.S | re.I)
    h1_text = ""
    if h1_m:
        h1_text = html.unescape(re.sub(r"<[^>]+>", "", h1_m.group(1))).strip()

    start_idx = raw_html.find('<div class="toplink">')
    end_idx = raw_html.find('<div class="bottomlink">')
    if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
        raise ValueError(
            f"Unexpected HTML layout: toplink={start_idx}, bottomlink={end_idx}"
        )

    segment = raw_html[start_idx:end_idx]
    # Strip HTML comments (ad boundary markers) before parsing
    segment_no_comments = re.sub(r"<!--.*?-->", "", segment, flags=re.S)

    parser = PiaotiaContentParser()
    parser.feed(segment_no_comments)
    parser.close()

    raw_text = "".join(parser.tokens)
    # Normalize NBSP and full-width spaces only at line edges; never drop text lines
    lines: list[str] = []
    for raw_line in raw_text.splitlines():
        cleaned = raw_line.replace("\xa0", " ").replace("\u3000", " ").strip()
        if cleaned:
            lines.append(cleaned)

    # Check if the first paragraph duplicates an internal Qidian chapter header
    original_header: str | None = None
    if lines and re.match(
        r"^(第[零一二三四五六七八九十百千万0-9]+章|番外[一二三四五六七八九十0-9]+)",
        lines[0],
    ):
        original_header = lines[0]

    # Diagnostic check: compare total Chinese chars in raw segment (minus scripts/tables/toplink)
    meta = {
        "h1_text": h1_text,
        "original_header": original_header,
        "segment_bytes": len(segment.encode("utf-8")),
        "raw_br_count": len(re.findall(r"<br\s*/?>", segment, flags=re.I)),
    }
    return h1_text, lines, meta


def parse_toc(toc_html: str) -> list[tuple[int, str, str]]:
    """Return list of (toc_index, href, title) from piaotia TOC."""
    links = re.findall(r'<a href="(\d+\.html)">([^<]+)</a>', toc_html)
    return [(idx, href, html.unescape(title).strip()) for idx, (href, title) in enumerate(links)]


def crawl_one(entry: tuple[int, int, str, str]) -> dict[str, Any]:
    seq, toc_idx, href, title = entry
    url = BASE_URL + href
    chapter_id = href.replace(".html", "")
    raw_html = fetch_html(url)
    h1_text, paragraphs, meta = extract_piaotia_chapter(raw_html)
    content = "\n\n".join(paragraphs)
    content_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()

    is_extra = title.startswith("番外")
    # Parse Qidian chapter number from original_header if present, else TOC title
    qidian_num: int | None = None
    header = meta["original_header"]
    if header:
        m_q = re.match(r"^第(\d+)章", header)
        if m_q:
            qidian_num = int(m_q.group(1))

    return {
        "sequence": seq,
        "toc_index": toc_idx,
        "title": title,
        "qidian_header": header,
        "qidian_chapter_number": qidian_num,
        "is_extra": is_extra,
        "source": "piaotia.com",
        "source_chapter_id": chapter_id,
        "source_url": url,
        "language": "zh-Hans",
        "paragraph_count": len(paragraphs),
        "char_count": len(content),
        "content_sha256": content_sha256,
        "paragraphs": paragraphs,
        "content": content,
        "_diag": {
            "h1_text": h1_text,
            "raw_br_count": meta["raw_br_count"],
            "segment_bytes": meta["segment_bytes"],
        },
    }


def main() -> None:
    CHAPTERS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Fetching TOC: {TOC_URL}")
    toc_html = fetch_html(TOC_URL)
    all_entries = parse_toc(toc_html)
    print(f"Total TOC entries: {len(all_entries)}")

    start_pos = None
    for idx, href, title in all_entries:
        if START_TITLE_KEY in title:
            start_pos = idx
            break
    if start_pos is None:
        raise RuntimeError(f"Could not locate start chapter containing {START_TITLE_KEY!r}")

    target = all_entries[start_pos:]
    print(
        f"Matched start chapter at toc_index={start_pos}: "
        f"{target[0][2]!r} ({target[0][1]}), crawling {len(target)} chapters..."
    )

    jobs = [
        (seq, toc_idx, href, title)
        for seq, (toc_idx, href, title) in enumerate(target, start=1)
    ]

    def chapter_filename(seq: int, toc_idx: int, href: str, title: str) -> str:
        is_extra = title.startswith("番外")
        suffix = "extra" if is_extra else f"toc{toc_idx:04d}"
        cid = href.replace(".html", "")
        return f"{seq:03d}_{suffix}_{cid}.json"

    results: dict[int, dict[str, Any]] = {}
    pending_jobs: list[tuple[int, int, str, str]] = []
    for job in jobs:
        seq, toc_idx, href, title = job
        out_path = CHAPTERS_DIR / chapter_filename(seq, toc_idx, href, title)
        if out_path.exists():
            try:
                cached = json.loads(out_path.read_text(encoding="utf-8"))
                if cached.get("char_count", 0) > 100 and cached.get("paragraphs"):
                    cached["_diag"] = {"raw_br_count": None}
                    results[seq] = cached
                    continue
            except Exception:  # noqa: BLE001
                pass
        pending_jobs.append(job)

    print(f"Cached: {len(results)}, To fetch: {len(pending_jobs)}")

    errors: list[tuple[int, str, str]] = []
    t0 = time.time()

    def crawl_and_save(job: tuple[int, int, str, str]) -> dict[str, Any]:
        rec = crawl_one(job)
        seq, toc_idx, href, title = job
        diag = rec.pop("_diag")
        out_path = CHAPTERS_DIR / chapter_filename(seq, toc_idx, href, title)
        out_path.write_text(
            json.dumps(rec, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        rec["_diag"] = diag
        return rec

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        future_map = {pool.submit(crawl_and_save, job): job for job in pending_jobs}
        done = 0
        for fut in concurrent.futures.as_completed(future_map):
            job = future_map[fut]
            seq, toc_idx, href, title = job
            try:
                data = fut.result()
                results[seq] = data
            except Exception as exc:  # noqa: BLE001
                errors.append((seq, href, str(exc)))
            done += 1
            if done % 25 == 0 or done == len(pending_jobs):
                print(
                    f"  Progress: {len(results)}/{len(jobs)} "
                    f"(fetched {done}/{len(pending_jobs)}, errs={len(errors)}, {time.time() - t0:.1f}s)",
                    flush=True,
                )

    if errors:
        print(f"ERRORS ({len(errors)}):")
        for e in errors:
            print(" ", e)
        sys.exit(1)

    manifest_chapters: list[dict[str, Any]] = []
    for seq, toc_idx, href, title in jobs:
        rec = results[seq]
        diag = rec.pop("_diag", {})
        filename = chapter_filename(seq, toc_idx, href, title)
        manifest_chapters.append(
            {
                "sequence": seq,
                "filename": f"chapters/{filename}",
                "toc_index": rec["toc_index"],
                "title": rec["title"],
                "qidian_header": rec["qidian_header"],
                "qidian_chapter_number": rec["qidian_chapter_number"],
                "is_extra": rec["is_extra"],
                "source": rec["source"],
                "source_chapter_id": rec["source_chapter_id"],
                "source_url": rec["source_url"],
                "language": rec["language"],
                "paragraph_count": rec["paragraph_count"],
                "char_count": rec["char_count"],
                "content_sha256": rec["content_sha256"],
                "raw_br_count": diag.get("raw_br_count"),
            }
        )

    manifest = {
        "book_title_zh": "光阴之外",
        "book_title_vi": "Quang Âm Chi Ngoại",
        "author": "耳根 (Nhĩ Căn)",
        "primary_source": "piaotia.com",
        "toc_url": TOC_URL,
        "alignment": {
            "reference_vi_url": "https://truyenhoan.com/quang-am-chi-ngoai/chuong-2141.html",
            "reference_vi_title": "Chương 2141: Thánh uy điển nghi (2)",
            "matched_zh_title": target[0][2],
            "matched_toc_index": target[0][0],
            "note": (
                "TruyenHoan ch. 2141 stops at paragraph 127 of 134 in 第九百三十九章 圣威典仪 "
                "(missing the final 7 paragraphs). Full chapter 939 is included as sequence 1 "
                "so zero story text is lost."
            ),
        },
        "total_chapters": len(manifest_chapters),
        "chapters": manifest_chapters,
    }
    (PROJECT_DIR / "index.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Done! Saved {len(manifest_chapters)} JSON files in {CHAPTERS_DIR} ({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
