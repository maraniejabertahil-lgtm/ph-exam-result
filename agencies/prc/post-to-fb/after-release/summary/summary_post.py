"""Summary Post: After-release passing rate infographic card for Facebook.

Stands alone. Imports only `facebook/fb_api.py` and reads `facebook/exam_codes.json`
and `facebook/sent.json` (read-only).

Confirmed rules:
  - Runs 6 minutes after `quick-post` (Results Are Out!) and `social-post` (Topnotchers/Schools)
  - Separate GitHub Action (`summary-post.yml`) gated by variable `SUMMARY_POST_ON == "true"`
  - Uses 1 decimal everywhere (card + caption), no URL in caption, no first comment, with hashtags
  - Skips automatically if `examinees` is missing or 0

Commands:
  prepare  generate JPEG card(s) under summary/cards/ for eligible recent releases
  send     post pending summary cards directly via Facebook Graph API and record in summary/posted.json
"""

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[5]
SUMMARY_DIR = ROOT / "summary"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from facebook.fb_api import has_credentials, publish_photos

DATA = ROOT / "data"
RELEASES_F = DATA / "releases.json"
QUICK_SENT_F = ROOT / "facebook" / "sent.json"
CARDS = SUMMARY_DIR / "cards"
STATE_F = SUMMARY_DIR / "posted.json"

TEMPLATE_CANDIDATES = [
    SUMMARY_DIR / "Schedule Advisory - Facebook announcement - Agriculturists result.png",
    SUMMARY_DIR / "template.png",
    SUMMARY_DIR / "template.jpg",
    SUMMARY_DIR / "template.jpeg",
    SUMMARY_DIR / "Schedule_Advisory_-_Facebook_announcement_-_Agriculturists_result.png",
]
FONT_BOLD = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    str(ROOT / "late" / "Tinos-Bold.ttf"),
]
FONT_REG = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    str(ROOT / "late" / "Tinos-Bold.ttf"),
]

MANILA = timezone(timedelta(hours=8))
MAX_AGE_DAYS = 3

CFG = json.loads((ROOT / "config.json").read_text())
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
CODES = {
    k: v
    for k, v in json.loads((ROOT / "facebook" / "exam_codes.json").read_text()).items()
    if not k.startswith("_")
}

TG_T = os.environ.get("TELEGRAM_BOT_TOKEN")
TG_C = os.environ.get("TELEGRAM_CHAT_ID")
DRY = os.environ.get("DRY_RUN") == "true"
FORCE = os.environ.get("FORCE_SLUG", "").strip()

WHITE = (255, 255, 255)
ROYAL_BLUE = (37, 99, 235)
TRACK_BLUE = (219, 234, 254)
NAVY = (12, 48, 99)
SOFT_BLUE = (147, 197, 253)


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
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower().replace("&", " and ")).strip()


def find_code(exam):
    want = norm(exam)
    for code, info in CODES.items():
        full = norm(info["full_name"].replace("Licensure Examination", "").replace("Licensure Examinations", ""))
        if want == full:
            return code, info
    for code, info in CODES.items():
        full = norm(info["full_name"].replace("Licensure Examination", "").replace("Licensure Examinations", ""))
        if want in full or full in want:
            return code, info
    return None, None


def find_template():
    for p in TEMPLATE_CANDIDATES:
        if p.exists():
            return p
    return None


def load_font(paths, size):
    for path in paths:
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


def fit_lines(draw, text, paths, max_w, max_lines, start_size, min_size=30):
    size = start_size
    while size >= min_size:
        f = load_font(paths, size)
        lines = wrap_lines(draw, text, f, max_w)
        if len(lines) <= max_lines and all(draw.textlength(ln, font=f) <= max_w for ln in lines):
            return f, lines
        size -= 4
    f = load_font(paths, min_size)
    return f, wrap_lines(draw, text, f, max_w)[:max_lines]


def fit_single(draw, text, paths, max_w, start_size, min_size=16):
    size = start_size
    while size >= min_size:
        f = load_font(paths, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return load_font(paths, min_size)


def announced_date_label(meta):
    """Return e.g. '11 December 2026' in Manila time."""
    pub = str(meta.get("published_on") or "").strip()
    if pub:
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", pub)
        if m:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return f"{dt.day} {dt.strftime('%B')} {dt.year}"
        return pub
    det = meta.get("detected_at")
    if det:
        try:
            dt = datetime.fromtimestamp(int(det) / 1000, tz=MANILA)
            return f"{dt.day} {dt.strftime('%B')} {dt.year}"
        except (ValueError, TypeError, OSError):
            pass
    upd = str(meta.get("updated") or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", upd)
    if m:
        dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return f"{dt.day} {dt.strftime('%B')} {dt.year}"
    dt = datetime.now(MANILA)
    return f"{dt.day} {dt.strftime('%B')} {dt.year}"


def draw_card(template_path, meta, pct, fail_pct, out_path):
    img = Image.open(template_path).convert("RGB")
    W, H = img.size
    d = ImageDraw.Draw(img)

    def sx(x):
        return int(W * x / 1080)

    def sy(y):
        return int(H * y / 1350)

    month = str(meta.get("month") or "").upper()
    year = str(meta.get("year") or "")
    exam = str(meta.get("exam") or "").strip()
    passed = int(meta["passed"])
    examinees = int(meta["examinees"])
    org = "CSC" if meta.get("source_org") == "CSC" else "PRC"

    # 1. Subheader
    sub_text = f"{org} BOARD RESULT  |  {month} {year}".strip()
    sub_font = fit_single(d, sub_text, FONT_BOLD, sx(880), sy(26))
    d.text((sx(80), sy(313)), sub_text, font=sub_font, fill=ROYAL_BLUE, anchor="lm")

    # 2. Big percentage (1 decimal)
    pct_str = f"{pct:.1f}%"
    pct_font = fit_single(d, pct_str, FONT_BOLD, sx(880), sy(180))
    d.text((sx(80), sy(465)), pct_str, font=pct_font, fill=ROYAL_BLUE, anchor="lm")

    # 3. Headline: "passed the <Exam> exam"
    headline = f"passed the {exam} exam"
    head_font, lines = fit_lines(d, headline, FONT_BOLD, sx(900), max_lines=3, start_size=sy(78), min_size=sy(42))
    step = int(head_font.size * 1.12)
    block_h = step * len(lines)
    center_y = sy(680)
    y = center_y - block_h // 2 + int(head_font.size * 0.45)
    for ln in lines:
        d.text((sx(80), y), ln, font=head_font, fill=NAVY, anchor="lm")
        y += step

    # 4. Rounded progress bar
    bar_x0, bar_x1 = sx(80), sx(1000)
    bar_y0, bar_y1 = sy(818), sy(834)
    radius = max(4, (bar_y1 - bar_y0) // 2)
    d.rounded_rectangle([bar_x0, bar_y0, bar_x1, bar_y1], radius=radius, fill=TRACK_BLUE)
    fill_w = max(radius * 2, int((bar_x1 - bar_x0) * max(0.0, min(100.0, pct)) / 100.0))
    if pct > 0:
        d.rounded_rectangle([bar_x0, bar_y0, min(bar_x1, bar_x0 + fill_w), bar_y1], radius=radius, fill=ROYAL_BLUE)

    # 5. Bar labels
    lbl_font = load_font(FONT_BOLD, sy(24))
    d.text((bar_x0, sy(865)), f"Passed  {pct:.1f}%", font=lbl_font, fill=ROYAL_BLUE, anchor="lm")
    d.text((bar_x1, sy(865)), f"Did not pass  {fail_pct:.1f}%", font=lbl_font, fill=NAVY, anchor="rm")

    # 6. Navy banner line 1 & line 2
    line1 = f"{passed:,} of {examinees:,} passed the {meta.get('month', '')} {year} exam"
    f1 = fit_single(d, line1, FONT_BOLD, sx(880), sy(36))
    d.text((sx(80), sy(976)), line1, font=f1, fill=WHITE, anchor="lm")

    line2 = f"Announced by the {org}, {announced_date_label(meta)}"
    f2 = fit_single(d, line2, FONT_REG, sx(760), sy(28))
    d.text((sx(80), sy(1055)), line2, font=f2, fill=SOFT_BLUE, anchor="lm")

    img.save(out_path, "JPEG", quality=92)


def hashtag_from(text):
    words = re.findall(r"[A-Za-z0-9]+", text)
    return "".join(w[:1].upper() + w[1:] for w in words)


def build_caption(meta, pct, code, info):
    exam = str(meta["exam"]).strip()
    month = str(meta["month"]).strip()
    year = str(meta["year"]).strip()
    passed = int(meta["passed"])
    examinees = int(meta["examinees"])
    org = "CSC" if meta.get("source_org") == "CSC" else "PRC"
    full_name = info["full_name"] if info else f"{exam} Licensure Examination"

    pct_str = f"{pct:.1f}%"
    headline = bold_italic(f"{passed:,} out of {examinees:,} ({pct_str}) examinees passed!")
    code_part = f" ({code})" if code else ""
    body = f"{org} announced that {pct_str} of the examinees passed in the {month} {year} {full_name}{code_part}!"

    prof_tag = hashtag_from(exam)
    tags = []
    if code:
        clean_code = re.sub(r"[^A-Za-z0-9]", "", code)
        if clean_code:
            tags.append(f"#{clean_code}Results{year}")
    if prof_tag:
        tags.append(f"#{prof_tag}")
    tags.append("#CivilServiceExam" if org == "CSC" else "#BoardExamResult")
    tags.append(f"#{org}")

    return "\n\n".join(
        [
            headline,
            body,
            bold("► Full list via link in bio ◄"),
            f"~Source: {org} Official",
            "\n".join(tags),
        ]
    )


def load_json(path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except (OSError, ValueError):
        return default


def alert(text):
    print(text)
    if TG_T and TG_C and not DRY:
        try:
            requests.post(
                f"https://api.telegram.org/bot{TG_T}/sendMessage",
                json={"chat_id": TG_C, "text": text},
                timeout=20,
            )
        except requests.RequestException as ex:
            print("telegram failed:", ex)


def quick_post_done(slug):
    sent = load_json(QUICK_SENT_F, [])
    return any(x.get("slug") == slug for x in sent)


def candidate_slugs():
    if FORCE:
        return [FORCE]
    now_ms = datetime.now(timezone.utc).timestamp() * 1000
    cutoff_ms = MAX_AGE_DAYS * 86400 * 1000
    slugs = []
    for r in load_json(RELEASES_F, []):
        slug = str(r.get("slug") or "").strip()
        at_ms = int(r.get("at") or 0)
        if slug and (not at_ms or (now_ms - at_ms) <= cutoff_ms):
            slugs.append(slug)
    return slugs


def cmd_prepare():
    template = find_template()
    if not template:
        alert("⚠️ Summary Post: template PNG missing in summary/. Upload your card template there.")
        return

    state = {} if (DRY or FORCE) else load_json(STATE_F, {})
    made = 0

    for slug in candidate_slugs():
        data_file = DATA / f"{slug}.json"
        if not data_file.exists():
            print(f"skip {slug}: data file missing")
            continue
        if not FORCE and not DRY and slug in state:
            continue
        if not FORCE and not quick_post_done(slug):
            print(f"waiting on quick-post for {slug}")
            continue

        meta = json.loads(data_file.read_text()).get("meta") or {}
        passed = int(meta.get("passed") or 0)
        examinees = int(meta.get("examinees") or 0)
        if examinees <= 0 or passed <= 0 or passed > examinees:
            print(f"skip {slug}: missing/invalid examinees ({passed}/{examinees})")
            continue

        pct = round((passed / examinees) * 100.0, 1)
        fail_pct = round(max(0.0, 100.0 - pct), 1)
        code, info = find_code(meta.get("exam", ""))

        CARDS.mkdir(exist_ok=True)
        card_path = CARDS / f"{slug}.jpeg"
        draw_card(template, meta, pct, fail_pct, card_path)

        message = build_caption(meta, pct, code, info)
        image_url = f"https://raw.githubusercontent.com/{REPO}/main/summary/cards/{card_path.name}"

        print("=" * 60)
        print("SLUG     :", slug)
        print("RATE     :", f"{pct:.1f}% ({passed:,} / {examinees:,})")
        print("IMAGE URL:", image_url)
        print(message)

        if DRY:
            made += 1
            continue

        state[slug] = {
            "status": "pending",
            "exam": meta.get("exam", ""),
            "passed": passed,
            "examinees": examinees,
            "pct": pct,
            "message": message,
            "image_url": image_url,
            "tries": 0,
            "created": datetime.now(MANILA).isoformat(timespec="seconds"),
        }
        made += 1

    if not DRY:
        STATE_F.write_text(json.dumps(state, indent=2))
    print(f"summary cards prepared: {made}")


def cmd_send():
    if DRY:
        print("DRY_RUN is true: skipping Facebook send")
        return
    if os.environ.get("SUMMARY_POST_ON") != "true" and not FORCE:
        print("SUMMARY_POST_ON is not 'true': nothing is posted")
        return

    state = load_json(STATE_F, {})
    now = datetime.now(MANILA)

    for slug, entry in list(state.items()):
        if entry.get("status") != "pending":
            continue
        if not FORCE and not quick_post_done(slug):
            print(f"still waiting on quick-post for {slug}")
            continue
        if not has_credentials():
            alert(f"⚠️ Summary Post failed for {slug}: FB_PAGE_TOKEN secret is missing.")
            STATE_F.write_text(json.dumps(state, indent=2))
            return

        entry["tries"] = int(entry.get("tries", 0)) + 1
        # Option B: no link in caption and no first comment
        res = publish_photos(entry["message"], [entry["image_url"]], comment=None)
        if res["ok"]:
            entry["status"] = "posted"
            entry["posted_at"] = now.isoformat(timespec="seconds")
            if res.get("post_id"):
                entry["post_id"] = res["post_id"]
            alert(f"📊 Summary Post sent: {entry.get('exam', slug)} ({entry.get('pct')}%)")
        else:
            why = res["error"][:150]
            print(f"summary post failed ({entry['tries']}/5): {why}")
            if entry["tries"] >= 5:
                entry["status"] = "failed"
                alert(f"⚠️ Summary Post dropped for {slug} after 5 tries: {why}")

    STATE_F.write_text(json.dumps(state, indent=2))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "prepare":
        cmd_prepare()
    elif cmd == "send":
        cmd_send()
    else:
        sys.exit("use: python agencies/prc/post-to-fb/after-release/summary/summary_post.py prepare   or   python agencies/prc/post-to-fb/after-release/summary/summary_post.py send")
