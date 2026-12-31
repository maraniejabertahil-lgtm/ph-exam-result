"""Standalone SC Bar & Shari'ah Finalizer + Scanned-PDF OCR Fallback.

Lives strictly inside agencies/sc/scraper/passers-list/ (zero mixing with agencies/prc/).
Commands:
  finish-commando   Package rows already extracted by sc_commando.py into data/<slug>.json + scans
  run               OCR fallback when sc_commando.py detects a scanned image PDF (mode=scanned)
  topnotchers       Attach late Top 20 / Top 10 PDF to the newest matching SC-BAR release
"""

from __future__ import annotations

import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path
from urllib.parse import urlparse

import pdfplumber
import pypdfium2 as pdfium
import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "processor"))

from agency_switch import is_enabled  # noqa: E402
import common  # noqa: E402

DATA = common.DATA
WORK = common.WORK
SCANS = ROOT / "scans"

BROWSER_HDR = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

ALLOWED_HOSTS = {
    "sc.judiciary.gov.ph",
    "www.sc.judiciary.gov.ph",
    "drive.google.com",
    "drive.usercontent.google.com",
    "docs.google.com",
}

DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"

NON_NAME_RE = re.compile(
    r"\b(?:SUPREME\s+COURT|OFFICE\s+OF\s+THE\s+BAR\s+CONFIDANT|LIST\s+OF\s+SUCCESSFUL|"
    r"ROLL\s+OF\s+SUCCESSFUL|SHARI.?AH\s+SPECIAL\s+BAR|PHILIPPINE\s+BAR\s+EXAM|"
    r"NOTHING\s+FOLLOWS|PAGE\s*\d+|SEQ\.?\s*NO\.?|EXAMINEE|CONGRATULATIONS)\b",
    re.I,
)


def validate_url(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    p = urlparse(u)
    if p.scheme.lower() != "https" or (p.hostname or "").lower() not in ALLOWED_HOSTS:
        raise ValueError(f"Blocked untrusted URL host: {u}")
    return u


def download_pdf(url: str) -> bytes:
    url = validate_url(url)
    host = (urlparse(url).hostname or "").lower()
    if "google.com" in host:
        raw = common.download_drive_pdf(url, timeout=60)
        if raw and raw[:5] == b"%PDF-":
            return raw
        raise RuntimeError(f"Could not download Google Drive PDF: {url}")

    r = requests.get(url, headers=BROWSER_HDR, timeout=90, allow_redirects=True)
    r.raise_for_status()
    if r.content[:5] != b"%PDF-":
        raise RuntimeError(f"Downloaded content is not a PDF from {url}")
    return r.content


def _find_tesseract() -> str:
    t = shutil.which("tesseract")
    if not t:
        raise RuntimeError("tesseract binary not found. Install tesseract-ocr.")
    return t


def _detect_column_boxes(img: Image.Image) -> list[tuple[int, int, int, int]]:
    gray = img.convert("L")
    w, h = gray.size
    y0, y1 = int(h * 0.16), int(h * 0.88)
    px = gray.load()
    col_ink = []
    for x in range(w):
        dark = 0
        for y in range(y0, y1, 3):
            if px[x, y] < 210:
                dark += 1
        col_ink.append(dark)

    gutters = []
    in_gap = False
    start = 0
    for x in range(int(w * 0.20), int(w * 0.80)):
        if col_ink[x] <= 1:
            if not in_gap:
                in_gap = True
                start = x
        else:
            if in_gap:
                if x - start >= max(16, int(w * 0.015)):
                    gutters.append((start + x) // 2)
                in_gap = False

    splits = []
    for g in gutters:
        if not splits or g - splits[-1] > int(w * 0.22):
            splits.append(g)

    if len(splits) in (1, 2):
        bounds = [0] + splits + [w]
        return [(bounds[i], 0, bounds[i + 1], h) for i in range(len(bounds) - 1)]
    return [(0, 0, w, h)]


def _ocr_image(pil_img: Image.Image) -> str:
    tmp_path = WORK / f"sc_ocr_{os.getpid()}_{time.monotonic_ns()}.png"
    pil_img.save(tmp_path, "PNG")
    try:
        res = subprocess.run(
            [_find_tesseract(), str(tmp_path), "stdout", "--psm", "6", "-l", "eng"],
            capture_output=True, text=True, timeout=60,
        )
        return res.stdout or ""
    finally:
        tmp_path.unlink(missing_ok=True)


def _ocr_page_worker(args: tuple[str, int, int]) -> tuple[int, str]:
    pdf_path_str, page_idx, dpi = args
    doc = pdfium.PdfDocument(pdf_path_str)
    try:
        pil_img = doc[page_idx].render(scale=dpi / 72.0).to_pil().convert("RGB")
    finally:
        doc.close()
    parts = [_ocr_image(pil_img.crop(box)) for box in _detect_column_boxes(pil_img)]
    return page_idx, "\n".join(parts)


def parse_sc_passer_lines(text: str, announced: int | None = None) -> list[list]:
    text = re.split(r"NOTHING\s+FOLLOWS", text, maxsplit=1, flags=re.I)[0]
    numbered = common.parse_rows(text, announced=announced)
    if len(numbered) >= 5:
        return [[n, numbered[n]] for n in sorted(numbered)]

    passers: list[list] = []
    seen_names: set[str] = set()
    seq = 0
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or NON_NAME_RE.search(line):
            continue
        line = re.sub(r"^(?:\d{4}[-–]\d{2,6}|\d{1,6}[.)]?)\s+", "", line)
        cand = common.fix_comma(common.clean(line))
        if "," not in cand or len(cand) < 6 or NON_NAME_RE.search(cand):
            continue
        if common.NAME_OK.match(cand) and cand not in seen_names:
            seen_names.add(cand)
            seq += 1
            passers.append([seq, cand])
    return passers


def ocr_pdf_pages(pdf_path: Path, announced: int | None = None) -> tuple[list[list], int]:
    _find_tesseract()
    doc = pdfium.PdfDocument(str(pdf_path))
    num_pages = len(doc)
    doc.close()

    tasks = [(str(pdf_path), idx, 200) for idx in range(num_pages)]
    workers = min(os.cpu_count() or 2, 4, max(1, num_pages))
    with Pool(processes=workers) as pool:
        results = pool.map(_ocr_page_worker, tasks)
    results.sort(key=lambda x: x[0])
    combined = "\n".join(txt for _, txt in results)
    return parse_sc_passer_lines(combined, announced=announced), num_pages


def _render_webp_worker(args: tuple[str, int, str, int]) -> str:
    pdf_path_str, page_idx, out_path_str, dpi = args
    doc = pdfium.PdfDocument(pdf_path_str)
    try:
        img = doc[page_idx].render(scale=dpi / 72.0).to_pil().convert("RGB")
    finally:
        doc.close()
    img.save(out_path_str, "WEBP", quality=72, method=4)
    return out_path_str


def render_pdf_scans(pdf_path: Path, slug: str, prefix: str, dpi: int = 130) -> list[str]:
    out_dir = SCANS / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf_path))
    n_pages = len(doc)
    doc.close()

    tasks = []
    rel_paths = []
    for i in range(n_pages):
        fname = f"{prefix}-{i + 1:04d}.webp"
        tasks.append((str(pdf_path), i, str(out_dir / fname), dpi))
        rel_paths.append(f"/scans/{slug}/{fname}")

    workers = min(os.cpu_count() or 2, 4, max(1, n_pages))
    with Pool(processes=workers) as pool:
        pool.map(_render_webp_worker, tasks)
    return rel_paths


def write_crop_index_standalone(pdf_path: Path, slug: str, scans: list[str]) -> None:
    folder = SCANS / slug
    hdrs: dict[str, list[float]] = {}
    rows: dict[str, list] = {}
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            if len(pdf.pages) != len(scans):
                return
            for idx, page in enumerate(pdf.pages, start=1):
                pw, ph = float(page.width or 1), float(page.height or 1)
                words = page.extract_words(keep_blank_chars=False) or []
                if not words:
                    continue
                lines_map: dict[int, list] = {}
                for w in words:
                    key = round(w["top"] / 3)
                    lines_map.setdefault(key, []).append(w)
                sorted_lines = []
                for k in sorted(lines_map):
                    ws = sorted(lines_map[k], key=lambda x: x["x0"])
                    txt = " ".join(w["text"] for w in ws)
                    sorted_lines.append({
                        "txt": txt,
                        "y0": min(w["top"] for w in ws),
                        "y1": max(w["bottom"] for w in ws),
                        "x0": min(w["x0"] for w in ws),
                        "x1": max(w["x1"] for w in ws),
                    })
                hdr_start = hdr_end = None
                for ln in sorted_lines:
                    low = ln["txt"].lower()
                    if hdr_start is None and ("roll of successful" in low or "list of successful" in low or "list of passers" in low):
                        hdr_start = ln["y0"]
                    if hdr_end is None and ("seq." in low and "name" in low):
                        hdr_end = ln["y1"]
                    if hdr_end is None and re.match(r"^\d{1,6}\s+[A-ZÑ]", ln["txt"]):
                        hdr_end = max(0.0, ln["y0"] - 4.0)
                if hdr_start is not None and hdr_end is not None and hdr_end > hdr_start:
                    hdrs[str(idx)] = [
                        0.0,
                        round(max(0.0, hdr_start - ph * 0.01) / ph, 4),
                        1.0,
                        round(min(ph, hdr_end + ph * 0.01) / ph, 4),
                    ]
                for ln in sorted_lines:
                    m = re.match(r"^(\d{1,6})\s+[A-ZÑ]", ln["txt"])
                    if m and m.group(1) not in rows:
                        rows[m.group(1)] = [
                            idx,
                            round(max(0.0, ln["x0"] - pw * 0.01) / pw, 4),
                            round(max(0.0, ln["y0"] - ph * 0.004) / ph, 4),
                            round(min(pw, ln["x1"] + pw * 0.01) / pw, 4),
                            round(min(ph, ln["y1"] + ph * 0.004) / ph, 4),
                        ]
    except Exception as e:
        print(f"crop_index skipped ({slug}): {e}")
        return

    if not rows:
        return
    (folder / "crop_index.json").write_text(
        json.dumps({"hdrs": hdrs, "rows": rows}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"crop_index ({slug}): {len(rows)} rows indexed")


def parse_topnotchers_from_text(text: str) -> list[dict]:
    rows = []
    seen = set()
    pattern = re.compile(
        r"(?m)^\s*(?:#|Top\s*)?(\d{1,2})[.)\s]+([A-ZÑÉÁÍÓÚÜ][A-Za-zÑñÉéÁáÍíÓóÚúÜü.,'\-\s]{4,60}?)"
        r"(?:\s*[-–|,(]\s*([A-Za-z0-9&.,'\-\s]{3,80}?)\)?)?(?:\s*[-–|:]?\s*(\d{2}\.\d{1,4}%?))?\s*$"
    )
    for m in pattern.finditer(text):
        rank = int(m.group(1))
        if not (1 <= rank <= 20):
            continue
        name = re.sub(r"\s+", " ", (m.group(2) or "").strip(" -–|,"))
        school = re.sub(r"\s+", " ", (m.group(3) or "").strip(" -–|(),"))
        if len(name) < 4 or NON_NAME_RE.search(name):
            continue
        key = (rank, name.upper())
        if key in seen:
            continue
        seen.add(key)
        rows.append({"rank": rank, "name": name.upper(), "school": school})
    rows.sort(key=lambda r: r["rank"])
    return rows


def extract_topnotchers_pdf(pdf_path: Path, slug: str) -> tuple[list[dict], list[str]]:
    scans = render_pdf_scans(pdf_path, slug, "topnotchers", dpi=150)
    text_chunks = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for p in pdf.pages:
            text_chunks.append(p.extract_text() or "")
    joined = "\n".join(text_chunks).strip()
    if len(joined) < 80:
        _find_tesseract()
        doc = pdfium.PdfDocument(str(pdf_path))
        ocr_parts = []
        try:
            for i in range(len(doc)):
                pil_img = doc[i].render(scale=200 / 72.0).to_pil().convert("RGB")
                ocr_parts.append(_ocr_image(pil_img))
        finally:
            doc.close()
        joined = "\n".join(ocr_parts)
    return parse_topnotchers_from_text(joined), scans


def fetch_press_release_meta(url: str) -> dict:
    if not url:
        return {}
    url = validate_url(url)
    r = requests.get(url, headers=BROWSER_HDR, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    title = html_lib.unescape((soup.title.string or "").split("|")[0].split("– Supreme Court")[0].strip())
    body = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))

    out: dict = {"title": title}
    m = re.search(r"([\d,]+)\s+out\s+of\s+([\d,]+)\s+(?:examinees?\s+)?passed", body, re.I)
    if m:
        out["passed"] = int(m.group(1).replace(",", ""))
        out["examinees"] = int(m.group(2).replace(",", ""))
    else:
        m2 = re.search(r"([\d,]+)\s+pass(?:ed)?[\s\S]{0,120}?([\d,]+)\s+examinees", body, re.I)
        if m2:
            out["passed"] = int(m2.group(1).replace(",", ""))
            out["examinees"] = int(m2.group(2).replace(",", ""))

    dm = re.search(
        r"held\s+on\s+((?:January|February|March|April|May|June|July|August|September|October|November|December)[^.]{3,65}?20\d\d)",
        body, re.I,
    )
    if dm:
        out["exam_dates"] = dm.group(1).strip(" ,.")

    pm = re.search(
        r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+20\d\d",
        title + " " + body[:1000], re.I,
    )
    if pm:
        out["published_on"] = common.published_on_text(pm.group(0))

    tops = parse_topnotchers_from_text(soup.get_text("\n"))
    if tops:
        out["topnotchers"] = tops
    return out


def infer_month_year(exam_type: str, year_env: str, pr_meta: dict) -> tuple[str, int]:
    now_utc = datetime.now(timezone.utc)
    year = int(year_env) if str(year_env).isdigit() else now_utc.year
    for src in (pr_meta.get("exam_dates"), pr_meta.get("published_on")):
        m = re.search(
            r"(January|February|March|April|May|June|July|August|September|October|November|December)",
            str(src or ""), re.I,
        )
        if m:
            return m.group(1).title(), year
    return ("May" if exam_type == "shariah" else now_utc.strftime("%B")), year


def finalize_release(passers: list[list], method: str, passers_pdf: Path | None) -> None:
    exam_type = os.environ.get("EXAM_TYPE", "bar").strip().lower()
    if exam_type not in ("bar", "shariah"):
        exam_type = "shariah" if "shari" in exam_type else "bar"

    list_url = os.environ.get("LIST_URL", "").strip()
    topnotchers_url = os.environ.get("TOPNOTCHERS_URL", "").strip()
    article_url = os.environ.get("ARTICLE_URL", "").strip()
    press_release_url = os.environ.get("PRESS_RELEASE_URL", "").strip()
    year_env = os.environ.get("EXAM_YEAR", "").strip()
    passed_env = os.environ.get("PASSED", "").strip()
    total_env = os.environ.get("TOTAL", "").strip()
    detected_at = int(os.environ.get("DETECTED_AT") or (time.time() * 1000))

    pr_meta = {}
    if press_release_url:
        try:
            pr_meta = fetch_press_release_meta(press_release_url)
        except Exception as e:
            print(f"Press release metadata warning: {e}")

    announced_passed = int(passed_env) if passed_env.isdigit() else pr_meta.get("passed")
    announced_total = int(total_env) if total_env.isdigit() else pr_meta.get("examinees")

    exam_name = (
        "Shari'ah Special Bar Examinations"
        if exam_type == "shariah"
        else "Philippine Bar Examinations"
    )
    month, year = infer_month_year(exam_type, year_env, pr_meta)
    slug = common.slug(f"{month} {year} {exam_name}")

    if announced_passed:
        diff = abs(len(passers) - announced_passed)
        if diff > max(5, int(announced_passed * 0.03)):
            common.tg(f"⚠️ SC Bar count check: extracted {len(passers):,} vs announced {announced_passed:,} for {slug}")

    topnotchers_rows = list(pr_meta.get("topnotchers") or [])
    topnotchers_scans: list[str] = []
    top_pdf = WORK / "sc_topnotchers.pdf"
    if topnotchers_url:
        try:
            top_pdf.write_bytes(download_pdf(topnotchers_url))
        except Exception as e:
            print(f"Topnotchers PDF warning: {e}")

    if DRY_RUN:
        print(f"DRY_RUN finalize -> {slug}: {len(passers):,} passers via {method}")
        print("Sample first 5:", passers[:5])
        print("Sample last 5 :", passers[-5:])
        common.out(slug=slug)
        return

    scans_dir = SCANS / slug
    if scans_dir.exists():
        shutil.rmtree(scans_dir)
    name_scans: list[str] = []
    if passers_pdf and passers_pdf.exists():
        name_scans = render_pdf_scans(passers_pdf, slug, "names", dpi=130)
        write_crop_index_standalone(passers_pdf, slug, name_scans)

    if top_pdf.exists():
        parsed_top, top_scans = extract_topnotchers_pdf(top_pdf, slug)
        if parsed_top:
            topnotchers_rows = parsed_top
        topnotchers_scans = top_scans

    now_utc = datetime.now(timezone.utc)
    meta = {
        "slug": slug,
        "exam": exam_name,
        "month": month,
        "year": year,
        "source_org": "SC-BAR",
        "source": article_url or press_release_url or list_url,
        "title": pr_meta.get("title") or os.environ.get("TITLE") or f"{year} {exam_name} Results",
        "count": len(passers),
        "passed": announced_passed or len(passers),
        "examinees": announced_total,
        "exam_dates": pr_meta.get("exam_dates") or "",
        "testing_centers": [],
        "published_on": pr_meta.get("published_on") or (now_utc.strftime("%B ") + str(now_utc.day) + now_utc.strftime(", %Y")),
        "updated": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "built_at": int(time.time() * 1000),
        "detected_at": detected_at,
        "method": method,
        "scans": name_scans,
        "topnotchers": topnotchers_rows,
        "topnotchers_scans": topnotchers_scans,
    }

    out_file = DATA / f"{slug}.json"
    out_file.write_text(json.dumps({"meta": meta, "passers": passers}, ensure_ascii=False, separators=(",", ":")))
    print(f"Saved {out_file} ({len(passers):,} passers, {len(name_scans)} scan(s), {len(topnotchers_scans)} topnotcher scan(s))")
    common.out(slug=slug)


def cmd_finish_commando() -> None:
    if not is_enabled("sc_bar"):
        return
    exact_file = Path(os.environ.get("COMMANDO_JSON", "work/sc_commando_exact.json"))
    if not exact_file.exists():
        raise SystemExit(f"Missing Commando JSON: {exact_file}")
    raw_list = json.loads(exact_file.read_text(encoding="utf-8"))
    row_map = raw_list[0] if isinstance(raw_list, list) and raw_list else raw_list
    passers = [[int(k), common.fix_comma(common.clean(v))] for k, v in sorted(row_map.items(), key=lambda x: int(x[0]))]
    if not passers:
        raise RuntimeError("Commando JSON contained 0 passers.")

    pdf_file = Path(os.environ.get("SAVE_PDF", "work/sc_passers.pdf"))
    if not pdf_file.exists() and os.environ.get("LIST_URL"):
        try:
            pdf_file.parent.mkdir(parents=True, exist_ok=True)
            pdf_file.write_bytes(download_pdf(os.environ["LIST_URL"]))
        except Exception:
            pdf_file = None
    finalize_release(passers, "sc-commando", pdf_file if (pdf_file and pdf_file.exists()) else None)


def cmd_run_ocr() -> None:
    if not is_enabled("sc_bar"):
        return
    list_url = os.environ.get("LIST_URL", "").strip()
    if not list_url:
        raise SystemExit("LIST_URL is required.")
    passed_env = os.environ.get("PASSED", "").strip()
    announced = int(passed_env) if passed_env.isdigit() else None

    passers_pdf = WORK / "sc_passers.pdf"
    passers_pdf.write_bytes(download_pdf(list_url))
    passers, pages = ocr_pdf_pages(passers_pdf, announced=announced)
    if not passers:
        raise RuntimeError("No passers extracted by SC OCR.")
    print(f"SC OCR extracted {len(passers):,} passers across {pages} scanned page(s)")
    finalize_release(passers, "sc-pdf-ocr", passers_pdf)


def cmd_topnotchers() -> None:
    if not is_enabled("sc_bar"):
        return
    topnotchers_url = os.environ.get("TOPNOTCHERS_URL", "").strip()
    exam_type = os.environ.get("EXAM_TYPE", "bar").strip().lower()
    year_env = os.environ.get("EXAM_YEAR", "").strip()
    slug = os.environ.get("SLUG", "").strip()
    if not topnotchers_url:
        raise SystemExit("TOPNOTCHERS_URL is required.")

    if not slug:
        candidates = []
        target_exam = "Shari'ah" if exam_type == "shariah" else "Philippine Bar"
        for p in DATA.glob("*.json"):
            if p.stem in ("state", "releases"):
                continue
            try:
                m = json.loads(p.read_text()).get("meta") or {}
                if m.get("source_org") == "SC-BAR" and target_exam.lower() in str(m.get("exam", "")).lower():
                    if not year_env or str(m.get("year")) == year_env:
                        candidates.append((m.get("built_at", 0), m["slug"]))
            except Exception:
                continue
        if not candidates:
            raise SystemExit("No matching SC-BAR release in data/ to attach topnotchers.")
        candidates.sort(reverse=True)
        slug = candidates[0][1]

    data_file = DATA / f"{slug}.json"
    top_pdf = WORK / "sc_topnotchers_late.pdf"
    top_pdf.write_bytes(download_pdf(topnotchers_url))
    if DRY_RUN:
        print(f"DRY RUN topnotchers -> would update {slug}")
        common.out(slug=slug)
        return

    doc = json.loads(data_file.read_text())
    rows, scans = extract_topnotchers_pdf(top_pdf, slug)
    if rows:
        doc["meta"]["topnotchers"] = rows
    if scans:
        doc["meta"]["topnotchers_scans"] = scans
    data_file.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    common.out(slug=slug)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "finish-commando":
        cmd_finish_commando()
    elif cmd == "run":
        cmd_run_ocr()
    elif cmd == "topnotchers":
        cmd_topnotchers()
    else:
        raise SystemExit("Usage: python agencies/sc/scraper/passers-list/sc_ocr_pipeline.py [finish-commando|run|topnotchers]")
