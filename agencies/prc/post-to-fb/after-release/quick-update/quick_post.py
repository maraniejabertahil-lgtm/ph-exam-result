"""Quick Post: one Facebook post with the reusable "Results Are Out!" graphic.
Runs in two steps (.github/workflows/quick-post.yml):
  prepare  validate the exam data, image, and caption (nothing is sent)
  send     verify the live results page opens, then post directly to Facebook via Graph API
Only this file and quick-post.yml touch Facebook. The site pipelines never post.
"""
import json, os, re, sys, time
from pathlib import Path
from urllib.parse import quote
import requests

ROOT = Path(__file__).resolve().parents[5]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from facebook.fb_api import has_credentials, publish_photos
CFG = json.loads((ROOT / "config.json").read_text())
CODES = json.loads((ROOT / "facebook" / "exam_codes.json").read_text())
SENT_F = ROOT / "facebook" / "sent.json"
QUICK_DIR = ROOT / "posts" / "quick"
CARD_CANDIDATES = [
    QUICK_DIR / "Schedule Advisory - Facebook announcement - Results are out.jpeg",
    QUICK_DIR / "results-are-out.jpeg",
]
CARD = next((p for p in CARD_CANDIDATES if p.exists()), CARD_CANDIDATES[0])
SITE = CFG["site_url"].rstrip("/")
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")

COMMAND = sys.argv[1] if len(sys.argv) > 1 else ""
slug = os.environ.get("SLUG", "").strip()
dry = os.environ.get("DRY_RUN") == "true"
TG_T = os.environ.get("TELEGRAM_BOT_TOKEN")
TG_C = os.environ.get("TELEGRAM_CHAT_ID")

# Profession title for the headline, by exam code (from the PRC reference list).
TITLES = {
    "AELE": "Aeronautical Engineer",
    "ABELE": "Agricultural and Biosystems Engineer",
    "AgLE": "Agriculturist",
    "LEA": "Architect",
    "CPALE": "Certified Public Accountant",
    "ChELE": "Chemical Engineer",
    "CLE": "Chemist",
    "CTLE": "Chemical Technician",
    "CELE": "Civil Engineer",
    "LEC": "Criminologist",
    "CuBLE": "Customs Broker",
    "DLE": "Dentist",
    "DHLE": "Dental Hygienist",
    "DTLE": "Dental Technologist",
    "REELE": "Registered Electrical Engineer",
    "RMELE": "Registered Master Electrician",
    "EELE": "Electronics Engineer",
    "ETLE": "Electronics Technician",
    "EnPLE": "Environmental Planner",
    "FPLE": "Fisheries Professional",
    "PFTLE": "Professional Food Technologist",
    "PFLE": "Forester",
    "GELE": "Geodetic Engineer",
    "GLE": "Geologist",
    "GCLE": "Guidance Counselor",
    "LEID": "Interior Designer",
    "LALE": "Landscape Architect",
    "LLE": "Librarian",
    "MPLE": "Master Plumber",
    "MELE": "Mechanical Engineer",
    "CPMLE": "Certified Plant Mechanic",
    "PME-OETE": "Professional Mechanical Engineer",
    "MTLE": "Medical Technologist",
    "PLE": "Physician",
    "QA-FMP": "Foreign Medical Professional",
    "MetELE": "Metallurgical Engineer",
    "MidLE": "Midwife",
    "MinELE": "Mining Engineer",
    "NALE": "Naval Architect",
    "NLE": "Registered Nurse",
    "NDLE": "Nutritionist-Dietitian",
    "OLE": "Optometrist",
    "OPSCLE": "Ocular Pharmacologist",
    "PhLE": "Pharmacist",
    "PTLE": "Physical Therapist",
    "OTLE": "Occupational Therapist",
    "LEPT": "Professional Teacher",
    "PsLE": "Psychologist",
    "PmLE": "Psychometrician",
    "RTLE": "Radiologic Technologist",
    "XTLE": "X-Ray Technologist",
    "REALE": "Real Estate Appraiser",
    "REBLE": "Real Estate Broker",
    "RECLE": "Real Estate Consultant",
    "ResTLE": "Respiratory Therapist",
    "SELE": "Sanitary Engineer",
    "SWLE": "Social Worker",
    "SLPLE": "Speech-Language Pathologist",
    "VLE": "Veterinarian",
}


def bold(text):
    """Turn letters and numbers into bold characters that Facebook shows in bold."""
    out = []
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(chr(0x1D400 + ord(ch) - ord("A")))
        elif "a" <= ch <= "z":
            out.append(chr(0x1D41A + ord(ch) - ord("a")))
        elif "0" <= ch <= "9":
            out.append(chr(0x1D7CE + ord(ch) - ord("0")))
        else:
            out.append(ch)
    return "".join(out)


def tg(text):
    """Send a Telegram alert. Never stops the run if Telegram itself fails."""
    if TG_T and TG_C:
        try:
            requests.post(f"https://api.telegram.org/bot{TG_T}/sendMessage",
                          json={"chat_id": TG_C, "text": text}, timeout=20)
        except requests.RequestException as e:
            print("telegram failed:", e)


def find_code(exam):
    """Find the exam code. Accepts the full PRC name or the shorter name used in the data files."""
    want = " ".join(exam.split()).lower()
    for code, info in CODES.items():
        if code.startswith("_"):
            continue
        full = " ".join(info["full_name"].split()).lower()
        short_form = full.replace(" licensure examination", "").replace("licensure examination for ", "")
        if want in (full, short_form):
            return code, info
    return None, None


def build_caption(meta, code, info):
    """The caption: headline, details line and hashtags. No link in the caption."""
    exam, month, year = meta["exam"], meta["month"], str(meta["year"])
    full = info["full_name"] if info else exam
    if code:
        tag = re.sub(r"[^A-Za-z0-9]", "", code) + "Results" + year
        details = f"{month} {year} {full} ({code}) Results"
    else:
        tag = re.sub(r"[^A-Za-z0-9]", "", exam) + "Results" + year
        details = f"{month} {year} {exam} Results"
        tg(f"⚠️ Quick Post: no exam code for '{exam}'. The plain-name fallback was used. "
           f"Add this exam to facebook/exam_codes.json.")
    title = TITLES.get(code, exam) if code else exam
    if code and code not in TITLES:
        tg(f"⚠️ Quick Post: no profession title for '{code}'. The exam name was used in the headline. "
           f"Add this code to TITLES in agencies/prc/post-to-fb/after-release/quick-update/quick_post.py.")
    headline_text = f"{title.upper()} ({code}) {year} RESULTS ARE OUT!" if code else f"{title.upper()} {year} RESULTS ARE OUT!"
    extra_tags = "#CivilServiceExam\n#CSC" if meta.get("source_org") == "CSC" else "#BoardExamResult\n#PRC"
    msg = "\n\n".join([bold(headline_text), bold("► Full list available via the link in my bio ◄"), details, f"#{tag}\n{extra_tags}"])
    return msg, tag


def picture_url():
    return f"https://raw.githubusercontent.com/{REPO}/main/posts/quick/{quote(CARD.name)}"


def load_sent():
    return json.loads(SENT_F.read_text()) if SENT_F.exists() else []


def save_sent(sent):
    SENT_F.parent.mkdir(parents=True, exist_ok=True)
    SENT_F.write_text(json.dumps(sent[-500:], indent=2))


def link_ok(url):
    """Check the results page opens. Tries 3 times, because a new deploy can take a moment."""
    for i in range(3):
        try:
            r = requests.get(url, timeout=20, allow_redirects=True)
            if r.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(10 * (i + 1))
    return False


def picture_ready(url):
    """Check the picture is reachable on GitHub."""
    for i in range(3):
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(5 * (i + 1))
    return False


def build_manifest():
    if not slug:
        print("no slug given, nothing to do")
        return None
    src = ROOT / "data" / f"{slug}.json"
    if not src.exists():
        print(f"no data file for {slug}, nothing to do")
        return None
    if not dry and any(x.get("slug") == slug for x in load_sent()):
        print(f"{slug} was already sent, skipping")
        return None
    if not CARD.exists():
        tg(f"⚠️ Quick Post HELD for {slug}: {CARD.name} is missing in posts/quick/. Nothing was posted.")
        raise SystemExit(1)

    meta = json.loads(src.read_text())["meta"]
    code, info = find_code(meta["exam"])
    msg, tag = build_caption(meta, code, info)
    return {
        "slug": slug,
        "exam": meta["exam"],
        "tag": tag,
        "code": code or "",
        "message": msg,
        "image_url": picture_url(),
    }


def prepare():
    man = build_manifest()
    if not man:
        return
    print("---- CAPTION ----")
    print(man["message"])
    print("---- PICTURE ----")
    print(man["image_url"])
    if dry:
        print("DRY RUN: caption and image checked, nothing will be sent")


def send():
    man = build_manifest()
    if not man:
        return
    if dry:
        print("DRY RUN: nothing was sent and nothing was saved")
        return
    if not has_credentials():
        tg(f"⚠️ Quick Post failed for {slug}: FB_PAGE_TOKEN secret is missing.")
        raise SystemExit(1)
    if not picture_ready(man["image_url"]):
        tg(f"⚠️ Quick Post HELD for {slug}: {CARD.name} is not reachable on GitHub. Nothing was posted.")
        raise SystemExit(1)
    if not link_ok(f"{SITE}/{slug}/"):
        tg(f"⚠️ Quick Post HELD for {slug}: the results page did not open. Nothing was posted.")
        raise SystemExit(1)

    res = publish_photos(
        man["message"],
        [man["image_url"]],
        comment=f"View full list here: {SITE}/{slug}/",
    )
    if not res["ok"]:
        tg(f"⚠️ Quick Post failed for {slug}: {res['error'][:180]}")
        raise SystemExit(1)

    # Record the post only after Facebook accepted it, so a failed send can be retried.
    sent = load_sent()
    sent.append({"slug": slug, "exam": man["exam"], "code": man["code"], "tag": man["tag"],
                 **({"post_id": res["post_id"]} if res.get("post_id") else {}),
                 "at": int(time.time() * 1000)})
    save_sent(sent)
    tg(f"Quick Post sent: {man['exam']}\n{SITE}/{slug}/")
    print("sent", slug)


if __name__ == "__main__":
    if COMMAND == "prepare":
        prepare()
    elif COMMAND == "send":
        send()
    else:
        sys.exit("use: python agencies/prc/post-to-fb/after-release/quick-update/quick_post.py prepare   or   python agencies/prc/post-to-fb/after-release/quick-update/quick_post.py send")
