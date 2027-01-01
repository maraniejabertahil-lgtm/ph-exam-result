"""Standalone Supreme Court Bar & Shari'ah Watcher (Smart Root-Word Classifier).

Primary sources (checked first, every pass):
  - https://sc.judiciary.gov.ph/bar-<bar_year>/
  - https://sc.judiciary.gov.ph/<shariah_year>-shariah-bar/

Fallback sources (checked only when a primary page fails or finds no results yet):
  - https://sc.judiciary.gov.ph/bar-matters/
  - https://sc.judiciary.gov.ph/feed/

Uses editable root-word rules from agencies/sc/sc_keywords.json (via sc_notice_reader.py)
and keeps lightweight HEAD fingerprints so multi-MB PDFs are only re-downloaded when changed.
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
from sc_notice_reader import (  # noqa: E402
    HEADERS as SC_HEADERS,
    classify_link,
    clean_before_anchor,
    clean_html_text,
    compile_rules,
    inspect_microsite_notices,
    pick_best_gear,
)

STATE_FILE = ROOT / "data" / "sc_bar_seen.json"
TIMEOUT = 15
BAR_MATTERS_URL = "https://sc.judiciary.gov.ph/bar-matters/"
SC_FEED_URL = "https://sc.judiciary.gov.ph/feed/"
MAX_HUB_HOPS = 6


def norm_url(url: str) -> str:
    p = urllib.parse.urlsplit(url.strip())
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    qs = urllib.parse.parse_qs(p.query)
    keep = [(k, qs[k][0]) for k in ("p", "id", "page_id") if k in qs and qs[k]]
    path = re.sub(r"^/index\.php(?=/)", "", p.path, flags=re.I).rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower() or "https", host, path, urllib.parse.urlencode(keep), ""))


def _is_sc_html_hub(url: str) -> bool:
    p = urllib.parse.urlsplit(url)
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host != "sc.judiciary.gov.ph":
        return False
    return not bool(re.search(r"\.pdf(?:\?|$)", url, re.I))


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=SC_HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode("utf-8", errors="replace")


def fetch_head_sig(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers=SC_HEADERS, method="HEAD")
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            etag = (r.headers.get("ETag") or "").strip()
            lm = (r.headers.get("Last-Modified") or "").strip()
            cl = (r.headers.get("Content-Length") or "").strip()
            if etag or lm or cl:
                return f"{etag}|{lm}|{cl}"
    except Exception:
        pass
    return None


def fetch_sha256(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers=SC_HEADERS)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = r.read()
        if data[:5] != b"%PDF-":
            return None
        return hashlib.sha256(data).hexdigest()
    except Exception:
        return None


def scan_page(url: str, compiled: dict) -> list[dict]:
    items, seen = [], set()
    page_html = fetch(url)
    base_norm = norm_url(url)
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', page_html, re.I):
        raw_href = html.unescape(m.group(1).strip())
        if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        href = urllib.parse.urljoin(url, raw_href)
        u = norm_url(href)
        if u in seen or u == base_norm:
            continue
        anchor = clean_html_text(m.group(2))
        before = clean_before_anchor(page_html, m.start())
        kind = classify_link(anchor, before, href, compiled)
        if kind not in ("passers_pdf", "passers_html", "topnotchers", "notice_release", "results_hub"):
            continue
        seen.add(u)
        title = (anchor if anchor and anchor.lower() not in compiled["generic_buttons"] else before) or Path(urllib.parse.urlsplit(href).path).name
        items.append({"kind": kind, "title": title[:160], "url": u, "raw_url": href})
    return items


def _follow_results_hubs(
    label: str,
    primary_url: str,
    got: list[dict],
    compiled: dict,
    *,
    dry_run: bool = False,
) -> list[dict]:
    """Follow HTML results_hub pages 1 hop to catch nested PDFs (e.g. Bar Bulletin -> Advisory/Top 20)."""
    extra: list[dict] = []
    visited: set[str] = {norm_url(primary_url)}
    hub_count = 0
    for g in got:
        if g.get("kind") != "results_hub":
            continue
        if hub_count >= MAX_HUB_HOPS:
            break
        hub_url = g["raw_url"]
        hub_norm = g["url"]
        if hub_norm in visited or not _is_sc_html_hub(hub_url):
            continue
        visited.add(hub_norm)
        hub_count += 1
        try:
            hub_got = [h for h in scan_page(hub_url, compiled) if h["kind"] != "results_hub"]
            hub_by_kind: dict[str, int] = {}
            for h in hub_got:
                hub_by_kind[h["kind"]] = hub_by_kind.get(h["kind"], 0) + 1
            print(f"[{label} hub] {len(hub_got)} item(s) from {hub_url}: {hub_by_kind}")
            if dry_run:
                for h in hub_got[:8]:
                    print(f"      - [{h['kind']}] {h['title'][:75]} -> {h['raw_url']}")
            extra.extend(hub_got)
        except Exception as e:
            print(f"[{label} hub] WARNING ({hub_url}): {e}")
    return extra


def parse_rss_fallback(compiled: dict) -> list[dict]:
    items, seen = [], set()
    root = ET.fromstring(fetch(SC_FEED_URL))
    for it in root.findall("./channel/item"):
        title = clean_html_text(it.findtext("title") or "")
        link = (it.findtext("link") or "").strip()
        if not title or not link:
            continue
        kind = classify_link(title, "", link, compiled)
        if kind not in ("passers_pdf", "passers_html", "topnotchers", "notice_release", "results_hub"):
            continue
        u = norm_url(link)
        if u in seen:
            continue
        seen.add(u)
        items.append({"kind": kind, "title": title[:160], "url": u, "raw_url": link})
    return items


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


def _run_single_pass(
    bar_year: int,
    shariah_year: int,
    allow_notice_ocr: bool,
    existing: dict,
    now_iso: str,
    dry_run: bool,
    compiled: dict,
) -> bool:
    changed = False
    microsites = [
        (f"SC-BAR {bar_year}", f"https://sc.judiciary.gov.ph/bar-{bar_year}/"),
        (f"SC-SHARIAH {shariah_year}", f"https://sc.judiciary.gov.ph/{shariah_year}-shariah-bar/"),
    ]
    meta = existing.setdefault("_meta", {})
    schedules = meta.setdefault("schedules", {})

    items: list[dict] = []
    primary_failed = False
    has_passer_hit = False

    # 1. PRIMARY sources first (with 1-hop results_hub follow-up)
    for label, url in microsites:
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

        try:
            got = scan_page(url, compiled)
            by_kind: dict[str, int] = {}
            for g in got:
                by_kind[g["kind"]] = by_kind.get(g["kind"], 0) + 1
                if g["kind"] in ("passers_pdf", "passers_html"):
                    has_passer_hit = True
            print(f"[{label}] {len(got)} classified item(s): {by_kind}")
            if dry_run:
                for g in got[:8]:
                    print(f"   - [{g['kind']}] {g['title'][:75]} -> {g['raw_url']}")
            items.extend(got)

            hub_extra = _follow_results_hubs(label, url, got, compiled, dry_run=dry_run)
            for h in hub_extra:
                if h["kind"] in ("passers_pdf", "passers_html"):
                    has_passer_hit = True
            items.extend(hub_extra)
        except Exception as e:
            primary_failed = True
            print(f"[{label}] WARNING: {e}")

    # 2. FALLBACK sources only if a primary page failed or found no passers link yet
    if primary_failed or not has_passer_hit:
        for fb_label, fb_fn in [
            ("FALLBACK bar-matters", lambda: scan_page(BAR_MATTERS_URL, compiled)),
            ("FALLBACK RSS", lambda: parse_rss_fallback(compiled)),
        ]:
            try:
                got = fb_fn()
                print(f"[{fb_label}] {len(got)} classified item(s)")
                items.extend(got)
            except Exception as e:
                print(f"[{fb_label}] WARNING: {e}")

    seen_urls: set[str] = set()
    for x in items:
        u = x["url"]
        if u in seen_urls:
            continue
        seen_urls.add(u)
        is_pdf = bool(re.search(r"\.pdf(?:\?|$)", u, re.I))
        prev = existing.get(u)
        is_new = prev is None
        head_sig = fetch_head_sig(x["raw_url"]) if is_pdf else None
        prev_sig = (prev or {}).get("http_sig")
        sig_changed = bool(is_pdf and prev and head_sig and prev_sig and head_sig != prev_sig)
        pdf_hash = fetch_sha256(x["raw_url"]) if (is_pdf and (is_new or sig_changed)) else None
        hash_changed = bool(pdf_hash and prev and prev.get("sha256") and prev.get("sha256") != pdf_hash)

        if not is_new and not hash_changed:
            if is_pdf and head_sig and not prev_sig and not dry_run:
                prev["http_sig"] = head_sig
                changed = True
            continue

        changed = True
        tag = f"NEW SC [{x['kind'].upper()}]" if is_new else f"UPDATED SC PDF [{x['kind'].upper()}]"
        lines = [tag, x["title"], f"Source: {x['raw_url']}"]
        if pdf_hash:
            lines.append(f"SHA256: {pdf_hash[:16]}...")
        msg = "\n".join(lines)
        if dry_run:
            print("--- DRY RUN ALERT ---\n" + msg)
        else:
            send_telegram(msg)
            existing[u] = {
                "kind": x["kind"],
                "title": x["title"],
                "first_seen": (prev or {}).get("first_seen", now_iso),
                "last_seen": now_iso,
                "http_sig": head_sig or prev_sig,
                "sha256": pdf_hash or (prev or {}).get("sha256"),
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
    compiled = compile_rules()

    existing = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else None
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    if existing is None:
        baseline: dict = {"_meta": {"last_cruise_epoch": int(now_utc.timestamp()), "schedules": {}}}
        for label, url in [
            (f"SC-BAR {bar_year}", f"https://sc.judiciary.gov.ph/bar-{bar_year}/"),
            (f"SC-SHARIAH {shariah_year}", f"https://sc.judiciary.gov.ph/{shariah_year}-shariah-bar/"),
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
                got = scan_page(url, compiled)
                hub_extra = _follow_results_hubs(label, url, got, compiled, dry_run=dry_run)
                for x in [*got, *hub_extra]:
                    if x["url"] in baseline:
                        continue
                    is_pdf = bool(re.search(r"\.pdf(?:\?|$)", x["url"], re.I))
                    head_sig = fetch_head_sig(x["raw_url"]) if is_pdf else None
                    sha = fetch_sha256(x["raw_url"]) if is_pdf else None
                    baseline[x["url"]] = {
                        "kind": x["kind"],
                        "title": x["title"],
                        "first_seen": now_iso,
                        "http_sig": head_sig,
                        "sha256": sha,
                    }
            except Exception as e:
                print(f"[{label}] WARNING: {e}")
        print(f"First run: recording {max(0, len(baseline) - 1)} SC-BAR item(s) silently.")
        if not dry_run:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    schedules = (existing.get("_meta") or {}).get("schedules") or {}
    gear_info = pick_best_gear(now_utc, schedules)
    gear = str(gear_info["gear"])
    passes = int(gear_info["passes"])
    sleep_sec = int(gear_info["sleep_between_sec"])
    now_epoch = int(now_utc.timestamp())
    last_cruise = int(((existing.get("_meta") or {}).get("last_cruise_epoch")) or 0)

    if gear == "cruise_15m" and not dry_run and not force_pass and (now_epoch - last_cruise) < 14 * 60:
        print(f"[{gear}] Skipping tick (elapsed {now_epoch - last_cruise}s < 840s).")
        return

    for idx in range(passes):
        pass_label = "A" if idx == 0 else "B"
        print(f"[{gear}] Pass {pass_label} @ {gear_info['pht_now']}")
        _run_single_pass(bar_year, shariah_year, allow_notice_ocr, existing, now_iso, dry_run, compiled)
        if idx + 1 < passes and sleep_sec > 0:
            time.sleep(sleep_sec)

    if gear == "cruise_15m":
        existing.setdefault("_meta", {})["last_cruise_epoch"] = now_epoch

    if not dry_run:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
