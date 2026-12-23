"""Standalone NAPOLCOM Prototype A2 (Camoufox stealth Firefox + switches/sockets).
Zero repo dependencies, zero CSC files touched.
Delete this file and .github/workflows/napo-proto-a2.yml anytime to unplug.
"""
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path(os.environ.get("OUT_DIR", "/tmp/napo-proto-a2-out"))
REPO_ROOT = Path(os.environ.get("REPO_ROOT", os.getcwd()))
ENABLED = os.environ.get("ENABLED", "true").strip().lower() != "false"
MODE = os.environ.get("PROTO_MODE", "recon").strip().lower()
TARGET_URL = os.environ.get("TARGET_URL", "https://www.napolcom.gov.ph/").strip()
EXAM_CYCLE = os.environ.get("EXAM_CYCLE", "").strip()
CATEGORIES = [s.strip() for s in os.environ.get("CATEGORIES", "").split(",") if s.strip()]
FOLLOW_LINKS = os.environ.get("FOLLOW_LINKS", "false").strip().lower() == "true"
MAX_PAGES = max(1, min(30, int(os.environ.get("MAX_PAGES", "5") or "5")))
SAVE_SCREENSHOT = os.environ.get("SAVE_SCREENSHOT", "true").strip().lower() == "true"
PROXY_URL = os.environ.get("PROXY_URL", "").strip()
CHALLENGE_WAIT_SECS = max(10, int(os.environ.get("CHALLENGE_WAIT_SECS", "35") or "35"))
DELAY_SECS = max(0.5, float(os.environ.get("DELAY_SECS", "1.5") or "1.5"))

ALLOWED_HOST_RE = re.compile(r"^https://(?:www\.)?napolcom\.gov\.ph(?:/|$)", re.I)
EXAMINEE_NO_RE = re.compile(r"\b(\d{2}-\d{2}-\d{5,8})\b")
EXAM_CATEGORIES = [
    ("PNP Entrance", re.compile(r"\b(?:pnp\s+entrance|pnpe|entrance\s+exam(?:ination)?)\b", re.I)),
    ("Police Officer 1st Class", re.compile(r"\b(?:po\s*1(?:st)?|police\s+officer\s+1st\s+class|1st\s+class)\b", re.I)),
    ("Police Officer 2nd Class", re.compile(r"\b(?:po\s*2(?:nd)?|police\s+officer\s+2nd\s+class|2nd\s+class)\b", re.I)),
    ("Police Officer 3rd Class", re.compile(r"\b(?:po\s*3(?:rd)?|police\s+officer\s+3rd\s+class|3rd\s+class)\b", re.I)),
    ("Police Officer 4th Class", re.compile(r"\b(?:po\s*4(?:th)?|police\s+officer\s+4th\s+class|4th\s+class)\b", re.I)),
    ("PESE", re.compile(r"\b(?:pese|police\s+executive\s+service\s+eligibility)\b", re.I)),
    ("Special Examination", re.compile(r"\bspecial\s+exam(?:ination)?\b", re.I)),
]
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"

OUT_DIR.mkdir(parents=True, exist_ok=True)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(name, payload):
    (OUT_DIR / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def norm_text(val):
    return re.sub(r"\s+", " ", html_lib.unescape(str(val or ""))).strip()


# --- SWITCH SOCKET (matches processor/agency_switch.py) ---
def resolve_switch():
    if not ENABLED:
        return False, "input.enabled=false"
    env_val = os.environ.get("ENABLE_NAPOLCOM", "").strip().lower()
    if env_val in ("false", "0", "no", "off"):
        return False, f"ENABLE_NAPOLCOM={env_val}"
    if env_val in ("true", "1", "yes", "on"):
        return True, f"ENABLE_NAPOLCOM={env_val}"
    cfg_path = REPO_ROOT / "config.json"
    if cfg_path.exists():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            agencies = cfg.get("agencies")
            if isinstance(agencies, dict) and "napolcom" in agencies:
                on = bool(agencies["napolcom"])
                return on, f"config.json:agencies.napolcom={on}"
        except Exception:
            pass
    return True, "default_on"


def parse_proxy(raw_url):
    if not raw_url:
        return None
    p = urllib.parse.urlsplit(raw_url)
    if not p.scheme or not p.hostname:
        return {"server": raw_url}
    hostport = f"{p.hostname}:{p.port}" if p.port else p.hostname
    cfg = {"server": f"{p.scheme}://{hostport}"}
    if p.username:
        cfg["username"] = urllib.parse.unquote(p.username)
    if p.password:
        cfg["password"] = urllib.parse.unquote(p.password)
    return cfg


def inspect_challenge(status, title, body):
    blob = f"{title} {str(body or '')[:2500]}".lower()
    if (
        "attention required! | cloudflare" in blob
        or "sorry, you have been blocked" in blob
        or "access denied |" in blob
    ):
        return "hard_block", False, "cloudflare_hard_block"
    if (
        "just a moment..." in blob
        or "/cdn-cgi/challenge-platform/" in blob
        or "cf-mitigated" in blob
        or "checking your browser" in blob
        or "enable javascript and cookies to continue" in blob
    ):
        return "managed_challenge", True, "cloudflare_managed_challenge"
    if status in (403, 429, 503):
        return "http_restricted", False, f"http_{status}"
    return "clear", False, "ok"


def detect_category(text):
    t = norm_text(text)
    for label, regex in EXAM_CATEGORIES:
        if regex.search(t):
            return label
    return "PNP Entrance"


def detect_cycle(text):
    t = norm_text(text)
    m1 = re.search(rf"\b({MONTHS})\s+(\d{{1,2}}),?\s+(20\d{{2}})\b", t, re.I)
    if m1:
        return f"{m1.group(1).title()} {int(m1.group(2))}, {m1.group(3)}"
    m2 = re.search(rf"\b(\d{{1,2}})\s+({MONTHS})\s+(20\d{{2}})\b", t, re.I)
    if m2:
        return f"{m2.group(2).title()} {int(m2.group(1))}, {m2.group(3)}"
    return ""


def strip_html_lines(raw_html):
    cleaned = re.sub(r"<script[\s\S]*?</script>", "\n", raw_html, flags=re.I)
    cleaned = re.sub(r"<style[\s\S]*?</style>", "\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<!--[\s\S]*?-->", "\n", cleaned)

    def row_to_pipe(m):
        cells = [
            norm_text(re.sub(r"<[^>]+>", " ", c))
            for c in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", m.group(1), flags=re.I)
        ]
        return ("\n" + " | ".join(cells) + "\n") if cells else "\n"

    cleaned = re.sub(r"<tr[^>]*>([\s\S]*?)</tr>", row_to_pipe, cleaned, flags=re.I)
    cleaned = re.sub(r"<(?:br|/p|/div|/li|/h[1-6]|/tr)\s*/?>", "\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return [norm_text(ln) for ln in cleaned.splitlines() if norm_text(ln)]


def extract_links(raw_html, base_url):
    links, seen = [], set()
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', raw_html, re.I):
        raw_href = norm_text(m.group(1))
        if not raw_href or re.match(r"^(?:#|javascript:|mailto:|tel:)", raw_href, re.I):
            continue
        url = urllib.parse.urljoin(base_url, raw_href)
        text = norm_text(re.sub(r"<[^>]+>", " ", m.group(2)))
        key = f"{url}|{text.lower()}"
        if key in seen:
            continue
        seen.add(key)
        combo = f"{text} {url}"
        is_result = bool(re.search(r"\b(?:list\s+of\s+passers|successful\s+examinees?|exam(?:ination)?\s+results?|top\s*20|pnp\s+entrance|promotional|po\s*[1-4]|pese)\b", combo, re.I))
        is_excluded = bool(re.search(r"\b(?:oleass|application\s+schedul|filing\s+period|room\s+assignment|notice\s+of\s+admission|memorandum\s+circular|bac\b|bid\b|career)\b", combo, re.I))
        is_pdf = bool(re.search(r"\.pdf(?:\?|$)", url, re.I))
        kind = "other"
        if is_result and not is_excluded:
            kind = "top20" if re.search(r"\btop\s*20\b", combo, re.I) else ("pdf_result" if is_pdf else "passer_list")
        elif is_excluded:
            kind = "advisory_non_result"
        links.append({
            "text": text or url,
            "url": url,
            "kind": kind,
            "isResultCandidate": is_result and not is_excluded,
            "categoryHint": detect_category(combo),
            "isPdf": is_pdf,
        })
    return links


def clean_name(raw):
    s = norm_text(raw)
    s = re.sub(r"^[\s—–\-:|•·]+", "", s)
    s = re.sub(r"[\s—–\-:|•·]+$", "", s)
    s = re.sub(r"\s+\d{2}\.\d{1,2}\s*%?$", "", s)
    return s.strip()


def parse_passers(raw_html):
    lines = strip_html_lines(raw_html)
    title_m = re.search(r"<title[^>]*>([\s\S]*?)</title>", raw_html, re.I)
    heading_m = re.search(r"<h[12][^>]*>([\s\S]*?)</h[12]>", raw_html, re.I)
    title = norm_text(re.sub(r"<[^>]+>", " ", title_m.group(1))) if title_m else ""
    heading = norm_text(re.sub(r"<[^>]+>", " ", heading_m.group(1))) if heading_m else (lines[0] if lines else "")
    cycle = EXAM_CYCLE or detect_cycle(f"{heading} {title} " + " ".join(lines[:12]))
    active_cat = CATEGORIES[0] if len(CATEGORIES) == 1 else detect_category(f"{heading} {title} " + " ".join(lines[:8]))
    in_top20 = bool(re.search(r"\btop\s*20\b", f"{heading} {title}", re.I))

    top20, passers, seen_nos = [], [], set()
    for line in lines:
        if re.match(r"^(?:rank|no\.?|seq\.?)\s*\|\s*(?:examinee|name)", line, re.I):
            continue
        if re.match(r"^(?:examinee\s*(?:no|number)\.?)\s*\|?\s*(?:name|full\s*name)", line, re.I):
            continue
        if re.search(r"\btop\s*20\b", line, re.I) and len(line) < 120:
            in_top20 = True
            continue
        if re.search(r"\b(?:alphabetical\s+list|list\s+of\s+passers|successful\s+examinees?)\b", line, re.I) and len(line) < 140:
            in_top20 = False
            for label, rx in EXAM_CATEGORIES:
                if rx.search(line):
                    active_cat = label
                    break
            continue

        rating_m = re.search(r"(\d{2}\.\d{1,2})\s*%", line)
        ex_m = EXAMINEE_NO_RE.search(line)

        if rating_m and (in_top20 or re.match(r"^\d{1,2}\s*[.|)\-—]", line)):
            rank_m = re.match(r"^\s*(\d{1,2})\b", line)
            rank = int(rank_m.group(1)) if rank_m else len(top20) + 1
            nm = re.sub(r"^\s*\d{1,2}\s*[.|)\-—:]?\s*", "", line)
            nm = EXAMINEE_NO_RE.sub("", nm)
            nm = re.sub(r"(\d{2}\.\d{1,2})\s*%", "", nm).replace("|", " ")
            full_name = clean_name(nm).upper()
            if len(full_name) >= 4 and 1 <= rank <= 20:
                top20.append({"rank": rank, "examineeNo": ex_m.group(1) if ex_m else "", "fullName": full_name, "rating": f"{rating_m.group(1)}%", "category": active_cat})
                continue

        if ex_m:
            ex_no = ex_m.group(1)
            nm = EXAMINEE_NO_RE.sub("", line).replace("|", " ")
            nm = re.sub(r"^\s*\d{1,5}\s*[.)]\s*", "", nm)
            full_name = clean_name(nm).upper()
            if len(full_name) >= 3 and re.search(r"[A-Z]{2,}", full_name) and ex_no not in seen_nos:
                seen_nos.add(ex_no)
                passers.append({"seq": len(passers) + 1, "examineeNo": ex_no, "fullName": full_name, "category": active_cat, "rating": f"{rating_m.group(1)}%" if rating_m else ""})
            continue

        pipe_m = re.match(r"^\d{1,5}\s*\|\s*([A-ZÑÉÁÍÓÚÜ][A-ZÑÉÁÍÓÚÜ'\-.\s]+,\s*[A-ZÑÉÁÍÓÚÜ'\-.\s]+)(?:\s*\|\s*(\d{2}\.\d{1,2}\s*%?))?$", line, re.I)
        if pipe_m:
            rt = norm_text(pipe_m.group(2)).rstrip("%") + "%" if pipe_m.group(2) else ""
            passers.append({"seq": len(passers) + 1, "examineeNo": "", "fullName": clean_name(pipe_m.group(1)).upper(), "category": active_cat, "rating": rt})

    return {"title": title, "heading": heading, "examCycle": cycle, "top20": top20, "passers": passers}


def wait_for_clear(page, init_status):
    start = time.time()
    status = init_status
    last_title, last_html, last_state, last_reason = "", "", "unknown", "init"
    while (time.time() - start) < CHALLENGE_WAIT_SECS:
        try:
            last_title = page.title() or ""
            last_html = page.content() or ""
        except Exception as exc:
            last_title, last_reason = "", f"eval_wait:{exc}"
            time.sleep(2)
            continue

        last_state, waitable, last_reason = inspect_challenge(status, last_title, last_html)
        cookies = []
        try:
            cookies = page.context.cookies()
        except Exception:
            pass
        has_cf = any(c.get("name") == "cf_clearance" for c in cookies)
        elapsed = round(time.time() - start, 1)
        print(f"[napo-a2] t={elapsed}s status={status} state={last_state} cf_clearance={has_cf} title={last_title!r}", flush=True)

        if last_state == "clear":
            return True, last_state, last_reason, last_title, last_html, has_cf
        if not waitable:
            return False, last_state, last_reason, last_title, last_html, has_cf

        time.sleep(2.5)
        status = 200

    cookies = page.context.cookies() if page.context else []
    has_cf = any(c.get("name") == "cf_clearance" for c in cookies)
    return False, "managed_challenge_timeout", "challenge_did_not_clear_in_time", last_title, last_html, has_cf


def main():
    on, reason = resolve_switch()
    if not on:
        write_json("output.json", {"proto": "A2", "status": "unplugged", "reason": reason, "checkedAt": now_iso()})
        print(f"[napo-a2] SWITCH OFF ({reason}). Exiting cleanly.")
        return

    if not ALLOWED_HOST_RE.match(TARGET_URL):
        write_json("output.json", {"proto": "A2", "status": "invalid_target_url", "targetUrl": TARGET_URL, "checkedAt": now_iso()})
        sys.exit(1)

    proxy_cfg = parse_proxy(PROXY_URL)
    print(f"[napo-a2] START mode={MODE} switch={reason} proxy={bool(proxy_cfg)} wait={CHALLENGE_WAIT_SECS}s", flush=True)

    from camoufox.sync_api import Camoufox

    seen, queue = set(), [TARGET_URL]
    all_top20, all_passers, reports = [], [], []
    exit_code = 0

    try:
        with Camoufox(
            headless=False,
            humanize=True,
            proxy=proxy_cfg,
            geoip=bool(proxy_cfg),
        ) as browser:
            page = browser.new_page(viewport={"width": 1440, "height": 900})

            while queue and len(seen) < MAX_PAGES:
                url = queue.pop(0)
                if url in seen:
                    continue
                seen.add(url)

                resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                init_status = resp.status if resp else 0
                cleared, state, ch_reason, title, page_html, has_cf = wait_for_clear(page, init_status)
                loaded_url = page.url or url

                if SAVE_SCREENSHOT and len(reports) == 0:
                    shot_name = "page.png" if cleared else "blocked.png"
                    try:
                        page.screenshot(path=str(OUT_DIR / shot_name), full_page=False)
                        print(f"[napo-a2] Saved screenshot: {shot_name}", flush=True)
                    except Exception as se:
                        print(f"[napo-a2] Screenshot warning: {se}", flush=True)

                if not cleared:
                    (OUT_DIR / "blocked_snippet.html").write_text(page_html[:4000], encoding="utf-8")
                    write_json("output.json", {
                        "proto": "A2",
                        "engine": "camoufox",
                        "mode": MODE,
                        "status": "access_challenged",
                        "state": state,
                        "reason": ch_reason,
                        "httpStatus": init_status,
                        "hasCfClearance": has_cf,
                        "proxyUsed": bool(proxy_cfg),
                        "title": title,
                        "url": loaded_url,
                        "nextStep": (
                            "Still challenged with NAPO_PROXY_URL — inspect blocked.png & blocked_snippet.html."
                            if proxy_cfg
                            else "Inspect blocked.png. If Cloudflare blocks GitHub Azure IP even on Camoufox, add repo secret NAPO_PROXY_URL (residential PH)."
                        ),
                        "checkedAt": now_iso(),
                    })
                    exit_code = 1
                    break

                time.sleep(DELAY_SECS)
                links = extract_links(page_html, loaded_url)
                result_links = [l for l in links if l["isResultCandidate"]]

                if MODE == "recon":
                    write_json("output.json", {
                        "proto": "A2",
                        "engine": "camoufox",
                        "mode": "recon",
                        "status": "ok",
                        "httpStatus": init_status,
                        "hasCfClearance": has_cf,
                        "proxyUsed": bool(proxy_cfg),
                        "url": loaded_url,
                        "title": title,
                        "totalLinks": len(links),
                        "resultLinksCount": len(result_links),
                        "resultLinks": result_links[:60],
                        "checkedAt": now_iso(),
                    })
                    print(f"[napo-a2] RECON OK: links={len(links)} candidates={len(result_links)}", flush=True)
                    break

                if MODE == "watch":
                    write_json("output.json", {
                        "proto": "A2",
                        "engine": "camoufox",
                        "mode": "watch",
                        "status": "ok",
                        "httpStatus": init_status,
                        "hasCfClearance": has_cf,
                        "proxyUsed": bool(proxy_cfg),
                        "url": loaded_url,
                        "title": title,
                        "announcements": result_links,
                        "checkedAt": now_iso(),
                    })
                    print(f"[napo-a2] WATCH OK: announcements={len(result_links)}", flush=True)
                    break

                parsed = parse_passers(page_html)
                all_top20.extend(parsed["top20"])
                all_passers.extend(parsed["passers"])
                reports.append({"url": loaded_url, "title": parsed["title"], "passers": len(parsed["passers"]), "top20": len(parsed["top20"])})
                print(f"[napo-a2] SCRAPE {loaded_url} -> passers={len(parsed['passers'])} top20={len(parsed['top20'])}", flush=True)

                if FOLLOW_LINKS and len(seen) < MAX_PAGES:
                    want = {c.lower() for c in CATEGORIES} if CATEGORIES else None
                    for l in result_links:
                        if l["isPdf"] or not ALLOWED_HOST_RE.match(l["url"]) or l["url"] in seen or l["url"] in queue:
                            continue
                        if want and l["categoryHint"].lower() not in want:
                            continue
                        queue.append(l["url"])

            if MODE == "scrape" and reports and exit_code == 0:
                compact = [[i + 1, p["fullName"], p["examineeNo"], p["category"]] for i, p in enumerate(all_passers)]
                write_json("passers.json", compact)
                write_json("output.json", {
                    "proto": "A2",
                    "engine": "camoufox",
                    "mode": "scrape",
                    "status": "ok",
                    "hasCfClearance": True,
                    "proxyUsed": bool(proxy_cfg),
                    "pagesProcessed": len(reports),
                    "meta": {
                        "agency": "napolcom",
                        "exam_date": EXAM_CYCLE,
                        "count": len(all_passers),
                        "passed": len(all_passers),
                        "top20_count": len(all_top20),
                        "method": "github-proto-a2-camoufox",
                    },
                    "top20": all_top20,
                    "pageReports": reports,
                    "completedAt": now_iso(),
                })
    except Exception as exc:
        if not (OUT_DIR / "output.json").exists():
            write_json("output.json", {
                "proto": "A2",
                "engine": "camoufox",
                "mode": MODE,
                "status": "error",
                "proxyUsed": bool(proxy_cfg),
                "error": f"{type(exc).__name__}: {exc}",
                "checkedAt": now_iso(),
            })
        print(f"[napo-a2] ERROR: {type(exc).__name__}: {exc}", flush=True)
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
