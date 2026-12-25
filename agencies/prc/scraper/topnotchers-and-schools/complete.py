"""Second pipeline, stage 2: page images. Same stages as pipeline 1 (process.yml):

  plan              page count from direct PDF or Drive viewer      (prepare job)   -> work/plan.json (+ work/doc.pdf)
                    + how many shard jobs this list needs            (outputs total, matrix, source_mode)
  shard N T         render/capture this shard's slice of the pages   (shards)        -> work/captures/
  check             which pages nobody captured                      (gaps)          -> work/missing.json
  fill N K          render/capture this fill job's missing pages     (fill)
  finish            merge, save all pages to scans/<slug>/           (finish)
  extras            schools and top-notchers pages, saved to scans   (extras)
  wait              late links only: wait until pipeline 1 has saved the release (add-links workflow)

Primary path downloads the official Google Drive PDF directly and renders every page cleanly with pypdfium2
(no page limit, no Drive lazy-loading truncation, no viewer margins). When Drive blocks direct download,
falls back to Playwright on the Drive preview viewer with full-page-count detection and scroll expansion.

Late links (add-links workflow): "extras" runs with ONLY_MISSING=1, so a page that is already saved is not
captured again, and it reports what it saved through the outputs "slug" and "saved"."""
import hashlib, io, json, math, os, re, shutil, subprocess, sys, time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
PROC = ROOT / "processor"
if str(PROC) not in sys.path:
    sys.path.insert(0, str(PROC))
from common import download_drive_pdf, out, tg

DATA = ROOT / "data"
SCANS = ROOT / "scans"
WORK = PROC / "work"
CAP = WORK / "captures"
PDF_CACHE = WORK / "doc.pdf"

VW, VH, DPR = 1200, 2000, 2
PDF_RENDER_SCALE = 2.0      # ~144 DPI crisp page images
STEP = 0.9                  # fallback scroll step when page boxes cannot be read
WAIT = 1100                 # ms to let each viewer scroll paint
PER_FILL_JOB = 10
MAX_FILL_JOBS = 20
PDF_VIEWS_PER_SHARD = 30    # direct PDF rendering is fast (~0.1s/page)
VIEWER_VIEWS_PER_SHARD = 8  # Drive viewer screenshots are slower per page
MAX_SHARDS = 20
WAIT_TRIES = 40             # late links: 40 tries x 30 seconds = 20 minutes at most
WORK.mkdir(parents=True, exist_ok=True)

READ_PAGE_COUNT_JS = """() => {
  const rx = /(?:^|\\b)(?:Page\\s*:?\\s*)?(\\d+)\\s*(?:\\/|of)\\s*(\\d+)(?:\\b|$)/i;
  for (const el of document.querySelectorAll('div,span,button,p,label')) {
    if (el.children.length > 3) continue;
    const txt = (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
    const aria = (el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('data-tooltip') || '');
    for (const s of [txt, aria]) {
      if (!s || s.length > 60) continue;
      const m = s.match(rx);
      if (m) {
        const total = parseInt(m[2], 10);
        if (total >= 1) return total;
      }
    }
  }
  return null;
}"""

HIDE_UI_JS = """() => {
  if (!document.getElementById('__ph_clean')) {
    const st = document.createElement('style');
    st.id = '__ph_clean';
    st.textContent = '::-webkit-scrollbar{display:none!important}[role="toolbar"]{display:none!important}';
    (document.head || document.documentElement).appendChild(st);
  }
  for (const el of document.querySelectorAll('div,button,a')) {
    if (el.querySelector('img,canvas')) continue;
    const cs = getComputedStyle(el);
    if (cs.position !== 'fixed' && cs.position !== 'absolute') continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    const txt = (el.innerText || '').trim();
    const aria = (el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('data-tooltip') || '');
    const topRightBtn = r.width <= 96 && r.height <= 96 && r.top < 140 && r.right > window.innerWidth - 140;
    const bottomPill = r.bottom > window.innerHeight - 140 && r.height <= 100 && r.width <= 600;
    if (/^Page\\s+\\d+\\s*\\/\\s*\\d+/i.test(txt) || /pop-out|open in new|zoom|toolbar/i.test(aria) || topRightBtn || bottomPill) {
      el.style.setProperty('display', 'none', 'important');
    }
  }
}"""

PAGES_JS = """() => {
  const sc = window.__sc;
  const st = sc ? sc.scrollTop : 0;
  let els = [...document.querySelectorAll('img')].filter(im =>
    (im.src && im.src.startsWith('blob:')) || /page\\s+\\d+/i.test(im.alt || '')
  );
  if (!els.length) els = [...document.querySelectorAll('canvas')];
  const pages = [];
  for (const el of els) {
    const r = el.getBoundingClientRect();
    if (r.width < 200 || r.height < 200) continue;
    const m = (el.alt || '').match(/page\\s+(\\d+)/i);
    const pageNum = m ? parseInt(m[1], 10) : null;
    const ready = el.tagName === 'IMG' ? (el.complete && el.naturalWidth > 0) : true;
    pages.push({
      pageNum,
      ready,
      left: r.left,
      top: r.top,
      width: r.width,
      height: r.height,
      docTop: st + r.top,
    });
  }
  pages.sort((a, b) => a.docTop - b.docTop);
  return {
    st,
    vh: window.innerHeight,
    h: sc ? sc.scrollHeight : document.documentElement.scrollHeight,
    c: sc ? sc.clientHeight : window.innerHeight,
    pages,
  };
}"""

FIND_VIEWER = """() => {
  let b = null, m = 0;
  for (const e of document.querySelectorAll('*')) {
    if (!/(auto|scroll)/.test(getComputedStyle(e).overflowY)) continue;
    if (e.scrollHeight > e.clientHeight + 200 && e.scrollHeight > m) { m = e.scrollHeight; b = e; }
  }
  if (!b && document.scrollingElement && document.scrollingElement.scrollHeight > window.innerHeight + 200) {
    b = document.scrollingElement;
  }
  if (!b) {
    const pages = [...document.querySelectorAll('img,canvas')].filter(el => {
      if (el.tagName === 'IMG') {
        const okSrc = (el.src && el.src.startsWith('blob:')) || /page\\s+\\d+/i.test(el.alt || '');
        if (!okSrc || !el.complete || el.naturalWidth <= 0) return false;
      }
      const r = el.getBoundingClientRect();
      return r.width >= 200 && r.height >= 200;
    });
    if (!pages.length) return null;
    let cur = pages[0].parentElement;
    while (cur && cur !== document.body) {
      if (/(auto|scroll)/.test(getComputedStyle(cur).overflowY) && cur.clientHeight >= 200) { b = cur; break; }
      cur = cur.parentElement;
    }
    if (!b) b = document.scrollingElement || document.documentElement || document.body;
  }
  if (!b) return null;
  window.__sc = b;
  return { h: b.scrollHeight || window.innerHeight, c: b.clientHeight || window.innerHeight };
}"""


def load(name):
    return json.loads((WORK / name).read_text())


def releases():
    out_list = []
    for p in DATA.glob("*.json"):
        if p.stem in ("state", "releases"):
            continue
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        if isinstance(d, dict) and isinstance(d.get("meta"), dict):
            out_list.append((p, d))
    return out_list


def drive_view_url(did):
    return f"https://drive.google.com/file/d/{did}/view"


def download_pdf_by_id(did, timeout=60):
    try:
        return download_drive_pdf(drive_view_url(did), timeout=timeout)
    except Exception as e:
        print(f"direct PDF download error for {did}: {str(e)[:150]}")
        return None


def pdf_page_count(pdf_source):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf_source)
    try:
        return len(doc)
    finally:
        doc.close()


def render_pdf_pages(pdf_source, idxs, folder, scale=PDF_RENDER_SCALE):
    import pypdfium2 as pdfium
    if not idxs:
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(pdf_source)
    rendered = 0
    try:
        total = len(doc)
        for idx in idxs:
            if idx < 0 or idx >= total:
                continue
            page = doc[idx]
            try:
                bitmap = page.render(scale=scale)
                try:
                    pil = bitmap.to_pil()
                    if pil.mode == "RGBA":
                        bg = Image.new("RGB", pil.size, (255, 255, 255))
                        bg.paste(pil, mask=pil.split()[3])
                        im = bg
                    else:
                        im = pil.convert("RGB")
                    im.save(folder / f"v{idx:05d}.webp", "WEBP", lossless=True, quality=100, method=6)
                    rendered += 1
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        doc.close()
    return rendered


def save_webp(png, path, trim_paper=True):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    if trim_paper:
        box = im.convert("L").point(lambda p: 255 if p > 235 else 0).getbbox()
        if box:
            bw, bh = box[2] - box[0], box[3] - box[1]
            # Crop out Drive's dark viewer margins/shadows while protecting real page content.
            if bw >= im.width * 0.45 and bh >= im.height * 0.45:
                im = im.crop(box)
    im.save(path, "WEBP", lossless=True, quality=100, method=6)


def read_total_pages(pg, fr):
    best = None
    for target in (fr, pg):
        try:
            n = target.evaluate(READ_PAGE_COUNT_JS)
            if isinstance(n, int) and n > (best or 0):
                best = n
        except Exception:
            pass
    return best


def hide_ui(pg, fr):
    for target in (fr, pg):
        try:
            target.evaluate(HIDE_UI_JS)
        except Exception:
            pass


def launch(p):
    """The runner's own Google Chrome when present (no download); else Playwright's Chromium."""
    try:
        return p.chromium.launch(channel="chrome")
    except Exception:
        return p.chromium.launch()


def open_page(br, did, dpr=DPR):
    for attempt in range(3):
        pg = br.new_page(viewport={"width": VW, "height": VH}, device_scale_factor=dpr)
        pg.set_default_timeout(20000)
        try:
            pg.goto(f"https://drive.google.com/file/d/{did}/preview", wait_until="domcontentloaded", timeout=90000)
        except Exception as e:
            print("page load problem (continuing):", str(e)[:200])
        for _ in range(90):
            pg.wait_for_timeout(700)
            for fr in pg.frames:
                try:
                    info = fr.evaluate(FIND_VIEWER)
                except Exception:
                    info = None
                if info:
                    pg.wait_for_timeout(2000)
                    total_hint = read_total_pages(pg, fr)
                    hide_ui(pg, fr)
                    try:
                        fresh = fr.evaluate("() => window.__sc ? { h: window.__sc.scrollHeight, c: window.__sc.clientHeight } : null")
                        if fresh:
                            info = fresh
                    except Exception:
                        pass
                    if total_hint:
                        info["total_hint"] = total_hint
                    return pg, fr, info
        print(f"viewer not ready (attempt {attempt + 1}/3); trying again")
        pg.close()
        time.sleep(15)
    return None, None, None


def positions(H, C):
    """Fallback scroll positions when page boxes cannot be read (unbounded)."""
    last = max(0, H - C)
    if last == 0:
        return [0]
    step = max(100.0, STEP * C)
    n = math.ceil(last / step) + 1
    return [round(min(last, k * step)) for k in range(n)]


def build_plan(pg, fr, info):
    """Find every PDF page's vertical position so each screenshot holds one complete, uncut page (no page limit)."""
    total_hint = info.get("total_hint")
    try:
        snap = fr.evaluate(PAGES_JS)
    except Exception:
        snap = None
    H = (snap or {}).get("h") or info["h"]
    C = (snap or {}).get("c") or info["c"]
    pages = (snap or {}).get("pages") or []

    # Probe downward once when only 1-2 pages are visible so Drive expands lazy virtual scroll containers.
    if len(pages) <= 2:
        try:
            probe_y = float(round(pages[0]["height"] * (1.6 if len(pages) == 2 else 0.75))) if pages else float(round(C * 0.85))
            fr.evaluate("y => window.__sc.scrollTop = y", probe_y)
            pg.wait_for_timeout(1200)
            snap2 = fr.evaluate(PAGES_JS)
            if snap2:
                H = max(H, snap2.get("h") or H)
                if len(snap2.get("pages") or []) >= len(pages):
                    pages = snap2["pages"]
            fr.evaluate("window.__sc.scrollTop = 0")
            pg.wait_for_timeout(500)
        except Exception:
            pass

    if len(pages) >= 2:
        p0, p1 = pages[0], pages[1]
        top0 = max(0.0, p0["docTop"])
        page_h = p0["height"]
        pitch = p1["docTop"] - p0["docTop"]
        if pitch > 200:
            n_height = max(1, round((H - top0 - page_h) / pitch) + 1)
            n = max(n_height, total_hint) if total_hint else n_height
            ys = [round(top0 + k * pitch) for k in range(n)]
            return {"H": H, "C": C, "ys": ys, "page_h": round(page_h), "total_hint": total_hint, "mode": "pages", "source_mode": "viewer"}

    if total_hint and total_hint > 1 and pages:
        top0 = max(0.0, pages[0]["docTop"])
        page_h = pages[0]["height"]
        pitch = page_h + 24.0
        ys = [round(top0 + k * pitch) for k in range(total_hint)]
        return {"H": H, "C": C, "ys": ys, "page_h": round(page_h), "total_hint": total_hint, "mode": "pages", "source_mode": "viewer"}

    if len(pages) == 1:
        return {"H": H, "C": C, "ys": [round(max(0.0, pages[0]["docTop"]))], "page_h": round(pages[0]["height"]), "total_hint": total_hint, "mode": "pages", "source_mode": "viewer"}

    return {"H": H, "C": C, "ys": positions(H, C), "total_hint": total_hint, "mode": "scroll", "source_mode": "viewer"}


def frame_offset(pg, fr):
    if fr == pg.main_frame:
        return 0.0, 0.0
    try:
        box = fr.frame_element().bounding_box()
        if box:
            return float(box["x"]), float(box["y"])
    except Exception:
        pass
    return 0.0, 0.0


def pick_page(pages, idx, y_target):
    if not pages:
        return None
    for p in pages:
        if p.get("pageNum") == idx + 1:
            return p
    return min(pages, key=lambda p: abs(p["docTop"] - y_target))


def scroll_to_target(pg, fr, idx, y_target, cur_vh):
    """Scroll to y_target, stepping down if Drive's virtualized container hasn't expanded yet."""
    scroll_to = max(0.0, y_target - 12.0)
    fr.evaluate("y => window.__sc.scrollTop = y", scroll_to)
    pg.wait_for_timeout(WAIT)
    for _ in range(8):
        snap = fr.evaluate(PAGES_JS)
        if not snap:
            return None, snap
        cur_st = float(snap.get("st") or 0.0)
        cur_h = float(snap.get("h") or 0.0)
        pages = snap.get("pages") or []
        target = pick_page(pages, idx, y_target)
        if target and (target.get("pageNum") == idx + 1 or abs(cur_st - scroll_to) <= 120):
            return target, snap
        if cur_st + cur_vh < cur_h - 40 and cur_st < scroll_to - 120:
            next_y = min(scroll_to, cur_st + cur_vh * 1.5)
            fr.evaluate("y => window.__sc.scrollTop = y", next_y)
            pg.wait_for_timeout(550)
        else:
            return target, snap
    snap = fr.evaluate(PAGES_JS)
    return pick_page((snap or {}).get("pages") or [], idx, y_target), snap


def grab(pg, fr, plan, idxs, folder):
    folder.mkdir(parents=True, exist_ok=True)
    ys = plan["ys"]
    page_mode = plan.get("mode") == "pages"
    cur_vh = VH
    for idx in idxs:
        try:
            y_target = float(ys[idx])
            target = None
            snap = None
            if page_mode:
                target, snap = scroll_to_target(pg, fr, idx, y_target, cur_vh)
                for _ in range(5):
                    hide_ui(pg, fr)
                    snap = fr.evaluate(PAGES_JS)
                    target = pick_page((snap or {}).get("pages") or [], idx, y_target)
                    if target and target.get("ready"):
                        break
                    pg.wait_for_timeout(450)
                if target:
                    need_vh = math.ceil(target["height"]) + 60
                    if need_vh > cur_vh:
                        cur_vh = need_vh
                        pg.set_viewport_size({"width": VW, "height": cur_vh})
                        pg.wait_for_timeout(300)
                        snap = fr.evaluate(PAGES_JS)
                        target = pick_page((snap or {}).get("pages") or [], idx, y_target)
                    if target and (target["top"] < 0 or target["top"] + target["height"] > cur_vh):
                        adj = max(0.0, float((snap or {}).get("st", y_target)) + target["top"] - 12.0)
                        fr.evaluate("y => window.__sc.scrollTop = y", adj)
                        pg.wait_for_timeout(450)
                        hide_ui(pg, fr)
                        snap = fr.evaluate(PAGES_JS)
                        target = pick_page((snap or {}).get("pages") or [], idx, y_target)
            else:
                fr.evaluate("y => window.__sc.scrollTop = y", y_target)
                pg.wait_for_timeout(WAIT)
            hide_ui(pg, fr)
            if target and target["width"] >= 200 and target["height"] >= 200:
                fx, fy = frame_offset(pg, fr)
                x = max(0.0, fx + target["left"])
                y = max(0.0, fy + target["top"])
                w = min(float(VW) - x, float(target["width"]))
                h = min(float(cur_vh) - y, float(target["height"]))
                if w >= 200 and h >= 200:
                    png = pg.screenshot(clip={"x": x, "y": y, "width": w, "height": h})
                    save_webp(png, folder / f"v{idx:05d}.webp", trim_paper=True)
                    continue
            save_webp(pg.screenshot(), folder / f"v{idx:05d}.webp", trim_paper=True)
        except Exception as e:
            print(f"view {idx} failed: {str(e)[:150]}")


def capture(idxs):
    """Render/capture only the given view numbers into work/captures/."""
    if not idxs:
        print("nothing to capture")
        return
    plan = load("plan.json")
    if plan.get("source_mode") == "pdf":
        if not PDF_CACHE.exists():
            pdf_bytes = download_pdf_by_id(plan["did"], timeout=90)
            if not pdf_bytes:
                print("direct PDF re-download failed; falling back to Drive viewer")
            else:
                PDF_CACHE.write_bytes(pdf_bytes)
        if PDF_CACHE.exists():
            count = render_pdf_pages(PDF_CACHE, idxs, CAP)
            print(f"rendered {count}/{len(idxs)} page(s) directly from PDF")
            return

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = launch(p)
        try:
            pg, frame, _ = open_page(br, plan["did"])
            if not frame:
                print("viewer not found; nothing captured")
                return
            grab(pg, frame, plan, idxs, CAP)
        finally:
            br.close()


def sorted_views(files):
    return sorted(files, key=lambda p: int(p.stem[1:]))


def unique(files):
    """Keep the first of every identical picture, in view order."""
    seen, keep = set(), []
    for f in sorted_views(files):
        h = hashlib.md5(f.read_bytes()).hexdigest()
        if h not in seen:
            seen.add(h)
            keep.append(f)
    return keep


def captured_numbers():
    return {int(p.stem[1:]) for p in CAP.glob("v*.webp")} if CAP.exists() else set()


def shard_count(views, per_shard):
    """How many shard jobs a list with this many views needs (1 to MAX_SHARDS)."""
    return max(1, min(MAX_SHARDS, math.ceil(views / per_shard)))


def cmd_plan():
    links = load("links.json")
    names = links["links"].get("names") or []
    if not names:
        print("no names link on the article")
        sys.exit(1)
    did = names[0]

    pdf_bytes = download_pdf_by_id(did, timeout=90)
    if pdf_bytes:
        PDF_CACHE.write_bytes(pdf_bytes)
        total_pages = pdf_page_count(PDF_CACHE)
        if total_pages >= 1:
            plan = {
                "did": did,
                "source_mode": "pdf",
                "mode": "pdf",
                "total_pages": total_pages,
                "ys": list(range(total_pages)),
            }
            (WORK / "plan.json").write_text(json.dumps(plan))
            shards = shard_count(total_pages, PDF_VIEWS_PER_SHARD)
            print(f"plan (direct PDF): {total_pages} page(s), {len(pdf_bytes) // 1024} KB, {shards} shard job(s)")
            out(total=shards, matrix=json.dumps(list(range(shards))), source_mode="pdf")
            return

    print("direct PDF download unavailable; planning via Google Drive preview viewer")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = launch(p)
        try:
            pg, frame, info = open_page(br, did)
            if not frame:
                print("viewer not found")
                sys.exit(1)
            plan = build_plan(pg, frame, info)
            plan["did"] = did
            plan["total_pages"] = len(plan["ys"])
        finally:
            br.close()
    (WORK / "plan.json").write_text(json.dumps(plan))
    shards = shard_count(len(plan["ys"]), VIEWER_VIEWS_PER_SHARD)
    print(f"plan (viewer {plan.get('mode')}, hint={plan.get('total_hint')}): {len(plan['ys'])} page(s), scroll box {plan['H']}px, visible {plan['C']}px, {shards} shard job(s)")
    out(total=shards, matrix=json.dumps(list(range(shards))), source_mode="viewer")


def cmd_shard(i, T):
    plan = load("plan.json")
    n = len(plan["ys"])
    idxs = list(range(i * n // T, (i + 1) * n // T))
    print(f"shard {i}/{T} ({plan.get('source_mode', 'viewer')}): views {idxs[:1]}..{idxs[-1:]} ({len(idxs)})")
    capture(idxs)


def cmd_check():
    plan = load("plan.json")
    total = len(plan["ys"])
    have = captured_numbers()
    missing = [i for i in range(total) if i not in have]
    (WORK / "missing.json").write_text(json.dumps(missing))
    k = min(MAX_FILL_JOBS, math.ceil(len(missing) / PER_FILL_JOB)) if missing else 0
    print(f"views {total}, captured {total - len(missing)}, missing {len(missing)} {missing[:30]}")
    out(need="yes" if missing else "no", k=k, matrix=json.dumps(list(range(k))))


def cmd_fill(me, K):
    missing = load("missing.json")
    mine = missing[me::K]
    print(f"fill {me + 1}/{K}: {len(mine)} views {mine}")
    capture(mine)


def write_crop_index(pdf_path, folder, slug, scans):
    """Build scans/<slug>/crop_index.json with exact normalized crop boxes
    from the official PDF so browsers crop REAL pixels (with watermark & Page #)
    straight out of names-XXX.webp — never faking or redrawing text."""
    if not pdf_path or not Path(pdf_path).exists() or not scans:
        return False
    try:
        import pdfplumber
    except Exception as e:
        print(f"crop_index skipped (pdfplumber unavailable): {e}")
        return False

    total = len(scans)
    hdrs = {}
    rows = {}
    seq_re = re.compile(r"^\d{1,6}$")

    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            if len(pdf.pages) != total:
                print(f"crop_index skipped ({slug}): pdf pages {len(pdf.pages)} != scans {total}")
                return False
            for idx, page in enumerate(pdf.pages, 1):
                pw, ph = float(page.width or 0), float(page.height or 0)
                if pw <= 0 or ph <= 0:
                    continue
                words = page.extract_words(keep_blank_chars=False, use_text_flow=False) or []
                if not words:
                    continue

                words.sort(key=lambda w: (float(w["top"]), float(w["x0"])))
                lines = []
                for w in words:
                    wy = (float(w["top"]) + float(w["bottom"])) / 2.0
                    if lines and abs(wy - lines[-1]["yc"]) <= 3.5:
                        lines[-1]["words"].append(w)
                        lines[-1]["y0"] = min(lines[-1]["y0"], float(w["top"]))
                        lines[-1]["y1"] = max(lines[-1]["y1"], float(w["bottom"]))
                        lines[-1]["x0"] = min(lines[-1]["x0"], float(w["x0"]))
                        lines[-1]["x1"] = max(lines[-1]["x1"], float(w["x1"]))
                    else:
                        lines.append({
                            "yc": wy,
                            "y0": float(w["top"]),
                            "y1": float(w["bottom"]),
                            "x0": float(w["x0"]),
                            "x1": float(w["x1"]),
                            "words": [w],
                        })

                hdr_start = None
                hdr_end = None
                hx0, hx1 = pw * 0.03, pw * 0.97
                for ln in lines:
                    txt = " ".join(w["text"] for w in sorted(ln["words"], key=lambda z: float(z["x0"])))
                    low = txt.lower()
                    if hdr_start is None and ("roll of successful" in low or "list of successful" in low or "licensure examination" in low or "page:" in low or "page " in low):
                        hdr_start = ln["y0"]
                    if hdr_end is None and ("seq." in low and "name" in low):
                        hdr_end = ln["y1"]
                        break
                    if hdr_end is None and re.match(r"^\d{1,6}\s+[A-ZÑ]", txt):
                        break

                if hdr_start is not None and hdr_end is not None and hdr_end > hdr_start:
                    pad_t = max(0.0, hdr_start - ph * 0.012)
                    pad_b = min(ph, hdr_end + ph * 0.012)
                    hdrs[str(idx)] = [
                        round(max(0.0, hx0 / pw), 4),
                        round(pad_t / ph, 4),
                        round(min(1.0, hx1 / pw), 4),
                        round(pad_b / ph, 4),
                    ]

                for ln in lines:
                    if hdr_end is not None and ln["y0"] <= hdr_end + 1.0:
                        continue
                    ws = sorted(ln["words"], key=lambda z: float(z["x0"]))
                    first = ws[0]["text"].strip().rstrip(".").replace(",", "")
                    if not seq_re.match(first) or len(ws) < 2:
                        continue
                    rest = " ".join(w["text"] for w in ws[1:]).strip()
                    if rest.lower().startswith("of ") or not re.search(r"[A-ZÑ]{2,}", rest):
                        continue
                    if first not in rows:
                        pad_rt = max(0.0, ln["y0"] - ph * 0.004)
                        pad_rb = min(ph, ln["y1"] + ph * 0.005)
                        rows[first] = [
                            idx,
                            round(max(0.0, hx0 / pw), 4),
                            round(pad_rt / ph, 4),
                            round(min(1.0, hx1 / pw), 4),
                            round(pad_rb / ph, 4),
                        ]
    except Exception as e:
        print(f"crop_index error ({slug}): {str(e)[:160]}")
        return False

    if not rows:
        print(f"crop_index skipped ({slug}): no selectable text rows found (likely image-only PDF)")
        return False

    out_obj = {
        "slug": slug,
        "total": total,
        "pages": list(scans),
        "hdrs": hdrs,
        "rows": rows,
    }
    (Path(folder) / "crop_index.json").write_text(json.dumps(out_obj, separators=(",", ":")), encoding="utf-8")
    print(f"crop_index ({slug}): {len(rows)} row(s) indexed across {len(hdrs)}/{total} header page(s)")
    return True


def cmd_finish():
    plan = load("plan.json")
    links = load("links.json")
    article = links["article"]
    target_slug = links.get("target_slug") or ""
    have = captured_numbers()
    gaps = [i for i in range(len(plan["ys"])) if i not in have]
    files = list(CAP.glob("v*.webp"))
    keep = sorted_views(files) if plan.get("source_mode") == "pdf" else unique(files)
    if not keep:
        print("no page images captured")
        sys.exit(1)
    rel = [(p, d) for p, d in releases() if d["meta"].get("source") == article]
    if target_slug:
        rel = [(p, d) for p, d in rel if d["meta"].get("slug") == target_slug]
    if not rel:
        print("no release matches this article yet")
        sys.exit(1)
    pad = max(3, len(str(len(keep))))
    for p, d in rel:
        m = d["meta"]
        folder = SCANS / m["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("names-*.webp"):
            old.unlink()
        names = []
        for n, f in enumerate(keep, 1):
            name = f"names-{n:0{pad}d}.webp"
            shutil.copy(f, folder / name)
            names.append(f"/scans/{m['slug']}/{name}")
        m["scans"] = names
        p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        print(f"{m['slug']}: {len(names)} page images")
        pdf_src = PDF_CACHE if PDF_CACHE.exists() else None
        if not pdf_src and plan.get("source_mode") == "pdf" and plan.get("did"):
            pb = download_pdf_by_id(plan["did"], timeout=60)
            if pb:
                PDF_CACHE.write_bytes(pb)
                pdf_src = PDF_CACHE
        write_crop_index(pdf_src, folder, m["slug"], names)
    first = rel[0][1]["meta"]
    out(slug=first["slug"])
    if gaps:
        tg(f"⚠️ {first['title']}: {len(gaps)} page position(s) still not captured: views {gaps[:30]}.")


def cmd_wait():
    """Late links: PRC added a schools / top-10 link while pipeline 1 may still be running.
    Wait (up to 20 minutes) until pipeline 1 has saved the release for this article, then carry on."""
    links = load("links.json")
    article = links["article"]
    target_slug = links.get("target_slug") or ""
    for attempt in range(1, WAIT_TRIES + 1):
        rel = [d for _, d in releases() if d["meta"].get("source") == article]
        if target_slug:
            if any(d["meta"].get("slug") == target_slug for d in rel):
                print("the release for this article is saved: continuing")
                return
        elif rel:
            expected = max(1, max((d["meta"].get("expected_lists") or 1) for d in rel))
            if len(rel) >= expected:
                print("the release for this article is saved: continuing")
                return
        print(f"release not saved yet (try {attempt}/{WAIT_TRIES}); waiting 30 seconds")
        time.sleep(30)
        subprocess.run(["git", "pull", "--ff-only", "-q"], cwd=ROOT, check=False)
    if not target_slug and any(d["meta"].get("source") == article for _, d in releases()):
        print("partial releases saved after 20 minutes: continuing with available release(s)")
        return
    print("no release for this article after 20 minutes: nothing to add the pages to")
    sys.exit(1)


def cmd_extras():
    only_missing = os.environ.get("ONLY_MISSING") == "1"
    links = load("links.json")
    article = links["article"]
    target_slug = links.get("target_slug") or ""
    rel = [(p, d) for p, d in releases() if d["meta"].get("source") == article]
    if target_slug:
        rel = [(p, d) for p, d in rel if d["meta"].get("slug") == target_slug]
    if not rel:
        print("no release matches this article yet")
        out(saved="")
        return
    saved, cleared = [], set()
    for kind in ("schools", "topnotchers"):
        entries = (links.get("link_details") or {}).get(kind) or [
            {"id": did, "label": ""} for did in (links["links"].get(kind) or [])
        ]
        if not entries:
            print(f"no {kind} link on the article")
            continue
        for idx, entry in enumerate(entries, 1):
            did = entry["id"]
            entry_label = (entry.get("label") or "").strip()
            targets = [
                (p2, d) for p2, d in rel
                if not entry_label or len(rel) == 1
                or (d["meta"].get("list_label") or "").casefold() == entry_label.casefold()
            ]
            if only_missing:
                targets = [(p2, d) for p2, d in targets if not d["meta"].get(f"{kind}_scans")]
            if not targets:
                print(f"{kind}: already saved or no matching release, skipped")
                continue
            tmp = WORK / "extras" / f"{kind}_{idx}"
            if tmp.exists():
                shutil.rmtree(tmp)
            pdf_bytes = download_pdf_by_id(did, timeout=60)
            keep = []
            if pdf_bytes:
                total_pages = pdf_page_count(pdf_bytes)
                render_pdf_pages(pdf_bytes, list(range(total_pages)), tmp)
                keep = sorted_views(list(tmp.glob("v*.webp"))) if tmp.exists() else []
            if not keep:
                from playwright.sync_api import sync_playwright
                with sync_playwright() as p:
                    br = launch(p)
                    try:
                        pg, frame, info = open_page(br, did)
                        if not frame:
                            print(f"{kind}: viewer not found")
                            continue
                        plan = build_plan(pg, frame, info)
                        grab(pg, frame, plan, list(range(len(plan["ys"]))), tmp)
                    finally:
                        br.close()
                keep = unique(list(tmp.glob("v*.webp"))) if tmp.exists() else []
            if not keep:
                print(f"{kind}: no page images captured")
                continue
            pad = max(3, len(str(len(keep))))
            for p2, d in targets:
                m = d["meta"]
                folder = SCANS / m["slug"]
                folder.mkdir(parents=True, exist_ok=True)
                if (m["slug"], kind) not in cleared:
                    for old in folder.glob(f"{kind}-*.webp"):
                        old.unlink()
                    m[f"{kind}_scans"] = []
                    cleared.add((m["slug"], kind))
                existing = m.get(f"{kind}_scans") or []
                start = len(existing) + 1
                names = list(existing)
                for n, f in enumerate(keep, start):
                    name = f"{kind}-{n:0{pad}d}.webp"
                    shutil.copy(f, folder / name)
                    names.append(f"/scans/{m['slug']}/{name}")
                m[f"{kind}_scans"] = names
                p2.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
            print(f"{kind}: {len(keep)} page images saved")
            if kind not in saved:
                saved.append(kind)
    out(slug=rel[0][1]["meta"]["slug"], saved=",".join(saved))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "plan":
        cmd_plan()
    elif cmd == "shard":
        cmd_shard(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == "check":
        cmd_check()
    elif cmd == "fill":
        cmd_fill(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == "finish":
        cmd_finish()
    elif cmd == "extras":
        cmd_extras()
    elif cmd == "wait":
        cmd_wait()
    else:
        sys.exit(f"unknown command: {cmd!r}")
