"""Lightweight Notice PDF Date, Window & PHT Gear Reader for SC Bar & Shari'ah.

Designed to sit alongside the watcher (stdlib-only core, optional text/OCR helpers):
- Checks microsite NOTICES tables using keyword priority:
  1. "Release of Results" (primary)
  2. "Guidelines on the Release" (backup/fallback)
- Ignores the HTML table's display date when selecting the notice; extracts dates
  from inside the PDF itself.
- Uses selectable PDF text first, and only falls back to OCR on page 1 if scanned.
- Scores sentences around release keywords so deadlines/exam dates are penalized.
- Provides mode_for_pht() for Asia/Manila gear shifting (15m -> 1m -> 2-pass burst).
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 25
PHT = ZoneInfo("Asia/Manila")

ALLOWED_HOSTS = {
    "sc.judiciary.gov.ph",
    "www.sc.judiciary.gov.ph",
    "drive.google.com",
    "drive.usercontent.google.com",
    "docs.google.com",
}

MONTHS_RE = (
    r"(?:January|February|March|April|May|June|July|August|"
    r"September|October|November|December)"
)

RELEASE_SIGNAL_RE = re.compile(
    r"\b(?:release\s+(?:of\s+)?(?:the\s+)?results?|will\s+be\s+released|"
    r"scheduled\s+(?:for|on)|set\s+(?:for|on)|afternoon\s+of|clearance\s+procedure)\b",
    re.I,
)

TRAP_SIGNAL_RE = re.compile(
    r"\b(?:deadline|filing|application|payment|held\s+on|conducted\s+on|"
    r"examinations?\s+on|deferred|submitted\s+on)\b",
    re.I,
)

WINDOW_RE = re.compile(
    r"\b(?:morning|afternoon|evening|12:00\s*(?:nn|noon|p\.?m\.?)|"
    r"\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?)(?:\s*(?:to|-|–)\s*\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?))?)\b",
    re.I,
)

PDF_DATE_RE = re.compile(rf"({MONTHS_RE}\s+\d{{1,2}},\s+20\d\d)", re.I)


def validate_url(url: str) -> str:
    parsed = urllib.parse.urlsplit((url or "").strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme.lower() != "https" or host not in ALLOWED_HOSTS:
        raise ValueError(f"Blocked untrusted URL: {url}")
    return url.strip()


def fetch_bytes(url: str, timeout: int = TIMEOUT) -> bytes:
    safe_url = validate_url(url)
    req = urllib.request.Request(
        safe_url,
        headers={
            "User-Agent": UA,
            "Accept": "application/pdf,text/html,*/*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_text(url: str, timeout: int = TIMEOUT) -> str:
    return fetch_bytes(url, timeout=timeout).decode("utf-8", errors="replace")


def rank_notices_html(page_html: str, base_url: str) -> list[dict[str, Any]]:
    """Find PDF links inside NOTICES rows, prioritizing Release of Results."""
    section_match = re.search(
        r"NOTICES\b([\s\S]{0,40000}?)(?:<h[1-4]\b|BAR\s+BULLETINS|QUESTIONNAIRES|</table>\s*<h)",
        page_html,
        re.I,
    )
    scope = section_match.group(1) if section_match else page_html

    candidates: list[dict[str, Any]] = []
    for row_match in re.finditer(r"<tr\b[^>]*>([\s\S]*?)</tr>", scope, re.I):
        row_html = row_match.group(1)
        link_match = re.search(
            r'<a\b[^>]*href=["\']([^"\']+\.pdf[^"\']*)["\'][^>]*>([\s\S]*?)</a>',
            row_html,
            re.I,
        )
        if not link_match:
            continue
        href = urllib.parse.urljoin(base_url, html.unescape(link_match.group(1).strip()))
        title = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", link_match.group(2)))).strip()
        hay = f"{title} {href}".lower()

        if "release of results" in hay:
            priority = 2
            source_role = "primary"
        elif "guidelines on the release" in hay or "guidelines on release" in hay:
            priority = 1
            source_role = "fallback"
        else:
            continue

        candidates.append(
            {
                "priority": priority,
                "source_role": source_role,
                "title": title,
                "url": href,
            }
        )

    candidates.sort(key=lambda item: item["priority"], reverse=True)
    return candidates


def extract_pdf_text_fast(pdf_bytes: bytes) -> str:
    """Try selectable text extraction via pypdfium2 or pdftotext if available."""
    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(pdf_bytes)
        chunks: list[str] = []
        try:
            for page in doc:
                tp = page.get_textpage()
                try:
                    txt = tp.get_text_bounded() if hasattr(tp, "get_text_bounded") else tp.get_text_range()
                finally:
                    tp.close()
                    page.close()
                if txt:
                    chunks.append(txt)
        finally:
            doc.close()
        joined = "\n".join(chunks).strip()
        if len(joined) >= 40:
            return joined
    except Exception:
        pass

    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "notice.pdf"
            pdf_path.write_bytes(pdf_bytes)
            res = subprocess.run(
                [pdftotext, str(pdf_path), "-"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if res.returncode == 0 and len(res.stdout.strip()) >= 40:
                return res.stdout.strip()

    return ""


def ocr_notice_page1(pdf_bytes: bytes) -> str:
    """Lightweight OCR fallback for image-scanned notice PDFs (page 1 only)."""
    tesseract = shutil.which("tesseract")
    if not tesseract:
        return ""

    try:
        import pypdfium2 as pdfium  # type: ignore
    except Exception:
        return ""

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        pdf_path = tmp_dir / "notice.pdf"
        img_path = tmp_dir / "page1.png"
        pdf_path.write_bytes(pdf_bytes)

        doc = pdfium.PdfDocument(str(pdf_path))
        try:
            if len(doc) == 0:
                return ""
            img = doc[0].render(scale=180 / 72.0).to_pil().convert("L")
            img.save(img_path, "PNG")
        finally:
            doc.close()

        env = dict(os.environ, OMP_THREAD_LIMIT="1", OPENBLAS_NUM_THREADS="1")
        res = subprocess.run(
            [tesseract, str(img_path), "stdout", "-l", "eng", "--oem", "1", "--psm", "6"],
            capture_output=True,
            text=True,
            env=env,
            timeout=45,
        )
        return (res.stdout or "").strip()


def extract_release_date_auto(text: str) -> dict[str, Any]:
    """Score sentences around release keywords to pick the most likely release date."""
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return {
            "expected_release_date": None,
            "date_confidence": "none",
            "matched_keyword": None,
            "evidence": None,
            "candidates": [],
        }

    sentences = re.split(r"(?<=[.!?])\s+|\s+(?=(?:NOTE|REMINDER|VENUE|GUIDELINES):)", cleaned)
    scored: list[dict[str, Any]] = []

    for sent in sentences:
        kw_match = RELEASE_SIGNAL_RE.search(sent)
        if not kw_match:
            continue
        for dm in PDF_DATE_RE.finditer(sent):
            raw_date = dm.group(1)
            try:
                iso_date = datetime.strptime(raw_date, "%B %d, %Y").strftime("%Y-%m-%d")
            except ValueError:
                continue

            score = 10
            if re.search(r"release\s+(?:of\s+)?(?:the\s+)?results?", sent, re.I):
                score += 6
            if re.search(r"\b(?:afternoon|12:00|p\.?m\.?)\b", sent, re.I):
                score += 3
            if TRAP_SIGNAL_RE.search(sent):
                score -= 8
            if re.search(r"\bpostpon", sent, re.I):
                score += 2

            scored.append(
                {
                    "score": score,
                    "date": iso_date,
                    "keyword": kw_match.group(0),
                    "evidence": sent[:180],
                }
            )

    if not scored:
        fallback = PDF_DATE_RE.search(cleaned)
        fallback_date = None
        if fallback:
            try:
                fallback_date = datetime.strptime(fallback.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
            except ValueError:
                fallback_date = None
        return {
            "expected_release_date": fallback_date,
            "date_confidence": "low" if fallback_date else "none",
            "matched_keyword": None,
            "evidence": cleaned[:180] if fallback_date else None,
            "candidates": [],
        }

    scored.sort(key=lambda item: item["score"], reverse=True)
    best = scored[0]
    confidence = "high" if best["score"] >= 14 else ("medium" if best["score"] >= 8 else "low")

    return {
        "expected_release_date": best["date"],
        "date_confidence": confidence,
        "matched_keyword": best["keyword"],
        "evidence": best["evidence"],
        "candidates": scored[:3],
    }


def parse_notice_schedule(text: str) -> dict[str, Any]:
    """Extract PDF issue date, target release date, and time-of-day hint."""
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return {
            "text_chars": 0,
            "pdf_date": None,
            "expected_release_date": None,
            "date_confidence": "none",
            "matched_keyword": None,
            "evidence": None,
            "candidates": [],
            "window_hint": None,
        }

    pdf_dates = [m.group(1) for m in PDF_DATE_RE.finditer(cleaned[:600])]
    pdf_date = pdf_dates[0] if pdf_dates else None

    date_info = extract_release_date_auto(cleaned)
    win = WINDOW_RE.search(cleaned)
    window_hint = re.sub(r"\s+", " ", win.group(0)).strip().lower() if win else None

    return {
        "text_chars": len(cleaned),
        "pdf_date": pdf_date,
        **date_info,
        "window_hint": window_hint,
    }


def inspect_microsite_notices(microsite_url: str, allow_ocr: bool = True) -> dict[str, Any]:
    page_html = fetch_text(microsite_url)
    ranked = rank_notices_html(page_html, microsite_url)
    if not ranked:
        return {
            "microsite_url": microsite_url,
            "matched": False,
            "reason": "No matching Release of Results or Guidelines on the Release PDF in NOTICES.",
        }

    chosen = ranked[0]
    pdf_bytes = fetch_bytes(chosen["url"])
    if pdf_bytes[:5] != b"%PDF-":
        return {
            "microsite_url": microsite_url,
            "matched": True,
            "source_role": chosen["source_role"],
            "title": chosen["title"],
            "pdf_url": chosen["url"],
            "error": "Downloaded notice was not a PDF.",
        }

    method = "selectable_text"
    text = extract_pdf_text_fast(pdf_bytes)
    if not text and allow_ocr:
        text = ocr_notice_page1(pdf_bytes)
        method = "ocr_page1" if text else "ocr_unavailable"
    elif not text:
        method = "scanned_no_ocr"

    parsed = parse_notice_schedule(text)
    return {
        "microsite_url": microsite_url,
        "matched": True,
        "source_role": chosen["source_role"],
        "title": chosen["title"],
        "pdf_url": chosen["url"],
        "extraction_method": method,
        "fallback_candidates": ranked[1:],
        **parsed,
    }


def mode_for_pht(
    now_utc: datetime,
    expected_release_date: str | None,
    date_confidence: str | None,
    *,
    morning_start: time = time(6, 0),
    buffer_start: time = time(10, 0),
    window_end: time = time(19, 0),
) -> dict[str, Any]:
    """Compute polling gear in PHT (2h buffer before noon, 2-pass burst in odd mode)."""
    now_pht = now_utc.astimezone(PHT)
    today_iso = now_pht.strftime("%Y-%m-%d")
    current_time = now_pht.time()

    confident = (date_confidence or "").lower() in ("high", "medium")
    is_release_day = bool(expected_release_date and today_iso == expected_release_date and confident)

    if not is_release_day:
        return {"gear": "cruise_15m", "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat()}
    if current_time < morning_start:
        return {"gear": "pre_morning_15m", "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat()}
    if current_time < buffer_start:
        return {"gear": "morning_1m", "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat()}
    if current_time <= window_end:
        return {"gear": "burst_30s", "passes": 2, "sleep_between_sec": 30, "odd_mode": True, "pht_now": now_pht.isoformat()}
    return {"gear": "post_window_15m", "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat()}


if __name__ == "__main__":
    target = os.environ.get("MICROSITE_URL", "https://sc.judiciary.gov.ph/bar-2025/").strip()
    allow_ocr_env = os.environ.get("ALLOW_NOTICE_OCR", "true").lower() == "true"
    print(json.dumps(inspect_microsite_notices(target, allow_ocr=allow_ocr_env), indent=2))
