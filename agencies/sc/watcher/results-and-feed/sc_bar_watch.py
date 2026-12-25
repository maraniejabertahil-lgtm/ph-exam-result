"""Standalone watcher for Supreme Court Bar & Shari'ah Special Bar Examinations.

- Monitors sc.judiciary.gov.ph/feed/ and sc.judiciary.gov.ph/bar-<year>/ (stdlib only, zero third parties).
- Respects plug-in / plug-out switch: config.json "agencies.sc_bar" or ENABLE_SC_BAR=false.
- Saves its own state in data/sc_bar_seen.json (zero conflict with other agencies).
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "processor"))
from agency_switch import is_enabled

STATE_FILE = ROOT / "data" / "sc_bar_seen.json"
UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 15

BAR_EXAM_RE = re.compile(
    r"\b(?:bar\s+exam(?:ination)?s?|bar\s+20\d\d|shari['\u2019]?ah\s+(?:special\s+)?bar|successful\s+examinees?|"
    r"bar\s+results?|passers?|topnotchers?|oath[\s-]*taking|bar\s+bulletin)\b",
    re.I,
)
BAR_SKIP_RE = re.compile(r"\b(?:dissenting\s+opinion|concurring\s+opinion|vs\.|v\.)\b", re.I)
LINK_RE = re.compile(
    r'href=["\'](https?://(?:drive\.google\.com|docs\.google\.com|[^"\']+\.pdf)[^"\']*)["\']',
    re.I,
)


def norm_url(url):
    p = urllib.parse.urlsplit(url.strip())
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"^/index\.php(?=/)", "", p.path, flags=re.I).rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower() or "https", host, path, "", ""))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode("utf-8", errors="replace")


def parse_rss():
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


def scan_bar_hub(bar_year):
    url = f"https://sc.judiciary.gov.ph/bar-{bar_year}/"
    items, seen = [], set()
    page_html = fetch(url)
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', page_html, re.I):
        href = urllib.parse.urljoin(url, m.group(1).strip())
        text = re.sub(r"<[^>]+>", " ", m.group(2))
        text = html.unescape(re.sub(r"\s+", " ", text)).strip()
        low = f"{text} {href}".lower()
        if not re.search(r"(result|passer|successful|roll|topnotch|drive\.google|\.pdf)", low):
            continue
        if not re.search(r"(bar|shari|passer|result|successful|topnotch|2026|2027)", low):
            continue
        if re.search(r"(access-to-information|saln_request|honor-code|liability-waiver|duties\.pdf)", low):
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


def extract_doc_links(page_url):
    try:
        body = fetch(page_url)
    except Exception:
        return []
    found, seen = [], set()
    for m in LINK_RE.finditer(body):
        u = html.unescape(m.group(1))
        if u not in seen:
            seen.add(u)
            found.append(u)
    return found[:8]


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
    if not is_enabled("sc_bar"):
        return
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    bar_year = int(os.environ.get("BAR_YEAR", "2026"))
    items = []
    for label, fn in [("SC-BAR RSS", parse_rss), (f"SC-BAR {bar_year} page", lambda: scan_bar_hub(bar_year))]:
        try:
            got = fn()
            print(f"[{label}] {len(got)} matching item(s)")
            items.extend(got)
        except Exception as e:
            print(f"[{label}] WARNING: {e}")

    existing = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else None
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if existing is None:
        baseline = {x["url"]: {"title": x["title"], "first_seen": now_iso} for x in items}
        print(f"First run: recording {len(baseline)} SC-BAR item(s) silently.")
        if not dry_run:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    new_items = [x for x in items if x["url"] not in existing]
    if not new_items:
        print("No new Bar/Shari'ah items.")
        return

    for x in new_items:
        docs = [] if x["url"].lower().endswith(".pdf") else extract_doc_links(x["raw_url"])
        lines = ["NEW BAR / SHARI'AH ANNOUNCEMENT", x["title"], f"Source: {x['raw_url']}"]
        if docs:
            lines.append("Attached links:")
            lines.extend(f"- {u}" for u in docs)
        msg = "\n".join(lines)
        if dry_run:
            print("--- DRY RUN ALERT ---\n" + msg)
        else:
            send_telegram(msg)
            existing[x["url"]] = {"title": x["title"], "first_seen": now_iso, "docs": docs}

    if not dry_run:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
