"""Reschedule Post: automatic Facebook notice when PRC reschedules an upcoming release date.

Stands alone. Nothing imports it, and it imports nothing from the other pipelines
(only reads facebook/exam_codes.json for the hashtag code).
Triggered via repository_dispatch (type: reschedule-post) from the Cloudflare Worker,
or manually via workflow_dispatch for testing.
"""
import json, os, re, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parents[4]
LATE_DIR = ROOT / "late"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from facebook.fb_api import has_credentials, publish_photos
LOG = LATE_DIR / "rescheduled.json"
CARD = LATE_DIR / "Schedule Advisory - Facebook announcement.jpeg"
MANILA = timezone(timedelta(hours=8))

REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
CODES = {k: v for k, v in json.loads((ROOT / "facebook" / "exam_codes.json").read_text()).items()
         if not k.startswith("_")}
IMAGE_URL = f"https://raw.githubusercontent.com/{REPO}/main/late/{quote(CARD.name)}"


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
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower().replace("&", " and ")).strip()


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def parse_exam(raw):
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
    want = norm(profession)
    for code, info in CODES.items():
        full = re.sub(r"(?i)^licen[sc]ure examination for\s+", "", info["full_name"])
        full = re.sub(r"(?i)\s+licen[sc]ure examination.*$", "", full)
        if norm(full) == want:
            return code, info
    return None, None


def fmt_date(iso):
    try:
        d = date.fromisoformat(iso)
        return f"{d.strftime('%B')} {d.day}, {d.year}"
    except ValueError:
        return iso or "TBA"


def fmt_short(iso):
    try:
        d = date.fromisoformat(iso)
        return f"{d.strftime('%b')} {d.day}, {d.year}"
    except ValueError:
        return iso or "TBA"


def exam_label(item):
    prof, cbt, phase = parse_exam(item.get("exam", ""))
    phase_txt = f" ({phase})" if phase else ""
    cbt_txt = " Computer-Based" if cbt else ""
    when = " ".join(x for x in [item.get("exam_month", ""), str(item.get("exam_year", ""))] if x).strip()
    prefix = f"{when} " if when else ""
    return f"{prefix}{prof}{phase_txt}{cbt_txt} Licensure Examination", prof


def build_caption(changes):
    if len(changes) == 1:
        c = changes[0]
        full_exam, prof = exam_label(c)
        code, _ = find_code(prof)
        yr = str(c.get("new_date") or c.get("old_date") or datetime.now(MANILA).year)[:4]
        tag_base = re.sub(r"[^A-Za-z0-9]", "", code or prof)
        old_txt = fmt_date(c.get("old_date", ""))
        if c.get("kind") == "rescheduled":
            new_txt = fmt_date(c.get("new_date", ""))
            lines = [
                bold("SCHEDULE ADVISORY: TARGET RELEASE RESCHEDULED"),
                "",
                f"The Professional Regulation Commission (PRC) has updated the target release schedule for the {bold_italic(full_exam)}.",
                "",
                f"• {bold('Previous Target Date:')} {old_txt}",
                f"• {bold('New Target Date:')} {bold_italic(new_txt)}",
                "",
                bold("► Full list available via the link in my bio ◄"),
                "",
                f"{bold('Please Note')}: This is an updated provisional schedule and remains subject to official PRC release announcements.",
                "",
                f"• {bold_italic('Stay updated')}: Follow PH Exam Result for timely notices.",
                "",
                f"#{tag_base}Results{yr}",
                "#BoardExamResult",
                "#PRC",
            ]
        else:
            status_label = c.get("new_label") or "To Be Announced (TBA)"
            lines = [
                bold("SCHEDULE ADVISORY: RELEASE POSTPONED (TBA)"),
                "",
                f"The target release of results for the {bold_italic(full_exam)} has been postponed until further notice.",
                "",
                f"• {bold('Previous Target Date:')} {old_txt}",
                f"• {bold('Status:')} {bold_italic(status_label)}",
                "",
                bold("► Full list available via the link in my bio ◄"),
                "",
                f"{bold('Please Note')}: We will post the updated release date as soon as PRC announces the new schedule.",
                "",
                f"• {bold_italic('Stay updated')}: Follow PH Exam Result for timely notices.",
                "",
                f"#{tag_base}Results{yr}",
                "#BoardExamResult",
                "#PRC",
            ]
        slug = f"resched-{slugify(code or prof)}-{c.get('old_date', 'tba')}"
        return "\n".join(lines), slug

    bullets = []
    for c in changes:
        prof, _, phase = parse_exam(c.get("exam", ""))
        name = f"{prof} ({phase})" if phase else prof
        when = " ".join(x for x in [c.get("exam_month", ""), str(c.get("exam_year", ""))] if x).strip()
        if when:
            name = f"{name} ({when})"
        old_s = fmt_short(c.get("old_date", ""))
        new_s = fmt_short(c.get("new_date", "")) if c.get("kind") == "rescheduled" else (c.get("new_label") or "TBA")
        bullets.append(f"• {name}: {old_s} → {new_s}")
    lines = [
        bold("SCHEDULE ADVISORY: UPDATED RELEASE DATES"),
        "",
        "PRC has adjusted the target release dates for the following upcoming board examinations:",
        "",
        *bullets,
        "",
        bold("► Full list available via the link in my bio ◄"),
        "",
        f"{bold('Please Note')}: Target release dates are provisional and remain subject to official PRC release updates.",
        "",
        f"• {bold_italic('Stay updated')}: Follow PH Exam Result for timely notices.",
        "",
        "#BoardExamResult",
        "#PRCSchedule",
        "#PRC",
    ]
    slug = f"resched-batch-{datetime.now(MANILA).strftime('%Y%m%d-%H%M')}"
    return "\n".join(lines), slug


def load_log():
    try:
        data = json.loads(LOG.read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_log(log):
    LOG.write_text(json.dumps(log[-100:], ensure_ascii=False, indent=1))


def alert(text):
    print(text)
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat and os.environ.get("DRY_RUN") != "true":
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text}, timeout=20)
        except requests.RequestException as e:
            print("telegram failed:", e)


def read_changes():
    if os.environ.get("TEST_EXAM"):
        old_d = os.environ.get("TEST_OLD_DATE") or "2026-12-16"
        new_d = os.environ.get("TEST_NEW_DATE") or ""
        label = os.environ.get("TEST_STATUS") or "To Be Announced (TBA)"
        kind = "rescheduled" if new_d else "tba"
        return [{"kind": kind, "exam": os.environ["TEST_EXAM"], "exam_month": "", "exam_year": "",
                 "old_date": old_d, "new_date": new_d, "new_label": "" if new_d else label}], True
    ep = os.environ.get("GITHUB_EVENT_PATH")
    if ep and Path(ep).exists():
        ev = json.loads(Path(ep).read_text())
        payload = ev.get("client_payload") or {}
        changes = payload.get("changes") or []
        return [c for c in changes if c.get("kind") in ("rescheduled", "tba", "removed")], False
    return [], False


def main():
    changes, is_test = read_changes()
    if not changes:
        print("No reschedule changes to post.")
        return
    if not CARD.exists():
        alert(f"⚠️ Reschedule Post: {CARD.name} is missing in late/. Nothing was posted.")
        return

    sig = "|".join(sorted(f"{c.get('kind')}:{c.get('exam')}:{c.get('old_date')}:{c.get('new_date','')}" for c in changes))
    log = load_log()
    if not is_test and any(e.get("sig") == sig and e.get("status") == "posted" for e in log):
        print("Already posted this exact reschedule notice:", sig)
        return

    message, slug = build_caption(changes)
    print("=" * 60)
    print(message)
    print("image_url:", IMAGE_URL)

    if is_test or os.environ.get("DRY_RUN") == "true":
        print("Dry/Test run: skipping Facebook post.")
        return
    if os.environ.get("LATE_POST_ON") != "true":
        print("LATE_POST_ON is not true: skipping Facebook post.")
        return

    if not has_credentials():
        alert("⚠️ Reschedule Post failed: FB_PAGE_TOKEN secret is missing.")
        return

    now = datetime.now(MANILA).isoformat(timespec="seconds")
    res = publish_photos(message, [IMAGE_URL])
    ok, why = res["ok"], res["error"][:150]

    log.append({"sig": sig, "slug": slug, "changes": changes, "message": message,
                "status": "posted" if ok else "failed", "error": "" if ok else why,
                **({"post_id": res["post_id"]} if res.get("post_id") else {}), "at": now})
    save_log(log)

    if ok:
        alert(f"📣 Reschedule Notice posted to Facebook ({len(changes)} exam(s)).")
    else:
        alert(f"⚠️ Reschedule Post failed to send to Facebook: {why}")


if __name__ == "__main__":
    main()
