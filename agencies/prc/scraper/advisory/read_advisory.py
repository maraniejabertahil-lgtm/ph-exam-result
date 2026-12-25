"""Read PRC Advisory PDF/HTML via the Cloudflare Worker proxy, extract text
(pdfplumber + Tesseract OCR fallback for scanned PDFs), save any updated release
date into data/advisory_overrides.json, and post the Reschedule Notice automatically.
"""
import json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import pdfplumber
import pypdfium2 as pdfium
import requests

ROOT = Path(__file__).resolve().parents[4]
RESCHEDULE_DIR = ROOT / "agencies" / "prc" / "post-to-fb" / "schedule-and-reschedule"
for _p in (str(ROOT), str(RESCHEDULE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from facebook.fb_api import has_credentials, publish_photos
OVERRIDES_PATH = ROOT / "data" / "advisory_overrides.json"
MANILA = timezone(timedelta(hours=8))
WATCHER = os.environ.get("WATCHER_URL", "https://ph-exam-result-watcher.maranie-jaber-tahil.workers.dev").rstrip("/")
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE_RE = re.compile(rf"\b({MONTHS})\s+(\d{{1,2}}),?\s+(20\d{{2}})\b", re.I)
RELEASE_CTX_RE = re.compile(
    r"(?:target\s+(?:date\s+(?:of\s+)?)?release|release\s+(?:of\s+)?(?:the\s+)?(?:examination\s+)?results?|reschedul\w*|postpon\w*|moved\s+to|reset\s+to)",
    re.I,
)


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower().replace("&", " and ")).strip()


def extract_text_from_pdf(pdf_bytes):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "adv.pdf"
        p.write_bytes(pdf_bytes)
        parts = []
        try:
            with pdfplumber.open(p) as pdf:
                for page in pdf.pages[:6]:
                    t = (page.extract_text() or "").strip()
                    if t:
                        parts.append(t)
        except Exception as e:
            print("pdfplumber note:", e)
        joined = "\n".join(parts).strip()
        if len(joined) >= 80:
            return joined
        ocr_parts = []
        doc = pdfium.PdfDocument(str(p))
        for idx in range(min(len(doc), 6)):
            page = doc[idx]
            pil = page.render(scale=200 / 72).to_pil().convert("L")
            img_path = Path(td) / f"p_{idx}.png"
            pil.save(img_path)
            r = subprocess.run(["tesseract", str(img_path), "stdout", "--psm", "6"], capture_output=True, text=True)
            if r.stdout.strip():
                ocr_parts.append(r.stdout.strip())
        return "\n".join(ocr_parts).strip()


def parse_release_date(text):
    for m in RELEASE_CTX_RE.finditer(text or ""):
        window = text[m.start():m.start() + 180]
        dm = DATE_RE.search(window)
        if dm:
            mon, day, yr = dm.group(1), int(dm.group(2)), int(dm.group(3))
            dt = datetime.strptime(f"{mon} {day} {yr}", "%B %d %Y").date()
            return dt.isoformat(), f"{dt.strftime('%B')} {dt.day}, {dt.year}"
    return None, None


def alert(text):
    print(text)
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text}, timeout=20)
        except requests.RequestException as e:
            print("telegram failed:", e)


def load_overrides():
    try:
        data = json.loads(OVERRIDES_PATH.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def main():
    ev_path = os.environ.get("GITHUB_EVENT_PATH")
    payload = {}
    if ev_path and Path(ev_path).exists():
        payload = (json.loads(Path(ev_path).read_text()).get("client_payload") or {})

    items = payload.get("advisories") or []
    manual_url = (os.environ.get("ADVISORY_URL") or "").strip()
    if manual_url:
        items = [{"url": manual_url, "title": manual_url.split("/")[-1], "exams": []}]
    if not items:
        print("No advisories provided.")
        return

    st = requests.get(f"{WATCHER}/api/upcoming-status", headers={"User-Agent": "advisory-reader"}, timeout=20).json()
    slot_items = [x for x in (st.get("upcoming") or []) if not x.get("published_at")]
    overrides = load_overrides()
    changed_exams = []

    for adv in items:
        src_url = adv.get("url", "")
        proxy_url = (f"{WATCHER}/api/advisory-pdf?id={quote(adv['pdf_id'])}"
                     if adv.get("pdf_id") else f"{WATCHER}/api/advisory-pdf?url={quote(src_url, safe='')}")
        r = requests.get(proxy_url, headers={"User-Agent": "advisory-reader"}, timeout=30)
        if not r.ok:
            print("Could not fetch advisory via Worker:", r.status_code, src_url)
            continue
        ctype = r.headers.get("content-type", "").lower()
        if "pdf" in ctype or src_url.lower().endswith(".pdf"):
            text = extract_text_from_pdf(r.content)
        else:
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text)).strip()

        new_iso, new_label = parse_release_date(text)
        if not new_iso:
            alert(f"📄 PRC Advisory checked (no new release date found): {adv.get('title') or src_url}\n{src_url}")
            continue

        hay = norm(f"{adv.get('title', '')} {src_url} {text}")
        matched = [x for x in slot_items
                   if (b := norm(re.sub(r"\([^)]*\)", " ", x.get("exam", "")))) and len(b) >= 4 and b in hay]
        if not matched and adv.get("exams"):
            wanted = set(adv["exams"])
            matched = [x for x in slot_items if x.get("exam") in wanted]

        for x in matched:
            old_iso = x.get("release_date", "")
            if not old_iso or old_iso == new_iso:
                continue
            key = f"{x['exam']}|{old_iso}"
            if overrides.get(key, {}).get("date") == new_iso:
                continue
            overrides[key] = {"date": new_iso, "label": new_label, "source": src_url,
                              "updated_at": datetime.now(MANILA).isoformat(timespec="seconds")}
            changed_exams.append({
                "kind": "rescheduled", "exam": x["exam"],
                "exam_month": x.get("exam_month", ""), "exam_year": x.get("exam_year", ""),
                "old_date": old_iso, "new_date": new_iso, "new_label": new_label,
            })

    if not changed_exams:
        print("No release date changes extracted.")
        return

    OVERRIDES_PATH.parent.mkdir(parents=True, exist_ok=True)
    OVERRIDES_PATH.write_text(json.dumps(overrides, ensure_ascii=False, indent=2) + "\n")

    from reschedule_post import build_caption, IMAGE_URL, load_log, save_log, CARD
    sig = "|".join(sorted(f"{c['kind']}:{c['exam']}:{c['old_date']}:{c['new_date']}" for c in changed_exams))
    log = load_log()
    if any(e.get("sig") == sig and e.get("status") == "posted" for e in log):
        print("Already posted this exact reschedule notice:", sig)
        return
    if CARD.exists() and os.environ.get("LATE_POST_ON") == "true":
        if not has_credentials():
            alert("⚠️ Auto-read PRC advisory updated schedule, but FB_PAGE_TOKEN secret is missing.")
            return
        message, slug = build_caption(changed_exams)
        res = publish_photos(message, [IMAGE_URL])
        ok = res["ok"]
        log.append({"sig": sig, "slug": slug, "changes": changed_exams, "message": message,
                    "status": "posted" if ok else "failed",
                    **({"error": res["error"][:150]} if not ok else {}),
                    **({"post_id": res["post_id"]} if res.get("post_id") else {}),
                    "at": datetime.now(MANILA).isoformat(timespec="seconds")})
        save_log(log)
        alert(f"📣 Auto-read PRC advisory & updated {len(changed_exams)} exam(s) to {changed_exams[0]['new_label']} (Facebook: {'posted' if ok else 'failed'}).")


if __name__ == "__main__":
    main()
