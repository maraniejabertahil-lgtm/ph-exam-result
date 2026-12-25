"""Standalone watcher for Civil Service Commission (CSC) official pages.

- Checks www.csc.gov.ph homepage for new Examination Advisory links.
- Optionally checks exam.csc.gov.ph portal (Playwright) for new passers/list entries.
- Respects plug-in / plug-out switch: config.json "agencies.csc" or ENABLE_CSC=false.
- Saves its own state in data/csc_portal_seen.json (zero conflict with other agencies).
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "processor"))
from agency_switch import is_enabled

STATE_FILE = ROOT / "data" / "csc_portal_seen.json"
UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 20

ADV_RE = re.compile(
    r"\b(?:exam(?:ination)?\s+advisory|cse[\s-]*ppt|csdex|comex|list\s+of\s+passers|ocsergs|"
    r"civil\s+service\s+exam|career\s+service|release\s+of\s+results?)\b",
    re.I,
)


def norm_url(url):
    p = urllib.parse.urlsplit(url.strip())
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"^/index\.php(?=/)", "", p.path, flags=re.I).rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower() or "https", host, path, "", ""))


def check_csc_homepage():
    req = urllib.request.Request("https://www.csc.gov.ph/", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        body = r.read().decode("utf-8", errors="replace")
    found, seen = [], set()
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', body, re.I):
        href = urllib.parse.urljoin("https://www.csc.gov.ph/", m.group(1).strip())
        text = re.sub(r"<[^>]+>", " ", m.group(2))
        text = html.unescape(re.sub(r"\s+", " ", text)).strip()
        if not text or not ADV_RE.search(f"{text} {href}"):
            continue
        u = norm_url(href)
        if u in seen:
            continue
        seen.add(u)
        found.append({"source": "csc.gov.ph", "title": text[:160], "url": u, "raw_url": href})
    return found


def check_exam_portal():
    """Reads exam.csc.gov.ph table rows using Playwright. Gracefully skips if blocked."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[CSC portal] Playwright not installed; skipping exam.csc.gov.ph.")
        return []
    found = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(user_agent=UA)
            resp = page.goto("https://exam.csc.gov.ph/", wait_until="domcontentloaded", timeout=30000)
            if not resp or resp.status >= 400:
                print(f"[CSC portal] exam.csc.gov.ph returned HTTP {resp.status if resp else 'none'}; skipping cleanly.")
                return []
            page.wait_for_timeout(3000)
            rows = page.evaluate(
                """() => Array.from(document.querySelectorAll('table tbody tr'))
                    .slice(0, 25)
                    .map(tr => tr.innerText.replace(/\\s+/g, ' ').trim())
                    .filter(Boolean)"""
            )
            for row in rows:
                if len(row) < 6:
                    continue
                key = "csc-portal:" + re.sub(r"[^a-z0-9]+", "-", row.lower()).strip("-")[:100]
                found.append({
                    "source": "exam.csc.gov.ph",
                    "title": row[:180],
                    "url": key,
                    "raw_url": "https://exam.csc.gov.ph/",
                })
        finally:
            browser.close()
    return found


def send_telegram(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram credentials not set:\n" + text)
        return False
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return 200 <= r.status < 300


def main():
    if not is_enabled("csc"):
        return
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    use_portal = os.environ.get("CSC_CHECK_PORTAL", "true").lower() == "true"
    items = []
    try:
        got = check_csc_homepage()
        print(f"[CSC home] {len(got)} matching item(s)")
        items.extend(got)
    except Exception as e:
        print(f"[CSC home] WARNING: {e}")
    if use_portal:
        try:
            got = check_exam_portal()
            print(f"[CSC portal] {len(got)} row(s)")
            items.extend(got)
        except Exception as e:
            print(f"[CSC portal] WARNING: {e}")

    existing = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else None
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if existing is None:
        baseline = {x["url"]: {"source": x["source"], "title": x["title"], "first_seen": now_iso} for x in items}
        print(f"First run: recording {len(baseline)} CSC item(s) silently.")
        if not dry_run:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    new_items = [x for x in items if x["url"] not in existing]
    if not new_items:
        print("No new CSC items.")
        return

    for x in new_items:
        msg = f"NEW CSC ANNOUNCEMENT ({x['source']})\n{x['title']}\nSource: {x['raw_url']}"
        if dry_run:
            print("--- DRY RUN ALERT ---\n" + msg)
        else:
            send_telegram(msg)
            existing[x["url"]] = {"source": x["source"], "title": x["title"], "first_seen": now_iso}

    if not dry_run:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
