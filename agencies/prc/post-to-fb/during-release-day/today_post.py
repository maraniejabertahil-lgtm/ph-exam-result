"""Today Post: Facebook target-release-today announcement while an exam is still pending.

Stands alone. Nothing imports it, and it imports nothing from the other pipelines
except the shared Facebook Graph API helper (`facebook/fb_api.py`) and read-only
exam code map (`facebook/exam_codes.json`).

Confirmed rules:
  - Only exams whose target release_date == TODAY (Manila time, UTC+8) and STILL PENDING
  - One single combined post per profession per day (excludes CBLE / phase tags on card)
  - Two scheduled slots per day: 08:00 AM ("morning") and 06:00 PM ("evening") Manila time
  - Automatically stops and cancels pending slots if results are already published

Commands:
  prepare  read the Worker's schedule, draw 1 combined card per pending exam due TODAY,
           and queue morning (08:00) + evening (18:00) slots in today/posts.json
  send     re-verify TODAY + STILL PENDING (via Worker & releases.json), then post
           pending slots for the current hour (or all pending if SEND_NOW == "true")
           when TODAY_POST_ON == "true"
"""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
TODAY_DIR = ROOT / "today"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from facebook.fb_api import has_credentials, publish_photos

CARDS = TODAY_DIR / "cards"
LOG = TODAY_DIR / "posts.json"
RELEASES_F = ROOT / "data" / "releases.json"
TEMPLATE_CANDIDATES = [
    TODAY_DIR / "Schedule Advisory - Facebook announcement - Today target release.png",
    TODAY_DIR / "template.png",
    TODAY_DIR / "template.jpg",
    TODAY_DIR / "template.jpeg",
]
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    str(ROOT / "late" / "Tinos-Bold.ttf"),
]

MANILA = timezone(timedelta(hours=8))

CFG = json.loads((ROOT / "config.json").read_text())
WATCHER = (
    os.environ.get("WATCHER_URL")
    or CFG.get("watcher_url")
    or "https://ph-exam-result-watcher.maranie-jaber-tahil.workers.dev"
).rstrip("/")
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
CODES = {
    k: v
    for k, v in json.loads((ROOT / "facebook" / "exam_codes.json").read_text()).items()
    if not k.startswith("_")
}

WHITE = (255, 255, 255)
NAVY_TEXT = (11, 45, 94)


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


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower().replace("&", " and ")).strip()


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def clean_profession(raw):
    """Strip CBLE, Written/Practical phase tags, and 'Licensure Examination' for 1 combined post."""
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    cbt = bool(re.search(r"computer[- ]based|\bCBLE\b", s, re.I))
    name = re.sub(r"\([^)]*\)", " ", s)
    name = re.sub(r"\bcomputer[- ]based\b", " ", name, flags=re.I)
    name = re.sub(r"\b(?:written|practical)\b", " ", name, flags=re.I)
    name = re.sub(r"licen[sc]ure\s+exam(?:ination)?s?", " ", name, flags=re.I)
    name = re.sub(r"^\s*for\s+", "", re.sub(r"\s+", " ", name).strip(), flags=re.I).strip(" -,")
    return name, cbt


def find_code(profession):
    want = norm(profession)
    for code, info in CODES.items():
        full = norm(info["full_name"].replace("Licensure Examination", "").replace("Licensure Examinations", ""))
        if want == full or want in full or full in want:
            return code, info
    return None, None


def find_template():
    for path in TEMPLATE_CANDIDATES:
        if path.exists():
            return path
    return None


def font(size):
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def wrap_lines(draw, text, f, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=f) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_title(draw, text, max_w, max_lines, start_size, min_size=34):
    size = start_size
    while size >= min_size:
        f = font(size)
        lines = wrap_lines(draw, text, f, max_w)
        too_wide = any(draw.textlength(ln, font=f) > max_w for ln in lines)
        if len(lines) <= max_lines and not too_wide:
            return f, lines
        size -= 4
    f = font(min_size)
    return f, wrap_lines(draw, text, f, max_w)[:max_lines]


def fit_single(draw, text, max_w, start_size, min_size=16):
    size = start_size
    while size >= min_size:
        f = font(size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return font(min_size)


def draw_card(template_path, card_title, pill_text, out_path):
    """Draw the TODAY card cleanly onto the uploaded template."""
    img = Image.open(template_path).convert("RGB")
    W, H = img.size
    d = ImageDraw.Draw(img)

    # Clear left exam-title zone and pill interior cleanly (safe on blank or sample PNG)
    d.rectangle(
        [int(W * 40 / 1200), int(H * 205 / 628), int(W * 675 / 1200), int(H * 475 / 628)],
        fill=WHITE,
    )
    pill_bg = img.getpixel((int(W * 774 / 1200), int(H * 436 / 628)))
    d.rectangle(
        [int(W * 785 / 1200), int(H * 415 / 628), int(W * 1100 / 1200), int(H * 458 / 628)],
        fill=pill_bg,
    )

    # Left panel: clean exam name (no CBLE / phase tags)
    left_x = int(W * 70 / 1200)
    max_title_w = int(W * 565 / 1200)
    title_font, lines = fit_title(d, card_title, max_title_w, max_lines=3, start_size=int(H * 86 / 628))
    line_step = int(title_font.size * 1.12)
    block_h = line_step * len(lines)
    center_y = int(H * 335 / 628)
    y = center_y - block_h // 2 + int(title_font.size * 0.48)
    for ln in lines:
        d.text((left_x, y), ln, font=title_font, fill=NAVY_TEXT, anchor="lm")
        y += line_step

    # Right pill: "Dec 16, 2026 Target"
    pill_font = fit_single(d, pill_text, int(W * 290 / 1200), start_size=int(H * 28 / 628))
    d.text((int(W * 942 / 1200), int(H * 436 / 628)), pill_text, font=pill_font, fill=NAVY_TEXT, anchor="mm")

    img.save(out_path, "JPEG", quality=92)


def hashtag_from(text):
    words = re.findall(r"[A-Za-z0-9]+", text)
    return "".join(w[:1].upper() + w[1:] for w in words)


def build_caption(profession, full_date_text, code):
    """Exact approved TODAY caption."""
    prof_tag = hashtag_from(profession)
    tags = []
    if prof_tag:
        tags.append(f"#{prof_tag}")
    tags.append("#BoardExamResult")
    if code:
        clean_code = re.sub(r"[^A-Za-z0-9]", "", code)
        if clean_code:
            tags.append(f"#{clean_code}")
    tags.append("#PRC")

    lines = [
        f"{bold('TODAY')}: The {bold_italic(profession)} Licensure Examination results are expected {bold('today')}, {bold_italic(full_date_text)}.",
        "",
        bold("► Full list via link in bio upon release ◄"),
        "",
        "Our team is monitoring PRC 24/7 for the official list.",
        "",
        f"{bold('Please Note')}: Provisional target only, subject to official PRC updates.",
        "Follow PH Exam Result for timely notice.",
        "",
        *tags,
    ]
    return "\n".join(lines)


def load_log():
    try:
        data = json.loads(LOG.read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_log(log):
    LOG.write_text(json.dumps(log[-400:], indent=2))


def alert(text):
    print(text)
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat and os.environ.get("DRY_RUN") != "true":
        try:
            requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat, "text": text},
                timeout=20,
            )
        except requests.RequestException as ex:
            print("telegram failed:", ex)


def released_in_repo(profession, release_iso):
    """Also check data/releases.json in case Pipeline 1 published just before Worker synced."""
    if not RELEASES_F.exists():
        return False
    try:
        rel_year = int(release_iso[:4])
        want = norm(profession)
        for r in json.loads(RELEASES_F.read_text()):
            ex = norm(r.get("exam", ""))
            yr = int(r.get("year") or 0)
            if ex == want and yr in (rel_year, rel_year - 1):
                # Only treat as released if built recently (within 5 days)
                at_ms = int(r.get("at") or 0)
                if at_ms and (datetime.now(timezone.utc).timestamp() * 1000 - at_ms) < 5 * 86400 * 1000:
                    return True
    except Exception:
        pass
    return False


def fetch_items(today):
    test_exam = os.environ.get("TEST_EXAM", "").strip()
    if test_exam:
        rel = os.environ.get("TEST_RELEASE_DATE", "").strip() or today.isoformat()
        return [{"exam": test_exam, "release_date": rel, "published_at": None}]
    r = requests.get(f"{WATCHER}/api/upcoming-status", timeout=20, headers={"User-Agent": "today-post"})
    r.raise_for_status()
    return r.json().get("upcoming") or []


def current_slot(now):
    """'morning' at 08:00, 'evening' at 18:00 (6:00 PM) Manila time."""
    if now.hour == 8:
        return "morning"
    if now.hour == 18:
        return "evening"
    return None


def still_pending_today(profession, release_iso, today_iso):
    if release_iso != today_iso:
        return False, "no longer today"
    if released_in_repo(profession, release_iso):
        return False, "results already published"
    try:
        r = requests.get(f"{WATCHER}/api/upcoming-status", timeout=20, headers={"User-Agent": "today-post"})
        r.raise_for_status()
        want = norm(profession)
        has_pending = False
        for x in r.json().get("upcoming") or []:
            if x.get("release_date") != release_iso:
                continue
            item_prof, _ = clean_profession(x.get("exam", ""))
            if norm(item_prof) != want:
                continue
            if x.get("published_at"):
                return False, "results already published"
            has_pending = True
        if has_pending:
            return True, ""
        return False, "removed from pending schedule"
    except Exception as ex:
        print("could not verify Worker status, keeping pending:", ex)
        return True, ""


def cmd_prepare():
    now = datetime.now(MANILA)
    today = now.date()
    test = bool(os.environ.get("TEST_EXAM", "").strip()) or os.environ.get("DRY_RUN") == "true"
    template = find_template()
    if not template:
        alert("⚠️ Today Post: today/template.png is missing. Upload the blank card template to today/template.png.")
        return

    log = [] if test else load_log()
    items = fetch_items(today)

    # Combine multiple phases of the same profession on TODAY into one single post.
    # If any item for that profession today already has published_at set, do not queue it.
    grouped = {}
    published_professions = set()
    for it in items:
        try:
            rel = date.fromisoformat(it.get("release_date", ""))
        except ValueError:
            continue
        if not test and rel != today:
            continue
        profession, _ = clean_profession(it.get("exam", ""))
        if not profession:
            continue
        key = f"{norm(profession)}|{rel.isoformat()}"
        if it.get("published_at") or (not test and released_in_repo(profession, rel.isoformat())):
            published_professions.add(key)
            continue
        if key not in grouped:
            grouped[key] = (profession, rel)

    # Cancel any existing pending entries whose exam was just published
    if not test and published_professions:
        for e in log:
            if e.get("status") == "pending" and e.get("key") in published_professions:
                e["status"] = "cancelled"

    made = 0
    for key, (profession, rel) in grouped.items():
        if key in published_professions:
            continue
        if not test and any(e.get("key") == key for e in log):
            continue

        code, _ = find_code(profession)
        pill_text = f"{rel.strftime('%b')} {rel.day}, {rel.year} Target"
        full_date_text = f"{rel.strftime('%B')} {rel.day}, {rel.year}"

        base_id = code or slugify(profession)
        slug = f"{base_id}-{rel.isoformat()}"
        CARDS.mkdir(exist_ok=True)
        card_path = CARDS / f"{slug}.jpeg"
        draw_card(template, profession, pill_text, card_path)

        message = build_caption(profession, full_date_text, code)
        image_url = f"https://raw.githubusercontent.com/{REPO}/main/today/cards/{card_path.name}"

        print("=" * 60)
        print("CARD TITLE:", profession)
        print("PILL TEXT :", pill_text)
        print("IMAGE URL :", image_url)
        print(message)

        if test:
            made += 1
            continue

        for slot in ("morning", "evening"):
            log.append(
                {
                    "key": key,
                    "slot": slot,
                    "exam": profession,
                    "release_date": rel.isoformat(),
                    "slug": slug,
                    "message": message,
                    "image_url": image_url,
                    "status": "pending",
                    "tries": 0,
                    "created": today.isoformat(),
                }
            )
        made += 1

    if not test:
        save_log(log)
    print(f"today cards prepared: {made}")


def cmd_send():
    if os.environ.get("TEST_EXAM", "").strip() or os.environ.get("DRY_RUN") == "true":
        print("Test / DRY_RUN mode: skipping Facebook send")
        return
    if os.environ.get("TODAY_POST_ON") != "true":
        print("TODAY_POST_ON is not 'true': nothing is posted")
        return

    now = datetime.now(MANILA)
    today_iso = now.date().isoformat()
    send_now = os.environ.get("SEND_NOW") == "true"
    slot = current_slot(now)
    if not send_now and slot is None:
        print(f"{now:%H:%M} Manila time is not 08:00 or 18:00: nothing to do")
        return

    log = load_log()
    cancelled_keys = set()

    for e in log:
        if e.get("status") != "pending":
            continue

        ok_pending, reason = still_pending_today(e["exam"], e["release_date"], today_iso)
        if not ok_pending:
            e["status"] = "expired" if reason == "no longer today" else "cancelled"
            if e["key"] not in cancelled_keys:
                cancelled_keys.add(e["key"])
                alert(f"ℹ️ Today Post stopped & cancelled for {e['exam']} ({e['release_date']}): {reason}.")
            continue

        if not send_now and e.get("slot") != slot:
            continue

        if not has_credentials():
            alert(f"⚠️ Today Post failed for {e['exam']}: FB_PAGE_TOKEN secret is missing.")
            save_log(log)
            return

        e["tries"] = int(e.get("tries", 0)) + 1
        res = publish_photos(e["message"], [e["image_url"]])
        if res["ok"]:
            e["status"] = "posted"
            e["posted_at"] = now.isoformat(timespec="seconds")
            if res.get("post_id"):
                e["post_id"] = res["post_id"]
            alert(f"📣 Today Post sent ({e.get('slot', 'manual')}): {e['exam']} ({e['release_date']})")
        else:
            why = res["error"][:150]
            print(f"today post failed ({e['tries']}/5): {why}")
            if e["tries"] >= 5:
                e["status"] = "failed"
                alert(f"⚠️ Today Post dropped for {e['exam']} after 5 tries: {why}")

    save_log(log)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "prepare":
        cmd_prepare()
    elif cmd == "send":
        cmd_send()
    else:
        sys.exit("use: python agencies/prc/post-to-fb/during-release-day/today_post.py prepare   or   python agencies/prc/post-to-fb/during-release-day/today_post.py send")
