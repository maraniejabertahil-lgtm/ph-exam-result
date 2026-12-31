"""Standalone watcher for Supreme Court Bar & Shari'ah Special Bar Examinations.

- Monitors sc.judiciary.gov.ph/feed/, sc.judiciary.gov.ph/bar-<year>/,
  and sc.judiciary.gov.ph/<year>-shariah-bar/ (stdlib-only core + sc_notice_reader).
- Respects plug-in / plug-out switch: config.json "agencies.sc_bar" or ENABLE_SC_BAR=false.
- Saves its own state in data/sc_bar_seen.json (zero conflict with other agencies).
- Tracks PDF sha256 hashes and uses sc_notice_reader.py for release-date & PHT gear checks.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "processor"))
sys.path.insert(0, str(HERE))

from agency_switch import is_enabled  # noqa: E402
from sc_notice_reader import inspect_microsite_notices, mode_for_pht  # noqa: E402

STATE_FILE = ROOT / "data" / "sc_bar_seen.json"
UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 15

BAR_EXAM_RE = re.compile(
    r"\b(?:bar\s+exam(?:ination)?s?|bar\s+20\d\d|shari['\u2019]?ah\s+(?:special\s+)?bar|successful\s+examinees?|"
    r"bar\s+results?|passers?|topnotchers?|oath[\s-]*taking|bar\s+bulletin)\b",
    re.I,
)
BAR_SKIP_RE = re.compile(r"\b(?:dissenting\s+opinion|concurring\s+opinion|vs\.|v\.)\b", re.I)
NOISE_RE = re.compile(
    r"(?:access-to-information|saln_request|honor-code|liability-waiver|duties\.pdf|"
    r"privacystatement|privacy\s+notice|user\s+guide|coding\s+exemption|examplify)",
    re.I,
)
LINK_RE = re.compile(
    r'href=["\'](https?://(?:drive\.google\.com|docs\.google\.com|[^"\']+\.pdf)[^"\']*|/[^"\']*\.pdf[^"\']*)["\']',
    re.I,
)


def norm_url(url: str) -> str:
    p = urllib.parse.urlsplit(url.strip())
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"^/index\.php(?=/)", "", p.path, flags=re.I).rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower() or "https", host, path, "", ""))


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode("utf-8", errors="replace")


def fetch_sha256(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*;q=0.8"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = r.read()
        if data[:5] != b"%PDF-":
            return None
        return hashlib.sha256(data).hexdigest()
    except Exception:
        return None


def parse_rss() -> list[dict]:
    items = []
    root = ET.fromstring(fetch("https://sc.judiciary.gov.ph/feed/"))
    for it in root.findall("./channel/item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        if not title or not link:
            continue
        if BAR_SKIP_RE.search(title) or not BAR_EXAM_RE.search(title):
            continue
        items.append({"title": title, "url": norm_url(link), "raw_url": link})
    return items


def scan_microsite(url: str, year_token: str) -> list[dict]:
    items, seen = [], set()
    page_html = fetch(url)
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', page_html, re.I):
        href = urllib.parse.urljoin(url, m.group(1).strip())
        text = re.sub(r"<[^>]+>", " ", m.group(2))
        text = html.unescape(re.sub(r"\s+", " ", text)).strip()
        low = f"{text} {href}".lower()
        if NOISE_RE.search(low):
            continue
        if not re.search(r"(result|passer|successful|roll|topnotch|notice|release|postpone|clearance|oath|drive\.google|\.pdf)", low):
            continue
        if not re.search(rf"(bar|shari|passer|result|successful|topnotch|{re.escape(year_token)})", low):
            continue
        u = norm_url(href)
        if u in seen:
            continue
        seen.add(u)
        items.append({
            "title": (text or os.path.basename(urllib.parse.urlsplit(href).path))[:160],
            "url": u,
            "raw_url": href,
        })
    return items


def extract_doc_links(page_url: str) -> list[str]:
    try:
        body = fetch(page_url)
    except Exception:
        return []
    found, seen = [], set()
    for m in LINK_RE.finditer(body):
        u = urllib.parse.urljoin(page_url, html.unescape(m.group(1)))
        if u not in seen:
            seen.add(u)
            found.append(u)
    return found[:8]


def send_telegram(text: str) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram credentials not set:\n" + text)
        return False
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return 200 <= r.status < 300


def _log_notice(label: str, notice: dict) -> None:
    print(
        f"[{label} notice] matched={notice.get('matched')} "
        f"role={notice.get('source_role')} "
        f"date={notice.get('expected_release_date')} "
        f"conf={notice.get('date_confidence')} "
        f"kw={notice.get('matched_keyword')} "
        f"method={notice.get('extraction_method')} "
        f"pdf={notice.get('pdf_url')}"
    )


def _run_single_pass(bar_year: int, shariah_year: int, allow_notice_ocr: bool, existing: dict, now_iso: str, dry_run: bool) -> bool:
    changed = False
    microsites = [
        (f"SC-BAR {bar_year} page", f"https://sc.judiciary.gov.ph/bar-{bar_year}/", str(bar_year)),
        (f"SC-SHARIAH {shariah_year} page", f"https://sc.judiciary.gov.ph/{shariah_year}-shariah-bar/", str(shariah_year)),
    ]

    meta = existing.setdefault("_meta", {})
    schedules = meta.setdefault("schedules", {})

    for label, url, yr in microsites:
        try:
            notice = inspect_microsite_notices(url, allow_ocr=allow_notice_ocr)
            _log_notice(label, notice)
            if notice.get("matched"):
                schedules[url] = {
                    "expected_release_date": notice.get("expected_release_date"),
                    "date_confidence": notice.get("date_confidence"),
                    "window_hint": notice.get("window_hint"),
                    "pdf_url": notice.get("pdf_url"),
                    "extraction_method": notice.get("extraction_method"),
                    "checked_at": now_iso,
                }
        except Exception as e:
            print(f"[{label} notice] WARNING: {e}")

    items = []
    for label, fn in [
        ("SC-BAR RSS", parse_rss),
        *[
            (label, lambda u=url, y=yr: scan_microsite(u, y))
            for label, url, yr in microsites
        ],
    ]:
        try:
            got = fn()
            print(f"[{label}] {len(got)} matching item(s)")
            items.extend(got)
        except Exception as e:
            print(f"[{label}] WARNING: {e}")

    for x in items:
        u = x["url"]
        is_pdf = u.lower().endswith(".pdf")
        pdf_hash = fetch_sha256(x["raw_url"]) if is_pdf else None
        prev = existing.get(u)
        is_new = prev is None
        hash_changed = bool(pdf_hash and prev and prev.get("sha256") and prev.get("sha256") != pdf_hash)

        if not is_new and not hash_changed:
            continue

        changed = True
        docs = [] if is_pdf else extract_doc_links(x["raw_url"])
        tag = "NEW BAR / SHARI'AH ANNOUNCEMENT" if is_new else "UPDATED PDF (HASH CHANGED)"
        lines = [tag, x["title"], f"Source: {x['raw_url']}"]
        if pdf_hash:
            lines.append(f"SHA256: {pdf_hash[:16]}...")
        if docs:
            lines.append("Attached links:")
            lines.extend(f"- {d}" for d in docs)
        msg = "\n".join(lines)

        if dry_run:
            print("--- DRY RUN ALERT ---\n" + msg)
        else:
            send_telegram(msg)
            existing[u] = {
                "title": x["title"],
                "first_seen": (prev or {}).get("first_seen", now_iso),
                "last_seen": now_iso,
                "sha256": pdf_hash or (prev or {}).get("sha256"),
                "docs": docs,
            }

    return changed


def main() -> None:
    if not is_enabled("sc_bar"):
        return

    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    bar_year = int(os.environ.get("BAR_YEAR", "2026"))
    shariah_year = int(os.environ.get("SHARIAH_YEAR", str(bar_year)))
    allow_notice_ocr = os.environ.get("ALLOW_NOTICE_OCR", "true").lower() == "true"
    force_pass = os.environ.get("FORCE_PASS", "false").lower() == "true"

    existing = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else None
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    if existing is None:
        baseline: dict = {"_meta": {"last_cruise_epoch": int(now_utc.timestamp()), "schedules": {}}}
        for label, url, yr in [
            (f"SC-BAR {bar_year} page", f"https://sc.judiciary.gov.ph/bar-{bar_year}/", str(bar_year)),
            (f"SC-SHARIAH {shariah_year} page", f"https://sc.judiciary.gov.ph/{shariah_year}-shariah-bar/", str(shariah_year)),
        ]:
            try:
                notice = inspect_microsite_notices(url, allow_ocr=allow_notice_ocr)
                _log_notice(label, notice)
                if notice.get("matched"):
                    baseline["_meta"]["schedules"][url] = {
                        "expected_release_date": notice.get("expected_release_date"),
                        "date_confidence": notice.get("date_confidence"),
                        "window_hint": notice.get("window_hint"),
                        "pdf_url": notice.get("pdf_url"),
                        "extraction_method": notice.get("extraction_method"),
                        "checked_at": now_iso,
                    }
            except Exception as e:
                print(f"[{label} notice] WARNING: {e}")
            try:
                for x in scan_microsite(url, yr):
                    sha = fetch_sha256(x["raw_url"]) if x["url"].lower().endswith(".pdf") else None
                    baseline[x["url"]] = {"title": x["title"], "first_seen": now_iso, "sha256": sha}
            except Exception as e:
                print(f"[{label}] WARNING: {e}")
        print(f"First run: recording {max(0, len(baseline) - 1)} SC-BAR item(s) silently.")
        if not dry_run:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    schedules = (existing.get("_meta") or {}).get("schedules") or {}
    best_sched = next(
        (v for v in schedules.values() if v.get("expected_release_date") and v.get("date_confidence") in ("high", "medium")),
        {},
    )
    gear_info = mode_for_pht(
        now_utc,
        best_sched.get("expected_release_date"),
        best_sched.get("date_confidence"),
    )
    gear = str(gear_info["gear"])
    passes = int(gear_info["passes"])
    sleep_sec = int(gear_info["sleep_between_sec"])

    now_epoch = int(now_utc.timestamp())
    last_cruise = int(((existing.get("_meta") or {}).get("last_cruise_epoch")) or 0)
    if gear.endswith("_15m") and not force_pass and (now_epoch - last_cruise) < 14 * 60:
        print(f"[{gear}] Skipping tick (elapsed {now_epoch - last_cruise}s < 840s).")
        return

    for idx in range(passes):
        pass_label = "A" if idx == 0 else "B"
        print(f"[{gear}] Pass {pass_label} @ {gear_info['pht_now']}")
        _run_single_pass(bar_year, shariah_year, allow_notice_ocr, existing, now_iso, dry_run)
        if idx + 1 < passes and sleep_sec > 0:
            time.sleep(sleep_sec)

    if gear.endswith("_15m"):
        existing.setdefault("_meta", {})["last_cruise_epoch"] = now_epoch

    if not dry_run:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
