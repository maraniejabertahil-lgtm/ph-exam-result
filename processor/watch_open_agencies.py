"""Watches official open government RSS feeds and exam pages (zero third parties, stdlib only):
- Supreme Court of the Philippines: Bar Examinations & Shari'ah Special Bar Examinations
- Philippine National Police Academy (PNPA): PNPACAT results & official Google Drive links

First run records existing items silently in data/open_agencies_seen.json so no old alerts are sent.
Subsequent runs send a Telegram alert whenever a new matching announcement appears.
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

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "open_agencies_seen.json"
UA = "Mozilla/5.0 (compatible; PHExamResultBot/1.0)"
TIMEOUT = 15

# Strict official exam keywords (avoids regular Supreme Court decisions & unrelated posts)
BAR_EXAM_RE = re.compile(
    r"\b(?:bar\s+exam(?:ination)?s?|bar\s+20\d\d|shari['\u2019]?ah\s+(?:special\s+)?bar|successful\s+examinees?|"
    r"bar\s+results?|passers?|topnotchers?|oath[\s-]*taking|bar\s+bulletin)\b",
    re.I,
)
BAR_SKIP_RE = re.compile(r"\b(?:dissenting\s+opinion|concurring\s+opinion|vs\.|v\.)\b", re.I)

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


def parse_rss(xml_text, agency, match_re, skip_re=None):
    items = []
    root = ET.fromstring(xml_text)
    for it in root.findall("./channel/item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        pub = (it.findtext("pubDate") or "").strip()
        if not title or not link:
            continue
        if skip_re and skip_re.search(title):
            continue
        if not match_re.search(title):
            continue
        items.append({
            "agency": agency,
            "title": title,
            "url": norm_url(link),
            "raw_url": link,
            "published": pub,
        })
    return items


def scan_bar_hub(url):
    """Scans sc.judiciary.gov.ph/bar-2026/ for newly added result/passer PDFs or Google Drive links."""
    items = []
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
        items.append({
            "agency": "SC-BAR",
            "title": (text or os.path.basename(urllib.parse.urlsplit(href).path))[:160],
            "url": norm_url(href),
            "raw_url": href,
            "published": "",
        })
    seen, out = set(), []
    for x in items:
        if x["url"] not in seen:
            seen.add(x["url"])
            out.append(x)
    return out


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
        print("Telegram credentials not set; printing message:\n" + text)
        return False
    data = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": "true",
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=data,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return 200 <= r.status < 300


def load_state():
    if not STATE_FILE.exists():
        return None
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_state(seen_dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps(seen_dict, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main():
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    bar_year = int(os.environ.get("BAR_YEAR", "2026"))
    sources_found = []

    checks = [
        ("SC-BAR RSS", lambda: parse_rss(fetch("https://sc.judiciary.gov.ph/feed/"), "SC-BAR", BAR_EXAM_RE, BAR_SKIP_RE)),
        (f"SC-BAR {bar_year} page", lambda: scan_bar_hub(f"https://sc.judiciary.gov.ph/bar-{bar_year}/")),
        ("PNPA RSS", lambda: parse_rss(fetch("https://pnpa.edu.ph/index.php/feed/"), "PNPA", PNPA_RE)),
    ]

    for label, fn in checks:
        try:
            got = fn()
            print(f"[{label}] {len(got)} matching item(s)")
            sources_found.extend(got)
        except Exception as e:
            print(f"[{label}] WARNING: {e}")

    existing = load_state()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if existing is None:
        baseline = {x["url"]: {"agency": x["agency"], "title": x["title"], "first_seen": now_iso} for x in sources_found}
        print(f"First run: recording {len(baseline)} existing item(s) silently.")
        if not dry_run:
            save_state(baseline)
        return

    new_items = [x for x in sources_found if x["url"] not in existing]
    if not new_items:
        print("No new announcements.")
        return

    print(f"Found {len(new_items)} NEW item(s)!")
    for x in new_items:
        docs = [] if x["url"].lower().endswith(".pdf") else extract_doc_links(x["raw_url"])
        lines = [
            f"NEW {x['agency']} ANNOUNCEMENT",
            x["title"],
            f"Source: {x['raw_url']}",
        ]
        if docs:
            lines.append("Attached links:")
            lines.extend(f"- {u}" for u in docs)
        msg = "\n".join(lines)
        if dry_run:
            print("--- DRY RUN ALERT ---\n" + msg)
        else:
            send_telegram(msg)
            existing[x["url"]] = {
                "agency": x["agency"],
                "title": x["title"],
                "first_seen": now_iso,
                "docs": docs,
            }

    if not dry_run:
        save_state(existing)


if __name__ == "__main__":
    main()
