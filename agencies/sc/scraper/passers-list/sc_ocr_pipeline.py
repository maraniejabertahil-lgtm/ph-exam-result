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
from urllib.parse import urljoin, urlparse

import pdfplumber
import pypdfium2 as pdfium
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "processor"))

from agency_switch import is_enabled  # noqa: E402
import common  # noqa: E402

DATA = common.DATA
WORK = common.WORK
SCANS = ROOT / "scans"

# One OpenMP thread per Tesseract subprocess; multiprocessing Pool already uses all cores.
TESS_ENV = dict(os.environ, OMP_THREAD_LIMIT="1", OPENBLAS_NUM_THREADS="1")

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
    r"\b(?:SUPREME\s+COURT|OFFICE\s+OF\s+THE\s+BAR\s+CONFIDANT|BAR\s+CONFIDANT|"
    r"DEPUTY\s+CLERK|LIST\s+OF\s+SUCCESSFUL|LIST\s+OF\s+PASSERS|"
    r"ROLL\s+OF\s+SUCCESSFUL|SHARI.?AH\s+SPECIAL\s+BAR|PHILIPPINE\s+BAR\s+EXAM|"
    r"NOTHING\s+FOLLOWS|PAGE\s*\d+|SEQ\.?\s*NO\.?|EXAMINEE|CONGRATULATIONS|"
    r"CERTIFIED\s+TRUE|REPUBLIC\s+OF\s+THE\s+PHILIPPINES|CLERK\s+OF\s+COURT|LOMIBAO-CUEVAS|"
    r"MARIFE\s+M\.|MARIFE\b.*\b(?:LOMIBAO|CUEVAS|CLERK|CONFIDANT)|ATTY\.?\s+MARIFE)\b",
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


def _detect_column_boxes(img: Image.Image, page_idx: int = 0) -> list[tuple[int, int, int, int]]:
    gray = img.convert("L")
    w, h = gray.size
    px = gray.load()
    # Scan lower body (30%..85%) so Page 1 centered seals/titles do not hide the column gutter.
    y0, y1 = int(h * 0.30), int(h * 0.85)
    rows_sampled = max(1, (y1 - y0 + 2) // 3)
    speck_tol = max(2, int(rows_sampled * 0.015))

    col_ink = []
    for x in range(w):
        dark = 0
        for y in range(y0, y1, 3):
            if px[x, y] < 200:
                dark += 1
        col_ink.append(dark)

    gutters = []
    in_gap = False
    start = 0
    for x in range(int(w * 0.20), int(w * 0.80)):
        if col_ink[x] <= speck_tol:
            if not in_gap:
                in_gap = True
                start = x
        else:
            if in_gap:
                if x - start >= max(16, int(w * 0.02)):
                    gutters.append((start + x) // 2)
                in_gap = False

    # Keep only true interior column gutters that have real text on BOTH sides.
    splits = []
    min_side_ink = max(30, int(rows_sampled * 0.15))
    for g in gutters:
        left_start = splits[-1] if splits else 0
        if splits and g - splits[-1] <= int(w * 0.22):
            continue
        if sum(col_ink[left_start:g]) >= min_side_ink and sum(col_ink[g:w]) >= min_side_ink:
            splits.append(g)

    if len(splits) not in (1, 2):
        return [(0, 0, w, h)]

    # Start right below any centered Page 1 header that crosses the first split above y = 0.29h.
    # Never run this on pages 2+, otherwise a scan speck or crease in the gutter chops off the top rows.
    y_top = 0
    if page_idx == 0:
        s0 = splits[0]
        band_x0 = max(0, s0 - max(8, int(w * 0.02)))
        band_x1 = min(w, s0 + max(8, int(w * 0.02)))
        last_cross = None
        for y in range(int(h * 0.03), int(h * 0.29), 2):
            if any(px[x, y] < 200 for x in range(band_x0, band_x1, 2)):
                last_cross = y
        if last_cross is not None:
            gap_clear = True
            for y in range(last_cross + 2, min(int(h * 0.31), last_cross + 8), 2):
                if any(px[x, y] < 200 for x in range(band_x0, band_x1, 2)):
                    gap_clear = False
                    break
            if gap_clear:
                y_top = min(int(h * 0.29), last_cross + 3)

    bounds = [0] + splits + [w]
    boxes = []
    for i in range(len(bounds) - 1):
        bx0, bx1 = bounds[i], bounds[i + 1]
        ink = 0
        for y in range(max(y_top, int(h * 0.08)), int(h * 0.88), 6):
            for x in range(bx0 + 8, max(bx0 + 9, bx1 - 8), 6):
                if px[x, y] < 200:
                    ink += 1
                    if ink >= 15:
                        break
            if ink >= 15:
                break
        if ink >= 15:
            boxes.append((bx0, y_top, bx1, h))
    return boxes or [(0, 0, w, h)]


def _stretch_contrast(im: Image.Image) -> Image.Image:
    hist = im.histogram()
    total = sum(hist)
    lo_target = max(1, int(total * 0.0005))
    hi_target = max(1, int(total * 0.005))
    acc, lo = 0, 0
    for i, c in enumerate(hist):
        acc += c
        if acc >= lo_target:
            lo = i
            break
    acc, hi = 0, 255
    for i in range(255, -1, -1):
        acc += hist[i]
        if acc >= hi_target:
            hi = i
            break
    if hi <= lo + 8:
        return im
    scale = 255.0 / (hi - lo)
    return im.point(lambda p, l=lo, s=scale: 0 if p <= l else (255 if p >= hi else int((p - l) * s + 0.5)))


def _otsu(im: Image.Image) -> int:
    hist = im.histogram()
    total = sum(hist)
    if total <= 0:
        return 128
    sum_total = sum(i * hist[i] for i in range(256))
    sum_bg, w_bg, best_t, best_var = 0, 0, 128, -1.0
    for t in range(256):
        w_bg += hist[t]
        if w_bg == 0:
            continue
        w_fg = total - w_bg
        if w_fg == 0:
            break
        sum_bg += t * hist[t]
        m_bg = sum_bg / w_bg
        m_fg = (sum_total - sum_bg) / w_fg
        var = w_bg * w_fg * (m_bg - m_fg) ** 2
        if var > best_var:
            best_var, best_t = var, t
    return best_t


def _prepare_ocr_image(pil_img: Image.Image, mode: str = "sharp") -> Image.Image:
    gray = pil_img.convert("L")
    if mode != "raw":
        gray = _stretch_contrast(gray)
        gray = gray.filter(ImageFilter.UnsharpMask(radius=1.8, percent=150, threshold=2))
        if mode == "otsu":
            th = _otsu(gray)
            gray = gray.point(lambda p, t=th: 255 if p > t else 0)
    return ImageOps.expand(gray, border=24, fill=255)


def _ocr_image(pil_img: Image.Image, dpi: int = 200, mode: str = "sharp", psm: int = 6) -> str:
    WORK.mkdir(parents=True, exist_ok=True)
    padded = _prepare_ocr_image(pil_img, mode=mode)
    tmp_path = WORK / f"sc_ocr_{os.getpid()}_{time.monotonic_ns()}.png"
    padded.save(tmp_path, "PNG", compress_level=1)
    cmd = [
        _find_tesseract(),
        str(tmp_path),
        "stdout",
        "-l", "eng",
        "--oem", "1",
        "--psm", str(psm),
        "--dpi", str(dpi),
        "-c", "preserve_interword_spaces=1",
        "-c", "load_system_dawg=0",
        "-c", "load_freq_dawg=0",
        "-c", "tessedit_do_invert=0",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, env=TESS_ENV, timeout=120)
        return res.stdout or ""
    except subprocess.TimeoutExpired:
        print(f"tesseract timed out on {tmp_path.name}")
        return ""
    finally:
        tmp_path.unlink(missing_ok=True)


def _ocr_page_worker(args: tuple[str, int, int]) -> tuple[int, str]:
    pdf_path_str, page_idx, dpi = args
    doc = pdfium.PdfDocument(pdf_path_str)
    try:
        pil_img = doc[page_idx].render(scale=dpi / 72.0).to_pil().convert("L")
    finally:
        doc.close()
    parts = [_ocr_image(pil_img.crop(box), dpi=dpi, mode="sharp", psm=6) for box in _detect_column_boxes(pil_img, page_idx=page_idx)]
    return page_idx, "\n".join(parts)


def _ocr_page_retry_worker(args: tuple[str, int, int, str, int]) -> tuple[int, str]:
    pdf_path_str, page_idx, dpi, mode, psm = args
    doc = pdfium.PdfDocument(pdf_path_str)
    try:
        pil_img = doc[page_idx].render(scale=dpi / 72.0).to_pil().convert("L")
    finally:
        doc.close()
    parts = [_ocr_image(pil_img.crop(box), dpi=dpi, mode=mode, psm=psm) for box in _detect_column_boxes(pil_img, page_idx=page_idx)]
    return page_idx, "\n".join(parts)


def _sc_restore_comma(raw_name: str) -> str:
    s = raw_name.strip()
    if "," not in s:
        # SC prints SURNAME in ALL CAPS and given name in Mixed Case: use that boundary if OCR drops the comma.
        s = re.sub(
            r"^([A-ZÑÉÁÍÓÚÜ0-9.\-'\s]{2,}?)[.;:,\s]+\s*([A-ZÑÉÁÍÓÚÜ][a-zñéáíóúü].+)$",
            r"\1, \2",
            s,
        )
    return common.fix_comma(common.clean(s))


_PASSER_NUM_OCR = str.maketrans({"A": "4", "a": "4", "q": "9"})


def parse_sc_passer_lines(
    text: str, announced: int | None = None, allow_unnumbered: bool = True
) -> list[list]:
    body = re.split(r"\*{0,5}\s*N[O0]TH[I1L]NG\s+F[O0][L1I][L1I][O0]WS?\b", text, maxsplit=1, flags=re.I)[0]
    cap = int(announced * 1.1) + 1 if announced else 10**6

    # SC PDFs format lines as "1. SURNAME, Firstname M." — strip the number+dot BEFORE common.clean()
    # so common.clean() never converts "1." into "I." inside the surname.
    seq: list[list] = []
    for raw in body.splitlines():
        s = re.sub(r"\s+", " ", raw).strip()
        if not s or NON_NAME_RE.search(s):
            continue
        if re.match(r"^(?:Page\s*:?\s*)?\d+\s*(?:of|/)\s*\d+$", s, re.I):
            continue

        # Normalize occasional thousands comma in row number like "5,213. NAME"
        s = re.sub(
            r"^\W*?([0-9OolI|!SBDiZzG]{1,2}),([0-9OolI|!SBDiZzG]{3})(\s*[.):])",
            r"\1\2\3",
            s,
        )

        m = re.match(r"^\W*?([0-9OolI|!SBDiZzGAaq]{1,6})(\s*[.):,]?)\s+([A-ZÑÉÁÍÓÚÜ].+)$", s)
        has_punct = bool(m and re.search(r"[.):]", m.group(2)))
        if m and (re.search(r"\d", m.group(1)) or (has_punct and len(m.group(1)) >= 2 and not re.search(r"[Aaq]", m.group(1)))):
            num_s = m.group(1).translate(_PASSER_NUM_OCR).translate(common.LOOK)
            name = _sc_restore_comma(m.group(3))
            if num_s.isdigit() and len(name) >= 5 and "," in name and not NON_NAME_RE.search(name):
                seq.append([int(num_s), name])
                continue

        # Handle OCR misreading "1." as "I." / "l." or an unnumbered line
        stripped = re.sub(r"^[lI|!]{1,3}[.)]\s+", "", s)
        cand = _sc_restore_comma(stripped)
        if (
            "," in cand
            and len(cand) >= 6
            and not NON_NAME_RE.search(cand)
            and not re.search(r"\b(?:JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\b", cand)
        ):
            seq.append([None, cand])

    # Repair runs of missing row numbers when bounded by matching sequential neighbors
    idx_i = 0
    while idx_i < len(seq):
        if seq[idx_i][0] is not None:
            idx_i += 1
            continue
        run_end = idx_i
        while run_end < len(seq) and seq[run_end][0] is None:
            run_end += 1
        k = run_end - idx_i
        prev = seq[idx_i - 1][0] if idx_i > 0 else None
        nxt = seq[run_end][0] if run_end < len(seq) else None
        if prev is not None and nxt is not None and nxt - prev == k + 1:
            for offset in range(k):
                seq[idx_i + offset][0] = prev + 1 + offset
        elif prev is not None and k == 1 and run_end == len(seq):
            prev_ch = re.sub(r"[^A-Z]", "", seq[idx_i - 1][1].upper())[:1]
            cur_ch = re.sub(r"[^A-Z]", "", seq[idx_i][1].upper())[:1]
            # Do not auto-number a trailing signatory line if list is already at Z and surname jumps backwards.
            if not (prev >= 50 and prev_ch >= "W" and cur_ch and cur_ch < prev_ch):
                seq[idx_i][0] = prev + 1
        elif nxt is not None and idx_i == 0 and k == 1 and nxt > 1:
            seq[idx_i][0] = nxt - 1
        idx_i = run_end

    # Repair 1..5 consecutive misread row numbers when sandwiched between exact sequence bounds (prev .. prev+m+1)
    numbered_items = [it for it in seq if it[0] is not None]
    for i in range(1, len(numbered_items)):
        prev = numbered_items[i - 1][0]
        for m_len in range(1, min(6, len(numbered_items) - i)):
            nxt = numbered_items[i + m_len][0]
            if nxt - prev == m_len + 1:
                if any(numbered_items[i + off][0] != prev + 1 + off for off in range(m_len)):
                    for off in range(m_len):
                        numbered_items[i + off][0] = prev + 1 + off
                break

    rows: dict[int, str] = {}
    for n, name in numbered_items:
        if 1 <= n <= cap and "," in name and n not in rows:
            rows[n] = name

    if len(rows) >= 5 or not allow_unnumbered:
        return [[n, rows[n]] for n in sorted(rows)]

    # Unnumbered fallback
    passers: list[list] = []
    seen_names: set[str] = set()
    idx = 0
    for raw in body.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or NON_NAME_RE.search(line):
            continue
        line = re.sub(r"^(?:\d{4}[-–]\d{2,6}|\d{1,6}[.)]?)\s+", "", line)
        cand = common.fix_comma(common.clean(line))
        if "," not in cand or len(cand) < 6 or NON_NAME_RE.search(cand):
            continue
        if common.NAME_OK.match(cand) and cand not in seen_names:
            seen_names.add(cand)
            idx += 1
            passers.append([idx, cand])
    return passers


def _find_missing_page_candidates(
    page_texts: list[str], missing: list[int], announced: int | None = None
) -> list[int]:
    num_pages = len(page_texts)
    if num_pages <= 1:
        return list(range(num_pages))
    page_ranges: list[tuple[int, int, int]] = []
    for p_idx, txt in enumerate(page_texts):
        p_rows = parse_sc_passer_lines(txt, announced=announced, allow_unnumbered=False)
        nums = sorted(r[0] for r in p_rows)
        if len(nums) >= 5:
            med = nums[len(nums) // 2]
            tol = max(300, len(nums) * 3)
            clean_nums = [n for n in nums if abs(n - med) <= tol]
            if clean_nums:
                nums = clean_nums
        if nums:
            page_ranges.append((p_idx, nums[0], nums[-1]))
    if not page_ranges:
        return list(range(min(num_pages, 10)))

    # Group missing numbers into nearby clusters
    clusters: list[tuple[int, int]] = []
    for n in missing:
        if clusters and n - clusters[-1][1] <= 8:
            clusters[-1] = (clusters[-1][0], n)
        else:
            clusters.append((n, n))

    cand_pages: list[int] = []
    seen_p: set[int] = set()
    for lo, hi in clusters:
        p_lo = 0
        for p_idx, mn, _ in page_ranges:
            if mn <= lo:
                p_lo = p_idx
        p_hi = num_pages - 1
        for p_idx, _, mx in page_ranges:
            if p_idx >= p_lo and mx >= hi:
                p_hi = p_idx
                break
        span = range(p_lo, p_hi + 1) if (p_hi - p_lo) <= 3 else (p_lo, min(num_pages - 1, p_lo + 1), max(0, p_hi - 1), p_hi)
        for p_idx in span:
            if p_idx not in seen_p:
                seen_p.add(p_idx)
                cand_pages.append(p_idx)
    return cand_pages[:12]


def ocr_pdf_pages(pdf_path: Path, announced: int | None = None) -> tuple[list[list], int]:
    _find_tesseract()
    doc = pdfium.PdfDocument(str(pdf_path))
    num_pages = len(doc)
    w_pt = float(doc[0].get_size()[0]) if num_pages else 612.0
    doc.close()
    dpi = max(160, min(220, int(2400 * 72.0 / max(1.0, w_pt))))
    tasks = [(str(pdf_path), idx, dpi) for idx in range(num_pages)]
    workers = min(os.cpu_count() or 2, 4, max(1, num_pages))
    with Pool(processes=workers) as pool:
        results = pool.map(_ocr_page_worker, tasks)
    results.sort(key=lambda x: x[0])
    page_texts = [txt for _, txt in results]

    rows_list = parse_sc_passer_lines("\n".join(page_texts), announced=announced)
    row_map = {r[0]: r[1] for r in rows_list}
    target = max(announced or 0, max(row_map, default=0))
    missing = [i for i in range(1, target + 1) if i not in row_map]

    # Targeted PRC-style gap-filler: re-read ONLY pages around missing row numbers at 300 DPI.
    if missing and num_pages > 0:
        hi_dpi = max(280, min(320, int(3000 * 72.0 / max(1.0, w_pt))))
        merged_pages = list(page_texts)
        recovered = 0
        for mode, psm in (("sharp", 6), ("otsu", 6), ("sharp", 4), ("otsu", 4)):
            cand_pages = _find_missing_page_candidates(merged_pages, missing, announced=announced)
            if not missing or not cand_pages:
                break
            retry_tasks = [(str(pdf_path), p_idx, hi_dpi, mode, psm) for p_idx in cand_pages]
            if len(retry_tasks) > 1 and workers > 1:
                with Pool(processes=min(workers, len(retry_tasks))) as pool:
                    retry_res = pool.map(_ocr_page_retry_worker, retry_tasks)
            else:
                retry_res = [_ocr_page_retry_worker(t) for t in retry_tasks]
            missing_set = set(missing)
            changed = False
            for p_idx, txt in retry_res:
                retry_rows = parse_sc_passer_lines(txt, announced=announced, allow_unnumbered=False)
                old_rows = parse_sc_passer_lines(merged_pages[p_idx], announced=announced, allow_unnumbered=False)
                page_hit = False
                for n, name in retry_rows:
                    if n in missing_set and n not in row_map:
                        row_map[n] = name
                        recovered += 1
                        page_hit = True
                if page_hit or len(retry_rows) > len(old_rows):
                    merged_pages[p_idx] = txt
                    changed = True
                elif len(retry_rows) >= len(old_rows):
                    probe_pages = list(merged_pages)
                    probe_pages[p_idx] = txt
                    probe_all = parse_sc_passer_lines("\n".join(probe_pages), announced=announced)
                    if any(n in missing_set and n not in row_map for n, _ in probe_all):
                        merged_pages[p_idx] = txt
                        changed = True
            if changed:
                re_all = parse_sc_passer_lines("\n".join(merged_pages), announced=announced)
                for n, name in re_all:
                    if n in missing_set and n not in row_map:
                        row_map[n] = name
                        recovered += 1
            missing = [i for i in range(1, target + 1) if i not in row_map]
        if recovered:
            print(f"SC OCR gap-filler recovered {recovered} missing row(s)")
        rows_list = [[n, row_map[n]] for n in sorted(row_map)]

    return rows_list, num_pages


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
                    if hdr_end is None and re.match(r"^\d{1,6}[.)]?\s+[A-ZÑ]", ln["txt"]):
                        hdr_end = max(0.0, ln["y0"] - 4.0)
                if hdr_start is not None and hdr_end is not None and hdr_end > hdr_start:
                    hdrs[str(idx)] = [
                        0.0,
                        round(max(0.0, hdr_start - ph * 0.01) / ph, 4),
                        1.0,
                        round(min(ph, hdr_end + ph * 0.01) / ph, 4),
                    ]
                for ln in sorted_lines:
                    m = re.match(r"^(\d{1,6})[.)]?\s+[A-ZÑ]", ln["txt"])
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


_OCR_DIGIT_MAP = str.maketrans({
    "l": "1", "I": "1", "|": "1",
    "Z": "2", "z": "2",
    "A": "4", "a": "4",
    "S": "5", "s": "5",
    "G": "6",
    "B": "8",
    "O": "0", "o": "0",
})

_SCHOOL_WORD_RE = re.compile(
    r"\b(?:UNIVERSITY|COLLEGE|COLLEGES|LAW\s+SCHOOL|SCHOOL\s+OF|INSTITUTE|"
    r"EDUCATIONAL|FOUNDATION|ACADEMY|SEMINARY|PAMANTASAN|ATENEO|DE\s+LA\s+SALLE|"
    r"SAN\s+BEDA|FAR\s+EASTERN|SAINT\s+[A-Z]+|ST\.?\s+[A-Z]+|SAN\s+SEBASTIAN|SAN\s+CARLOS|AQUINAS|UST[-–\s]+LEGAZPI|"
    r"LYCEUM|POLYTECHNIC|POLYTECHNICAL|BUKIDNON\s+STATE|WEST\s+VISAYAS|"
    r"NORTH\s+EASTERN|EASTERN\s+VISAYAS|NOTRE\s+DAME|JOSE\s+MARIA|JOSE\s+RIZAL|"
    r"TOMAS\s+CLAUDIO|WESTERN\s+LEYTE|LEYTE\s+COLLEGES|FATHER\s+SATURNINO|"
    r"DR\.?\s*V\.?\s*ORESTES|THE\s+COLLEGE|FERNANDEZ\s+COLLEGE|HARVARDIAN|"
    r"SILLIMAN|XAVIER|MINDANAO\s+STATE|ARELLANO|ADAMSON|MAPUA|NEW\s+ERA|"
    r"CENTRAL\s+PHILIPPINE|HOLY\s+ANGEL|OUR\s+LADY|SOUTHWESTERN|COR\s+JESU|"
    r"ANGELES\s+UNIVERSITY|EMILIO\s+AGUINALDO|WESLEYAN|LICEO\s+DE|"
    r"LA\s+CONSOLACION|DIVINE\s+WORD|SAN\s+JOSE|LA\s+SALETTE|UNIVERSITY\s+OF|"
    r"INCORPORATED|INC\.)\b",
    re.I,
)

_SCHOOL_START_RE = re.compile(
    r"\s+((?:UNIVERSITY\s+OF|ATENEO\s+DE|DE\s+LA\s+SALLE|SAN\s+BEDA|"
    r"ARELLANO\s+UNIVERSITY|FAR\s+EASTERN|SAINT\s+[A-Z]+|ST\.?\s+[A-Z]+|"
    r"AQUINAS(?:[-–\s]+UST)?(?:[-–\s]+LEGAZPI)?|UST[-–\s]+LEGAZPI|"
    r"SAN\s+(?:CARLOS|JOSE|SEBASTIAN|AGUSTIN|PEDRO)|LYCEUM|PAMANTASAN|"
    r"POLYTECHNIC(?:AL)?|BUKIDNON\s+STATE|WEST\s+VISAYAS|NORTH\s+EASTERN|"
    r"EASTERN\s+VISAYAS|CENTRAL\s+PHILIPPINE|CENTRAL\s+MINDANAO|"
    r"MINDANAO\s+STATE|WESTERN\s+MINDANAO|NOTRE\s+DAME|JOSE\s+(?:MARIA|RIZAL)|"
    r"SILLIMAN|XAVIER|ADAMSON|MAPUA|NEW\s+ERA|HOLY\s+ANGEL|OUR\s+LADY|"
    r"SOUTHWESTERN|COR\s+JESU|ANGELES\s+UNIVERSITY|EMILIO\s+AGUINALDO|"
    r"WESLEYAN|LICEO\s+DE|LA\s+CONSOLACION|DIVINE\s+WORD|FOUNDATION\s+UNIVERSITY|"
    r"DR\.?\s*V\.?\s*ORESTES|FATHER\s+SATURNINO|TARLAC\s+STATE|BULACAN\s+STATE|"
    r"CAVITE\s+STATE|BATANGAS\s+STATE|BICOL\s+UNIVERSITY|PALAWAN\s+STATE|"
    r"MARIANO\s+MARCOS|ISABELA\s+STATE|CAGAYAN\s+STATE|NUEVA\s+ECIJA|"
    r"PANGASINAN\s+STATE|BENGUET\s+STATE|DON\s+(?:HONORIO|MARIANO)|"
    r"CEBU\s+NORMAL|SAMAR\s+STATE|CAPIZ\s+STATE|AKLAN\s+STATE|BOHOL\s+ISLAND|"
    r"CARAGA\s+STATE|NEGROS\s+ORIENTAL|PARTIDO\s+STATE|VISAYAS\s+STATE|"
    r"WESTERN\s+LEYTE|SOUTHERN\s+LEYTE|LEYTE\s+COLLEGES|TOMAS\s+CLAUDIO|"
    r"FERNANDEZ\s+COLLEGE|MANUEL\s+L\.?\s*QUEZON|SYSTEMS\s+PLUS|"
    r"UNIVERSITY\s+COLLEGE)\b.*)$",
    re.I,
)

_TOP_SECTION_RE = re.compile(
    r"\b(?:TEN|TWENTY|10|20)\s+HIGHEST\s+RATINGS?\b|"
    r"\bTOP\s*(?:TEN|TWENTY|10|20)\b(?!\s+PERFORMING)|"
    r"\bHIGHEST\s+(?:RATINGS?|SCORES?|AVERAGES?)\b|"
    r"\bTOPNOTCHERS?\b",
    re.I,
)

_SCHOOL_SECTION_RE = re.compile(
    r"\bTOP\s+PERFORMING\s+(?:LAW\s+)?SCHOOLS?\b|"
    r"\bPERFORMANCE\s+OF\s+(?:LAW\s+)?SCHOOLS?\b|"
    r"\bLAW\s+SCHOOLS?\s+WITH\b|"
    r"\bSCHOOLS?\s+WITH\s+(?:\d+|MORE|AT\s+LEAST|FIRST[-\s]TIME)|"
    r"\bRANKING\s+OF\s+(?:LAW\s+)?SCHOOLS?\b",
    re.I,
)

_RATING_RE = re.compile(r"\b(\d{2}\.\d{1,4})\s*%")


def _parse_topnotcher_rank(token: str, is_ordinal: bool) -> int | None:
    s = str(token or "").strip()
    if is_ordinal:
        s = s.translate(_OCR_DIGIT_MAP)
    if not s.isdigit():
        return None
    rank = int(s)
    return rank if 1 <= rank <= 20 else None


def _is_topnotcher_person(name: str) -> bool:
    n = re.sub(r"\s+", " ", str(name or "")).strip(" -–|,")
    if len(n) < 5 or NON_NAME_RE.search(n):
        return False
    # Reject bare percentages or school-only rows (e.g., "UNIVERSITY OF MAKATI 100%")
    if "%" in n or "," not in n:
        return False
    before_comma, after_comma = n.split(",", 1)
    before_comma = before_comma.strip()
    after_comma = after_comma.strip(" .")
    if len(before_comma) < 2 or len(after_comma) < 2:
        return False
    if after_comma.upper() in ("INC", "CORP", "LTD", "LLC", "PH", "PHILIPPINES"):
        return False
    if _SCHOOL_WORD_RE.search(before_comma):
        return False
    return True


def _split_name_and_school(rest: str) -> tuple[str, str]:
    rest = re.sub(r"\s+", " ", str(rest or "")).strip()
    # Clean stray OCR punctuation/symbols before surname (e.g., "= YAP, ..." or "© GONZALES, ...")
    rest = re.sub(r"^[=\-–—|©•·*.:]+\s*", "", rest).strip()
    # Check full-school parens first ONLY when the parenthetical itself contains a school keyword
    # (so "... UNIVERSITY OF SANTO TOMAS (Manila)" is not mistakenly split at "(Manila)").
    paren = re.match(r"^(.+?)\s*\(([^()]{3,120})\)\s*$", rest)
    sm_in_paren = _SCHOOL_START_RE.search(paren.group(1)) if paren else None
    if paren and _SCHOOL_WORD_RE.search(paren.group(2)) and not (
        sm_in_paren and "," in paren.group(1)[: sm_in_paren.start()]
    ):
        return paren.group(1), paren.group(2)
    sm = _SCHOOL_START_RE.search(rest)
    if sm and "," in rest[: sm.start()]:
        return rest[: sm.start()], sm.group(1)
    if paren:
        return paren.group(1), paren.group(2)
    if re.search(r"\s[-–|]\s", rest):
        parts = re.split(r"\s[-–|]\s", rest, maxsplit=1)
        return parts[0], parts[1]
    return rest, ""


def _parse_topnotcher_table_rows(pdf_path: Path) -> list[dict]:
    rows: list[dict] = []
    seen: set[tuple[int, str]] = set()
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            try:
                tables = page.extract_tables() or []
            except Exception:
                continue
            for tbl in tables:
                for raw_row in tbl:
                    cells = [re.sub(r"\s+", " ", str(c or "")).strip() for c in raw_row]
                    cells = [c for c in cells if c]
                    if len(cells) < 2:
                        continue
                    joined = " ".join(cells)
                    if _SCHOOL_SECTION_RE.search(joined):
                        break
                    rank = None
                    c0 = cells[0]
                    mo = re.match(r"^([0-9lIZzAaSsGBOo]{1,2})\s*(?:st|nd|rd|th)\b(?:\s+Place\b)?[.):,-]?\s*(.*)$", c0, re.I)
                    mn = re.match(r"^(?:#|Top\s*)?(\d{1,2})[.):]?\s*(.*)$", c0, re.I)
                    rest_cells = cells[1:]
                    if mo:
                        rank = _parse_topnotcher_rank(mo.group(1), is_ordinal=True)
                        if mo.group(2).strip():
                            rest_cells = [mo.group(2).strip()] + rest_cells
                    elif mn:
                        rank = _parse_topnotcher_rank(mn.group(1), is_ordinal=False)
                        if mn.group(2).strip():
                            rest_cells = [mn.group(2).strip()] + rest_cells
                    if rank is None or not rest_cells:
                        continue

                    rating = ""
                    clean_cells = []
                    for c in rest_cells:
                        rm = _RATING_RE.search(c)
                        if rm and re.fullmatch(r"\d{2}\.\d{1,4}\s*%?", c.strip()):
                            rating = f"{rm.group(1)}%"
                        else:
                            c_no_rate = re.sub(r"\s*\d{2}\.\d{1,4}\s*%\s*$", "", c).strip()
                            if rm and not rating:
                                rating = f"{rm.group(1)}%"
                            if c_no_rate:
                                clean_cells.append(c_no_rate)
                    if not clean_cells:
                        continue

                    name = clean_cells[0]
                    school = " ".join(clean_cells[1:]) if len(clean_cells) > 1 else ""
                    if not school:
                        name, school = _split_name_and_school(name)
                    name = re.sub(r"\s+", " ", name.strip(" -–|,"))
                    school = re.sub(r"\s+", " ", school.strip(" -–|(),"))
                    if not _is_topnotcher_person(name):
                        continue
                    if school and not _SCHOOL_WORD_RE.search(school) and re.fullmatch(r"[\d.,%\s]+", school):
                        school = ""
                    key = (rank, name.upper())
                    if key in seen:
                        continue
                    seen.add(key)
                    item = {"rank": rank, "name": name.upper(), "school": school}
                    if rating:
                        item["rating"] = rating
                    rows.append(item)
    rows.sort(key=lambda r: r["rank"])
    return rows


def _extract_topnotcher_fields(rest: str) -> tuple[str, str, str]:
    rating = ""
    rm = re.search(r"\s*[-–—|:]?\s*(\d{2}\.\d{1,4})\s*%\s*$", rest)
    if rm:
        rating = f"{rm.group(1)}%"
        rest = rest[: rm.start()].strip()
    else:
        rest = re.sub(r"\s*[-–—|:]?\s*\d{2}\.\d{1,4}\s*%?\s*$", "", rest).strip()

    rest = re.sub(r"^[=\-–—|©•·*.:]+\s*", "", rest).strip()
    name = ""
    school = ""
    paren = re.match(r"^(.+?)\s*\(([^()]{3,120})\)\s*$", rest)
    sm_in_paren = _SCHOOL_START_RE.search(paren.group(1)) if paren else None
    if paren and _SCHOOL_WORD_RE.search(paren.group(2)) and not (
        sm_in_paren and "," in paren.group(1)[: sm_in_paren.start()]
    ):
        name, school = paren.group(1), paren.group(2)
    elif re.search(r"\s{2,}", rest):
        parts = [p.strip() for p in re.split(r"\s{2,}", rest) if p.strip()]
        if _is_topnotcher_person(parts[0]):
            name, school = _split_name_and_school(parts[0])
            if len(parts) > 1:
                extra = " ".join(parts[1:])
                school = f"{school} {extra}".strip() if school else extra
        else:
            name, school = _split_name_and_school(rest)
    else:
        name, school = _split_name_and_school(rest)

    name = re.sub(r"^[=\-–—|©•·*.:]+\s*", "", name)
    name = re.sub(r"\s+", " ", name.strip(" -–—|©•·=*,"))
    school = re.sub(r"\s+", " ", school.strip(" -–—|,"))
    if school.startswith("(") and school.endswith(")"):
        school = school[1:-1].strip()
    elif school.count(")") > school.count("("):
        school = school.rstrip(")").strip()
    return name, school, rating


def parse_topnotchers_from_text(text: str) -> list[dict]:
    seq: list[dict] = []
    has_top_heading = bool(_TOP_SECTION_RE.search(text))
    in_top_section = not has_top_heading
    in_school_section = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _TOP_SECTION_RE.search(line):
            in_top_section = True
            in_school_section = False
            continue
        if _SCHOOL_SECTION_RE.search(line):
            in_school_section = True
            if has_top_heading:
                in_top_section = False
            continue
        if in_school_section or not in_top_section:
            continue

        mo = re.match(
            r"^\s*(?:[#|=©•·*]\s*)*(?:Top\s*)?([0-9lIZzAaSsGBOo]{1,2})\s*(?:st|nd|rd|th)\b(?:\s+Place\b)?[.):,=\-—|©•·*]*\s*(.+)$",
            line, re.I,
        )
        mn = re.match(
            r"^\s*(?:[#|=©•·*]\s*)*(?:Top\s*)?(\d{1,2})(?:[.):,=\-—|©•·*]+\s*|\s+)(.+)$",
            line, re.I,
        )
        rank: int | None = None
        rest = ""
        if mo:
            rank = _parse_topnotcher_rank(mo.group(1), is_ordinal=True)
            rest = mo.group(2).strip()
        elif mn:
            rank = _parse_topnotcher_rank(mn.group(1), is_ordinal=False)
            rest = mn.group(2).strip()
        else:
            # Candidate unranked line: tied examinee (no rank label) or OCR-mangled 1-char rank like "A." / "A MITRA," / "©"
            cand = re.sub(
                r"^\s*(?:[#=©•·*|\-—]+\s*|[A-Za-z0-9][.):,=\-—|©•·*]+\s*|[A-Za-z0-9]\s+(?=[A-ZÑ]{2,},))",
                "",
                line,
            ).strip()
            name_c, school_c, rating_c = _extract_topnotcher_fields(cand)
            if _is_topnotcher_person(name_c):
                seq.append({"rank": None, "name": name_c.upper(), "school": school_c, "rating": rating_c})
            continue
        if rank is None:
            continue

        name, school, rating = _extract_topnotcher_fields(rest)
        if not _is_topnotcher_person(name):
            continue
        seq.append({"rank": rank, "name": name.upper(), "school": school, "rating": rating})

    # Recover unranked lines when:
    #   - sandwiched between rank R and R+2 (OCR dropped R+1, e.g. #3 -> [missing #4] -> #5), OR
    #   - tied at rank R between R and R+1 (SC lists tied examinees without repeating "8th Place" / "10th Place")
    for i, item in enumerate(seq):
        if item["rank"] is not None:
            continue
        prev_item = next((seq[j] for j in range(i - 1, -1, -1) if seq[j]["rank"] is not None), None)
        next_item = next((seq[j] for j in range(i + 1, len(seq)) if seq[j]["rank"] is not None), None)
        if not prev_item:
            continue
        prev_r = prev_item["rank"]
        next_r = next_item["rank"] if next_item else None
        if next_r is not None and next_r - prev_r == 2:
            item["rank"] = prev_r + 1
        elif (next_r is not None and next_r - prev_r == 1) or (
            next_r is None and prev_item.get("rating") and item.get("rating") == prev_item.get("rating")
        ):
            item["rank"] = prev_r

    rows = []
    seen = set()
    for item in seq:
        r = item["rank"]
        if r is None:
            continue
        key = (r, item["name"])
        if key in seen:
            continue
        seen.add(key)
        out_row = {"rank": r, "name": item["name"], "school": item["school"]}
        if item.get("rating"):
            out_row["rating"] = item["rating"]
        rows.append(out_row)
    rows.sort(key=lambda r: r["rank"])
    return rows


def _read_topnotchers_text(pdf_path: Path) -> str:
    text_chunks = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            text_chunks.append(page.extract_text() or "")
    joined = "\n".join(text_chunks).strip()
    if len(joined) < 80:
        _find_tesseract()
        doc = pdfium.PdfDocument(str(pdf_path))
        ocr_parts = []
        try:
            for i in range(len(doc)):
                pil_img = doc[i].render(scale=200 / 72.0).to_pil().convert("L")
                ocr_parts.append(_ocr_image(pil_img, dpi=200))
        finally:
            doc.close()
        joined = "\n".join(ocr_parts).strip()
    return joined


def _parse_topnotchers_pdf(pdf_path: Path) -> tuple[list[dict], str, str]:
    """Return (rows, method, raw_text)."""
    table_rows = _parse_topnotcher_table_rows(pdf_path)
    if len(table_rows) >= 5:
        return table_rows, "tables", ""
    raw_text = _read_topnotchers_text(pdf_path)
    text_rows = parse_topnotchers_from_text(raw_text)
    if len(text_rows) >= len(table_rows):
        return text_rows, "text", raw_text
    return table_rows, "tables", raw_text


def _resolve_topnotchers_source(url: str) -> tuple[bytes | None, str, str]:
    """Fetch topnotchers_url which may be a PDF OR an HTML page (like Bar 2023) linking to a PDF or listing names.

    Returns (pdf_bytes_or_None, html_text, resolved_pdf_url).
    """
    safe_url = validate_url(url)
    host = (urlparse(safe_url).hostname or "").lower()
    if "google.com" in host:
        return download_pdf(safe_url), "", safe_url
    r = requests.get(safe_url, headers=BROWSER_HDR, timeout=90, allow_redirects=True)
    r.raise_for_status()
    if r.content[:5] == b"%PDF-":
        return r.content, "", safe_url

    soup = BeautifulSoup(r.text, "html.parser")
    skip_re = re.compile(r"(?:access-to-information|saln|foi|privacy|message|performance|school)", re.I)
    best_pdf = ""
    best_score = -1
    for a in soup.find_all("a", href=True):
        href = urljoin(r.url, a["href"].strip())
        if not re.search(r"\.pdf(?:\?|$)|drive\.google\.com/file", href, re.I):
            continue
        if skip_re.search(href) or skip_re.search(a.get_text(" ", strip=True)):
            continue
        txt = f"{a.get_text(' ', strip=True)} {href}".lower()
        score = 1
        if any(k in txt for k in ("top", "highest", "rating", "passer", "download pdf")):
            score += 5
        if score > best_score:
            best_score = score
            best_pdf = href
    if best_pdf:
        try:
            pdf_bytes = download_pdf(best_pdf)
            return pdf_bytes, r.text, best_pdf
        except Exception as e:
            print(f"HTML topnotchers PDF fallback warning: {e}")

    main_node = soup.find("main") or soup.find("article") or soup
    return None, main_node.get_text("\n"), ""


def extract_topnotchers_pdf(pdf_path: Path, slug: str, render_scans: bool = True) -> tuple[list[dict], list[str]]:
    scans = render_pdf_scans(pdf_path, slug, "topnotchers", dpi=150) if render_scans else []
    rows, _, _ = _parse_topnotchers_pdf(pdf_path)
    return rows, scans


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
        r"(?:held|conducted|administered)\s+on\s+((?:January|February|March|April|May|June|July|August|September|October|November|December)[^.]{3,65}?20\d\d)",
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
    m = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)",
        str(pr_meta.get("exam_dates") or ""), re.I,
    )
    if m:
        return m.group(1).title(), year
    # Default to the actual exam month (Shari'ah = May, Bar = September), never the results-release month.
    return ("May" if exam_type == "shariah" else "September"), year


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
    if top_pdf.exists():
        top_pdf.unlink()
    if topnotchers_url:
        try:
            pdf_bytes, html_text, _ = _resolve_topnotchers_source(topnotchers_url)
            if pdf_bytes:
                top_pdf.write_bytes(pdf_bytes)
            elif html_text:
                html_rows = parse_topnotchers_from_text(html_text)
                if html_rows:
                    topnotchers_rows = html_rows
        except Exception as e:
            print(f"Topnotchers source warning: {e}")

    if DRY_RUN:
        max_n = passers[-1][0] if passers else 0
        got_nums = {r[0] for r in passers}
        missing = [i for i in range(1, max_n + 1) if i not in got_nums]
        print(f"DRY_RUN finalize -> {slug}: {len(passers):,} passers via {method}")
        if missing:
            print(f"Missing row numbers ({len(missing)}): {missing[:30]}")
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
    WORK.mkdir(parents=True, exist_ok=True)
    passers_pdf = WORK / "sc_passers.pdf"
    passers_pdf.write_bytes(download_pdf(list_url))
    passers, pages = ocr_pdf_pages(passers_pdf, announced=announced)
    if not passers:
        raise RuntimeError("No passers extracted by SC OCR.")
    print(f"SC OCR extracted {len(passers):,} passers across {pages} scanned page(s)")
    finalize_release(passers, "sc-pdf-ocr", passers_pdf)


def cmd_topnotchers() -> None:
    if not DRY_RUN and not is_enabled("sc_bar"):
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
        if candidates:
            candidates.sort(reverse=True)
            slug = candidates[0][1]
        elif not DRY_RUN:
            raise SystemExit("No matching SC-BAR release in data/ to attach topnotchers.")

    WORK.mkdir(parents=True, exist_ok=True)
    top_pdf = WORK / "sc_topnotchers_late.pdf"
    if top_pdf.exists():
        top_pdf.unlink()
    pdf_bytes, html_text, resolved_pdf_url = _resolve_topnotchers_source(topnotchers_url)
    if pdf_bytes:
        top_pdf.write_bytes(pdf_bytes)

    if DRY_RUN:
        if top_pdf.exists():
            rows, method, raw_text = _parse_topnotchers_pdf(top_pdf)
            if not rows and html_text:
                html_rows = parse_topnotchers_from_text(html_text)
                if html_rows:
                    rows, method = html_rows, "html"
        else:
            rows = parse_topnotchers_from_text(html_text)
            method, raw_text = "html", html_text
        target_note = slug if slug else "no matching SC-BAR release in data/ yet (preview only)"
        print(f"DRY RUN topnotchers -> target: {target_note}")
        if resolved_pdf_url and resolved_pdf_url != topnotchers_url:
            print(f"Resolved PDF from webpage: {resolved_pdf_url}")
        print(f"Extracted {len(rows)} topnotcher(s) via {method}")
        for r in rows:
            school = f" ({r['school']})" if r.get("school") else ""
            rating = f" — {r['rating']}" if r.get("rating") else ""
            print(f"  #{r['rank']} {r['name']}{school}{rating}")
        if raw_text and (not rows or (rows and any(r not in {x["rank"] for x in rows} for r in range(1, max(x["rank"] for x in rows) + 1)))):
            print("RAW TEXT PREVIEW (first 1600 chars):")
            print(raw_text[:1600])
        common.out(slug=slug)
        return

    data_file = DATA / f"{slug}.json"
    doc = json.loads(data_file.read_text())
    rows: list[dict] = []
    scans: list[str] = []
    if top_pdf.exists():
        rows, scans = extract_topnotchers_pdf(top_pdf, slug)
    if not rows and html_text:
        rows = parse_topnotchers_from_text(html_text)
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
