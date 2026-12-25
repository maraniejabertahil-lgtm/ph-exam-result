"""Late Post: the 'results expected' photo post for Facebook.
This file stands alone. Nothing imports it, and it imports nothing from the other pipelines.
Each exam (including distinct phases like Practical vs Written on the same date) gets TWO posts
on its first day in the 3-day window: one at 12:00 (Saturday 09:00) and one at 20:00 (Manila time).
Commands:
  prepare  read the Worker's schedule, draw a card for each exam due within 3 days, record both posts as pending
  send     post the pending posts whose time has come (or all pending posts when SEND_NOW is "true")
Test without posting: set TEST_EXAM and TEST_RELEASE_DATE (for example 2026-12-07). Nothing is recorded or posted."""
import json, os, re, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
LATE_DIR = ROOT / "late"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from facebook.fb_api import has_credentials, publish_photos
CARDS = LATE_DIR / "cards"
LOG = LATE_DIR / "posts.json"
TEMPLATE = LATE_DIR / "IMG_1188.jpeg"              # the blank card with the blue pill
TEMPLATE_NO_PILL = LATE_DIR / "IMG_1232.jpeg"      # the same card without the pill (used when an exam has no code)
MANILA = timezone(timedelta(hours=8))
POST_DAYS = 3                                       # the 3-day window before the target release date
CFG = json.loads((ROOT / "config.json").read_text())
SITE = CFG["site_url"].rstrip("/")
WATCHER = (os.environ.get("WATCHER_URL") or CFG.get("watcher_url")
           or "https://ph-exam-result-watcher.maranie-jaber-tahil.workers.dev").rstrip("/")
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
# Read-only copy of the exam code list (this file is never changed by Late Post)
CODES = {k: v for k, v in json.loads((ROOT / "facebook" / "exam_codes.json").read_text()).items()
         if not k.startswith("_")}
NAVY = (16, 47, 110)
DATE_BLUE = (20, 60, 140)
WHITE = (255, 255, 255)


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
    """Bold letters and digits (used for 'Please Note')."""
    return _map(text, 0x1D400, 0x1D41A, 0x1D7CE)


def bold_italic(text):
    """Bold italic letters and digits (used for the exam name, the date, 'View here' and 'Stay updated')."""
    return _map(text, 0x1D468, 0x1D482, 0x1D7CE)


# ---------------------------------------------------------------- names and codes
def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower().replace("&", " and ")).strip()


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def parse(raw):
    """'Dental Technologists (Written-CBLE)' -> ('Dental Technologists', True, 'Written')."""
    raw = raw or ""
    cbt = bool(re.search(r"computer[- ]based|\bCBLE\b", raw, re.I))
    phases = []
    for grp in re.findall(r"\(([^)]*)\)", raw):
        cleaned = re.sub(r"\b(?:computer[- ]based|cble)\b", " ", grp, flags=re.I)
        cleaned = re.sub(r"[-/,]+", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            phases.append(cleaned)
    phase = " ".join(phases)
    name = re.sub(r"\([^)]*\)", " ", raw)
    name = re.sub(r"computer[- ]based", " ", name, flags=re.I)
    name = re.sub(r"licen[sc]ure\s+exam(?:ination)?s?", " ", name, flags=re.I)
    name = re.sub(r"\s+", " ", name).strip(" -,")
    return name, cbt, phase


def find_code(profession):
    """Match the profession to our code list, for example 'Occupational Therapists' -> OTLE."""
    want = norm(profession)
    for code, info in CODES.items():
        full = re.sub(r"(?i)^licen[sc]ure examination for\s+", "", info["full_name"])
        full = re.sub(r"(?i)\s+licen[sc]ure examination.*$", "", full)
        if norm(full) == want:
            return code, info
    return None, None


# ---------------------------------------------------------------- the caption
def caption(profession, cbt, phase, date_text, code, year, link):
    """Layout approved: opening line, View here, Please Note, Stay updated, then one hashtag per line."""
    tag_base = re.sub(r"[^A-Za-z0-9]", "", code or profession)
    phase_txt = f" ({bold_italic(phase)})" if phase else ""
    lines = [
        f"The target release date for {bold_italic(profession)}{phase_txt}"
        f"{' Computer-Based' if cbt else ''} Licensure Examination is {bold_italic(date_text)}.",
        "",
        f"{bold('► Full list available via the link in my bio ◄')}",
        "",
        f"{bold('Please Note')}: This is a provisional target schedule and remains subject to official release updates.",
        "",
        f"• {bold_italic('Stay updated')}: Follow PH Exam Result for timely notices.",
        "",
        f"#{tag_base}Results{year}",
        "#BoardExamResult",
        "#PRC",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- the picture
def font(size):
    try:
        return ImageFont.truetype(str(LATE_DIR / "Tinos-Bold.ttf"), size)
    except OSError:
        return ImageFont.load_default(size=size)


def fit(draw, text, max_w, start):
    """The largest size (not smaller than 18) at which the text fits in max_w pixels."""
    size = start
    while size > 18:
        f = font(size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 3
    return font(18)


def draw_card(template, short, code, date_text, out):
    """Fill the blank card: short name under the logo, code in the pill (if any), release date in the box."""
    img = Image.open(template).convert("RGB")
    W, H = img.size
    d = ImageDraw.Draw(img)

    f = font(int(H * 0.085))
    words, lines, line = short.split(), [], ""
    for w in words:
        test = (line + " " + w).strip()
        if d.textlength(test, font=f) <= W * 0.84 or not line:
            line = test
        else:
            lines.append(line)
            line = w
    lines.append(line)
    y = H * 0.27 - (len(lines) - 1) * H * 0.045
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=NAVY, anchor="mm")
        y += H * 0.09

    if code:
        f = fit(d, code, W * 0.50, int(H * 0.034))
        d.text((W / 2, H * 0.418), code, font=f, fill=WHITE, anchor="mm")

    f = fit(d, date_text, W * 0.62, int(H * 0.055))
    d.text((W * 0.30, H * 0.607), date_text, font=f, fill=DATE_BLUE, anchor="lm")

    img.save(out, "JPEG", quality=92)


# ---------------------------------------------------------------- records, alerts, schedule
def load_log():
    try:
        data = json.loads(LOG.read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_log(log):
    LOG.write_text(json.dumps(log[-400:], indent=1))


def alert(text):
    print(text)
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat and os.environ.get("DRY_RUN") != "true":
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text}, timeout=20)
        except requests.RequestException as e:
            print("telegram failed:", e)


def fetch_items():
    if os.environ.get("TEST_EXAM"):
        rel = os.environ.get("TEST_RELEASE_DATE") or (datetime.now(MANILA).date() + timedelta(days=2)).isoformat()
        return [{"exam": os.environ["TEST_EXAM"], "release_date": rel}]
    r = requests.get(f"{WATCHER}/api/upcoming-status", timeout=20, headers={"User-Agent": "late-post"})
    r.raise_for_status()
    return [x for x in (r.json().get("upcoming") or []) if x.get("release_date") and not x.get("published_at")]


def current_slot(now):
    """'night' at 20:00, 'day' at 12:00 (Saturday 09:00). Any other hour has no slot."""
    if now.hour == 20:
        return "night"
    if now.hour == (9 if now.weekday() == 5 else 12):
        return "day"
    return None


# ---------------------------------------------------------------- commands
def cmd_prepare():
    now = datetime.now(MANILA)
    today = now.date()
    test = bool(os.environ.get("TEST_EXAM"))
    log = [] if test else load_log()
    made = 0
    for it in fetch_items():
        try:
            rel = date.fromisoformat(it["release_date"])
        except ValueError:
            continue
        days = (rel - today).days
        if not test and not (0 <= days <= POST_DAYS):
            continue
        raw_exam = it.get("exam", "")
        profession, cbt, phase = parse(raw_exam)
        if not profession:
            continue
        code, info = find_code(profession)
        short = info["short_name"] if info else profession.upper()
        if phase:
            short = f"{short} ({phase.upper()})"
        date_text = f"{rel.strftime('%B')} {rel.day}, {rel.year}"
        key = f"{norm(profession)}|{norm(phase)}|{rel.isoformat()}" if phase else f"{norm(profession)}|{rel.isoformat()}"
        already = any(
            e.get("key") == key
            or (norm(e.get("exam", "")) == norm(raw_exam) and e.get("release_date") == rel.isoformat())
            for e in log
        )
        if not test and already:
            continue
        template = TEMPLATE if code else TEMPLATE_NO_PILL
        if not template.exists():
            alert(f"⚠️ Late Post: {template.name} is missing. Nothing was made for {profession}.")
            continue
        base_id = code or slugify(profession)
        slug = f"{base_id}-{slugify(phase)}-{rel.isoformat()}" if phase else f"{base_id}-{rel.isoformat()}"
        CARDS.mkdir(exist_ok=True)
        card = CARDS / f"{slug}.jpeg"
        draw_card(template, short, code, date_text, card)
        if not code:
            alert(f"⚠️ Late Post: no exam code for '{profession}', so the card has no pill. Add it to facebook/exam_codes.json.")
        message = caption(profession, cbt, phase, date_text, code, rel.year, f"{SITE}/upcoming/")
        image_url = f"https://raw.githubusercontent.com/{REPO}/main/late/cards/{card.name}"
        print("=" * 60)
        print(message)
        print("picture:", image_url)
        if test:
            continue
        for slot in ("day", "night"):
            log.append({"key": key, "slot": slot, "exam": raw_exam, "release_date": rel.isoformat(), "slug": slug,
                        "message": message, "image_url": image_url, "status": "pending", "tries": 0,
                        "created": today.isoformat()})
        made += 1
    if not test:
        save_log(log)
    print(f"cards made: {made}")


def still_pending(item_exam, release_iso):
    """True only if the Worker still lists this exam as not yet published. Any doubt keeps the post pending."""
    try:
        r = requests.get(f"{WATCHER}/api/upcoming-status", timeout=20, headers={"User-Agent": "late-post"})
        r.raise_for_status()
        for x in r.json().get("upcoming") or []:
            if x.get("release_date") == release_iso and norm(x.get("exam", "")) == norm(item_exam):
                return not x.get("published_at")
        return False
    except Exception as ex:
        print("could not check the Worker, the post is kept pending:", ex)
        return True


def cmd_send():
    if os.environ.get("TEST_EXAM"):
        print("TEST_EXAM is set: skipping send")
        return
    if os.environ.get("LATE_POST_ON") != "true":
        print("LATE_POST_ON is not 'true': nothing is posted")
        return
    now = datetime.now(MANILA)
    send_now = os.environ.get("SEND_NOW") == "true"
    slot = current_slot(now)
    if not send_now and slot is None:
        print(f"{now:%H:%M} Manila time is not a posting hour: nothing to do")
        return
    log = load_log()
    for e in log:
        if e["status"] != "pending":
            continue
        if not send_now and e.get("slot") != slot:
            continue
        if not still_pending(e["exam"], e["release_date"]):
            e["status"] = "cancelled"
            alert(f"ℹ️ Late Post cancelled for {e['exam']}: its results are already published.")
            continue
        if not has_credentials():
            alert(f"⚠️ Late Post failed for {e['exam']}: FB_PAGE_TOKEN secret is missing.")
            save_log(log)
            return
        e["tries"] += 1
        res = publish_photos(e["message"], [e["image_url"]])
        ok, why = res["ok"], res["error"][:150]
        if ok:
            e["status"] = "posted"
            e["posted_at"] = now.isoformat(timespec="seconds")
            if res.get("post_id"):
                e["post_id"] = res["post_id"]
            alert(f"📣 Late Post sent: {e['exam']} ({e['release_date']}, {e.get('slot', 'manual')})")
        else:
            print(f"post failed ({e['tries']}/5): {why}")
            if e["tries"] >= 5:
                e["status"] = "failed"
                alert(f"⚠️ Late Post dropped for {e['exam']} after 5 tries: {why}")
    save_log(log)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "prepare":
        cmd_prepare()
    elif command == "send":
        cmd_send()
    else:
        sys.exit("use: python agencies/prc/post-to-fb/late-release/late_post.py prepare   or   python agencies/prc/post-to-fb/late-release/late_post.py send")
