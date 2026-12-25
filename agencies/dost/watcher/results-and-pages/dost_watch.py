"""Standalone watcher for DOST-SEI official scholarship exam pages.

- Monitors science-scholarships.ph and sei.dost.gov.ph (Playwright renders JS content).
- Respects plug-in / plug-out switch: config.json "agencies.dost" or ENABLE_DOST=false.
- Saves its own state in data/dost_seen.json (zero conflict with other agencies).
"""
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

STATE_FILE = ROOT / "data" / "dost_seen.json"
UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 20

TARGETS = [
    ("science-scholarships.ph", "https://science-scholarships.ph/"),
    ("sei.dost.gov.ph", "https://sei.dost.gov.ph/"),
]
DOST_RE = re.compile(
    r"\b(?:qualifier(?:s)?|result(?:s)?|passer(?:s)?|jlss|undergraduate|scholarship|list\s+of|exam(?:ination)?|announcement)\b",
    re.I,
)


def norm_url(url):
    p = urllib.parse.urlsplit(url.strip())
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"^/index\.php(?=/)", "", p.path, flags=re.I).rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower() or "https", host, path, "", ""))


def scan_site(label, url):
    from playwright.sync_api import sync_playwright
    found, seen = [], set()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(user_agent=UA)
            resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if not resp or resp.status >= 400:
                print(f"[DOST {label}] HTTP {resp.status if resp else 'none'}; skipping.")
                return []
            page.wait_for_timeout(4000)
            links = page.evaluate(
                """() => Array.from(document.querySelectorAll('a[href]'))
                    .map(a => ({ text: (a.innerText || '').replace(/\\s+/g, ' ').trim(), href: a.href }))
                    .filter(x => x.text.length >= 6 && x.href)"""
            )
            for ln in links:
                text = ln["text"]
                href = ln["href"]
                if not DOST_RE.search(f"{text} {href}"):
                    continue
                if re.search(r"(facebook|twitter|youtube|instagram|mailto:|javascript:|#$)", href, re.I):
                    continue
                key = norm_url(href) if href.startswith("http") else f"{label}:{text.lower()[:80]}"
                if key in seen:
                    continue
                seen.add(key)
                found.append({"source": label, "title": text[:180], "url": key, "raw_url": href})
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
    if not is_enabled("dost"):
        return
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    items = []
    for label, url in TARGETS:
        try:
            got = scan_site(label, url)
            print(f"[DOST {label}] {len(got)} matching link(s)")
            items.extend(got)
        except Exception as e:
            print(f"[DOST {label}] WARNING: {e}")

    existing = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else None
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if existing is None:
        baseline = {x["url"]: {"source": x["source"], "title": x["title"], "first_seen": now_iso} for x in items}
        print(f"First run: recording {len(baseline)} DOST item(s) silently.")
        if not dry_run:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    new_items = [x for x in items if x["url"] not in existing]
    if not new_items:
        print("No new DOST items.")
        return

    for x in new_items:
        msg = f"NEW DOST-SEI ANNOUNCEMENT ({x['source']})\n{x['title']}\nSource: {x['raw_url']}"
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
