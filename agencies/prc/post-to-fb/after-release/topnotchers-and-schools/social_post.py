"""Social posts: TOPNOTCHERS and PERFORMANCE OF SCHOOLS, sent directly to Facebook via Graph API.

Each post carries every page of the scan (up to MAX_PHOTOS) with the approved caption.
Its link goes in the first comment.
Stands alone: imports nothing from the other pipelines.
The first run only records what already exists, so nothing old is posted again.
Nothing posts while SOCIAL_POST_ON is not "true" (a manual FORCE_SLUG test is the only exception).
Commands:
  prepare  convert new topnotchers/schools scans into JPEG cards under social/cards/
  send     post pending cards directly to Facebook (with optional first-comment link) and record in social/posted.json
"""
import json, os, re, sys, time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[5]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from facebook.fb_api import has_credentials, publish_photos

CFG = json.loads((ROOT / "config.json").read_text())
SITE = CFG["site_url"].rstrip("/")
DATA = ROOT / "data"
CARDS = ROOT / "social" / "cards"
STATE_F = ROOT / "social" / "posted.json"
CODES = {k: v for k, v in json.loads((ROOT / "facebook" / "exam_codes.json").read_text()).items()
         if not k.startswith("_")}
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
TG_T = os.environ.get("TELEGRAM_BOT_TOKEN")
TG_C = os.environ.get("TELEGRAM_CHAT_ID")
DRY = os.environ.get("DRY_RUN") == "true"
FORCE = os.environ.get("FORCE_SLUG", "").strip()   # manual test only
MAX_PHOTOS = 29                                     # Facebook allows 30 per post; one spare


# ---------------------------------------------------------------- text styles (Facebook ignores normal bold from Make)
def _map(text, upper, lower, digit):
    out = []
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(chr(upper + ord(ch) - 65))
        elif "a" <= ch <= "z":
            out.append(chr(lower + ord(ch) - 97))
        elif "0" <= ch <= "9":
            out.append(chr(digit + ord(ch) - 48))
        else:
            out.append(ch)
    return "".join(out)


def bold(text):
    return _map(text, 0x1D400, 0x1D41A, 0x1D7CE)


def bold_italic(text):
    return _map(text, 0x1D468, 0x1D482, 0x1D7CE)


# ---------------------------------------------------------------- helpers
def alert(text):
    print(text)
    if TG_T and TG_C and not DRY:
        try:
            requests.post(f"https://api.telegram.org/bot{TG_T}/sendMessage",
                          json={"chat_id": TG_C, "text": text}, timeout=20)
        except requests.RequestException as e:
            print("telegram failed:", e)


def code_for(exam):
    """The exam code from our list, for example 'Speech-Language Pathologists' -> SLPLE."""
    for code, info in CODES.items():
        if exam.lower() in info["full_name"].lower():
            return code
    return ""


def lists():
    """Every list on the site (one file per list in data/)."""
    out = []
    for p in sorted(DATA.glob("*.json")):
        if p.stem in ("state", "releases"):
            continue
        try:
            meta = json.loads(p.read_text()).get("meta", {})
        except (OSError, ValueError):
            continue
        if meta.get("slug"):
            out.append(meta)
    return out


def jobs_for(meta):
    """The two posts a list can have: topnotchers and schools, each with all its scan pages (up to MAX_PHOTOS)."""
    out = []
    for kind, field in (("topnotchers", "topnotchers_scans"),):  # ("schools", "schools_scans") paused
        scans = (meta.get(field) or [])[:MAX_PHOTOS]
        if scans:
            out.append((kind, [ROOT / s.lstrip("/") for s in scans]))
    return out


def card_file(slug, kind, n):
    return CARDS / f"{slug}-{kind}-{n:02d}.jpeg"


def card_url(slug, kind, n):
    return f"https://raw.githubusercontent.com/{REPO}/main/social/cards/{slug}-{kind}-{n:02d}.jpeg"


LOCK_DAYS = 30


def _norm_exam(exam):
    s = (exam or "").lower()
    s = re.sub(r"\b(the|licensure|examination|examinations|exam|board|results?|for)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def fingerprint(meta, kind):
    """30-day duplicate lock key: exam + month + year + post type + pass count."""
    exam_n = _norm_exam(meta.get("exam", ""))
    month_n = str(meta.get("month", "")).strip().lower()
    year_n = str(meta.get("year", "")).strip()
    pass_n = str(meta.get("passed") or meta.get("count") or "")
    return f"{exam_n}|{month_n}|{year_n}|{kind}|{pass_n}"


def _active_locks(state, all_lists):
    by_slug = {m["slug"]: m for m in all_lists}
    cutoff = time.time() - LOCK_DAYS * 86400
    locks = {}
    for k, v in (state or {}).items():
        if not isinstance(v, dict) or v.get("status") not in ("posted", "baseline"):
            continue
        at = v.get("at")
        if at and at < cutoff:
            continue
        fp = v.get("fp")
        if not fp and "|" in k:
            slug, kind = k.split("|", 1)
            m = by_slug.get(slug)
            if m:
                fp = fingerprint(m, kind)
        if fp:
            locks[fp] = k
    return locks


def pending_jobs(state):
    """Yield (meta, kind, scans, key) for every job that still needs to be posted."""
    all_lists = lists()
    locks = _active_locks(state, all_lists)
    for meta in all_lists:
        slug = meta["slug"]
        for kind, scans in jobs_for(meta):
            key = f"{slug}|{kind}"
            status = state.get(key, {}).get("status")
            if status in ("posted", "baseline") and FORCE != slug:
                continue
            fp = fingerprint(meta, kind)
            if fp in locks and locks[fp] != key and FORCE != slug:
                print(f"skipped duplicate (30-day lock): {key} matches {locks[fp]}")
                continue
            yield meta, kind, scans, key


# ---------------------------------------------------------------- the approved text
def caption(meta, kind):
    exam, month, year = meta["exam"], meta["month"], str(meta["year"])
    code = code_for(exam)
    tag = f"#{code}Results{year}" if code else f"#{re.sub(r'[^A-Za-z0-9]', '', exam)}Results{year}"
    heading = "TOPNOTCHERS" if kind == "topnotchers" else "PERFORMANCE OF SCHOOLS"
    return "\n".join([
        f"{bold(heading)}: {month} {year} {exam}",
        f"{bold('► Full list available via the link in my bio ◄')}",
        "",
        f"Congratulations to the new Registered {exam}!",
        "",
        f"({bold_italic('Source')}: PRC Official Website)",
        "",
        tag,
        "#BoardExamResult",
        "#PRC",
    ])


def comment_text(meta, kind):
    link = f"{SITE}/results/{meta['slug']}/{kind}/"
    return f"{bold_italic('View here')}: {link}"


# ---------------------------------------------------------------- commands
def cmd_prepare():
    all_lists = lists()
    if not STATE_F.exists():
        if DRY:
            print("DRY RUN: first run would record baseline for existing lists")
            return
        state = {f"{m['slug']}|{k}": {"status": "baseline", "fp": fingerprint(m, k), "at": int(time.time())} for m in all_lists for k, _ in jobs_for(m)}
        STATE_F.parent.mkdir(exist_ok=True)
        STATE_F.write_text(json.dumps(state, indent=1))
        print(f"first run: recorded {len(state)} existing post(s), nothing sent")
        return

    if os.environ.get("SOCIAL_POST_ON") != "true" and not FORCE:
        print("SOCIAL_POST_ON is not 'true': nothing prepared")
        return

    state = json.loads(STATE_F.read_text())
    made = 0
    for meta, kind, scans, key in pending_jobs(state):
        missing = [s for s in scans if not s.exists()]
        if missing:
            alert(f"⚠️ Social post: scan file missing for {key}: {missing[0].name}")
            continue
        if DRY:
            print("DRY RUN prepare:", key, "->", len(scans), "page(s)")
            continue
        CARDS.mkdir(parents=True, exist_ok=True)
        for n, scan in enumerate(scans, start=1):
            Image.open(scan).convert("RGB").save(card_file(meta["slug"], kind, n), "JPEG", quality=92)
        made += 1
    print(f"cards prepared: {made}")


def cmd_send():
    if not STATE_F.exists():
        print("no posted.json yet, nothing to send")
        return
    if os.environ.get("SOCIAL_POST_ON") != "true" and not FORCE:
        print("SOCIAL_POST_ON is not 'true': nothing is posted")
        return
    if not DRY and not has_credentials():
        alert("⚠️ Social post: FB_PAGE_TOKEN secret is missing.")
        sys.exit(1)

    state = json.loads(STATE_F.read_text())
    sent = 0
    for meta, kind, scans, key in pending_jobs(state):
        slug = meta["slug"]
        msg = caption(meta, kind)
        cmt = comment_text(meta, kind)
        urls = [card_url(slug, kind, n) for n in range(1, len(scans) + 1)]
        if DRY:
            print("DRY RUN", key, "\n--- caption ---\n", msg,
                  "\n--- pictures (", len(urls), ") ---\n", "\n".join(urls))
            continue
        if not all(card_file(slug, kind, n).exists() for n in range(1, len(scans) + 1)):
            alert(f"⚠️ Social post: JPEG card missing for {key}")
            continue
        res = publish_photos(msg, urls, comment=cmt)
        ok, why = res["ok"], res["error"][:150]

        if ok:
            state[key] = {"status": "posted", "fp": fingerprint(meta, kind), "at": int(time.time()), **({"post_id": res["post_id"]} if res.get("post_id") else {})}
            sent += 1
            alert(f"📣 Social post sent: {key} ({len(urls)} picture(s))")
        else:
            alert(f"⚠️ Social post failed for {key}: {why}")

    if not DRY:
        STATE_F.write_text(json.dumps(state, indent=1))
    print(f"sent: {sent}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "prepare":
        cmd_prepare()
    elif cmd == "send":
        cmd_send()
    else:
        sys.exit("use: python agencies/prc/post-to-fb/after-release/topnotchers-and-schools/social_post.py prepare   or   python agencies/prc/post-to-fb/after-release/topnotchers-and-schools/social_post.py send")
