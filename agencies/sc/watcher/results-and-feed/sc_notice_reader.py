"""Smart SC Notice Reader, Link Classifier & Unified 3-Speed PHT Gear Module.

Reads editable root-word rules from agencies/sc/sc_keywords.json so classification
does not depend on brittle hardcoded exact phrases:
  - topnotchers    (checked first so "top passer" never collides with passers)
  - passers_pdf    (actual list of passers PDF)
  - passers_html   (actual list of passers webpage, e.g. 2024/2025 Shari'ah)
  - notice_release (release dates, guidelines, postponements, livestream notices)
  - results_hub    (webpage linking to passers + topnotchers)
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

SC_DIR = Path(__file__).resolve().parents[2]
KEYWORDS_FILE = SC_DIR / "sc_keywords.json"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Referer": "https://sc.judiciary.gov.ph/",
    "Accept": "application/pdf,text/html,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
TIMEOUT = 25
PHT = ZoneInfo("Asia/Manila")

ALLOWED_HOSTS = {
    "sc.judiciary.gov.ph",
    "www.sc.judiciary.gov.ph",
    "drive.google.com",
    "drive.usercontent.google.com",
    "docs.google.com",
}

DEFAULT_RULES: dict[str, Any] = {
    "generic_buttons": [
        "click here", "download", "view", "open", "here", "link", "download pdf file here"
    ],
    "skip_assets_ext": ["png", "jpg", "jpeg", "gif", "webp", "svg", "css", "js"],
    "skip_urls": [
        "youtu.be", "youtube.com", "x.com", "twitter.com", "facebook.com",
        "/press-releases", "/videos", "access-to-information", "saln_request", "foi", "privacy"
    ],
    "skip_decoy_patterns": [
        r"applicant\w*", r"may take", r"message", r"mensahe", r"refund\w*", r"venue\w*",
        r"testing center\w*", r"local testing", r"annex [a-z]\b", r"honesty", r"checklist",
        r"deferred doc\w*", r"dress code", r"event guide", r"guests", r"law school",
        r"performance of law", r"school\w* performance", r"sample assessment",
        r"syllabus", r"syllabi", r"honor code", r"liability waiver", r"duties", r"application\w*",
    ],
    "topnotchers_patterns": [
        r"top\s*(?:\d+|ten|twenty|pass\w*|notch\w*)",
        r"topnotch\w*",
        r"highest\s+place\w*",
        r"rank\w*\s+(?:first|1st)",
    ],
    "passers": {
        "list_roots": ["list", "roll"],
        "pass_roots": [r"pass\w*", r"success\w*"],
        "exam_roots": [r"examinee\w*", r"taker\w*"],
        "block_roots": [
            "notice", r"release\w*", r"postpon\w*", r"guideline\w*",
            r"livestream\w*", "oath", "clearance", "further notice", "revised", r"procedure\w*",
        ],
    },
    "notice_release": {
        "release_root": r"release\w*",
        "release_pair_roots": [
            r"result\w*", r"date\w*", r"guideline\w*", "notice", "clearance",
            "oath", r"livestream\w*", r"revis\w*", "new", r"sched\w*",
        ],
        "standalone_roots": [r"postpon\w*", "further notice", r"livestream\w*"],
        "notice_result_pair": ["notice", r"result\w*"],
    },
    "results_hub": {
        "result_root": r"result\w*",
        "exam_roots": ["bar", r"shari\w*", "ssbe"],
    },
}


def load_keyword_rules() -> dict[str, Any]:
    try:
        if KEYWORDS_FILE.exists():
            data = json.loads(KEYWORDS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "passers" in data:
                return data
    except Exception:
        pass
    return DEFAULT_RULES


def _or_re(patterns: list[str]) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b", re.I)


def compile_rules(rules: dict[str, Any] | None = None) -> dict[str, Any]:
    r = rules or load_keyword_rules()
    ext_re = r"\.(?:" + "|".join(re.escape(e) for e in r["skip_assets_ext"]) + r")(?:\?|$)"
    url_re = "(?:" + "|".join(re.escape(u) for u in r["skip_urls"]) + ")"
    return {
        "generic_buttons": {g.strip().lower() for g in r["generic_buttons"]},
        "skip_ext": re.compile(ext_re, re.I),
        "skip_url": re.compile(url_re, re.I),
        "skip_decoy": _or_re(r["skip_decoy_patterns"]),
        "topnotchers": _or_re(r["topnotchers_patterns"]),
        "pass_list": _or_re(r["passers"]["list_roots"]),
        "pass_word": _or_re(r["passers"]["pass_roots"]),
        "pass_exam": _or_re(r["passers"]["exam_roots"]),
        "pass_block": _or_re(list(r["passers"]["block_roots"]) + [r"advisor\w*"]),
        "rel_root": re.compile(r"\b(?:" + r["notice_release"]["release_root"] + r")\b", re.I),
        "rel_pair": _or_re(r["notice_release"]["release_pair_roots"]),
        "rel_standalone": _or_re(r["notice_release"]["standalone_roots"]),
        "rel_notice": re.compile(r"\b(?:" + r["notice_release"]["notice_result_pair"][0] + r"|advisor\w*)\b", re.I),
        "rel_result": re.compile(r"\b(?:" + r["notice_release"]["notice_result_pair"][1] + r")\b", re.I),
        "hub_result": re.compile(r"\b(?:" + r["results_hub"]["result_root"] + r")\b", re.I),
        "hub_exam": _or_re(r["results_hub"]["exam_roots"]),
    }


def clean_html_text(raw: str) -> str:
    txt = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", raw or "", flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = txt.replace("\u2019", "'").replace("\u2018", "'").replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", txt).strip()


def norm_match_text(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", clean_html_text(raw).lower()).strip()


def clean_before_anchor(page_html: str, match_start: int, lookback: int = 3000) -> str:
    raw = page_html[max(0, match_start - lookback) : match_start]
    raw = re.sub(r"^[^<]*>", "", raw)
    return clean_html_text(raw)[-140:]


def classify_link(
    anchor: str,
    before: str,
    href: str,
    compiled: dict[str, Any] | None = None,
) -> str:
    c = compiled or compile_rules()
    is_pdf = bool(re.search(r"\.pdf(?:\?|$)|drive\.google\.com/file", href, re.I))
    if c["skip_ext"].search(href):
        return "skip_asset"
    if c["skip_url"].search(href):
        return "skip_nav"

    file_slug = re.sub(r"\.pdf$", "", urllib.parse.urlsplit(href).path.rstrip("/").split("/")[-1], flags=re.I)
    anchor_clean = clean_html_text(anchor)
    is_generic = anchor_clean.lower() in c["generic_buttons"] or not anchor_clean
    raw_ctx = f"{before} {file_slug}" if is_generic else f"{anchor_clean} {file_slug}"
    text = norm_match_text(raw_ctx)
    if not text:
        return "other"

    if c["skip_decoy"].search(text):
        return "skip_decoy"

    # 1. Topnotchers first (prevents "top passer" from matching passers list)
    if c["topnotchers"].search(text):
        return "topnotchers"

    # 2. Actual Passers List (PDF or HTML webpage)
    has_notice_word = bool(c["pass_block"].search(text))
    has_list = bool(c["pass_list"].search(text))
    has_pass = bool(c["pass_word"].search(text))
    has_exam = bool(c["pass_exam"].search(text))
    if not has_notice_word and ((has_list and has_pass) or (has_pass and has_exam)):
        return "passers_pdf" if is_pdf else "passers_html"

    # 3. Notice of Release (dates, guidelines, postponements, livestream)
    if (
        (c["rel_root"].search(text) and c["rel_pair"].search(text))
        or c["rel_standalone"].search(text)
        or (c["rel_notice"].search(text) and c["rel_result"].search(text))
    ):
        return "notice_release"

    # 4. Results Hub Webpage (links to passers + topnotchers)
    if not is_pdf and c["hub_result"].search(text) and c["hub_exam"].search(text):
        return "results_hub"

    return "other"


MONTHS_RE = (
    r"(?:January|February|March|April|May|June|July|August|"
    r"September|October|November|December)"
)
RELEASE_SIGNAL_RE = re.compile(
    r"\b(?:release\w*\s+(?:of\s+)?(?:the\s+)?results?|will\s+be\s+released|"
    r"scheduled\s+(?:for|on)|set\s+(?:for|on)|new\s+date|afternoon\s+of|clearance\s+procedure)\b",
    re.I,
)
TRAP_SIGNAL_RE = re.compile(
    r"\b(?:deadline|filing|application|payment|(?:held|conducted)\s+on|"
    r"deferred|submitted\s+on)\b",
    re.I,
)
WINDOW_RE = re.compile(
    r"\b(?:morning|afternoon|evening|12:00\s*(?:nn|noon|p\.?m\.?)|"
    r"\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?)(?:\s*(?:to|-|–)\s*\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?))?)\b",
    re.I,
)
PDF_DATE_RE = re.compile(
    rf"((?:{MONTHS_RE})\s+\d{{1,2}},\s+20\d\d|\d{{1,2}}\s+(?:{MONTHS_RE})(?:,|\s)\s*20\d\d)",
    re.I,
)


def _parse_date_iso(raw_date: str) -> str | None:
    s = re.sub(r"\s+", " ", (raw_date or "").replace(",", " ")).strip()
    for fmt in ("%B %d %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def validate_url(url: str) -> str:
    parsed = urllib.parse.urlsplit((url or "").strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme.lower() != "https" or host not in ALLOWED_HOSTS:
        raise ValueError(f"Blocked untrusted URL: {url}")
    return url.strip()


def fetch_bytes(url: str, timeout: int = TIMEOUT) -> bytes:
    safe_url = validate_url(url)
    req = urllib.request.Request(safe_url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_text(url: str, timeout: int = TIMEOUT) -> str:
    return fetch_bytes(url, timeout=timeout).decode("utf-8", errors="replace")


def _row_date_ordinal(page_html: str, link_start: int) -> int:
    """Read row/post date near a notice link (MM-DD-YYYY, Month D YYYY, or D Month YYYY) so newer notices outrank older ones."""
    window = clean_html_text(page_html[link_start : link_start + 500] + " " + page_html[max(0, link_start - 300) : link_start])
    m_num = re.search(r"\b(0?[1-9]|1[0-2])-(0?[1-9]|[12]\d|3[01])-(20\d\d)\b", window)
    if m_num:
        return int(m_num.group(3)) * 10000 + int(m_num.group(1)) * 100 + int(m_num.group(2))
    m_txt = PDF_DATE_RE.search(window)
    if m_txt:
        iso = _parse_date_iso(m_txt.group(1))
        if iso:
            return int(iso.replace("-", ""))
    return 0


def _score_notice_candidate(anchor: str, href: str) -> tuple[int, str]:
    text = norm_match_text(f"{anchor} {href.split('/')[-1]}")
    if re.search(r"\b(postpon\w*|new date|revis\w*)\b", text):
        return 3, "primary_update"
    if (re.search(r"\brelease\w*\b", text) or re.search(r"\badvisor\w*\b", text)) and re.search(r"\bresult\w*\b", text):
        return 2, "primary"
    return 1, "fallback"


def rank_notices_html(page_html: str, base_url: str, *, inherited_date_ord: int = 0) -> list[dict[str, Any]]:
    compiled = compile_rules()
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for dom_idx, m in enumerate(re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', page_html, re.I)):
        href = urllib.parse.urljoin(base_url, html.unescape(m.group(1).strip()))
        if not re.search(r"\.pdf(?:\?|$)", href, re.I) or href in seen:
            continue
        seen.add(href)
        anchor = clean_html_text(m.group(2))
        before = clean_before_anchor(page_html, m.start())
        if classify_link(anchor, before, href, compiled) != "notice_release":
            continue
        priority, role = _score_notice_candidate(anchor, href)
        date_ord = max(_row_date_ordinal(page_html, m.start()), _row_date_ordinal(href, 0), inherited_date_ord)
        candidates.append({
            "priority": priority,
            "date_ord": date_ord,
            "dom_idx": dom_idx,
            "source_role": role,
            "title": anchor or before,
            "url": href,
        })
    # SC adds newer notices at the bottom of Notices / Bar Bulletins tables; sort by (priority, row date, DOM order) desc.
    candidates.sort(key=lambda item: (item["priority"], item["date_ord"], item["dom_idx"]), reverse=True)
    return candidates


def rank_notice_subpages_html(page_html: str, base_url: str) -> list[dict[str, Any]]:
    """Find HTML webpages under Notices or Bar Bulletins (e.g. No. 5, S. 2024: 2024 BAR EXAMINATION RESULTS) that embed a notice PDF."""
    compiled = compile_rules()
    base_norm = base_url.rstrip("/")
    pages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for dom_idx, m in enumerate(re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', page_html, re.I)):
        raw_href = html.unescape(m.group(1).strip())
        if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        href = urllib.parse.urljoin(base_url, raw_href)
        if re.search(r"\.pdf(?:\?|$)", href, re.I) or href.rstrip("/") == base_norm or href in seen:
            continue
        try:
            validate_url(href)
        except ValueError:
            continue
        seen.add(href)
        anchor = clean_html_text(m.group(2))
        before = clean_before_anchor(page_html, m.start())
        kind = classify_link(anchor, before, href, compiled)
        if kind not in ("notice_release", "results_hub"):
            continue
        priority, _ = _score_notice_candidate(anchor, href)
        if kind == "results_hub" and re.search(r"\bresult\w*\b", norm_match_text(f"{anchor} {href}")):
            priority = max(priority, 2)
        date_ord = max(_row_date_ordinal(page_html, m.start()), _row_date_ordinal(href, 0))
        pages.append({"priority": priority, "date_ord": date_ord, "dom_idx": dom_idx, "title": anchor or before, "url": href})
    pages.sort(key=lambda item: (item["priority"], item["date_ord"], item["dom_idx"]), reverse=True)
    return pages


def extract_pdf_text_fast(pdf_bytes: bytes) -> str:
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
            res = subprocess.run([pdftotext, str(pdf_path), "-"], capture_output=True, text=True, timeout=20)
            if res.returncode == 0 and len(res.stdout.strip()) >= 40:
                return res.stdout.strip()
    return ""


def ocr_notice_page1(pdf_bytes: bytes) -> str:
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
            capture_output=True, text=True, env=env, timeout=45,
        )
        return (res.stdout or "").strip()


def extract_release_date_auto(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return {"expected_release_date": None, "date_confidence": "none", "matched_keyword": None, "evidence": None, "candidates": []}
    first_header_match = PDF_DATE_RE.search(cleaned[:600])
    header_iso = _parse_date_iso(first_header_match.group(1)) if first_header_match else None
    sentences = re.split(r"(?<=[.!?])\s+|\s+(?=(?:NOTE|REMINDER|VENUE|GUIDELINES):)", cleaned)
    scored: list[dict[str, Any]] = []
    for sent in sentences:
        kw = RELEASE_SIGNAL_RE.search(sent)
        if not kw:
            continue
        for dm in PDF_DATE_RE.finditer(sent):
            iso_date = _parse_date_iso(dm.group(1))
            if not iso_date:
                continue
            pre_ctx = sent[max(0, dm.start() - 65) : dm.start()]
            post_ctx = sent[dm.end() : dm.end() + 40]
            score = 10
            if re.search(r"release\w*\s+(?:of\s+)?(?:the\s+)?results?", sent, re.I):
                score += 6
            if re.search(r"\b(?:afternoon|12:00|p\.?m\.?)\b", pre_ctx + " " + post_ctx, re.I):
                score += 3
            if TRAP_SIGNAL_RE.search(pre_ctx):
                score -= 8
            if re.search(r"\b(?:postpon\w*|new date|revis\w*)\b", sent, re.I):
                score += 4
            # Penalize header issue dates ("NOTICE December 9, 2026") and reward target release prepositions ("on the afternoon of January 8, 2027").
            if re.search(r"\b(?:NOTICE|DATE[D]?|MANILA)\s*[,:-]?\s*$", pre_ctx, re.I):
                score -= 12
            if re.search(r"\b(?:on(?:\s+the\s+(?:morning|afternoon|evening)\s+of)?|by|until|to|scheduled\s+(?:for|on)|set\s+(?:for|on)|new\s+date(?:\s+of)?|(?:morning|afternoon|evening)\s+of)\s*$", pre_ctx, re.I):
                score += 10
            elif RELEASE_SIGNAL_RE.search(pre_ctx):
                score += 4
            if re.match(r"\s*\((?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\)", post_ctx, re.I):
                score += 2
            if header_iso and iso_date > header_iso:
                score += 4
            scored.append({"score": score, "date": iso_date, "keyword": kw.group(0), "evidence": sent[:180]})
    if not scored:
        fallback = PDF_DATE_RE.search(cleaned)
        if not fallback:
            return {"expected_release_date": None, "date_confidence": "none", "matched_keyword": None, "evidence": None, "candidates": []}
        iso = _parse_date_iso(fallback.group(1))
        return {"expected_release_date": iso, "date_confidence": "low" if iso else "none", "matched_keyword": None, "evidence": cleaned[:180], "candidates": []}
    scored.sort(key=lambda item: item["score"], reverse=True)
    best = scored[0]
    conf = "high" if best["score"] >= 14 else ("medium" if best["score"] >= 8 else "low")
    return {"expected_release_date": best["date"], "date_confidence": conf, "matched_keyword": best["keyword"], "evidence": best["evidence"], "candidates": scored[:3]}


def parse_notice_schedule(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return {"text_chars": 0, "pdf_date": None, "expected_release_date": None, "date_confidence": "none", "matched_keyword": None, "evidence": None, "candidates": [], "window_hint": None}
    pdf_dates = [m.group(1) for m in PDF_DATE_RE.finditer(cleaned[:600])]
    win = WINDOW_RE.search(cleaned)
    return {
        "text_chars": len(cleaned),
        "pdf_date": pdf_dates[0] if pdf_dates else None,
        **extract_release_date_auto(cleaned),
        "window_hint": re.sub(r"\s+", " ", win.group(0)).strip().lower() if win else None,
    }


def inspect_microsite_notices(microsite_url: str, allow_ocr: bool = True) -> dict[str, Any]:
    page_html = fetch_text(microsite_url)
    ranked = rank_notices_html(page_html, microsite_url)
    # Also inspect up to 2 newest HTML notice/bulletin/results pages (e.g., Bar Bulletin No. 5 embedding BAR-RESULTS-ADVISORY.pdf).
    seen_pdf_urls = {r["url"] for r in ranked}
    for sub in rank_notice_subpages_html(page_html, microsite_url)[:2]:
        try:
            sub_html = fetch_text(sub["url"])
            for cand in rank_notices_html(sub_html, sub["url"], inherited_date_ord=sub.get("date_ord", 0)):
                if cand["url"] not in seen_pdf_urls:
                    seen_pdf_urls.add(cand["url"])
                    ranked.append(cand)
        except Exception:
            continue
    ranked.sort(key=lambda item: (item["priority"], item["date_ord"], item["dom_idx"]), reverse=True)
    for item in ranked:
        item.pop("date_ord", None)
        item.pop("dom_idx", None)
    if not ranked:
        return {"microsite_url": microsite_url, "matched": False, "reason": "No release notice PDF found on microsite."}
    chosen = ranked[0]
    pdf_bytes = fetch_bytes(chosen["url"])
    if pdf_bytes[:5] != b"%PDF-":
        return {"microsite_url": microsite_url, "matched": True, "source_role": chosen["source_role"], "title": chosen["title"], "pdf_url": chosen["url"], "error": "Downloaded notice was not a PDF."}
    method = "selectable_text"
    text = extract_pdf_text_fast(pdf_bytes)
    if not text and allow_ocr:
        text = ocr_notice_page1(pdf_bytes)
        method = "ocr_page1" if text else "ocr_unavailable"
    elif not text:
        method = "scanned_no_ocr"
    return {
        "microsite_url": microsite_url,
        "matched": True,
        "source_role": chosen["source_role"],
        "title": chosen["title"],
        "pdf_url": chosen["url"],
        "extraction_method": method,
        "fallback_candidates": ranked[1:4],
        **parse_notice_schedule(text),
    }


def mode_for_pht(
    now_utc: datetime,
    expected_release_date: str | None,
    date_confidence: str | None,
    *,
    burst_start: time = time(6, 0),
) -> dict[str, Any]:
    """Unified 3-speed polling gear in PHT (matches Cloudflare Worker):
    - Outside 3 days / after release: every 15 minutes (cruise_15m)
    - 1 to 3 days before release:     every 1 minute (approaching_1m)
    - Release day 00:00-05:59 PHT:    every 1 minute (pre_morning_1m)
    - Release day 06:00-23:59 PHT:    2 passes/min, 30s apart (burst_30s)
    """
    now_pht = now_utc.astimezone(PHT)
    today_date = now_pht.date()
    confident = (date_confidence or "").lower() in ("high", "medium")
    if not expected_release_date or not confident:
        return {"gear": "cruise_15m", "priority": 0, "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat(), "target_date": None}
    try:
        target_date = datetime.strptime(expected_release_date, "%Y-%m-%d").date()
    except ValueError:
        return {"gear": "cruise_15m", "priority": 0, "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat(), "target_date": None}
    days_away = (target_date - today_date).days
    if days_away == 0:
        if now_pht.time() >= burst_start:
            return {"gear": "burst_30s", "priority": 3, "passes": 2, "sleep_between_sec": 30, "odd_mode": True, "pht_now": now_pht.isoformat(), "target_date": expected_release_date}
        return {"gear": "pre_morning_1m", "priority": 2, "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat(), "target_date": expected_release_date}
    if 1 <= days_away <= 3:
        return {"gear": "approaching_1m", "priority": 1, "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat(), "target_date": expected_release_date}
    return {"gear": "cruise_15m", "priority": 0, "passes": 1, "sleep_between_sec": 0, "odd_mode": False, "pht_now": now_pht.isoformat(), "target_date": expected_release_date}


def pick_best_gear(now_utc: datetime, schedules: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    best = mode_for_pht(now_utc, None, None)
    for source_url, sched in (schedules or {}).items():
        if not isinstance(sched, dict):
            continue
        cand = mode_for_pht(now_utc, sched.get("expected_release_date"), sched.get("date_confidence"))
        if cand["priority"] > best["priority"]:
            best = {**cand, "source_url": source_url}
    return best


if __name__ == "__main__":
    target = os.environ.get("MICROSITE_URL", "https://sc.judiciary.gov.ph/bar-2025/").strip()
    allow_ocr_env = os.environ.get("ALLOW_NOTICE_OCR", "true").lower() == "true"
    print(json.dumps(inspect_microsite_notices(target, allow_ocr=allow_ocr_env), indent=2))
