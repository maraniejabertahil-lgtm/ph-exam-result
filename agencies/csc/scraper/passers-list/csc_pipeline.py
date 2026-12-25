"""Civil Service Commission (CSC) Passer List pipeline.

Follows the same structure as the PRC pipeline:
  inspect   read a CSC Google Drive folder (Professional & Subprofessional) and output JSON summary
  prepare   build shard plan (letter PDFs) for one level (professional | subprofessional)
  shard     download assigned letter PDF(s), extract text or run watermark-cleaned Tesseract OCR
  finish    merge shards in A-Z order, write data/<slug>.json
  scans     render letter PDF pages into compressed WebP scans under scans/<slug>/
"""
import io, json, os, re, shutil, subprocess, sys, time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATA = ROOT / "data"
SCANS = ROOT / "scans"
WORK = ROOT / "work"

HDR = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"}
TESS_ENV = dict(os.environ, OMP_THREAD_LIMIT="1")
FIX = str.maketrans({"0": "O", "1": "I", "5": "S", "8": "B", "|": "I", "!": "I", "_": " ", "’": "'", "`": "'", "—": "-"})
REGION_RE = re.compile(r"^(?:\d{2}|NCR|CAR|ARMM|BARMM|CARAGA)$", re.I)
LETTERS_ORDER = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + ["Ñ", "#"]
MONTHS = {
    "01": "January", "02": "February", "03": "March", "04": "April",
    "05": "May", "06": "June", "07": "July", "08": "August",
    "09": "September", "10": "October", "11": "November", "12": "December",
}


def _detect_lang():
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=5).stdout
        if "spa" in {line.strip() for line in out.splitlines()}:
            return "eng+spa"
    except Exception:
        pass
    return "eng"


def drive_id(url):
    m = re.search(r"/(?:folders|file/d)/([A-Za-z0-9_-]{10,})|[?&]id=([A-Za-z0-9_-]{10,})", str(url or ""))
    return (m.group(1) or m.group(2)) if m else ""


def list_drive_folder(fid, timeout=25):
    url = f"https://drive.google.com/embeddedfolderview?id={fid}#list"
    r = requests.get(url, headers=HDR, timeout=timeout)
    r.raise_for_status()
    out = []
    for href, title in re.findall(r'<a[^>]+href="(https://drive\.google\.com/[^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
        name = re.sub(r"<[^>]+>", "", title).strip()
        item_id = drive_id(href)
        if name and item_id:
            out.append({"name": name, "id": item_id, "href": href, "is_dir": "/folders/" in href})
    return out


def download_drive_pdf(fid, timeout=120):
    sess = requests.Session()
    sess.headers.update(HDR)
    urls = [
        f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t",
        f"https://drive.google.com/uc?export=download&id={fid}",
    ]
    for _ in range(3):
        for u in urls:
            try:
                r = sess.get(u, timeout=timeout, allow_redirects=True)
                if r.status_code != 200:
                    continue
                if r.content[:5] == b"%PDF-":
                    return r.content
                if b"<form" in r.content[:65536].lower():
                    soup = BeautifulSoup(r.text, "html.parser")
                    form = soup.find("form", id="download-form") or soup.find("form")
                    if form and form.get("action"):
                        params = {i["name"]: i.get("value", "") for i in form.find_all("input", {"name": True})}
                        r2 = sess.get(urljoin(r.url, form["action"]), params=params, timeout=timeout, allow_redirects=True)
                        if r2.status_code == 200 and r2.content[:5] == b"%PDF-":
                            return r2.content
            except Exception:
                continue
        time.sleep(2)
    return None


def parse_exam_date(names, fallback_month="", fallback_year=""):
    for nm in names:
        m = re.search(r"(20\d{2})[-_](\d{2})(\d{2})", nm)
        if m:
            y, mm = m.group(1), m.group(2)
            if mm in MONTHS:
                return MONTHS[mm], int(y)
    now = datetime.now(timezone.utc)
    return (fallback_month or now.strftime("%B")), int(fallback_year or now.year)


def letter_key(filename):
    m = re.match(r"^([A-Za-zÑñ])_", filename.strip())
    if m:
        return m.group(1).upper()
    return "#"


def classify_folders(root_url):
    fid = drive_id(root_url)
    if not fid:
        raise ValueError("Invalid Google Drive folder URL")
    items = list_drive_folder(fid)
    dirs = [x for x in items if x["is_dir"]]
    pdfs = [x for x in items if not x["is_dir"] and x["name"].lower().endswith(".pdf")]

    levels = {}
    if dirs:
        for d in dirs:
            low = d["name"].lower()
            lvl = "subprofessional" if "sub" in low else ("professional" if "prof" in low else "")
            if not lvl:
                continue
            files = [f for f in list_drive_folder(d["id"]) if not f["is_dir"] and f["name"].lower().endswith(".pdf")]
            letters = [f for f in files if not re.match(r"^[\^_]?national", f["name"], re.I)] or files
            letters.sort(key=lambda f: (LETTERS_ORDER.index(letter_key(f["name"])) if letter_key(f["name"]) in LETTERS_ORDER else 99, f["name"]))
            levels[lvl] = {"folder_id": d["id"], "folder_name": d["name"], "files": letters}
    elif pdfs:
        letters = [f for f in pdfs if not re.match(r"^[\^_]?national", f["name"], re.I)] or pdfs
        sample = " ".join(f["name"] for f in pdfs[:5]).lower()
        lvl = "subprofessional" if "(sp)" in sample or "sub" in sample else "professional"
        letters.sort(key=lambda f: (LETTERS_ORDER.index(letter_key(f["name"])) if letter_key(f["name"]) in LETTERS_ORDER else 99, f["name"]))
        levels[lvl] = {"folder_id": fid, "folder_name": lvl.title(), "files": letters}
    return levels


def meta_for(level, month, year, drive_url, source_url=""):
    is_sub = level == "subprofessional"
    exam = "Civil Service Exam (Subprofessional)" if is_sub else "Civil Service Exam (Professional)"
    slug = f"{month.lower()}-{year}-cse-ppt-{'subprofessional' if is_sub else 'professional'}"
    return {
        "slug": slug,
        "exam": exam,
        "month": month,
        "year": year,
        "title": f"{month} {year} {exam} Results",
        "source_org": "CSC",
        "source": source_url or drive_url,
        "drive_url": drive_url,
        "level": level,
    }


def cmd_inspect():
    drive_url = os.environ.get("DRIVE_URL", "").strip()
    levels = classify_folders(drive_url)
    all_names = [f["name"] for info in levels.values() for f in info["files"]]
    month, year = parse_exam_date(all_names, os.environ.get("EXAM_MONTH", ""), os.environ.get("EXAM_YEAR", ""))
    out = {
        "drive_url": drive_url,
        "month": month,
        "year": year,
        "levels": {k: {"count": len(v["files"]), "folder_id": v["folder_id"]} for k, v in levels.items()},
    }
    print(json.dumps(out, indent=2))
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a") as f:
            f.write(f"info={json.dumps(out, separators=(',', ':'))}\n")
            f.write(f"has_prof={'true' if levels.get('professional', {}).get('files') else 'false'}\n")
            f.write(f"has_sub={'true' if levels.get('subprofessional', {}).get('files') else 'false'}\n")


def cmd_prepare():
    drive_url = os.environ.get("DRIVE_URL", "").strip()
    level = (os.environ.get("LEVEL") or "professional").strip().lower()
    source_url = os.environ.get("SOURCE_URL", "").strip()
    detected_at = int(os.environ.get("DETECTED_AT") or int(time.time() * 1000))
    levels = classify_folders(drive_url)
    info = levels.get(level)
    if not info or not info["files"]:
        raise SystemExit(f"No letter PDFs found for level '{level}'")
    month, year = parse_exam_date([f["name"] for f in info["files"]], os.environ.get("EXAM_MONTH", ""), os.environ.get("EXAM_YEAR", ""))
    meta = meta_for(level, month, year, drive_url, source_url)
    meta["detected_at"] = detected_at

    WORK.mkdir(parents=True, exist_ok=True)
    files = info["files"]
    total_shards = min(20, len(files))
    job = {"meta": meta, "files": files, "total_shards": total_shards}
    (WORK / "csc_job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1))
    matrix = list(range(total_shards))
    print(f"Prepared {meta['slug']}: {len(files)} letter PDFs across {total_shards} shards")
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a") as f:
            f.write(f"slug={meta['slug']}\n")
            f.write(f"total={total_shards}\n")
            f.write(f"matrix={json.dumps(matrix)}\n")


def _clean_name(s):
    s = s.upper().translate(FIX)
    s = re.sub(r"[^A-ZÑÉÁÍÓÚÜ.,'\- ]", "", s)
    s = re.sub(r"\s*,\s*", ", ", s)
    return re.sub(r"\s+", " ", s).strip(" .-")


def _clean_center(s):
    return re.sub(r"\s+", " ", s).strip(" ._")


def _prep_image(png_path):
    """Remove light-gray csc.gov.ph watermark and boost contrast for crisp OCR."""
    im = Image.open(png_path).convert("L")
    w, h = im.size
    crop = im.crop((0, int(h * 0.165), w, int(h * 0.965)))
    lut = [255 if i > 175 else min(255, int(i * 255 / 175)) for i in range(256)]
    clean_im = crop.point(lut)
    out = str(png_path) + ".clean.png"
    clean_im.save(out)
    return out, clean_im.size


def _parse_tsv_rows(tsv_text, cw, ch):
    words = []
    for line in tsv_text.splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12:
            continue
        txt = parts[11].strip()
        if not txt:
            continue
        try:
            top = int(parts[7]) / ch
            left = int(parts[6]) / cw
            height = int(parts[9]) / ch
        except ValueError:
            continue
        if height > 0.04:
            continue
        words.append((top, left, txt))
    words.sort(key=lambda x: (x[0], x[1]))

    rows_raw, cur_t, cur = [], None, []
    for top, left, txt in words:
        if cur_t is None or abs(top - cur_t) > 0.006:
            if cur:
                rows_raw.append(sorted(cur, key=lambda x: x[0]))
            cur_t, cur = top, [(left, txt)]
        else:
            cur.append((left, txt))
    if cur:
        rows_raw.append(sorted(cur, key=lambda x: x[0]))

    parsed = []
    for row in rows_raw:
        joined = " ".join(t for _, t in row)
        if re.search(r"NOTHING\s+FOLLOWS|NATIONAL\s+LIST|Testing\s+Center|^Career\s+Service", joined, re.I):
            continue
        if re.match(r"^Name\b", joined, re.I) and "region" in joined.lower():
            continue

        has_seq = any(lx < 0.14 and re.match(r"^\d+\.?$", tok) for lx, tok in row)
        reg_idx = None
        for idx, (lx, tok) in enumerate(row):
            if 0.48 <= lx <= 0.64 and REGION_RE.match(tok):
                reg_idx = idx
                break
        if reg_idx is None:
            name_toks = [t for lx, t in row if 0.13 <= lx < 0.55]
            reg_toks = [t for lx, t in row if 0.55 <= lx < 0.61]
            ctr_toks = [t for lx, t in row if lx >= 0.61]
        else:
            name_toks = [t for lx, t in row[:reg_idx] if lx >= 0.13]
            reg_toks = [row[reg_idx][1]]
            ctr_toks = [t for _, t in row[reg_idx + 1:]]

        if not has_seq and not name_toks and not reg_toks and ctr_toks and parsed:
            extra = _clean_center(" ".join(ctr_toks))
            if extra:
                parsed[-1][2] = (parsed[-1][2] + " " + extra).strip()
            continue

        name = _clean_name(" ".join(name_toks))
        if "," not in name and (has_seq or reg_idx is not None):
            name = re.sub(r"^([A-ZÑÉÁÍÓÚÜ'\-]+)\.\s+(.+)$", r"\1, \2", name)
        if len(name) < 4 or ("," not in name and reg_idx is None):
            continue
        region = reg_toks[0].upper() if reg_toks else ""
        center = _clean_center(" ".join(ctr_toks))
        parsed.append([name, region, center])
    return parsed


def _ocr_page_task(args):
    png_path, lang = args
    clean_path, (cw, ch) = _prep_image(png_path)
    res = subprocess.run(
        ["tesseract", clean_path, "stdout", "--psm", "6", "-l", lang, "tsv"],
        capture_output=True, text=True, env=TESS_ENV, timeout=60,
    )
    try:
        Path(clean_path).unlink()
    except OSError:
        pass
    return _parse_tsv_rows(res.stdout, cw, ch)


def _extract_pdf_rows(pdf_bytes, tmp_dir, lang):
    try:
        import pdfplumber
        text_rows = []
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                txt = page.extract_text() or ""
                for line in txt.splitlines():
                    m = re.match(r"^\s*\d+\.\s+([A-ZÑÉÁÍÓÚÜ][^0-9]+?)\s+(\d{2}|NCR|CAR|ARMM|BARMM|CARAGA)\s+(.+)$", line.strip(), re.I)
                    if m:
                        text_rows.append([_clean_name(m.group(1)), m.group(2).upper(), _clean_center(m.group(3))])
        if text_rows:
            return text_rows
    except Exception:
        pass

    pdf_path = tmp_dir / "doc.pdf"
    pdf_path.write_bytes(pdf_bytes)
    subprocess.run(["pdftoppm", "-png", "-r", "220", str(pdf_path), str(tmp_dir / "page")], check=True)
    pngs = sorted(tmp_dir.glob("page-*.png"))
    if not pngs:
        return []
    with Pool(processes=min(os.cpu_count() or 2, len(pngs))) as pool:
        pages_rows = pool.map(_ocr_page_task, [(p, lang) for p in pngs])
    out = []
    for pr in pages_rows:
        out.extend(pr)
    return out


def cmd_shard():
    job = json.loads((WORK / "csc_job.json").read_text())
    shard = int(os.environ["SHARD"])
    total = int(job["total_shards"])
    files = job["files"]
    mine = [(idx, f) for idx, f in enumerate(files) if idx % total == shard]
    lang = _detect_lang()
    results = []
    for idx, f in mine:
        print(f"Shard {shard}: downloading {f['name']}")
        pdf_bytes = download_drive_pdf(f["id"])
        if not pdf_bytes:
            raise RuntimeError(f"Failed to download {f['name']} ({f['id']})")
        tmp_dir = WORK / f"tmp_{shard}_{idx}"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True)
        rows = _extract_pdf_rows(pdf_bytes, tmp_dir, lang)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        print(f"  {f['name']}: {len(rows)} passer(s)")
        results.append({"idx": idx, "file": f["name"], "rows": rows})
    (WORK / f"csc_shard_{shard}.json").write_text(json.dumps(results, ensure_ascii=False))


def cmd_finish():
    job = json.loads((WORK / "csc_job.json").read_text())
    meta = job["meta"]
    chunks = []
    for p in sorted(WORK.glob("csc_shard_*.json")):
        chunks.extend(json.loads(p.read_text()))
    chunks.sort(key=lambda c: c["idx"])

    passers = []
    seq = 0
    for c in chunks:
        for name, region, center in c["rows"]:
            seq += 1
            passers.append([seq, name, region, center])

    if not passers:
        raise SystemExit("No passers extracted across any letter PDFs")

    now_utc = datetime.now(timezone.utc)
    meta.update({
        "count": len(passers),
        "passed": len(passers),
        "examinees": None,
        "method": "pdf-ocr",
        "updated": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "published_on": now_utc.strftime("%B ") + str(now_utc.day) + now_utc.strftime(", %Y"),
        "built_at": int(time.time() * 1000),
        "scans": [],
    })
    DATA.mkdir(parents=True, exist_ok=True)
    out_file = DATA / f"{meta['slug']}.json"
    out_file.write_text(json.dumps({"meta": meta, "passers": passers}, ensure_ascii=False, separators=(",", ":")))
    print(f"Saved {out_file} with {len(passers)} passers")
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a") as f:
            f.write(f"slug={meta['slug']}\n")


def _png_to_webp_task(args):
    png_path, out_path = args
    Image.open(png_path).convert("RGB").save(out_path, "WEBP", quality=72, method=4)


def cmd_scans():
    slug = os.environ["SLUG"].strip()
    data_file = DATA / f"{slug}.json"
    if not data_file.exists():
        raise SystemExit(f"Missing {data_file}")
    doc = json.loads(data_file.read_text())
    meta = doc["meta"]
    levels = classify_folders(meta["drive_url"])
    info = levels.get(meta.get("level", "professional"))
    if not info or not info["files"]:
        raise SystemExit("No letter PDFs found for scans")

    out_dir = SCANS / slug
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    scan_paths = []
    page_counter = 0
    workers = os.cpu_count() or 2
    for f in info["files"]:
        pdf_bytes = download_drive_pdf(f["id"])
        if not pdf_bytes:
            raise RuntimeError(f"Failed to download {f['name']} ({f['id']}) for scans")
        tmp_dir = WORK / "scan_tmp"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True)
        (tmp_dir / "doc.pdf").write_bytes(pdf_bytes)
        subprocess.run(["pdftoppm", "-png", "-r", "130", str(tmp_dir / "doc.pdf"), str(tmp_dir / "p")], check=True)
        pngs = sorted(tmp_dir.glob("p-*.png"))
        tasks = []
        for png in pngs:
            page_counter += 1
            name = f"names-{page_counter:04d}.webp"
            tasks.append((png, out_dir / name))
            scan_paths.append(f"/scans/{slug}/{name}")
        if tasks:
            with Pool(processes=min(workers, len(tasks))) as pool:
                pool.map(_png_to_webp_task, tasks)
        shutil.rmtree(tmp_dir, ignore_errors=True)

    meta["scans"] = scan_paths
    data_file.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    print(f"Saved {len(scan_paths)} WebP scan(s) for {slug}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "inspect":
        cmd_inspect()
    elif cmd == "prepare":
        cmd_prepare()
    elif cmd == "shard":
        cmd_shard()
    elif cmd == "finish":
        cmd_finish()
    elif cmd == "scans":
        cmd_scans()
    else:
        sys.exit("use: python agencies/csc/scraper/passers-list/csc_pipeline.py [inspect|prepare|shard|finish|scans]")
