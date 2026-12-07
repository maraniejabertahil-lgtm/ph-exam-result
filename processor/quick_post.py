"""Quick Post: builds one Facebook post for a results list and sends it to Make.
Run by .github/workflows/quick-post.yml right after the list is live on the website.
Only this file and quick-post.yml touch Facebook. The site pipelines never post.
"""
import json, os, re, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
CODES = json.loads((ROOT / "facebook" / "exam_codes.json").read_text())
SENT_F = ROOT / "facebook" / "sent.json"
SITE = CFG["site_url"].rstrip("/")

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


if not slug:
    print("no slug given, nothing to do")
    raise SystemExit(0)

src = ROOT / "data" / f"{slug}.json"
if not src.exists():
    print(f"no data file for {slug}, nothing to do")
    raise SystemExit(0)

sent = json.loads(SENT_F.read_text()) if SENT_F.exists() else []
if not dry and any(x.get("slug") == slug for x in sent):
    print(f"{slug} was already sent, skipping")
    raise SystemExit(0)

m = json.loads(src.read_text())["meta"]
exam, month, year = m["exam"], m["month"], str(m["year"])
code, info = find_code(exam)
full = info["full_name"] if info else exam
short = info["short_name"] if info else exam.upper()
link = f"{SITE}/{slug}/"
image_url = f"{SITE}/posts/quick/IMG_1197.jpeg"

# Second line and hashtag. Hashtags keep only letters and numbers (hyphens and spaces removed).
if code:
    tag = re.sub(r"[^A-Za-z0-9]", "", code) + "Results" + year
    details = f"{month} {year} {full} ({code}) Results"
else:
    tag = re.sub(r"[^A-Za-z0-9]", "", exam) + "Results" + year
    details = f"{month} {year} {exam} Results"
    tg(f"⚠️ Quick Post: no exam code for '{exam}'. The plain-name fallback was used. "
       f"Add this exam to facebook/exam_codes.json.")

# Headline: profession title, exam code, year, then RESULTS ARE OUT!
title = TITLES.get(code, exam) if code else exam
if code and code not in TITLES:
    tg(f"⚠️ Quick Post: no profession title for '{code}'. The exam name was used in the headline. "
       f"Add this code to TITLES in processor/quick_post.py.")
headline_text = f"{title.upper()} ({code}) {year} RESULTS ARE OUT!" if code else f"{title.upper()} {year} RESULTS ARE OUT!"
headline = bold(headline_text)
extra_tags = "#CivilServiceExam\n#CSC" if m.get("source_org") == "CSC" else "#BoardExamResult\n#PRC"
msg = "\n\n".join([headline, f"► View here: {link}", details, f"#{tag}\n{extra_tags}"])

print("---- CAPTION ----")
print(msg)
print("---- PICTURE ----")
print(image_url)

if not link_ok(link):
    tg(f"⚠️ Quick Post HELD for {slug}: the results page did not open. Nothing was posted.")
    print("results page did not open, post held")
    raise SystemExit(1)

if dry:
    print("DRY RUN: nothing was sent and nothing was saved")
    raise SystemExit(0)

if not HOOK:
    tg(f"⚠️ Quick Post failed for {slug}: FB_WEBHOOK_URL secret is missing.")
    raise SystemExit(1)

try:
    r = requests.post(HOOK, json={"message": msg, "link": link, "image_url": image_url,
                                  "exam": exam, "slug": slug}, timeout=30)
    ok, status, body = r.ok, str(r.status_code), r.text[:150]
except requests.RequestException as e:
    ok, status, body = False, "error", str(e)[:150]

if not ok:
    tg(f"⚠️ Quick Post failed for {slug}: {status} {body}")
    raise SystemExit(1)

# Record the post only after Make accepted it, so a failed send can be retried.
sent.append({"slug": slug, "exam": exam, "code": code or "", "tag": tag,
             "at": int(time.time() * 1000)})
SENT_F.parent.mkdir(parents=True, exist_ok=True)
SENT_F.write_text(json.dumps(sent[-500:], indent=2))

tg(f"Quick Post sent: {short}\n{link}")
print("sent", slug)
