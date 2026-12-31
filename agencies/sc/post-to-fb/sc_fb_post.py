"""Standalone SC Bar & Shari'ah Facebook Publisher.

Lives strictly inside agencies/sc/post-to-fb/ (zero edits to agencies/prc/).
Posts Quick Results update + Topnotchers card scans ONLY (no Law School Performance).
Optional toggle: set SC_SHARIAH_FB=false to skip Facebook posts for Shari'ah Special Bar.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from facebook.fb_api import has_credentials, publish_photos  # noqa: E402

SC_FB_DIR = Path(__file__).resolve().parent
CODES = json.loads((SC_FB_DIR / "exam_codes.json").read_text(encoding="utf-8"))
SENT_F = SC_FB_DIR / "sent.json"
CARDS_DIR = SC_FB_DIR / "cards"

CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SITE = CFG["site_url"].rstrip("/")
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
DRY = os.environ.get("DRY_RUN", "false").lower() == "true"
TG_T = os.environ.get("TELEGRAM_BOT_TOKEN")
TG_C = os.environ.get("TELEGRAM_CHAT_ID")
MAX_PHOTOS = 29

QUICK_CARD_CANDIDATES = [
    SC_FB_DIR / "results-are-out.jpeg",
    ROOT / "posts" / "quick" / "Schedule Advisory - Facebook announcement - Results are out.jpeg",
]


def _map(text: str, upper: int, lower: int, digit: int) -> str:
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


def bold(text: str) -> str:
    return _map(text, 0x1D400, 0x1D41A, 0x1D7CE)


def bold_italic(text: str) -> str:
    return _map(text, 0x1D468, 0x1D482, 0x1D7CE)


def tg(text: str) -> None:
    if DRY or not TG_T or not TG_C:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TG_T}/sendMessage",
            json={"chat_id": TG_C, "text": text}, timeout=20,
        )
    except requests.RequestException:
        pass


def load_sent() -> dict:
    if SENT_F.exists():
        try:
            return json.loads(SENT_F.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_sent(state: dict) -> None:
    SENT_F.write_text(json.dumps(state, indent=2), encoding="utf-8")


def code_for(exam: str) -> tuple[str, dict]:
    if "shari" in exam.lower():
        return "SSBE", CODES["SSBE"]
    return "BAR", CODES["BAR"]


def quick_card_url(card_path: Path) -> str:
    rel = card_path.relative_to(ROOT).as_posix()
    return f"https://raw.githubusercontent.com/{REPO}/main/{'/'.join(quote(p) for p in rel.split('/'))}"


def link_ok(url: str) -> bool:
    for i in range(3):
        try:
            if requests.get(url, timeout=20, allow_redirects=True).status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(8 * (i + 1))
    return False


def cmd_prepare() -> None:
    slug = os.environ.get("SLUG", "").strip()
    if not slug:
        print("No SLUG given.")
        return
    data_f = ROOT / "data" / f"{slug}.json"
    if not data_f.exists():
        print(f"Missing {data_f}")
        return
    meta = json.loads(data_f.read_text(encoding="utf-8")).get("meta") or {}
    if meta.get("source_org") != "SC-BAR":
        print(f"Skip {slug}: not SC-BAR")
        return
    if "shari" in str(meta.get("exam", "")).lower() and os.environ.get("SC_SHARIAH_FB", "true").lower() == "false":
        print(f"SC_SHARIAH_FB=false: skipping {slug}")
        return

    top_scans = (meta.get("topnotchers_scans") or [])[:MAX_PHOTOS]
    if not DRY and top_scans:
        CARDS_DIR.mkdir(parents=True, exist_ok=True)
        for n, rel in enumerate(top_scans, 1):
            src = ROOT / rel.lstrip("/")
            if src.exists():
                Image.open(src).convert("RGB").save(CARDS_DIR / f"{slug}-topnotchers-{n:02d}.jpeg", "JPEG", quality=92)
        print(f"Prepared {len(top_scans)} topnotcher card(s) in {CARDS_DIR}")


def cmd_send() -> None:
    slug = os.environ.get("SLUG", "").strip()
    if not slug:
        return
    data_f = ROOT / "data" / f"{slug}.json"
    if not data_f.exists():
        return
    meta = json.loads(data_f.read_text(encoding="utf-8")).get("meta") or {}
    if meta.get("source_org") != "SC-BAR":
        return
    if "shari" in str(meta.get("exam", "")).lower() and os.environ.get("SC_SHARIAH_FB", "true").lower() == "false":
        print(f"SC_SHARIAH_FB=false: skipping send for {slug}")
        return

    state = load_sent()
    exam, month, year = meta["exam"], meta["month"], str(meta["year"])
    code, info = code_for(exam)
    tag = f"#{code}Results{year}"
    page_url = f"{SITE}/{slug}/"

    q_key = f"{slug}|quick"
    if q_key not in state:
        card = next((p for p in QUICK_CARD_CANDIDATES if p.exists()), None)
        headline = bold(f"{info['short_name']} ({code}) {year} RESULTS ARE OUT!")
        q_msg = "\n\n".join([
            headline,
            bold("► Full list available via the link in my bio ◄"),
            f"{month} {year} {info['full_name']} ({code}) Results",
            f"{tag}\n#PhilippineBar\n#BarExamResult\n#SC",
        ])
        if DRY:
            print("DRY RUN QUICK POST:\n" + q_msg)
        elif card and has_credentials() and link_ok(page_url):
            res = publish_photos(q_msg, [quick_card_url(card)], comment=f"View full list here: {page_url}")
            if res["ok"]:
                state[q_key] = {"at": int(time.time()), "post_id": res.get("post_id")}
                tg(f"📣 SC Quick Post sent: {exam}")

    t_key = f"{slug}|topnotchers"
    top_scans = (meta.get("topnotchers_scans") or [])[:MAX_PHOTOS]
    if top_scans and t_key not in state:
        urls = [
            f"https://raw.githubusercontent.com/{REPO}/main/agencies/sc/post-to-fb/cards/{slug}-topnotchers-{n:02d}.jpeg"
            for n in range(1, len(top_scans) + 1)
        ]
        t_msg = "\n".join([
            f"{bold('TOPNOTCHERS')}: {month} {year} {exam}",
            f"{bold('► Full list available via the link in my bio ◄')}",
            "",
            f"Congratulations to the new {exam} Topnotchers!",
            "",
            f"({bold_italic('Source')}: Supreme Court of the Philippines)",
            "",
            tag,
            "#PhilippineBar",
            "#BarExamResult",
            "#SC",
        ])
        if DRY:
            print("DRY RUN TOPNOTCHERS POST:\n" + t_msg, "\nImages:", urls)
        elif os.environ.get("SOCIAL_POST_ON") == "true" and has_credentials():
            res = publish_photos(t_msg, urls, comment=f"{bold_italic('View here')}: {SITE}/results/{slug}/topnotchers/")
            if res["ok"]:
                state[t_key] = {"at": int(time.time()), "post_id": res.get("post_id")}
                tg(f"🏆 SC Topnotchers Post sent: {exam}")

    if not DRY:
        save_sent(state)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "prepare":
        cmd_prepare()
    elif cmd == "send":
        cmd_send()
    else:
        raise SystemExit("Usage: python agencies/sc/post-to-fb/sc_fb_post.py [prepare|send]")
