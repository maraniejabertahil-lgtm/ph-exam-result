"""Social posts: TOPNOTCHERS and TOP SCHOOLS, sent to the Facebook Page (Graph API).
Each post is the site's scan as a photo, with the approved caption. Its link goes in the first comment.
Stands alone: imports nothing from the other pipelines.
The first run only records what already exists, so nothing old is posted again.
Nothing posts while SOCIAL_POST_ON is not "true" (a manual FORCE_SLUG test is the only exception).
"""
import io, json, os, re, sys
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
SITE = CFG["site_url"].rstrip("/")
DATA = ROOT / "data"
STATE_F = ROOT / "social" / "posted.json"
CODES = {k: v for k, v in json.loads((ROOT / "facebook" / "exam_codes.json").read_text()).items()
         if not k.startswith("_")}
GRAPH = "https://graph.facebook.com/v27.0"
TOKEN = os.environ.get("FB_PAGE_TOKEN", "")
PAGE_ID = os.environ.get("FB_PAGE_ID", "")
TG_T = os.environ.get("TELEGRAM_BOT_TOKEN")
TG_C = os.environ.get("TELEGRAM_CHAT_ID")
DRY = os.environ.get("DRY_RUN") == "true"
FORCE = os.environ.get("FORCE_SLUG", "").strip()   # manual test only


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
    """The two posts a list can have: topnotchers and schools, each with its first scan."""
    out = []
    for kind, field in (("topnotchers", "topnotchers_scans"), ("schools", "schools_scans")):
        scans = meta.get(field) or []
        if scans:
            out.append((kind, ROOT / scans[0].lstrip("/")))
    return out


# ---------------------------------------------------------------- the approved text
def caption(meta, kind):
    exam, month, year = meta["exam"], meta["month"], str(meta["year"])
    code = code_for(exam)
    tag = f"#{code}Results{year}" if code else f"#{re.sub(r'[^A-Za-z0-9]', '', exam)}Results{year}"
    heading = "TOPNOTCHERS" if kind == "topnotchers" else "TOP SCHOOLS"
    return "\n".join([
        f"{bold(heading)}: {month} {year} {exam}",
        f"{bold_italic('View here')}: see the link in the comments ▼",
        f"Congratulations to the new Registered {exam}!",
        f"({bold_italic('Source')}: PRC Official Website)",
        "",
        tag,
        "#BoardExamResult",
        "#PRC",
    ])


def comment_text(meta, kind):
    link = f"{SITE}/results/{meta['slug']}/{kind}/"
    return f"{bold_italic('View here')}: {link}"


# ---------------------------------------------------------------- sending
def send_photo(message, scan):
    """Upload the scan unpublished, then create the Page post from it. Returns the post id."""
    buf = io.BytesIO()
    Image.open(scan).convert("RGB").save(buf, "JPEG", quality=92)
    buf.seek(0)
    up = requests.post(f"{GRAPH}/{PAGE_ID}/photos",
                       data={"published": "false", "access_token": TOKEN},
                       files={"source": ("scan.jpg", buf, "image/jpeg")}, timeout=90)
    up_body = up.json() if up.content else {}
    if not up.ok or "id" not in up_body:
        raise RuntimeError(f"upload HTTP {up.status_code}: {str(up_body)[:200]}")
    post = requests.post(f"{GRAPH}/{PAGE_ID}/feed",
                         data={"message": message,
                               "attached_media[0]": json.dumps({"media_fbid": up_body["id"]}),
                               "access_token": TOKEN}, timeout=60)
    post_body = post.json() if post.content else {}
    if not post.ok or "id" not in post_body:
        raise RuntimeError(f"post HTTP {post.status_code}: {str(post_body)[:200]}")
    return post_body["id"]


def send_comment(post_id, text):
    r = requests.post(f"{GRAPH}/{post_id}/comments",
                      data={"message": text, "access_token": TOKEN}, timeout=60)
    body = r.json() if r.content else {}
    if not r.ok:
        raise RuntimeError(f"comment HTTP {r.status_code}: {str(body)[:200]}")
    return body.get("id", "")


# ---------------------------------------------------------------- main
def main():
    all_lists = lists()
    if not STATE_F.exists():
        state = {f"{m['slug']}|{k}": {"status": "baseline"} for m in all_lists for k, _ in jobs_for(m)}
        STATE_F.parent.mkdir(exist_ok=True)
        STATE_F.write_text(json.dumps(state, indent=1))
        print(f"first run: recorded {len(state)} existing post(s), nothing sent")
        return

    state = json.loads(STATE_F.read_text())
    if os.environ.get("SOCIAL_POST_ON") != "true" and not FORCE:
        print("SOCIAL_POST_ON is not 'true': nothing is posted")
        return
    if not (TOKEN and PAGE_ID):
        alert("⚠️ Social post: FB_PAGE_TOKEN or FB_PAGE_ID is missing.")
        sys.exit(1)

    sent = 0
    for meta in all_lists:
        slug = meta["slug"]
        for kind, scan in jobs_for(meta):
            key = f"{slug}|{kind}"
            status = state.get(key, {}).get("status")
            if status in ("posted", "baseline") and FORCE != slug:
                continue

            # The photo is up, but its link comment failed earlier: retry only the comment.
            if status == "photo_only" and FORCE != slug:
                post_id = state[key]["post_id"]
                if DRY:
                    print("DRY RUN: would retry the comment for", key)
                    continue
                try:
                    send_comment(post_id, comment_text(meta, kind))
                    state[key] = {"status": "posted", "post_id": post_id}
                    sent += 1
                    alert(f"📣 Social post comment added: {key}")
                except Exception as e:
                    alert(f"⚠️ Social post: comment still failing for {key}: {str(e)[:150]}")
                continue

            if not scan.exists():
                alert(f"⚠️ Social post: scan file missing for {key}")
                continue
            if DRY:
                print("DRY RUN", key, "\n--- caption ---\n", caption(meta, kind),
                      "\n--- first comment ---\n", comment_text(meta, kind), "\n", scan)
                continue
            try:
                post_id = send_photo(caption(meta, kind), scan)
            except Exception as e:
                alert(f"⚠️ Social post failed for {key}: {str(e)[:200]}")
                continue
            try:
                send_comment(post_id, comment_text(meta, kind))
                state[key] = {"status": "posted", "post_id": post_id}
            except Exception as e:
                state[key] = {"status": "photo_only", "post_id": post_id}
                alert(f"⚠️ Social post: photo is up for {key}, but the link comment failed: {str(e)[:150]}")
                continue
            sent += 1
            alert(f"📣 Social post sent: {key}")

    if not DRY:
        STATE_F.write_text(json.dumps(state, indent=1))
    print(f"sent: {sent}")


if __name__ == "__main__":
    main()
