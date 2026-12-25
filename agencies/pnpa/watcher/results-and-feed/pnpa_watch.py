"""Standalone watcher for Philippine National Police Academy (PNPA).

- Monitors pnpa.edu.ph/index.php/feed/ (stdlib only, zero third parties).
- Extracts official Google Drive folder / PDF links directly from each new post.
- Respects plug-in / plug-out switch: config.json "agencies.pnpa" or ENABLE_PNPA=false.
- Saves its own state in data/pnpa_seen.json (zero conflict with other agencies).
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

STATE_FILE = ROOT / "data" / "pnpa_seen.json"
UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 15

PNPA_RE = re.compile(
    r"\b(?:pnpacat|results?\s+(?:are|is)\s+out|list\s+of\s+(?:passers|successful|qualified)|examinees?|admission\s+test)\b",
    re.I,
)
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
    root = ET.fromstring(fetch("https://pnpa.edu.ph/index.php/feed/"))
    for it in root.findall("./channel/item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        if not title or not link or not PNPA_RE.search(title):
            continue
        items.append({"title": title, "url": norm_url(link), "raw_url": link})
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
    if not is_enabled("pnpa"):
        return
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    try:
        items = parse_rss()
        print(f"[PNPA RSS] {len(items)} matching item(s)")
    except Exception as e:
        print(f"[PNPA RSS] WARNING: {e}")
        return

    existing = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else None
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if existing is None:
        baseline = {x["url"]: {"title": x["title"], "first_seen": now_iso} for x in items}
        print(f"First run: recording {len(baseline)} PNPA item(s) silently.")
        if not dry_run:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    new_items = [x for x in items if x["url"] not in existing]
    if not new_items:
        print("No new PNPA items.")
        return

    for x in new_items:
        docs = extract_doc_links(x["raw_url"])
        lines = ["NEW PNPA ANNOUNCEMENT", x["title"], f"Source: {x['raw_url']}"]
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
