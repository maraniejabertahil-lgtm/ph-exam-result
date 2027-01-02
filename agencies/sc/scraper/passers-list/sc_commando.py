"""SC Commando Engine — Standalone Unified Smart Extractor for Supreme Court Bar & Shari'ah.

Copied from the Commando architecture purely for SC (zero overlap with PRC).
Stage 0 (HTML passers webpage, e.g. 2024/2025 Shari'ah):
  - Extracts digital names directly with zero OCR when a webpage already lists passers.
Stage 1 (Direct PDF in RAM via pypdfium2):
  - Downloads PDF directly from sc.judiciary.gov.ph (realistic Chrome headers) or Google Drive.
  - Extracts 100% of rows in ~1-2s when selectable text exists (exit 0).
  - If PDF is image-scanned (< 100 chars text), exits 1 -> hands off cleanly to sc-bar-process.yml (SC OCR).
Stage 2 (Hidden Browser DOM fallback + 12-shard parallel + self-healing gap hunter):
  - Runs automatically if Drive blocks direct fetch (exit 3 -> Stage 2 DOM).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "processor"))
from agency_switch import is_enabled  # noqa: E402

ALLOWED_HOSTS = {
    "sc.judiciary.gov.ph",
    "www.sc.judiciary.gov.ph",
    "drive.google.com",
    "drive.usercontent.google.com",
    "docs.google.com",
}

HDR = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://sc.judiciary.gov.ph/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

DRIVE_ID_RE = re.compile(r"(?:/d/|/file/d/|[?&]id=)([\w-]+)|/folders/([\w-]+)")

NON_NAME_RE = re.compile(
    r"(?:Roll of Successful|List of Successful|Held on\b|Released on\b|Page\s*:|Seq\.?\s*No\.?\b|"
    r"SUPREME COURT|REPUBLIC OF THE PHILIPPINES|OFFICE OF THE BAR|BAR CONFIDANT|"
    r"PHILIPPINE BAR|SHARI.?AH\s+(?:SPECIAL\s+)?BAR|SPECIAL\s+BAR\s+EXAMINATIONS?|"
    r"Manila,\s*Philippines|RECOMMENDING\s+APPROVAL|APPROVED\s*:|\(Original Signed\)|"
    r"MARIFE\s+M\.|LOMIBAO-CUEVAS|CLERK\s+OF\s+COURT|BAR\s+CHAIRPERSON|BAR\s+CHAIRMAN|"
    r"NOTHING\s+FOLLOWS|"
    r"^(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+20\d\d$|"
    r"^\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d\d$)",
    re.I,
)

EXTRACT_DOM_JS = """() => {
  const imgs = [...document.querySelectorAll('img')].filter(im =>
    (im.src && im.src.startsWith('blob:')) || /page\\s+\\d+/i.test(im.alt || '')
  );
  const pages = [];
  const seen = new Set();
  for (const im of imgs) {
    const ir = im.getBoundingClientRect();
    if (ir.width < 150 || ir.height < 150) continue;
    if (ir.bottom < -200 || ir.top > window.innerHeight + 200) continue;
    let box = im.parentElement;
    for (let k = 0; k < 6 && box && box !== document.body; k++) {
      const blobImgs = [...box.querySelectorAll('img')].filter(x => x.getBoundingClientRect().width > 150);
      if (blobImgs.length > 1) { box = null; break; }
      if (box.querySelectorAll('p').length >= 3) break;
      box = box.parentElement;
    }
    const key = im.alt || im.src;
    if (!box || box === document.body || box.querySelectorAll('p').length < 3 || seen.has(box)) {
      if (!box || box === document.body || box.querySelectorAll('p').length < 3) pages.push({ key, text: '' });
      continue;
    }
    seen.add(box);
    const pr = box.getBoundingClientRect();
    if (pr.height < 150) { pages.push({ key, text: '' }); continue; }
    const tw = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
    const items = [];
    let node;
    while ((node = tw.nextNode())) {
      const el = node.parentElement;
      if (el && el.closest('button,[role="toolbar"],[aria-hidden="true"]')) continue;
      const txt = (node.nodeValue || '').replace(/\\s+/g, ' ').trim();
      if (!txt || /^(?:Page\\s*:?\\s*)?\\d+\\s*(?:of|\\/)\\s*\\d+$/i.test(txt)) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const r = range.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      if (r.height / pr.height >= 0.045) continue;
      items.push({ t: (r.top - pr.top) / pr.height, l: (r.left - pr.left) / pr.width, s: txt });
    }
    if (!items.length) { pages.push({ key, text: '' }); continue; }
    items.sort((a, b) => a.t - b.t || a.l - b.l);
    const lines = [];
    let curT = null, row = [];
    for (const it of items) {
      if (curT === null || Math.abs(it.t - curT) > 0.006) {
        if (row.length) {
          row.sort((a, b) => a.l - b.l);
          lines.push(row.map(x => x.s).join(' '));
        }
        curT = it.t;
        row = [it];
      } else {
        row.push(it);
      }
    }
    if (row.length) {
      row.sort((a, b) => a.l - b.l);
      lines.push(row.map(x => x.s).join(' '));
    }
    pages.push({ key, text: lines.join('\\n') });
  }
  return pages;
}"""


def validate_url(url: str) -> str:
    u = str(url or "").strip()
    p = urlparse(u)
    if p.scheme.lower() != "https" or (p.hostname or "").lower() not in ALLOWED_HOSTS:
        raise ValueError(f"Blocked untrusted URL host: {u}")
    return u


def drive_id(url: str) -> str:
    m = DRIVE_ID_RE.search(str(url or ""))
    return (m.group(1) or m.group(2)) if m else ""


def is_switch_on(force: bool = False) -> bool:
    if force:
        return True
    if os.environ.get("SC_COMMANDO_ON", "").strip().lower() == "false":
        return False
    return is_enabled("sc_bar")


def parse_pdf_text(text: str, announced: int | None = None) -> dict[int, str]:
    cap = int(announced * 1.1) + 1 if announced else 10**6
    rows: dict[int, str] = {}
    body = re.split(r"NOTHING\s+FOLLOWS", text, maxsplit=1, flags=re.I)[0]
    body = re.sub(r"(?m)^(\s*\d{1,6}[.)]?)\s*\r?\n\s*([^\W\d_])", r"\1 \2", body)

    last_single_n = None
    for raw in body.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        line = re.sub(r"\s*\bPage\s*:?\s*\d+\s*(?:of|/)\s*\d+\b", "", line, flags=re.I).strip()
        if not line or NON_NAME_RE.search(line):
            last_single_n = None
            continue
        if re.match(r"^(?:Page\s*:?\s*)?\d+\s*(?:of|/)\s*\d+$", line, re.I):
            last_single_n = None
            continue

        matches = re.findall(
            r"(?:^|\s)(\d{1,6})[.)]?\s+([^\W\d_].+?)(?=\s+\d{1,6}[.)]?\s+[^\W\d_]|$)",
            line,
        )
        if not matches:
            if (
                last_single_n is not None
                and not re.search(r"\d", line)
                and re.match(r"^[A-ZÑÁÉÍÓÚÜ][A-ZÑÁÉÍÓÚÜ .,'\-]+$", line)
            ):
                rows[last_single_n] = f"{rows[last_single_n]} {line}".strip()
            else:
                last_single_n = None
            continue

        added = []
        for n_s, name in matches:
            n = int(n_s)
            if 1 <= n <= cap:
                name = re.sub(r"\s+", " ", name).strip()
                if not name or re.match(r"^(?:of|/)\s*\d+$", name, re.I):
                    continue
                if len(re.findall(r"[A-Za-zÑñÁÉÍÓÚÜáéíóúü]", name)) < 3:
                    continue
                if n not in rows:
                    rows[n] = name
                added.append(n)
        last_single_n = added[0] if len(added) == 1 else None

    if not rows:
        seq = 0
        seen = set()
        for raw in body.splitlines():
            line = re.sub(r"\s+", " ", raw).strip()
            if not line or NON_NAME_RE.search(line):
                continue
            line = re.sub(r"^(?:\d{4}[-–]\d{2,6}|\d{1,6}[.)]?)\s+", "", line)
            if "," in line and re.match(r"^[A-ZÑÁÉÍÓÚÜ][A-Za-zÑñÁÉÍÓÚÜ .'\-]+,\s*[A-Za-zÑñÁÉÍÓÚÜ .'\-]+$", line):
                clean_nm = re.sub(r"\s+", " ", line.upper()).strip()
                if clean_nm not in seen:
                    seen.add(clean_nm)
                    seq += 1
                    rows[seq] = clean_nm
    return rows


def parse_flat(text: str, announced: int | None = None) -> dict[int, str]:
    body = re.split(r"NOTHING\s+FOLLOWS", text, maxsplit=1, flags=re.I)[0]
    cleaned = re.sub(
        r"(?im)^(Roll of Successful.*|List of Successful.*|.*?\bBAR\s+EXAMINATION.*|Held on\b.*|Released on\b.*|Seq\.?\s*No\.?\b.*)$",
        " ",
        body,
    )
    cleaned = re.sub(r"(?im)\bpage\s*:\s*\d+(?:\s*(?:of|/)\s*\d+)?", " ", cleaned)
    flat = re.sub(r"\s+", " ", cleaned)
    cap = int(announced * 1.1) + 1 if announced else 10**6
    rows: dict[int, str] = {}
    for n, name in re.findall(
        r"(?:^|\s)(\d{1,6})[.)]?\s+([^\W\d_][^\d]*?)(?=\s+\d{1,6}[.)]?\s+[^\W\d_]|\s*$)",
        flat,
    ):
        num = int(n)
        if 1 <= num <= cap:
            rows.setdefault(num, name.strip())
    return rows


def is_complete(rows: dict[int, str], passed: int | None) -> bool:
    target = passed or max(rows, default=0)
    return target > 0 and all(i in rows for i in range(1, target + 1))


def audit_rows(rows: dict[int, str], passed: int | None, saw_eof: bool) -> dict:
    target = passed or max(rows, default=0)
    missing = [i for i in range(1, target + 1) if i not in rows] if target else []
    ordered_keys = sorted(rows)
    seen_names: set[str] = set()
    duplicates = 0
    order_warnings = 0
    short_names = 0
    prev_first = ""
    for k in ordered_keys:
        nm = rows[k].upper()
        if nm in seen_names:
            duplicates += 1
        seen_names.add(nm)
        if len(nm) < 6 or "," not in nm:
            short_names += 1
        first_ch = re.sub(r"[^A-ZÑ]", "", nm)[:1]
        if first_ch and prev_first and first_ch < prev_first:
            if not (prev_first == "Ñ" and first_ch >= "N") and not (first_ch == "Ñ" and prev_first <= "O"):
                order_warnings += 1
        prev_first = first_ch

    coverage = round((len(rows) / target) * 100, 1) if target else 0.0
    if not missing and (saw_eof or passed):
        confidence = "high"
    elif coverage >= 98:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "expected": passed,
        "extracted": len(rows),
        "coverage_pct": coverage,
        "missing_count": len(missing),
        "missing_sample": missing[:20],
        "has_nothing_follows": saw_eof,
        "duplicates": duplicates,
        "order_warnings": order_warnings,
        "short_or_no_comma": short_names,
        "confidence": confidence,
    }


def split_by_letter_groups(rows: dict[int, str]) -> dict[str, dict[str, str]]:
    groups: dict[str, dict[str, str]] = {"A-G": {}, "H-O": {}, "P-Z": {}}
    for k in sorted(rows):
        name = rows[k]
        ch = re.sub(r"[^A-ZÑ]", "", name.upper())[:1]
        if ch == "Ñ":
            ch = "N"
        if "A" <= ch <= "G":
            bucket = "A-G"
        elif "H" <= ch <= "O":
            bucket = "H-O"
        else:
            bucket = "P-Z"
        groups[bucket][str(k)] = name
    return groups


def write_split_outputs(rows: dict[int, str], split_dir: str, out_path: Path, audit: dict) -> dict[str, int]:
    sdir = Path(split_dir)
    sdir.mkdir(parents=True, exist_ok=True)
    stem = out_path.stem
    groups = split_by_letter_groups(rows)
    counts: dict[str, int] = {}
    for label, data in groups.items():
        counts[label] = len(data)
        (sdir / f"{stem}-{label}.json").write_text(
            json.dumps([data], ensure_ascii=False), encoding="utf-8"
        )
    stats = {
        "total": len(rows),
        "groups": counts,
        "has_nothing_follows": audit.get("has_nothing_follows", False),
        "confidence": audit.get("confidence", "low"),
    }
    (sdir / f"{stem}-stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return counts


def compute_shard_bounds(scroll_h: float, view_h: float, shard: int, total_shards: int) -> tuple[float, float]:
    if total_shards <= 1:
        return 0.0, scroll_h
    overlap = max(200.0, view_h * 0.8)
    raw_start = (shard / total_shards) * scroll_h
    raw_end = ((shard + 1) / total_shards) * scroll_h
    return max(0.0, raw_start - overlap), min(scroll_h, raw_end + overlap)


def download_pdf_to_ram(link: str, timeout: int = 60) -> bytes | None:
    link = validate_url(link)
    sess = requests.Session()
    sess.headers.update(HDR)
    fid = drive_id(link)
    candidates = (
        [
            f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t",
            f"https://drive.google.com/uc?export=download&id={fid}",
        ]
        if fid
        else [link]
    )
    for url in candidates:
        try:
            r = sess.get(url, timeout=timeout, allow_redirects=True)
            if r.status_code != 200:
                continue
            if r.content[:5] == b"%PDF-":
                return r.content
            if fid and b"<form" in r.content[:65536].lower():
                soup = BeautifulSoup(r.text, "html.parser")
                form = soup.find("form", id="download-form") or soup.find("form")
                if form and form.get("action"):
                    params = {
                        inp["name"]: inp.get("value", "")
                        for inp in form.find_all("input", {"name": True})
                    }
                    r2 = sess.get(
                        urljoin(r.url, form["action"]),
                        params=params,
                        timeout=timeout,
                        allow_redirects=True,
                    )
                    if r2.status_code == 200 and r2.content[:5] == b"%PDF-":
                        return r2.content
        except requests.RequestException:
            continue
    return None


def extract_text_pypdfium2(pdf_bytes: bytes) -> tuple[str, int]:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(pdf_bytes)
    page_count = len(doc)
    pages_text: list[str] = []
    try:
        for page in doc:
            tp = page.get_textpage()
            try:
                txt = (
                    tp.get_text_bounded()
                    if hasattr(tp, "get_text_bounded")
                    else tp.get_text_range()
                )
            finally:
                tp.close()
                page.close()
            if txt:
                pages_text.append(txt)
    finally:
        doc.close()
    return "\n".join(pages_text), page_count


def run_stage0_html(url: str, passed: int | None = None, timeout: int = 60) -> dict:
    """Fast path for SC HTML passers pages (e.g. list-of-successful-shariah-bar-examinees-2025/)."""
    t0 = time.perf_counter()
    url = validate_url(url)
    r = requests.get(url, headers=HDR, timeout=timeout, allow_redirects=True)
    t_dl = time.perf_counter() - t0
    if r.status_code != 200:
        return {"ok": False, "stage": "html", "mode": "unavailable", "reason": f"HTTP {r.status_code}", "download_sec": round(t_dl, 2)}
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    text = soup.get_text("\n")
    saw_eof = bool(re.search(r"NOTHING\s+FOLLOWS", text, re.I))
    raw_rows = parse_pdf_text(text, passed)
    # HTML pages contain nav/footer lines like "2024 National Summit" or "1973 Constitutions...".
    # Keep only "ALL-CAPS SURNAME, Firstname" rows (allowing hyphens, en/em-dashes, spaces, apostrophes, periods).
    surname_re = re.compile(r"^[A-ZÑÁÉÍÓÚÜ][A-ZÑÁÉÍÓÚÜ'’.,\s\-–—]{0,60},\s*[A-Za-zÑñÁÉÍÓÚÜ]")
    filtered = {k: v for k, v in raw_rows.items() if "," in v and surname_re.match(v)}
    # Keep contiguous numbering from row 1 (allows a small gap of up to 2, drops distant footer years like 1973/2024).
    rows: dict[int, str] = {}
    if 1 in filtered or (filtered and min(filtered) <= 3):
        last_k = 0
        for k in sorted(filtered):
            if last_k == 0 or k - last_k <= 3:
                rows[k] = filtered[k]
                last_k = k
            else:
                break
    else:
        rows = filtered
    comma_rows = len(rows)
    if len(rows) < 10 and comma_rows < 5:
        return {"ok": False, "stage": "html", "mode": "not_passers_html", "reason": f"Only {len(rows)} rows found on HTML page.", "download_sec": round(t_dl, 2)}
    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed) if passed else (len(rows) >= 10 and comma_rows >= int(len(rows) * 0.8))
    return {
        "ok": ok,
        "stage": "html",
        "mode": "exact" if ok else "partial",
        "download_sec": round(t_dl, 2),
        "total_sec": round(time.perf_counter() - t0, 2),
        "audit": audit,
        "rows": rows,
    }


def run_stage1_pdf(url: str, passed: int | None = None, timeout: int = 60, save_pdf: str = "") -> dict:
    t0 = time.perf_counter()
    pdf_bytes = download_pdf_to_ram(url, timeout=timeout)
    t_dl = time.perf_counter() - t0
    if not pdf_bytes:
        return {
            "ok": False,
            "stage": "pdf",
            "mode": "unavailable",
            "reason": "Direct PDF fetch blocked or unreachable; escalating to Stage 2 DOM.",
            "download_sec": round(t_dl, 2),
        }

    if save_pdf:
        sp = Path(save_pdf)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_bytes(pdf_bytes)

    t1 = time.perf_counter()
    full_text, pages = extract_text_pypdfium2(pdf_bytes)
    t_ext = time.perf_counter() - t1

    saw_eof = bool(re.search(r"NOTHING\s+FOLLOWS", full_text, re.I))
    if len(full_text.strip()) < 100:
        return {
            "ok": False,
            "stage": "pdf",
            "mode": "scanned",
            "reason": "SC PDF is an image scan with no copyable text; handing off to SC OCR.",
            "pages": pages,
            "size_kb": len(pdf_bytes) // 1024,
            "download_sec": round(t_dl, 2),
            "extract_sec": round(t_ext, 2),
        }

    rows = parse_pdf_text(full_text, passed)
    if not is_complete(rows, passed):
        alt = parse_flat(full_text, passed)
        if len(alt) > len(rows):
            rows = alt

    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed)
    return {
        "ok": ok,
        "stage": "pdf",
        "mode": "exact" if ok else "partial",
        "pages": pages,
        "size_kb": len(pdf_bytes) // 1024,
        "download_sec": round(t_dl, 2),
        "extract_sec": round(t_ext, 2),
        "total_sec": round(time.perf_counter() - t0, 2),
        "audit": audit,
        "rows": rows,
    }


def read_frames_dom(
    frames, seen_pages: set[str], rows: dict[int, str], passed: int | None
) -> tuple[int, int, bool]:
    new_pages = 0
    empty_pages = 0
    saw_eof = False
    for fr in frames:
        try:
            pages = fr.evaluate(EXTRACT_DOM_JS) or []
        except Exception:
            continue
        for p in pages:
            key = p.get("key") or ""
            txt = p.get("text") or ""
            if re.search(r"NOTHING\s+FOLLOWS", txt, re.I):
                saw_eof = True
            parsed = parse_pdf_text(txt, passed)
            if parsed and any("," in v for v in parsed.values()):
                if key not in seen_pages:
                    seen_pages.add(key)
                    new_pages += 1
                for k, v in parsed.items():
                    rows.setdefault(k, v)
            elif key and key not in seen_pages:
                empty_pages += 1
    return new_pages, empty_pages, saw_eof


def hunt_missing_gaps(
    frame,
    pg,
    scroll_h: float,
    seen_pages: set[str],
    rows: dict[int, str],
    passed: int | None,
    rows_per_page: int = 50,
    max_jumps: int = 20,
    range_lo: int | None = None,
    range_hi: int | None = None,
) -> int:
    if not frame or not rows:
        return 0
    lo = range_lo if range_lo is not None else 1
    hi = range_hi if range_hi is not None else (passed or max(rows, default=0))
    if not hi or hi < lo:
        return 0
    missing = [i for i in range(lo, hi + 1) if i not in rows]
    if not missing:
        return 0

    total_est = passed or max(rows, default=hi)
    total_pages = max(1, math.ceil(total_est / rows_per_page))
    target_page_idxs: list[int] = []
    for m in missing:
        idx = (m - 1) // rows_per_page
        if idx not in target_page_idxs:
            target_page_idxs.append(idx)

    healed = 0
    for idx in target_page_idxs[:max_jumps]:
        before = len(rows)
        y = max(0.0, min(scroll_h, (idx / total_pages) * scroll_h))
        frame.evaluate("y => window.__sc.scrollTop = y", y)
        for _ in range(6):
            pg.wait_for_timeout(150)
            read_frames_dom(pg.frames, seen_pages, rows, passed)
            if len(rows) > before:
                healed += len(rows) - before
                break
    return healed


def run_stage2_dom(
    url: str,
    passed: int | None = None,
    budget_sec: int = 180,
    rows_per_page: int = 50,
    shard: int = 0,
    total_shards: int = 1,
) -> dict:
    from playwright.sync_api import sync_playwright

    t0 = time.perf_counter()
    url = validate_url(url)
    fid = drive_id(url)
    view_url = f"https://drive.google.com/file/d/{fid}/preview" if fid else url

    rows: dict[int, str] = {}
    seen_pages: set[str] = set()
    saw_eof = False
    healed = 0

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 1800},
            user_agent=HDR["User-Agent"],
        )
        pg = context.new_page()
        pg.goto(view_url, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(3000)

        box = None
        scroll_frame = None
        for _ in range(25):
            for fr in pg.frames:
                try:
                    found = fr.evaluate("""() => {
                        let b = null, m = 0;
                        for (const e of document.querySelectorAll('*')) {
                          if (!/(auto|scroll)/.test(getComputedStyle(e).overflowY)) continue;
                          if (e.scrollHeight > e.clientHeight + 200 && e.scrollHeight > m) { m = e.scrollHeight; b = e; }
                        }
                        if (!b && document.scrollingElement && document.scrollingElement.scrollHeight > window.innerHeight + 200) {
                          b = document.scrollingElement;
                        }
                        if (!b) return null;
                        window.__sc = b;
                        return { h: b.scrollHeight, c: b.clientHeight };
                    }""")
                except Exception:
                    found = None
                if found:
                    box = found
                    scroll_frame = fr
                    break
            if box:
                break
            pg.wait_for_timeout(500)

        if not box or not scroll_frame:
            browser.close()
            return {
                "ok": False,
                "stage": "dom",
                "mode": "unavailable",
                "reason": "Could not locate Drive/PDF scrollable viewer.",
                "total_sec": round(time.perf_counter() - t0, 2),
                "rows": {},
            }

        scroll_h = float(box["h"])
        view_h = float(box["c"])
        y_start, y_end = compute_shard_bounds(scroll_h, view_h, shard, total_shards)
        step = max(400.0, view_h * 0.72)

        y = y_start
        idle_rounds = 0
        while y <= y_end + step and (time.perf_counter() - t0) < budget_sec:
            scroll_frame.evaluate("pos => window.__sc.scrollTop = pos", min(y, scroll_h))
            pg.wait_for_timeout(260)
            new_p, _, eof = read_frames_dom(pg.frames, seen_pages, rows, passed)
            saw_eof = saw_eof or eof
            idle_rounds = 0 if new_p else (idle_rounds + 1)
            if total_shards == 1 and passed and is_complete(rows, passed):
                break
            if idle_rounds > 18 and seen_pages:
                break
            y += step

        if (time.perf_counter() - t0) < budget_sec - 10 and rows:
            lo = min(rows) if total_shards > 1 else 1
            hi = max(rows) if total_shards > 1 else (passed or max(rows))
            healed = hunt_missing_gaps(
                scroll_frame, pg, scroll_h, seen_pages, rows, passed,
                rows_per_page=rows_per_page, range_lo=lo, range_hi=hi,
            )

        browser.close()

    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed) if total_shards == 1 else bool(rows)
    return {
        "ok": ok,
        "stage": "dom",
        "mode": "exact" if ok else ("empty_shard" if total_shards > 1 and not rows else "partial"),
        "shard": shard,
        "total_shards": total_shards,
        "dom_pages_read": len(seen_pages),
        "healed_rows": healed,
        "has_nothing_follows": saw_eof,
        "total_sec": round(time.perf_counter() - t0, 2),
        "audit": audit,
        "rows": rows,
    }


def merge_parts(parts_dir: str, passed: int | None = None) -> dict:
    pdir = Path(parts_dir)
    part_files = sorted(pdir.glob("part-*.json"))
    if not part_files:
        return {"ok": False, "stage": "dom_parallel_merge", "mode": "empty", "reason": f"No part-*.json under {parts_dir}"}

    rows: dict[int, str] = {}
    saw_eof = False
    shards_loaded = 0
    shard_times: list[float] = []
    pages_sum = 0
    for pf in part_files:
        try:
            data = json.loads(pf.read_text(encoding="utf-8"))
        except Exception:
            continue
        shards_loaded += 1
        saw_eof = saw_eof or bool(data.get("has_nothing_follows"))
        if data.get("total_sec") is not None:
            shard_times.append(float(data["total_sec"]))
        pages_sum += int(data.get("dom_pages_read") or 0)
        for k, v in (data.get("rows") or {}).items():
            rows.setdefault(int(k), v)

    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed)
    return {
        "ok": ok,
        "stage": "dom_parallel_merge",
        "mode": "exact" if ok else ("partial" if rows else "empty"),
        "shards_loaded": shards_loaded,
        "slowest_shard_sec": round(max(shard_times), 2) if shard_times else 0.0,
        "fastest_shard_sec": round(min(shard_times), 2) if shard_times else 0.0,
        "total_pages_seen_with_overlap": pages_sum,
        "audit": audit,
        "rows": rows,
    }


def _find_passers_pdf_in_html(url: str, timeout: int = 30) -> str:
    """Check an SC results HTML page for an embedded Passers PDF or Drive link."""
    try:
        r = requests.get(validate_url(url), headers=HDR, timeout=timeout, allow_redirects=True)
        if r.status_code != 200:
            return ""
        soup = BeautifulSoup(r.text, "html.parser")
        main_node = soup.find("main") or soup.find("article") or soup
        skip_re = re.compile(r"(?:top|highest|rating|notice|schedule|clearance|oath|performance|primer|memorandum|circular)", re.I)
        best_url = ""
        best_score = -1
        for a in main_node.find_all("a", href=True):
            href = urljoin(r.url, a["href"].strip())
            if not re.search(r"\.pdf(?:\?|$)|drive\.google\.com/file", href, re.I):
                continue
            txt = f"{a.get_text(' ', strip=True)} {href}"
            if skip_re.search(txt):
                continue
            score = 1
            if re.search(r"(?:list|roll|passer|successful|bar[-_\s]*20\d\d)", txt, re.I):
                score += 5
            if score > best_score:
                best_score = score
                best_url = href
        return best_url
    except Exception:
        return ""


def run_commando(
    url: str,
    passed: int | None = None,
    stage: str = "auto",
    timeout: int = 60,
    budget_sec: int = 180,
    rows_per_page: int = 50,
    shard: int = 0,
    total_shards: int = 1,
    save_pdf: str = "",
) -> dict:
    is_pdf_like = bool(re.search(r"\.pdf(?:\?|$)|drive\.google\.com|docs\.google\.com", url, re.I))
    if stage == "html" or (stage == "auto" and not is_pdf_like):
        res0 = run_stage0_html(url, passed=passed, timeout=timeout)
        if stage == "html" or res0.get("ok") or res0.get("mode") == "partial":
            return res0
        if stage == "auto" and res0.get("mode") == "not_passers_html":
            pdf_link = _find_passers_pdf_in_html(url, timeout=timeout)
            if not pdf_link:
                return res0
            url = pdf_link
            is_pdf_like = True
        elif stage == "auto" and res0.get("mode") == "unavailable":
            return res0
    if stage in ("auto", "pdf"):
        res1 = run_stage1_pdf(url, passed=passed, timeout=timeout, save_pdf=save_pdf)
        if stage == "pdf" or res1.get("ok") or res1.get("mode") in ("scanned", "partial"):
            return res1
        if res1.get("mode") == "unavailable":
            # In probe job (s1), playwright is intentionally absent: return unavailable so main() exits 3 -> s2.
            if importlib.util.find_spec("playwright") is None:
                return res1
            res2 = run_stage2_dom(
                url, passed=passed, budget_sec=budget_sec,
                rows_per_page=rows_per_page, shard=shard, total_shards=total_shards,
            )
            res2["escalated_from"] = "pdf_unavailable"
            return res2
        return res1

    return run_stage2_dom(
        url, passed=passed, budget_sec=budget_sec,
        rows_per_page=rows_per_page, shard=shard, total_shards=total_shards,
    )

def main() -> int:
    parser = argparse.ArgumentParser(description="SC Commando Unified Extractor (PDF + Parallel DOM).")
    parser.add_argument("--url", default=os.environ.get("LIST_URL", "").strip())
    parser.add_argument(
        "--passed",
        type=int,
        default=int(os.environ["PASSED"]) if os.environ.get("PASSED", "").isdigit() else None,
    )
    parser.add_argument("--stage", choices=("auto", "html", "pdf", "dom"), default="auto")
    parser.add_argument("--out", default=os.environ.get("OUT_FILE", "work/sc_commando_exact.json"))
    parser.add_argument("--save-pdf", default=os.environ.get("SAVE_PDF", ""))
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--budget", type=int, default=180)
    parser.add_argument("--rows-per-page", type=int, default=50)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--total-shards", type=int, default=1)
    parser.add_argument("--merge", default="")
    parser.add_argument("--save-part", action="store_true")
    parser.add_argument("--split-dir", default="")
    parser.add_argument("--dry-run", action="store_true", default=os.environ.get("DRY_RUN", "").lower() == "true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    if not args.dry_run and not is_switch_on(force=args.force):
        print("SC Bar / Commando is switched OFF.")
        return 0

    if args.merge:
        res = merge_parts(args.merge, passed=args.passed)
        rows = res.pop("rows", {})
        print(json.dumps(res, indent=2))
        if not rows:
            return 1
        groups_preview = {label: len(d) for label, d in split_by_letter_groups(rows).items()}
        if args.dry_run:
            sample = [{str(k): rows[k]} for k in sorted(rows)[:5]]
            print("DRY RUN split counts:", json.dumps(groups_preview))
            print("DRY RUN sample (first 5):", json.dumps(sample, ensure_ascii=False))
            return 0 if res["ok"] else 2
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps([{str(k): v for k, v in sorted(rows.items())}], ensure_ascii=False))
        if args.split_dir:
            write_split_outputs(rows, args.split_dir, out_path, res.get("audit", {}))
        return 0 if res["ok"] else 2

    if not args.url:
        print("No --url / LIST_URL provided.")
        return 1

    res = run_commando(
        args.url, passed=args.passed, stage=args.stage, timeout=args.timeout,
        budget_sec=args.budget, rows_per_page=args.rows_per_page,
        shard=args.shard, total_shards=args.total_shards, save_pdf=args.save_pdf,
    )
    rows = res.pop("rows", {})

    if args.save_part or args.total_shards > 1:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({**res, "rows": {str(k): v for k, v in sorted(rows.items())}}, ensure_ascii=False))
        print(json.dumps(res, indent=2))
        return 0 if (rows or res.get("mode") == "empty_shard") else 1

    print(json.dumps(res, indent=2))

    if res.get("mode") == "unavailable":
        return 3
    if not rows:
        return 1
    if args.dry_run:
        sample = [{str(k): rows[k]} for k in sorted(rows)[:5]]
        print("DRY RUN sample (first 5):", json.dumps(sample, ensure_ascii=False))
        return 0 if res["ok"] else 2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps([{str(k): v for k, v in sorted(rows.items())}], ensure_ascii=False))
    if args.split_dir:
        write_split_outputs(rows, args.split_dir, out_path, res.get("audit", {}))
    print(f"wrote {len(rows)} rows -> {out_path}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
