"""Commando Unified Smart Extractor (Standalone).

Combines Stage 1 (Direct PDF + pypdfium2 in RAM) and Stage 2 (View-Only Browser DOM
on Google Drive /preview) with smart self-healing, 50-row/Page-2 prediction, gap
hunting, automatic quality auditing, and parallel shard + merge support.

Leaves all existing repository files untouched.

Switch:
  COMMANDO_ON=true   (required for live CI runs unless --force or --dry-run)
  DRY_RUN=true       (test run: extract & report stats without writing final output)

Modes:
  --stage auto       (default) Try Stage 1 first, auto-switch to Stage 2 if blocked
  --stage pdf        Run Stage 1 only (fast RAM PDF check)
  --stage dom        Run Stage 2 only (view-only Drive /preview DOM reader)
  --merge DIR        Stitch parallel shard part-*.json files in DIR into one verified JSON
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HDR = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "Chrome/126.0.0.0 Safari/537.36"
    )
}

DRIVE_ID_RE = re.compile(
    r"/(?:folders|file/d)/([A-Za-z0-9_-]{10,})|[?&]id=([A-Za-z0-9_-]{10,})"
)

FIND_SCROLL_JS = """() => {
  let b = null, m = 0;
  for (const e of document.querySelectorAll('*')) {
    if (!/(auto|scroll)/.test(getComputedStyle(e).overflowY)) continue;
    if (e.scrollHeight > e.clientHeight + 200 && e.scrollHeight > m) {
      m = e.scrollHeight;
      b = e;
    }
  }
  if (!b && document.scrollingElement && document.scrollingElement.scrollHeight > window.innerHeight + 200) {
    b = document.scrollingElement;
  }
  if (!b) return null;
  window.__sc = b;
  return { h: b.scrollHeight, c: b.clientHeight };
}"""

EXTRACT_DOM_JS = """() => {
  const imgs = [...document.querySelectorAll('img')].filter(im =>
    (im.src && im.src.startsWith('blob:')) || /page\\s+\\d+/i.test(im.alt || '')
  );
  const pages = [];
  const seen = new Set();
  for (const im of imgs) {
    const ir = im.getBoundingClientRect();
    if (ir.width < 150 || ir.height < 150) continue;
    if (ir.bottom < -200 || ir.top > window.innerHeight + 200) continue;
    let box = im.parentElement;
    for (let k = 0; k < 6 && box && box !== document.body; k++) {
      const blobImgs = [...box.querySelectorAll('img')].filter(x => x.getBoundingClientRect().width > 150);
      if (blobImgs.length > 1) { box = null; break; }
      if (box.querySelectorAll('p').length >= 1) break;
      box = box.parentElement;
    }
    const key = im.alt || im.src;
    if (!box || box === document.body || box.querySelectorAll('p').length < 1 || seen.has(box)) {
      if (!box || box === document.body || box.querySelectorAll('p').length < 1) {
        pages.push({ key, text: '' });
      }
      continue;
    }
    seen.add(box);
    const pr = box.getBoundingClientRect();
    const lines = [...box.querySelectorAll('p')].map(p => {
      const r = p.getBoundingClientRect();
      return {
        x: Math.round(r.left - pr.left),
        y: Math.round(r.top - pr.top),
        t: (p.innerText || '').trim(),
      };
    }).filter(o => o.t);
    lines.sort((a, b) => (Math.abs(a.y - b.y) > 4 ? a.y - b.y : a.x - b.x));
    const grouped = [];
    for (const o of lines) {
      if (grouped.length && Math.abs(o.y - grouped[grouped.length - 1].y) <= 4) {
        grouped[grouped.length - 1].t += ' ' + o.t;
      } else {
        grouped.push({ y: o.y, t: o.t });
      }
    }
    pages.push({ key, text: grouped.map(g => g.t).join('\\n') });
  }
  return pages;
}"""


def drive_id(url: str) -> str:
    m = DRIVE_ID_RE.search(str(url or ""))
    return (m.group(1) or m.group(2)) if m else ""


def is_switch_on(force: bool = False) -> bool:
    if force:
        return True
    val = os.environ.get("COMMANDO_ON", "").strip().lower()
    return val != "false"


# ------------------------------------------------------------------ text parsing
def parse_pdf_text(text: str, announced: int | None = None) -> dict[int, str]:
    """Extract {number: name} from 1-col or multi-col PRC text, ignoring footers & wrapped names."""
    cap = int(announced * 1.1) + 1 if announced else 10**6
    rows: dict[int, str] = {}
    body = re.split(r"NOTHING\s+FOLLOWS", text, maxsplit=1, flags=re.I)[0]
    body = re.sub(r"(?m)^(\s*\d{1,6})\s*\r?\n\s*([^\W\d_])", r"\1 \2", body)

    last_single_n = None
    for raw in body.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        line = re.sub(r"\s*\bPage\s*:?\s*\d+\s*(?:of|/)\s*\d+\b", "", line, flags=re.I).strip()
        if not line or re.search(
            r"^(Roll of Successful|Held on\b|Released on\b|Page\s*:|Seq\.?\s*No\.?\b|Manila,\s*Philippines|RECOMMENDING\s+APPROVAL|APPROVED\s*:|\(Original Signed\))",
            line,
            re.I,
        ):
            last_single_n = None
            continue
        if re.match(r"^(?:Page\s*:?\s*)?\d+\s*(?:of|/)\s*\d+$", line, re.I):
            last_single_n = None
            continue
        if re.search(r"\bLICENSURE\s+EXAMINATION\b", line, re.I) and "," not in line:
            last_single_n = None
            continue

        matches = re.findall(
            r"(?:^|\s)(\d{1,6})\s+([^\W\d_].+?)(?=\s+\d{1,6}\s+[^\W\d_]|$)",
            line,
        )
        if not matches:
            if (
                last_single_n is not None
                and not re.search(r"\d", line)
                and re.match(r"^[A-ZÑÁÉÍÓÚÜ][A-ZÑÁÉÍÓÚÜ .,'\-]+$", line)
            ):
                rows[last_single_n] = f"{rows[last_single_n]} {line}".strip()
            else:
                last_single_n = None
            continue

        added = []
        for n_s, name in matches:
            n = int(n_s)
            if 1 <= n <= cap:
                name = re.sub(r"\s+", " ", name).strip()
                if not name or re.match(r"^(?:of|/)\s*\d+$", name, re.I):
                    continue
                if len(re.findall(r"[A-Za-zÑñÁÉÍÓÚÜáéíóúü]", name)) < 3:
                    continue
                if n not in rows:
                    rows[n] = name
                added.append(n)
        last_single_n = added[0] if len(added) == 1 else None
    return rows


def parse_flat(text: str, announced: int | None = None) -> dict[int, str]:
    """Fallback flat-stream parser when line breaks split numbered rows."""
    body = re.split(r"NOTHING\s+FOLLOWS", text, maxsplit=1, flags=re.I)[0]
    cleaned = re.sub(
        r"(?im)^(Roll of Successful.*|.*?\bLICENSURE\s+EXAMINATION\b.*|Held on\b.*|Released on\b.*|Seq\.?\s*No\.?\b.*)$",
        " ",
        body,
    )
    cleaned = re.sub(r"(?im)\bpage\s*:\s*\d+(?:\s*(?:of|/)\s*\d+)?", " ", cleaned)
    flat = re.sub(r"\s+", " ", cleaned)
    cap = int(announced * 1.1) + 1 if announced else 10**6
    rows: dict[int, str] = {}
    for n, name in re.findall(
        r"(?:^|\s)(\d{1,6})\s+([^\W\d_][^\d]*?)(?=\s+\d{1,6}\s+[^\W\d_]|\s*$)",
        flat,
    ):
        num = int(n)
        if 1 <= num <= cap:
            rows.setdefault(num, name.strip())
    return rows


def is_complete(rows: dict[int, str], passed: int | None) -> bool:
    target = passed or max(rows, default=0)
    return target > 0 and all(i in rows for i in range(1, target + 1))


# ------------------------------------------------------------------ smart self-audit
def audit_rows(rows: dict[int, str], passed: int | None, saw_eof: bool) -> dict:
    """Check completeness, alphabetical order sanity, duplicates, and suspicious short names."""
    target = passed or max(rows, default=0)
    missing = [i for i in range(1, target + 1) if i not in rows] if target else []
    ordered_keys = sorted(rows)
    seen_names: set[str] = set()
    duplicates = 0
    order_warnings = 0
    short_names = 0
    prev_first = ""
    for k in ordered_keys:
        nm = rows[k].upper()
        if nm in seen_names:
            duplicates += 1
        seen_names.add(nm)
        if len(nm) < 6 or "," not in nm:
            short_names += 1
        first_ch = re.sub(r"[^A-ZÑ]", "", nm)[:1]
        if first_ch and prev_first and first_ch < prev_first:
            # Allow Ñ to sort near N in Philippine PRC lists
            if not (prev_first == "Ñ" and first_ch >= "N") and not (first_ch == "Ñ" and prev_first <= "O"):
                order_warnings += 1
        prev_first = first_ch

    coverage = round((len(rows) / target) * 100, 1) if target else 0.0
    if not missing and (saw_eof or passed):
        confidence = "high"
    elif coverage >= 98:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "expected": passed,
        "extracted": len(rows),
        "coverage_pct": coverage,
        "missing_count": len(missing),
        "missing_sample": missing[:20],
        "has_nothing_follows": saw_eof,
        "duplicates": duplicates,
        "order_warnings": order_warnings,
        "short_or_no_comma": short_names,
        "confidence": confidence,
    }


def split_by_letter_groups(rows: dict[int, str]) -> dict[str, dict[str, str]]:
    """Split extracted rows into A-G, H-O, P-Z buckets by first letter of surname."""
    groups: dict[str, dict[str, str]] = {"A-G": {}, "H-O": {}, "P-Z": {}}
    for k in sorted(rows):
        name = rows[k]
        ch = re.sub(r"[^A-ZÑ]", "", name.upper())[:1]
        if ch == "Ñ":
            ch = "N"
        if "A" <= ch <= "G":
            bucket = "A-G"
        elif "H" <= ch <= "O":
            bucket = "H-O"
        else:
            bucket = "P-Z"
        groups[bucket][str(k)] = name
    return groups


def write_split_outputs(rows: dict[int, str], split_dir: str, out_path: Path, audit: dict) -> dict[str, int]:
    """Write A-G, H-O, P-Z JSON files plus summary stats JSON."""
    sdir = Path(split_dir)
    sdir.mkdir(parents=True, exist_ok=True)
    stem = out_path.stem
    groups = split_by_letter_groups(rows)
    counts: dict[str, int] = {}
    for label, data in groups.items():
        counts[label] = len(data)
        (sdir / f"{stem}-{label}.json").write_text(
            json.dumps([data], ensure_ascii=False), encoding="utf-8"
        )
    stats = {
        "total": len(rows),
        "groups": counts,
        "has_nothing_follows": audit.get("has_nothing_follows", False),
        "confidence": audit.get("confidence", "low"),
    }
    (sdir / f"{stem}-stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return counts


def predict_page_for_row(row_num: int, rows_per_page: int = 50, first_page_num: int = 2) -> int:
    """PRC lists place 50 rows per page starting at Page 2 (e.g., 1..50 -> Page 2)."""
    return ((max(1, row_num) - 1) // max(1, rows_per_page)) + first_page_num


def predict_total_rendered_pages(passed: int | None, rows_per_page: int = 50) -> int | None:
    if not passed or passed <= 0:
        return None
    return math.ceil(passed / max(1, rows_per_page))


def compute_shard_bounds(scroll_h: float, view_h: float, shard: int, total_shards: int) -> tuple[float, float]:
    """Return (y_start, y_end) with overlap so boundary pages are never skipped."""
    if total_shards <= 1:
        return 0.0, scroll_h
    overlap = max(200.0, view_h * 0.8)
    raw_start = (shard / total_shards) * scroll_h
    raw_end = ((shard + 1) / total_shards) * scroll_h
    y_start = max(0.0, raw_start - overlap)
    y_end = min(scroll_h, raw_end + overlap)
    return y_start, y_end


# ------------------------------------------------------------------ Stage 1: Direct RAM PDF
def download_pdf_to_ram(link: str, timeout: int = 45) -> bytes | None:
    sess = requests.Session()
    sess.headers.update(HDR)
    fid = drive_id(link)
    candidates = (
        [
            f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t",
            f"https://drive.google.com/uc?export=download&id={fid}",
        ]
        if fid
        else [link]
    )
    for url in candidates:
        try:
            r = sess.get(url, timeout=timeout, allow_redirects=True)
            if r.status_code != 200:
                continue
            if r.content[:5] == b"%PDF-":
                return r.content
            if fid and b"<form" in r.content[:65536].lower():
                soup = BeautifulSoup(r.text, "html.parser")
                form = soup.find("form", id="download-form") or soup.find("form")
                if form and form.get("action"):
                    params = {
                        inp["name"]: inp.get("value", "")
                        for inp in form.find_all("input", {"name": True})
                    }
                    r2 = sess.get(
                        urljoin(r.url, form["action"]),
                        params=params,
                        timeout=timeout,
                        allow_redirects=True,
                    )
                    if r2.status_code == 200 and r2.content[:5] == b"%PDF-":
                        return r2.content
        except requests.RequestException:
            continue
    return None


def extract_text_pypdfium2(pdf_bytes: bytes) -> tuple[str, int]:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(pdf_bytes)
    page_count = len(doc)
    pages_text: list[str] = []
    try:
        for page in doc:
            tp = page.get_textpage()
            try:
                txt = (
                    tp.get_text_bounded()
                    if hasattr(tp, "get_text_bounded")
                    else tp.get_text_range()
                )
            finally:
                tp.close()
                page.close()
            if txt:
                pages_text.append(txt)
    finally:
        doc.close()
    return "\n".join(pages_text), page_count


def run_stage1_pdf(url: str, passed: int | None = None, timeout: int = 45) -> dict:
    t0 = time.perf_counter()
    pdf_bytes = download_pdf_to_ram(url, timeout=timeout)
    t_dl = time.perf_counter() - t0
    if not pdf_bytes:
        return {
            "ok": False,
            "stage": "pdf",
            "mode": "unavailable",
            "reason": "Google Drive blocked direct fetch (view-only) or link unreachable.",
            "download_sec": round(t_dl, 2),
        }

    t1 = time.perf_counter()
    full_text, pages = extract_text_pypdfium2(pdf_bytes)
    t_ext = time.perf_counter() - t1

    saw_eof = bool(re.search(r"NOTHING\s+FOLLOWS", full_text, re.I))
    if len(full_text.strip()) < 100:
        return {
            "ok": False,
            "stage": "pdf",
            "mode": "scanned",
            "reason": "PDF is an image scan with no copyable text; needs OCR.",
            "pages": pages,
            "size_kb": len(pdf_bytes) // 1024,
            "download_sec": round(t_dl, 2),
            "extract_sec": round(t_ext, 2),
        }

    rows = parse_pdf_text(full_text, passed)
    if not is_complete(rows, passed):
        alt = parse_flat(full_text, passed)
        if len(alt) > len(rows):
            rows = alt

    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed)
    return {
        "ok": ok,
        "stage": "pdf",
        "mode": "exact" if ok else "partial",
        "pages": pages,
        "size_kb": len(pdf_bytes) // 1024,
        "download_sec": round(t_dl, 2),
        "extract_sec": round(t_ext, 2),
        "total_sec": round(time.perf_counter() - t0, 2),
        "audit": audit,
        "rows": rows,
    }


# ------------------------------------------------------------------ Stage 2: View-Only Browser DOM
def read_frames_dom(
    frames, seen_pages: set[str], rows: dict[int, str], passed: int | None
) -> tuple[int, int, bool]:
    new_pages = 0
    empty_pages = 0
    saw_eof = False
    for fr in frames:
        try:
            pages = fr.evaluate(EXTRACT_DOM_JS) or []
        except Exception:
            continue
        for p in pages:
            key = p.get("key") or ""
            txt = p.get("text") or ""
            if re.search(r"NOTHING\s+FOLLOWS", txt, re.I):
                saw_eof = True
            parsed = parse_pdf_text(txt, passed)
            if parsed and any("," in v for v in parsed.values()):
                if key not in seen_pages:
                    seen_pages.add(key)
                    new_pages += 1
                for k, v in parsed.items():
                    rows.setdefault(k, v)
            elif key and key not in seen_pages:
                empty_pages += 1
    return new_pages, empty_pages, saw_eof


def hunt_missing_gaps(
    frame,
    pg,
    scroll_h: float,
    seen_pages: set[str],
    rows: dict[int, str],
    passed: int | None,
    rows_per_page: int = 50,
    max_jumps: int = 20,
    range_lo: int | None = None,
    range_hi: int | None = None,
) -> int:
    """Self-healing gap hunter: jumps back to exact scroll positions of any missing row numbers."""
    if not frame or not rows:
        return 0
    lo = range_lo if range_lo is not None else 1
    hi = range_hi if range_hi is not None else (passed or max(rows, default=0))
    if not hi or hi < lo:
        return 0
    missing = [i for i in range(lo, hi + 1) if i not in rows]
    if not missing:
        return 0

    total_est = passed or max(rows, default=hi)
    total_pages = max(1, math.ceil(total_est / rows_per_page))
    target_page_idxs: list[int] = []
    for m in missing:
        idx = (m - 1) // rows_per_page
        if idx not in target_page_idxs:
            target_page_idxs.append(idx)

    healed = 0
    for idx in target_page_idxs[:max_jumps]:
        before = len(rows)
        y = max(0.0, min(scroll_h, (idx / total_pages) * scroll_h))
        frame.evaluate("y => window.__sc.scrollTop = y", y)
        for _ in range(6):
            pg.wait_for_timeout(240)
            read_frames_dom([frame], seen_pages, rows, passed)
            if len(rows) > before:
                break
        healed += len(rows) - before
    return healed


def run_stage2_dom(
    url: str,
    passed: int | None = None,
    budget_sec: int = 180,
    rows_per_page: int = 50,
    viewport_w: int = 1200,
    viewport_h: int = 1600,
    shard: int = 0,
    total_shards: int = 1,
) -> dict:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "ok": False,
            "stage": "dom",
            "mode": "playwright_missing",
            "reason": "Playwright is not installed for Stage 2 view-only fallback.",
        }

    fid = drive_id(url)
    if not fid:
        return {"ok": False, "stage": "dom", "mode": "invalid_url", "reason": "Not a Google Drive URL."}

    sharded = total_shards > 1
    preview_url = f"https://drive.google.com/file/d/{fid}/preview"
    t0 = time.perf_counter()
    rows: dict[int, str] = {}
    seen_pages: set[str] = set()
    saw_eof = False
    empty_pages_total = 0
    scroll_box_found = False
    healed_rows = 0
    predicted_pages = predict_total_rendered_pages(passed, rows_per_page)

    with sync_playwright() as p:
        br = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        pg = br.new_page(viewport={"width": viewport_w, "height": viewport_h})
        pg.set_default_timeout(20000)
        try:
            pg.goto(preview_url, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            br.close()
            return {"ok": False, "stage": "dom", "mode": "load_error", "reason": str(e)[:200]}

        frame, info = None, None
        for _ in range(14):
            pg.wait_for_timeout(600)
            for fr in pg.frames:
                try:
                    info = fr.evaluate(FIND_SCROLL_JS)
                except Exception:
                    info = None
                if info:
                    frame = fr
                    break
            if info:
                pg.wait_for_timeout(700)
                break

        if info and frame:
            scroll_box_found = True
            H, C = info["h"], info["c"]
            y_start, y_end = compute_shard_bounds(H, C, shard, total_shards)
            y = y_start
            step = C * 0.65
            while time.perf_counter() - t0 < budget_sec:
                frame.evaluate("y => window.__sc.scrollTop = y", y)
                empty_n = 0
                for _ in range(6):
                    pg.wait_for_timeout(180)
                    _, empty_n, eof = read_frames_dom([frame], seen_pages, rows, passed)
                    saw_eof = saw_eof or eof
                    if empty_n == 0:
                        break
                if empty_n:
                    empty_pages_total += empty_n
                if len(seen_pages) == 0 and empty_pages_total >= 3:
                    break
                if not sharded:
                    if saw_eof and (not passed or is_complete(rows, passed)):
                        break
                    if passed and is_complete(rows, passed):
                        break
                if y + C >= H or (sharded and y >= y_end):
                    break
                y += step

            # Self-healing pass: fill any skipped pages inside this runner's range
            if rows and time.perf_counter() - t0 < budget_sec:
                if sharded:
                    lo = 1 if shard == 0 else min(rows)
                    hi = passed if (shard == total_shards - 1 and passed) else max(rows)
                    healed_rows = hunt_missing_gaps(
                        frame, pg, H, seen_pages, rows, passed,
                        rows_per_page=rows_per_page, max_jumps=35,
                        range_lo=lo, range_hi=hi,
                    )
                elif not is_complete(rows, passed):
                    healed_rows = hunt_missing_gaps(
                        frame, pg, H, seen_pages, rows, passed, rows_per_page=rows_per_page
                    )
        else:
            pg.mouse.move(viewport_w // 2, viewport_h // 2)
            stagnant = 0
            while stagnant < 4 and time.perf_counter() - t0 < budget_sec:
                new_n, empty_n, eof = read_frames_dom(pg.frames, seen_pages, rows, passed)
                saw_eof = saw_eof or eof
                empty_pages_total += empty_n
                if (saw_eof and (not passed or is_complete(rows, passed))) or (passed and is_complete(rows, passed)):
                    break
                if len(seen_pages) == 0 and empty_pages_total >= 3:
                    break
                stagnant = 0 if new_n > 0 else stagnant + 1
                pg.mouse.wheel(0, int(viewport_h * 0.6))
                pg.wait_for_timeout(500)

        br.close()

    elapsed = round(time.perf_counter() - t0, 2)
    if sharded:
        return {
            "ok": bool(rows),
            "stage": "dom_shard",
            "mode": "shard" if rows else "empty_shard",
            "shard": shard,
            "total_shards": total_shards,
            "scroll_box_found": scroll_box_found,
            "dom_pages_read": len(seen_pages),
            "extracted": len(rows),
            "healed_rows": healed_rows,
            "first_row": min(rows) if rows else None,
            "last_row": max(rows) if rows else None,
            "has_nothing_follows": saw_eof,
            "empty_dom_pages": empty_pages_total,
            "total_sec": elapsed,
            "rows": rows,
        }

    if not rows:
        return {
            "ok": False,
            "stage": "dom",
            "mode": "scanned" if empty_pages_total > 0 else "no_dom",
            "reason": "No copyable text found in Drive /preview; file is likely a scanned photo and needs OCR.",
            "scroll_box_found": scroll_box_found,
            "empty_dom_pages": empty_pages_total,
            "predicted_pages": predicted_pages,
            "total_sec": elapsed,
        }

    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed)
    return {
        "ok": ok,
        "stage": "dom",
        "mode": "exact" if ok else "partial",
        "scroll_box_found": scroll_box_found,
        "dom_pages_read": len(seen_pages),
        "predicted_pages": predicted_pages,
        "healed_rows": healed_rows,
        "total_sec": elapsed,
        "audit": audit,
        "rows": rows,
    }


# ------------------------------------------------------------------ Merge Parallel Shards
def merge_parts(parts_dir: str, passed: int | None = None) -> dict:
    pdir = Path(parts_dir)
    part_files = sorted(pdir.rglob("part-*.json"))
    if not part_files:
        return {
            "ok": False,
            "stage": "merge",
            "mode": "no_parts",
            "reason": f"No part-*.json files found under {parts_dir}.",
        }

    rows: dict[int, str] = {}
    saw_eof = False
    shards_loaded = 0
    shard_times: list[float] = []
    pages_sum = 0
    for pf in part_files:
        try:
            data = json.loads(pf.read_text(encoding="utf-8"))
        except Exception:
            continue
        shards_loaded += 1
        saw_eof = saw_eof or bool(data.get("has_nothing_follows"))
        if data.get("total_sec") is not None:
            shard_times.append(float(data["total_sec"]))
        pages_sum += int(data.get("dom_pages_read") or 0)
        for k, v in (data.get("rows") or {}).items():
            rows.setdefault(int(k), v)

    audit = audit_rows(rows, passed, saw_eof)
    ok = is_complete(rows, passed)
    return {
        "ok": ok,
        "stage": "dom_parallel_merge",
        "mode": "exact" if ok else ("partial" if rows else "empty"),
        "shards_loaded": shards_loaded,
        "slowest_shard_sec": round(max(shard_times), 2) if shard_times else 0.0,
        "fastest_shard_sec": round(min(shard_times), 2) if shard_times else 0.0,
        "total_pages_seen_with_overlap": pages_sum,
        "audit": audit,
        "rows": rows,
    }


# ------------------------------------------------------------------ Unified Brain
def run_commando(
    url: str,
    passed: int | None = None,
    stage: str = "auto",
    timeout: int = 45,
    budget_sec: int = 180,
    rows_per_page: int = 50,
    shard: int = 0,
    total_shards: int = 1,
) -> dict:
    if stage in ("auto", "pdf"):
        res1 = run_stage1_pdf(url, passed=passed, timeout=timeout)
        if stage == "pdf" or res1.get("ok") or res1.get("mode") in ("scanned", "partial"):
            return res1
        if res1.get("mode") == "unavailable":
            res2 = run_stage2_dom(
                url,
                passed=passed,
                budget_sec=budget_sec,
                rows_per_page=rows_per_page,
                shard=shard,
                total_shards=total_shards,
            )
            res2["escalated_from"] = "pdf_unavailable"
            return res2
        return res1

    return run_stage2_dom(
        url,
        passed=passed,
        budget_sec=budget_sec,
        rows_per_page=rows_per_page,
        shard=shard,
        total_shards=total_shards,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Commando Unified Smart Extractor (PDF + Parallel View-Only DOM).")
    parser.add_argument("--url", default=os.environ.get("LIST_URL", "").strip(), help="Google Drive or PDF URL")
    parser.add_argument(
        "--passed",
        type=int,
        default=int(os.environ["PASSED"]) if os.environ.get("PASSED", "").isdigit() else None,
        help="Expected passer count",
    )
    parser.add_argument("--stage", choices=("auto", "pdf", "dom"), default="auto", help="Which stage to run")
    parser.add_argument("--out", default=os.environ.get("OUT_FILE", "work/commando_exact.json"), help="Output JSON path")
    parser.add_argument("--timeout", type=int, default=45, help="Stage 1 HTTP timeout (s)")
    parser.add_argument("--budget", type=int, default=180, help="Stage 2 browser budget (s)")
    parser.add_argument("--rows-per-page", type=int, default=50, help="Rows per page hint (PRC default: 50)")
    parser.add_argument("--shard", type=int, default=0, help="0-based shard index for parallel mode")
    parser.add_argument("--total-shards", type=int, default=1, help="Total number of parallel shards (1 = single runner)")
    parser.add_argument("--merge", default="", help="Directory containing part-*.json files to stitch together")
    parser.add_argument("--save-part", action="store_true", help="Always save part JSON (for matrix read -> merge)")
    parser.add_argument("--split-dir", default="", help="Optional folder to also write A-G / H-O / P-Z split files")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.environ.get("DRY_RUN", "").lower() == "true",
        help="Test mode: inspect & report without writing final output",
    )
    parser.add_argument("--force", action="store_true", help="Bypass COMMANDO_ON switch")
    args = parser.parse_args()

    if not args.dry_run and not is_switch_on(force=args.force):
        print("COMMANDO_ON is not 'true': Commando is switched OFF.")
        return 0

    # Merge mode: combine parallel shard outputs
    if args.merge:
        res = merge_parts(args.merge, passed=args.passed)
        rows = res.pop("rows", {})
        print(json.dumps(res, indent=2))
        if not rows:
            return 1
        groups_preview = {label: len(d) for label, d in split_by_letter_groups(rows).items()}
        if args.dry_run:
            sample = [{str(k): rows[k]} for k in sorted(rows)[:5]]
            print("DRY RUN split counts:", json.dumps(groups_preview))
            print("DRY RUN sample (first 5):", json.dumps(sample, ensure_ascii=False))
            return 0 if res["ok"] else 2
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps([{str(k): v for k, v in sorted(rows.items())}], ensure_ascii=False))
        if args.split_dir:
            write_split_outputs(rows, args.split_dir, out_path, res.get("audit", {}))
            print(f"wrote split files -> {args.split_dir} {groups_preview}")
        print(f"wrote {len(rows)} rows -> {out_path}")
        return 0 if res["ok"] else 2

    if not args.url:
        print("No --url / LIST_URL provided; nothing to do.")
        return 1

    res = run_commando(
        args.url,
        passed=args.passed,
        stage=args.stage,
        timeout=args.timeout,
        budget_sec=args.budget,
        rows_per_page=args.rows_per_page,
        shard=args.shard,
        total_shards=args.total_shards,
    )
    rows = res.pop("rows", {})

    # In read->merge mode, always write part JSON (even for 1 shard or dry-run).
    if args.save_part or args.total_shards > 1:
        part_payload = {
            **res,
            "rows": {str(k): v for k, v in sorted(rows.items())},
        }
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(part_payload, ensure_ascii=False))
        print(json.dumps(res, indent=2))
        return 0 if (rows or res.get("mode") == "empty_shard") else 1

    print(json.dumps(res, indent=2))

    # Exit codes for GitHub Actions routing:
    #   0 = exact success
    #   2 = partial (missing some rows)
    #   3 = unavailable (Stage 1 blocked, needs Stage 2)
    #   1 = scanned / error (needs OCR fallback)
    if res.get("mode") == "unavailable":
        return 3
    if not rows:
        return 1
    if args.dry_run:
        sample = [{str(k): rows[k]} for k in sorted(rows)[:5]]
        print("DRY RUN sample (first 5):", json.dumps(sample, ensure_ascii=False))
        return 0 if res["ok"] else 2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps([{str(k): v for k, v in sorted(rows.items())}], ensure_ascii=False))
    if args.split_dir:
        groups_preview = write_split_outputs(rows, args.split_dir, out_path, res.get("audit", {}))
        print(f"wrote split files -> {args.split_dir} {groups_preview}")
    print(f"wrote {len(rows)} rows -> {out_path}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
