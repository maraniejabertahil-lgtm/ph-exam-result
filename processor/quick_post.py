"""Quick Post: one Facebook post with the first two pages of the Successful Examinees roll.
Runs in two steps (.github/workflows/quick-post.yml):
  prepare  make the two picture files, the caption and a small manifest (nothing is sent)
  send     after the pictures are saved on GitHub, send the post to Make
Only this file and quick-post.yml touch Facebook. The site pipelines never post.
"""
import json, os, re, sys, time
from pathlib import Path
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
CODES = json.loads((ROOT / "facebook" / "exam_codes.json").read_text())
SENT_F = ROOT / "facebook" / "sent.json"
CARDS = ROOT / "posts" / "quick" / "cards"
SITE = CFG["site_url"].rstrip("/")
REPO = os.environ.get("GITHUB_REPOSITORY", "maraniejabertahil-lgtm/ph-exam-result")
PAGES_NEEDED = 2

COMMAND = sys.argv[1] if len(sys.argv) > 1 else ""
slug = os.environ.get("SLUG", "").strip()
dry = os.environ.get("DRY_RUN") == "true"
TG_T = os.environ.get("TELEGRAM_BOT_TOKEN")
TG_C = os.environ.get("TELEGRAM_CHAT_ID")
HOOK = os.environ.get("FB_WEBHOOK_URL")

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
           f"Add this code to TITLES in processor/quick_post.py.")
    headline_text = f"{title.upper()} ({code}) {year} RESULTS ARE OUT!" if code else f"{title.upper()} {year} RESULTS ARE OUT!"
    extra_tags = "#CivilServiceExam\n#CSC" if meta.get("source_org") == "CSC" else "#BoardExamResult\n#PRC"
    msg = "\n\n".join([bold(headline_text), bold("► Full list available via the link in my bio ◄"), details, f"#{tag}\n{extra_tags}"])
    return msg, tag


def picture_url(name):
    return f"https://raw.githubusercontent.com/{REPO}/main/posts/quick/cards/{name}"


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
    """Check the picture is already on GitHub. Tries 8 times, because GitHub can take a moment."""
    for i in range(8):
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(15)
    return False


def prepare():
    if not slug:
        print("no slug given, nothing to do")
        return
    src = ROOT / "data" / f"{slug}.json"
    if not src.exists():
        print(f"no data file for {slug}, nothing to do")
        return
    if not dry and any(x.get("slug") == slug for x in load_sent()):
        print(f"{slug} was already sent, skipping")
        return

    meta = json.loads(src.read_text())["meta"]
    code, info = find_code(meta["exam"])
    msg, tag = build_caption(meta, code, info)

    scans = (meta.get("scans") or [])[:PAGES_NEEDED]
    if len(scans) < PAGES_NEEDED:
        tg(f"⚠️ Quick Post HELD for {slug}: it has {len(scans)} roll page(s) and two are needed. Nothing was posted.")
        raise SystemExit(1)

    CARDS.mkdir(parents=True, exist_ok=True)
    images = []
    for i, rel in enumerate(scans, start=1):
        scan = ROOT / rel.lstrip("/")
        if not scan.exists():
            tg(f"⚠️ Quick Post HELD for {slug}: roll page {rel} is missing. Nothing was posted.")
            raise SystemExit(1)
        name = f"{slug}-{i}.jpeg"
        Image.open(scan).convert("RGB").save(CARDS / name, "JPEG", quality=92)
        images.append(picture_url(name))

    manifest = {"slug": slug, "exam": meta["exam"], "tag": tag, "code": code or "",
                "message": msg, "images": images, "created": int(time.time() * 1000)}
    (CARDS / f"{slug}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))

    print("---- CAPTION ----")
    print(msg)
    print("---- PICTURES ----")
    for u in images:
        print(u)
    if dry:
        print("DRY RUN: pictures and caption made, nothing will be sent")


def send():
    if not slug:
        print("no slug given, nothing to do")
        return
    mf = CARDS / f"{slug}.json"
    if not mf.exists():
        print(f"no pictures prepared for {slug}, nothing to send")
        return
    man = json.loads(mf.read_text())
    sent = load_sent()
    if not dry and any(x.get("slug") == slug for x in sent):
        print(f"{slug} was already sent, skipping")
        return
    if dry:
        print("DRY RUN: nothing was sent and nothing was saved")
        return
    if not HOOK:
        tg(f"⚠️ Quick Post failed for {slug}: FB_WEBHOOK_URL secret is missing.")
        raise SystemExit(1)
    for url in man["images"]:
        if not picture_ready(url):
            tg(f"⚠️ Quick Post HELD for {slug}: a picture is not on GitHub yet. Nothing was posted.")
            raise SystemExit(1)
    if not link_ok(f"{SITE}/{slug}/"):
        tg(f"⚠️ Quick Post HELD for {slug}: the results page did not open. Nothing was posted.")
        raise SystemExit(1)

    payload = {"message": man["message"], "image_url": man["images"][0],
               "image_url_2": man["images"][1], "slug": slug, "exam": man["exam"]}
    try:
        r = requests.post(HOOK, json=payload, timeout=30)
        ok, status, body = r.ok, str(r.status_code), r.text[:150]
    except requests.RequestException as e:
        ok, status, body = False, "error", str(e)[:150]

    if not ok:
        tg(f"⚠️ Quick Post failed for {slug}: {status} {body}")
        raise SystemExit(1)

    # Record the post only after Make accepted it, so a failed send can be retried.
    sent.append({"slug": slug, "exam": man["exam"], "code": man["code"], "tag": man["tag"],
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
        sys.exit("use: python processor/quick_post.py prepare   or   python processor/quick_post.py send")
