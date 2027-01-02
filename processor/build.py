"""Builds the entire static website from data/ and config.json into site/."""
import html, json, re, shutil, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exam_page
from pages import landing_page, static_pages, not_found_page
from study_tips import study_tips_page
from guides import guide_pages
from tools import tools_pages
from exam_results import exam_results_pages, results_index
from upcoming import upcoming_page, build_status
from books import books_page

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
CFG = json.loads((ROOT / "config.json").read_text())
NOW = datetime.now(timezone.utc)
STAMP = "%Y-%m-%d %H:%M UTC"
RETENTION = timedelta(days=int(CFG.get("retention_days", 365)))
SCAN_RETENTION = timedelta(days=int(CFG.get("scan_retention_days", CFG.get("retention_days", 365))))
RESULTS_LIVE = bool(CFG.get("results_index_and_ads", False))
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
E = html.escape

FAVICON = (
    '<link rel="icon" href="/favicon-48.png?v=2" type="image/png" sizes="48x48">'
    '<link rel="icon" href="/favicon-96.png?v=2" type="image/png" sizes="96x96">'
    '<link rel="icon" href="/favicon-192.png?v=2" type="image/png" sizes="192x192">'
    '<link rel="icon" href="/favicon-512.png?v=2" type="image/png" sizes="512x512">'
    '<link rel="shortcut icon" href="/favicon.ico?v=2">'
    '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png?v=2">'
)


def write_favicons():
    """Generate circular transparent PNG/ICO favicons and 512px logo from processor/logo.*."""
    old_svg = SITE / "favicon.svg"
    if old_svg.exists():
        old_svg.unlink()
    logo_path = next(
        (ROOT / "processor" / n for n in ("logo.jpg", "logo.jpeg", "logo.png") if (ROOT / "processor" / n).exists()),
        None,
    )
    if not logo_path:
        print("processor/logo.(jpg|jpeg|png) not found; skipping favicons.")
        return
    try:
        from PIL import Image, ImageDraw
        resample = getattr(Image, "Resampling", Image).LANCZOS
        src = Image.open(logo_path).convert("RGBA")
        # Crop tightly to the outer circle ring so it sits flush on the edge.
        bbox = src.convert("L").point(lambda v: 255 if v < 238 else 0).getbbox()
        if bbox:
            l, t, r, b = bbox
            cx, cy = (l + r) / 2, (t + b) / 2
            half = max(r - l, b - t) / 2
            src = src.crop((
                int(round(cx - half)),
                int(round(cy - half)),
                int(round(cx + half)),
                int(round(cy + half)),
            ))
        base = src.resize((512, 512), resample)
        # Smooth circular alpha mask (transparent outside the ring).
        mask = Image.new("L", (2048, 2048), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 2047, 2047), fill=255)
        mask = mask.resize((512, 512), resample)
        circle = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        circle.paste(base, (0, 0), mask)
        for px, fname in [
            (512, "favicon-512.png"),
            (192, "favicon-192.png"),
            (96, "favicon-96.png"),
            (48, "favicon-48.png"),
        ]:
            circle.resize((px, px), resample).save(SITE / fname, format="PNG")
        # Solid white background behind the circle for iOS Home Screen.
        apple = Image.new("RGBA", (512, 512), (255, 255, 255, 255))
        apple.alpha_composite(circle)
        apple.resize((180, 180), resample).save(SITE / "apple-touch-icon.png", format="PNG")
        circle.save(SITE / "favicon.ico", format="ICO", sizes=[(48, 48), (32, 32), (16, 16)])
    except Exception as e:
        print(f"Favicon generation failed: {e}")


FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Caveat:wght@700&family=Plus+Jakarta+Sans:wght@500;700&family=Sofia+Sans+Condensed:wght@700;800&family=Sofia+Sans:wght@400;500;600;700&display=swap">'
)

CSS = """:root{--bg:#f1f1f1;--card:#ffffff;--soft:#f3f4f6;--text:#111827;--mu:#4b5563;--line:#e2e8f0;--ink:#091936;--pri:#02344d;--pri2:#091936;--cyan:#a6e5ff;--cream:#eef0df;--g:#2f6f30;--g2:#02344d;--gbg:#eaf4ec;--shadow:0 20px 44px -14px rgba(9,25,54,.12);--shadow-sm:0 10px 26px -10px rgba(9,25,54,.08)}*{box-sizing:border-box}html,body{max-width:100%;overflow-x:hidden}body{margin:0;background:var(--bg);color:var(--text);font:400 16px/1.6 "Sofia Sans",system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}a{color:var(--pri);text-decoration:none;font-weight:600}a:hover{color:var(--ink)}.wrap{max-width:960px;margin:0 auto;padding:10px 14px 12px}.hdr-shell{background:transparent;padding:0 10px 6px}.site-header{max-width:960px;margin:0 auto;font-family:"Plus Jakarta Sans",system-ui,-apple-system,"Segoe UI",sans-serif}.site-header .brand{display:flex;align-items:center;justify-content:center;gap:.35rem;padding:16px 12px 10px;text-decoration:none;color:#0b1437;margin:0}.brand__mark{font-family:"Caveat",cursive;font-size:3rem;line-height:1;font-weight:700;display:inline-flex}.brand__mark .p{color:#0a7cff}.brand__mark .h{color:#e8590c}.brand__name{font-size:clamp(1.5rem,4vw,2.1rem);font-weight:700;letter-spacing:-.01em;white-space:nowrap;color:#0b1437}.nav{background:linear-gradient(95deg,#091936 0%,#02344d 100%);border-radius:26px;box-shadow:0 14px 30px -10px rgba(9,25,54,.28);padding:6px 8px;position:relative;overflow:hidden}.nav__bar{display:none;align-items:center;justify-content:space-between;gap:10px;padding:2px 4px}.nav__current{font:700 15px/1.2 "Sofia Sans",system-ui,sans-serif;color:#fff;padding:8px 10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}.nav__toggle{flex:0 0 auto;display:inline-flex;align-items:center;gap:7px;min-height:42px;padding:8px 15px;border:1px solid rgba(255,255,255,.28);border-radius:999px;background:rgba(255,255,255,.12);color:#fff;font:700 14px/1 "Sofia Sans",system-ui,sans-serif;cursor:pointer;-webkit-tap-highlight-color:transparent}.nav__toggle:hover,.nav__toggle:focus-visible{background:rgba(255,255,255,.22);outline:2px solid var(--cyan);outline-offset:2px}.nav__toggle svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2.3;stroke-linecap:round;display:block}.nav__toggle .ic-close,.nav.is-open .nav__toggle .ic-open{display:none}.nav.is-open .nav__toggle .ic-close{display:block}.nav__list{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;justify-content:center;gap:6px}.nav__list li{flex:0 0 auto}.nav__link{display:inline-flex;align-items:center;justify-content:center;position:relative;min-height:42px;padding:8px 11px;font:600 13.8px/1 "Sofia Sans",system-ui,sans-serif;color:rgba(255,255,255,.9);text-decoration:none;white-space:nowrap;border-radius:999px;transition:background-color .15s,color .15s}.nav__link:hover{color:var(--cyan);background:rgba(255,255,255,.1)}.nav__link[aria-current="page"]{color:#fff;background:rgba(255,255,255,.18);font-weight:700}.nav__link[aria-current="page"]::after{content:"";position:absolute;left:16px;right:16px;bottom:3px;height:2.5px;border-radius:99px;background:linear-gradient(90deg,transparent,var(--cyan),transparent)}.nav__link:focus-visible,.site-header .brand:focus-visible{outline:2px solid #0a7cff;outline-offset:3px;border-radius:8px}@media(min-width:860px){  .nav{border-radius:999px;padding:4px 8px}  .nav__list{flex-wrap:nowrap;justify-content:center;gap:4px;padding:0 4px}}@media(max-width:859px){  .nav__bar{display:flex}  .nav__list{display:none;flex-direction:column;gap:4px;padding:8px 2px 4px;margin-top:6px;border-top:1px solid rgba(255,255,255,.14)}  .nav.is-open .nav__list{display:flex}  .nav__list li{width:100%}  .nav__link{display:flex;width:100%;justify-content:flex-start;min-height:46px;padding:12px 16px;font-size:15.5px;border-radius:14px}  .nav__link[aria-current="page"]::after{display:none}  .nav__link[aria-current="page"]{background:rgba(166,229,255,.18);color:#fff}}@media(max-width:680px){  .site-header .brand{padding:14px 12px 9px}  .brand__mark{font-size:2.4rem}}.bar{display:flex;align-items:center;gap:8px}.letters{flex:1;min-width:0;display:flex;gap:6px;overflow-x:auto;overflow-y:hidden;padding:4px 2px 8px;scrollbar-width:thin;-webkit-overflow-scrolling:touch}.letters button{flex:0 0 auto;min-width:36px;height:38px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--ink);font:700 13px inherit;cursor:pointer}.letters button:hover{border-color:var(--pri)}.letters button.on{background:linear-gradient(135deg,#091936,#02344d);border-color:#091936;color:#fff}.sbtn{flex:0 0 auto;width:44px;height:44px;border-radius:12px;border:1px solid var(--line);background:var(--card);color:var(--pri);display:flex;align-items:center;justify-content:center;cursor:pointer}.sbtn[aria-expanded="true"]{background:var(--ink);color:#fff;border-color:var(--ink)}.sbtn svg,.backbtn svg{width:20px;height:20px;fill:currentColor}.sbox{margin:6px 0 4px}.sbox[hidden]{display:none}input,select{width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:12px;background:var(--soft);color:var(--text);font:inherit;font-size:16px}input:focus,select:focus{outline:2px solid var(--pri);outline-offset:1px;border-color:var(--pri);background:#fff}.card{background:var(--card);border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px;margin:12px 0;box-shadow:var(--shadow-sm)}h1{font-family:"Sofia Sans Condensed",system-ui,sans-serif;font-weight:800;font-size:clamp(1.65rem,5.5vw,2.25rem);line-height:1.1;margin:8px 0;color:var(--ink);letter-spacing:.01em}h2{font-family:"Sofia Sans Condensed",system-ui,sans-serif;font-weight:700;font-size:clamp(1.25rem,4vw,1.5rem);line-height:1.18;margin:6px 0 6px;color:var(--ink)}.exsel{width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:12px;background:var(--soft);color:var(--ink);font:600 16px inherit;margin-bottom:8px}.mu{color:var(--mu);font-size:14.5px}.names{list-style:none;margin:0;padding:0}.names li{padding:11px 6px;border-bottom:1px solid var(--line);word-break:break-word;font-size:15.5px}.names li:last-child{border-bottom:none}.empty{color:var(--mu);text-align:center;padding:24px 0;font-size:15px}.res a{font-weight:600;text-decoration:none}table{width:100%;border-collapse:collapse}td,th{padding:9px 7px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}td:first-child{width:68px;color:var(--mu);font-weight:600}tr.grp th{background:var(--soft);color:var(--pri);font-size:14px}.tabs a{display:inline-flex;align-items:center;min-height:40px;padding:6px 14px;border:1.5px solid var(--ink);border-radius:999px;margin:3px;text-decoration:none;color:var(--ink);font-weight:700;font-size:13.5px;transition:background-color .15s,color .15s}.tabs a:hover{background:linear-gradient(135deg,#091936,#02344d);color:#fff;border-color:#091936}.backbtn{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--ink);margin:4px 0 6px;box-shadow:var(--shadow-sm)}.letterrow{flex:1;min-width:0;display:flex;flex-wrap:nowrap;overflow-x:auto;gap:6px;margin:8px 0 12px;padding-bottom:4px;scrollbar-width:thin;-webkit-overflow-scrolling:touch}.letterrow a,.letterrow span{flex:0 0 auto;min-width:36px;height:38px;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:10px;background:var(--card);font:700 13px inherit;text-decoration:none;color:var(--ink)}.letterrow a:hover{border-color:var(--pri);background:var(--soft)}.letterrow span{color:#cbd5e1;background:var(--soft)}footer{max-width:960px;margin:16px auto 0;color:var(--mu);font-size:13px;text-align:center;padding:18px 16px 40px;line-height:1.68}.ft-pillars{font:700 13px/1.2 "Sofia Sans Condensed",sans-serif;letter-spacing:.16em;text-transform:uppercase;color:var(--ink);margin:0 0 8px}footer a{color:var(--pri);font-weight:700}.ft-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;text-align:left;max-width:820px;margin:0 auto 18px;padding-top:16px;border-top:1px solid var(--line)}.ft-col h3{margin:0 0 8px;font:700 12.5px/1.2 "Sofia Sans Condensed",sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--ink)}.ft-col ul{list-style:none;margin:0;padding:0}.ft-col li{margin:0 0 6px}.ft-col a{color:var(--mu);font-weight:600;font-size:13.5px;text-decoration:none}.ft-col a:hover{color:var(--pri);text-decoration:underline}.ft-bottom{font-size:12.8px;color:var(--mu);line-height:1.65;max-width:820px;margin:0 auto}@media(max-width:600px){.ft-grid{grid-template-columns:1fr;gap:14px;text-align:left}}""".strip()

FB_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13.5 22v-8h2.7l.4-3.2h-3.1V8.8c0-.9.3-1.6 1.6-1.6h1.7V4.3c-.3 0-1.3-.1-2.5-.1-2.5 0-4.2 1.5-4.2 4.3v2.3H7.3V14h2.8v8h3.4z"/></svg>'
USER_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zm0 2c-4.2 0-8 2.1-8 5v2h16v-2c0-2.9-3.8-5-8-5z"/></svg>'
SEARCH_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 2a8 8 0 0 1 6.3 12.9l5.4 5.4-1.4 1.4-5.4-5.4A8 8 0 1 1 10 2zm0 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z"/></svg>'
BACK_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11H7.8l5.6-5.6L12 4l-8 8 8 8 1.4-1.4L7.8 13H20z"/></svg>'

# Homepage script. EXAMS (the examination list) is written in front of it by main().
INDEX_JS = """const LET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
const $ = id => document.getElementById(id);
const first = n => n.split(",")[0].trim().toUpperCase();   // first name = text before the comma
let exam = EXAMS.length ? EXAMS[0].slug : "", cur = "A", q = "", cache = {};
function mk(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
async function getLetter(L) {
  const key = exam + "/" + L;
  if (!cache[key]) { try { cache[key] = await (await fetch("/letters/" + exam + "/" + L + ".json")).json(); } catch (e) { cache[key] = []; } }
  return cache[key];
}
async function allNames() {
  return (await Promise.all(LET.map(getLetter))).flat();
}
function closeSearch() { $("sbox").hidden = true; $("sb").setAttribute("aria-expanded", "false"); }
function buildExamSelect() {
  const sel = $("exsel");
  for (const e of EXAMS) { const o = mk("option", e.label + (e.released ? " \\u00b7 Released " + e.released : "")); o.value = e.slug; sel.appendChild(o); }
  sel.onchange = () => { exam = sel.value; cur = "A"; q = ""; $("q").value = ""; closeSearch(); render(); };
  if (!EXAMS.length) sel.hidden = true;
}
function buildLetters() {
  const bar = $("letters");
  for (const L of LET) {
    const b = mk("button", L); b.type = "button"; b.dataset.l = L;
    b.onclick = () => { cur = L; q = ""; $("q").value = ""; closeSearch(); render(); };
    bar.appendChild(b);
  }
}
async function render() {
  for (const b of document.querySelectorAll("#letters button")) {
    const on = !q && b.dataset.l === cur;
    b.classList.toggle("on", on);
    if (on) b.scrollIntoView({ inline: "nearest", block: "nearest" });
  }
  let items = [], head;
  if (!exam) {
    head = "No active exam results listed right now";
  } else if (q) {
    const Q = q.toUpperCase();
    items = (await allNames()).filter(n => first(n).startsWith(Q)).slice(0, 300);
    head = "Search: \\u201c" + q + "\\u201d";
  } else {
    items = await getLetter(cur);
    head = "Letter " + cur;
  }
  $("hd").textContent = head;
  $("cnt").textContent = items.length ? items.length + " name(s)" : "";
  $("none").textContent = q ? "No passer's surname starts with that." : "No names published for this letter yet.";
  $("none").hidden = items.length > 0;
  $("names").replaceChildren(...items.map(n => mk("li", n)));
}
buildExamSelect();
buildLetters();
$("sb").onclick = () => {
  const open = $("sbox").hidden;
  $("sbox").hidden = !open;
  $("sb").setAttribute("aria-expanded", String(open));
  if (open) $("q").focus(); else { q = ""; $("q").value = ""; render(); }
};
$("q").addEventListener("input", () => { q = $("q").value.trim(); render(); });
render();"""


def parse(stamp):
    try:
        return datetime.strptime(stamp, STAMP).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def live(meta):
    """True while a result is within the retention window (default 365 days after processing)."""
    t = parse(meta.get("updated")) or NOW
    return NOW - t <= RETENTION


def scans_live(meta):
    """True while heavy PDF page scan images should remain on the site."""
    t = parse(meta.get("updated")) or NOW
    return NOW - t <= SCAN_RETENTION


def released(meta):
    """The PRC's own publication date (set by the scraper as published_on). Never our processing time."""
    return meta.get("published_on") or ""


def letter_of(name):
    k = name.split(",")[0].strip()[:1].upper()
    return k if k in LETTERS else "#"


def ad_banner_top():
    if (CFG.get("ad_mode") or "").strip().lower() != "adsterra":
        return ""
    code = (CFG.get("adsterra_banner_html") or "").strip()
    if not code:
        return ""
    return f'<div id="ad-top" style="max-width:320px;margin:6px auto 4px;text-align:center;overflow:hidden;">{code}</div>'


def ad_banner_bottom():
    if (CFG.get("ad_mode") or "").strip().lower() != "adsterra":
        return ""
    code = (CFG.get("adsterra_banner_bottom_html") or "").strip()
    if not code:
        return ""
    return (
        '<div id="ad-bottom" style="max-width:300px;margin:24px auto;text-align:center;">'
        '<div style="display:flex;justify-content:flex-end;margin-bottom:6px;">'
        '<button type="button" onclick="this.closest(\'#ad-bottom\').style.display=\'none\'" aria-label="Close ad" '
        'style="display:inline-flex;align-items:center;gap:4px;min-height:40px;padding:7px 14px;'
        'border-radius:999px;border:1px solid #dfe6e2;background:#fff;color:#16211b;'
        'font-size:14.5px;font-weight:600;line-height:1;cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,0.08);">'
        '× Close Ad</button></div>'
        f'{code}</div>'
    )


MENU_SVG = (
    '<svg class="ic-open" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'
    '<svg class="ic-close" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>'
)

NAV_JS = (
    '<script>(function(){var n=document.getElementById("main-nav"),b=document.getElementById("nav-toggle");'
    'if(!n||!b)return;var l=b.querySelector("span");'
    'function set(o){n.classList.toggle("is-open",o);b.setAttribute("aria-expanded",String(o));if(l)l.textContent=o?"Close":"Menu";}'
    'b.addEventListener("click",function(){set(!n.classList.contains("is-open"));});'
    'document.addEventListener("keydown",function(e){if(e.key==="Escape"&&n.classList.contains("is-open")){set(false);b.focus();}});})();</script>'
)


def site_header(path=""):
    def _cur(match):
        return ' aria-current="page"' if match else ""

    is_home = path == ""
    is_upcoming = path.startswith("upcoming/")
    is_guides = path.startswith("guides/")
    is_tips = path.startswith("study-tips/")
    is_books = path.startswith("books/")
    is_tools = path.startswith("tools/")
    is_exam_slug = bool(re.match(r"^(?:january|february|march|april|may|june|july|august|september|october|november|december)-\d{4}-", path))
    is_results = path.startswith("results/") or is_exam_slug
    if is_home:
        cur_label = "Home"
    elif is_guides:
        cur_label = "Guides"
    elif is_tips:
        cur_label = "Study Tips"
    elif is_tools:
        cur_label = "Free Tools"
    elif is_books:
        cur_label = "Books"
    elif is_results:
        cur_label = "Exam Results"
    elif is_upcoming:
        cur_label = "Upcoming"
    elif path.startswith("about/"):
        cur_label = "About"
    elif path.startswith("mission/"):
        cur_label = "Editorial Standards"
    elif path.startswith("privacy-policy/"):
        cur_label = "Privacy Policy"
    elif path.startswith("terms/"):
        cur_label = "Terms of Use"
    elif path.startswith("disclaimer/"):
        cur_label = "Disclaimer"
    elif path.startswith("policies/"):
        cur_label = "Legal Hub"
    elif path.startswith("contact/"):
        cur_label = "Contact"
    else:
        cur_label = "PH Exam Result"
    return (
        '<div class="hdr-shell"><header class="site-header">'
        f'{ad_banner_top()}'
        '<a class="brand" href="/"><span class="brand__mark" aria-hidden="true"><span class="p">P</span><span class="h">H</span></span><span class="brand__name">Exam Result</span></a>'
        '<nav class="nav" id="main-nav" aria-label="Main">'
        '<div class="nav__bar">'
        f'<span class="nav__current">{E(cur_label)}</span>'
        f'<button type="button" class="nav__toggle" id="nav-toggle" aria-expanded="false" aria-controls="main-nav-list"><span>Menu</span>{MENU_SVG}</button>'
        '</div>'
        '<ul class="nav__list" id="main-nav-list">'
        f'<li><a class="nav__link" href="/"{_cur(is_home)}>Home</a></li>'
        '<li><a class="nav__link" href="/cscreviewer/">CSC Reviewer</a></li>'
        f'<li><a class="nav__link" href="/guides/"{_cur(is_guides)}>Guides</a></li>'
        f'<li><a class="nav__link" href="/study-tips/"{_cur(is_tips)}>Study Tips</a></li>'
        f'<li><a class="nav__link" href="/tools/"{_cur(is_tools)}>Free Tools</a></li>'
        f'<li><a class="nav__link" href="/books/"{_cur(is_books)}>Books</a></li>'
        + (f'<li><a class="nav__link" href="/results/"{_cur(is_results)}>Exam Results</a></li>' if RESULTS_LIVE else "")
        + f'<li><a class="nav__link" href="/upcoming/"{_cur(is_upcoming)}>Upcoming</a></li>'
        '</ul></nav>'
        f'{NAV_JS}'
        '</header></div>'
    )


OG_SLUGS = set()   # exams whose share picture (site/og/<slug>.png) was made in this build

SHORT_WORDS = {
    "physical-therapists": "pt",
    "occupational-therapists": "ot",
    "x-ray-technologists": "xray",
    "radiologic-technologists": "radtech",
    "speech-language-pathologists": "slp",
    "dental-technologists": "dental-tech",
    "professional-electrical-engineers": "pee",
    "registered-electrical-engineers": "ree",
    "professional-mechanical-engineers": "pme",
    "mechanical-engineers": "me",
    "civil-engineers": "ce",
    "chemical-engineers": "che",
    "electronics-engineers": "ece",
    "certified-public-accountants": "cpa",
    "professional-teachers": "let",
    "criminologists": "cle",
    "medical-technologists": "medtech",
    "agriculturists": "agri",
    "pharmacists": "pharma",
    "architects": "ale",
    "midwives": "mle",
    "dentists": "dentists",
    "nurses": "pnle",
}


def make_short_code(m, used):
    sl = m.get("slug", "")
    mon = (m.get("month") or "")[:3].lower()
    yr = str(m.get("year") or "")[-2:]
    tail = f"-{mon}{yr}" if (mon or yr) else ""
    base = None
    for k, abbr in SHORT_WORDS.items():
        if k in sl:
            base = abbr
            break
    if not base:
        cleaned = re.sub(r"^(?:january|february|march|april|may|june|july|august|september|october|november|december)-\d{4}-", "", sl)
        parts = [w for w in cleaned.split("-") if w not in ("and", "the", "for", "of", "licensure", "examination", "oral")][:2]
        base = "-".join(parts) or sl[:16]
    cand = f"{base}{tail}".strip("-")
    n = 2
    while cand in used:
        cand = f"{base}{tail}-{n}"
        n += 1
    used.add(cand)
    return cand


def og_image_for(path):
    """Share picture of a page: the exam's own picture if the path has an exam slug, otherwise the default one."""
    slug = next((s for s in path.strip("/").split("/") if s in OG_SLUGS), "default")
    return f'{CFG["site_url"]}/og/{slug}.png'


def head(title, desc, path="", noindex=False, jsonld=None):
    ga = (f'<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{{"token":"{CFG["cf_beacon"]}"}}\'></script>'
          if CFG.get("cf_beacon") else "")
    ad_mode = (CFG.get("ad_mode") or "none").strip().lower()
    ads = ""
    if not noindex and ad_mode == "adsense" and CFG.get("adsense_client"):
        ads = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={CFG["adsense_client"]}" crossorigin="anonymous"></script>'
    elif not noindex and ad_mode == "adsterra" and CFG.get("adsterra_head_script"):
        ads = CFG["adsterra_head_script"]
    gsc = (f'<meta name="google-site-verification" content="{E(CFG["gsc_verification"])}">'
           if CFG.get("gsc_verification") else "")
    if not noindex and CFG.get("adsense_client"):
        gsc += f'<meta name="google-adsense-account" content="{E(CFG["adsense_client"])}">'
    robots = '<meta name="robots" content="noindex, follow">' if noindex else ""
    canon = "" if noindex else f'<link rel="canonical" href="{CFG["site_url"]}/{path}">'
    img = og_image_for(path)
    og = (f'<meta property="og:type" content="website"><meta property="og:site_name" content="PH Exam Result">'
          f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">'
          f'<meta property="og:url" content="{CFG["site_url"]}/{path}"><meta property="og:image" content="{img}">'
          f'<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
          f'<meta property="og:image:alt" content="{E(title)}"><meta name="twitter:card" content="summary_large_image">'
          f'<meta name="twitter:image" content="{img}">')
    ld = ""
    if jsonld and not noindex:
        ld_txt = json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")
        ld = f'<script type="application/ld+json">{ld_txt}</script>'
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<title>{E(title)}</title><meta name="description" content="{E(desc)}">{FAVICON}{robots}{gsc}{og}'
            f'{canon}{ld}{FONTS}<style>{CSS}</style>{ga}{ads}</head><body>'
            f'{site_header(path)}<main class="wrap">')


FOOT = (f'</main>{ad_banner_bottom()}<footer>'
        f'<div class="ft-grid">'
        f'<div class="ft-col"><h3>Resources</h3><ul>'
        f'<li><a href="/cscreviewer/">CSC Reviewer</a></li>'
        f'<li><a href="/guides/">Exam Guides</a></li>'
        f'<li><a href="/study-tips/">Study Tips</a></li>'
        f'<li><a href="/tools/">Free Tools</a></li>'
        f'<li><a href="/books/">Books</a></li>'
        f'</ul></div>'
        f'<div class="ft-col"><h3>Releases</h3><ul>'
        + (
            '<li><a href="/results/">PRC Results</a></li>'
            '<li><a href="/results/csc/">CSC Results</a></li>'
            '<li><a href="/results/bar/">Bar &amp; Shari&#39;ah</a></li>'
            '<li><a href="/results/dost/">DOST-SEI</a></li>'
            '<li><a href="/results/pnpa/">PNPA</a></li>'
            if RESULTS_LIVE
            else ""
        )
        + '<li><a href="/upcoming/">Upcoming</a></li>'
        + '</ul></div>'
        + f'<div class="ft-col"><h3>Trust &amp; Legal</h3><ul>'
        f'<li><a href="/about/">About</a></li>'
        f'<li><a href="/mission/">Editorial Standards</a></li>'
        f'<li><a href="/contact/">Contact</a></li>'
        f'<li><a href="/privacy-policy/">Privacy Policy</a></li>'
        f'<li><a href="/terms/">Terms of Use</a></li>'
        f'<li><a href="/disclaimer/">Disclaimer</a></li>'
        f'</ul></div>'
        f'</div>'
        f'<p class="ft-pillars">Independent &middot; Free &middot; Exam-Prep First</p>'
        f'<p class="ft-bottom">Independent site, not affiliated with PRC, CSC, the Supreme Court, DOST-SEI, PNPA, or any Philippine government agency. '
        f'Always verify official records directly at <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> '
        f'or <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.<br>'
        f'&copy; {NOW.year} PH Exam Result &middot; Published by Abih M.</p></footer></body></html>')


def _fetch_remote_sitemap_locs(sitemap_url, allowed_prefix, timeout=10):
    """Fetch `<loc>` URLs from another same-origin sitemap so all sections share one root sitemap.xml."""
    import urllib.request
    import xml.etree.ElementTree as ET
    try:
        req = urllib.request.Request(
            sitemap_url,
            headers={"User-Agent": "ph-exam-result-builder/1.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        locs = []
        for elem in root.iter():
            tag = elem.tag.rsplit("}", 1)[-1]
            if tag == "loc" and elem.text:
                url = elem.text.strip()
                if url.startswith(allowed_prefix):
                    locs.append(url)
        return locs
    except Exception as e:
        print(f"WARNING: could not merge remote sitemap {sitemap_url}: {e}")
        return []


def write(rel, content):
    p = SITE / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "data").mkdir(parents=True)
    write_favicons()
    raw = []
    for p in (ROOT / "data").glob("*.json"):
        if p.stem in ("state", "releases"):
            continue
        try:
            data = json.loads(p.read_text())
            if isinstance(data, dict) and "meta" in data:
                raw.append(data)
        except Exception as e:
            print(f"Skipping malformed JSON {p.name}: {e}")
    # Every published result, official lists included, leaves the site after the retention window.
    exams = [d for d in raw if live(d["meta"])]
    exams.sort(key=lambda d: d["meta"].get("updated", ""), reverse=True)
    archived_scans = 0
    for d in exams:
        m = dict(d["meta"])
        m["exam"] = re.sub(
            r"\s*\((?:the\s+)?[^)]*licensure\s+examination\)\s*$",
            "",
            m.get("exam", ""),
            flags=re.I,
        ).strip()
        if m.get("exam") == "Radiologic Technologists (Radiologic Technologists)":
            m["exam"] = "Radiologic Technologists"
        if not scans_live(m):
            m["scans"] = []
            m["topnotchers_scans"] = []
            m["schools_scans"] = []
            m["scans_archived"] = True
            archived_scans += 1
        d["meta"] = m
    print(f"{len(exams)} live result(s), {len(raw) - len(exams)} past the {RETENTION.days}-day window; {archived_scans} with scans archived (>{SCAN_RETENTION.days}d)")
    # Share pictures (1200 x 630) so Facebook shows a card: one default picture and one per live exam.
    OG_SLUGS.clear()
    pics = [("default", "LICENSURE EXAM RESULTS", "Official lists of passers, topnotchers and schools")]
    pics += [(d["meta"]["slug"], "RESULTS ARE OUT", f'{d["meta"]["exam"]} {d["meta"]["month"]} {d["meta"]["year"]}') for d in exams]
    for pic, headline, sub in pics:
        try:
            from card import make_card_lines
            make_card_lines(headline, sub, SITE / "og" / f"{pic}.png", site=CFG["site_url"].split("//")[-1])
            OG_SLUGS.add(pic)
        except Exception as e:
            print(f"share picture {pic} not made (the default picture is used): {e}")

    state_f = ROOT / "data" / "state.json"
    state = json.loads(state_f.read_text()) if state_f.exists() else {"upcoming": []}
    exam_list, dash_exams, urls, used_short, short_rows = [], [], ["/"], set(), []
    for d in exams:
        m, rows = d["meta"], d["passers"]
        label = f'{m["exam"]} · {m["month"]} {m["year"]}'
        write(f'data/{m["slug"]}.json', json.dumps({"meta": m, "passers": rows}, ensure_ascii=False, separators=(",", ":")))
        # Letter files for this examination only (one examination is shown at a time)
        per = {L: [] for L in LETTERS}
        for r in rows:
            nm = r[1]
            k = nm.split(",")[0].strip()[:1].upper()
            if k == "Ñ":
                k = "N"
            if k in per:
                per[k].append(nm)
        for L in LETTERS:
            per[L].sort()
            write(f'letters/{m["slug"]}/{L}.json', json.dumps(per[L], ensure_ascii=False, separators=(",", ":")))
        exam_list.append({"slug": m["slug"], "label": label, "released": released(m)})
        scode = make_short_code(m, used_short)
        short_rows.append({"code": scode, "target": f'/{m["slug"]}/', "exam": m["exam"], "month": m["month"], "year": m["year"]})
        dash_exams.append({
            "short": f"/r/{scode}",
            "slug": m["slug"],
            "exam": m["exam"],
            "month": m["month"],
            "year": m["year"],
            "count": len(rows),
            "passed": m.get("passed"),
            "examinees": m.get("examinees"),
            "method": m.get("method", ""),
            "updated": m.get("updated", ""),
            "published_on": released(m),
            "source": m.get("source", ""),
            "has_scans": bool(m.get("scans")),
            "has_topnotchers": bool(m.get("topnotchers") or m.get("topnotchers_scans")),
            "has_schools": bool(m.get("schools") or m.get("schools_scans")),
            "letters": {L: len(per[L]) for L in LETTERS if per[L]},
        })
        # List pages: all names (200 per page), one page set per letter, frame on the first all-names page.
        # Only the canonical first page (/<slug>/) goes into sitemap.xml; letter/paginated slices carry noindex, follow.
        scans = m.get("scans") or None
        for u in exam_page.write_list_pages(write, head, FOOT, m, rows, scans, force_noindex=not RESULTS_LIVE, all_exams=exams):
            if RESULTS_LIVE and u.count("/") == 2:
                urls.append(u)

    for d in exams:
        for rel, doc in exam_results_pages(head, FOOT, d, force_noindex=not RESULTS_LIVE, all_exams=exams).items():
            write(rel, doc)
            if RESULTS_LIVE and '<meta name="robots" content="noindex' not in doc:
                urls.append("/" + rel.replace("index.html", ""))

    status = build_status(state, exams)
    write("status.json", json.dumps(status, ensure_ascii=False))
    # Homepage. The examination list is embedded and server-rendered for instant indexing & UX.
    exams_json = json.dumps(exam_list, ensure_ascii=False).replace("</", "<\\/")
    for ag, rpath in [("prc", "results/"), ("csc", "results/csc/"), ("bar", "results/bar/"), ("dost", "results/dost/"), ("pnpa", "results/pnpa/")]:
        doc = results_index(head, FOOT, exams, ag, force_noindex=not RESULTS_LIVE, status=status)
        write(rpath + "index.html", doc)
        if RESULTS_LIVE and '<meta name="robots" content="noindex' not in doc:
            urls.append("/" + rpath)
    write("index.html", landing_page(head, FOOT, CFG, exams, results_live=RESULTS_LIVE))

    write("upcoming/index.html", upcoming_page(head, FOOT, INDEX_JS, exams_json, status))
    urls.append("/upcoming/")
    write("study-tips/index.html", study_tips_page(head, FOOT))
    urls.append("/study-tips/")
    write("books/index.html", books_page(head, FOOT))
    urls.append("/books/")
    for rel, doc in guide_pages(head, FOOT).items():
        write(rel, doc)
        urls.append("/" + rel.replace("index.html", ""))
    for rel, doc in tools_pages(head, FOOT, status=status, has_exams=bool(exams)).items():
        write(rel, doc)
        urls.append("/" + rel.replace("index.html", ""))
    for rel, doc in static_pages(head, FOOT, CFG).items():
        write(rel, doc)
        urls.append("/" + rel.replace("index.html", ""))
    # Dedicated HTTP 404 page for Cloudflare Pages (prevents Soft 404s; excluded from sitemap).
    write("404.html", not_found_page(head, FOOT))
    write("robots.txt", (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /owner/\n"
        "Disallow: /posts/\n"
        "Disallow: /expected/\n"
        f'Sitemap: {CFG["site_url"]}/sitemap.xml\n'
    ))
    if (ROOT / "ads.txt").exists():
        shutil.copy(ROOT / "ads.txt", SITE / "ads.txt")
    redirects = [
        "/r/prc /results/ 301",
        "/r/csc /results/csc/ 301",
        "/r/bar /results/bar/ 301",
        "/r/dost /results/dost/ 301",
        "/r/pnpa /results/pnpa/ 301",
        "/r/tools /tools/ 301",
        "/r/guides /guides/ 301",
        "/r/upcoming /upcoming/ 301",
    ] + [f'/r/{r["code"]} {r["target"]} 301' for r in short_rows]
    write("_redirects", "\n".join(redirects) + "\n")
    write("data/shortlinks.json", json.dumps(short_rows, ensure_ascii=False, indent=2))
    # Sitemap index pointing to both repos separately (no fragile remote merge at build time).
    site_base = CFG["site_url"].rstrip("/")
    today_iso = NOW.strftime("%Y-%m-%d")

    seen_locs = set()
    main_locs = []
    for u in urls:
        loc = f"{site_base}{u}"
        if loc not in seen_locs:
            seen_locs.add(loc)
            main_locs.append(loc)

    # Child sitemap 1: ph-exam-result repo
    write(
        "sitemap-main.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(
            f"  <url><loc>{E(loc)}</loc><lastmod>{today_iso}</lastmod></url>"
            for loc in main_locs
        )
        + "\n</urlset>\n",
    )

    # Root sitemap index: lists BOTH repos
    child_sitemaps = [
        f"{site_base}/sitemap-main.xml",
        f"{site_base}/cscreviewer/sitemap.xml",
    ]
    write(
        "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(
            f"  <sitemap><loc>{E(sm)}</loc><lastmod>{today_iso}</lastmod></sitemap>"
            for sm in child_sitemaps
        )
        + "\n</sitemapindex>\n",
    )
    print(f"sitemap.xml index: sitemap-main.xml ({len(main_locs)} URLs) + cscreviewer/sitemap.xml")
    write("data/dashboard.json", json.dumps({
        "retention_days": RETENTION.days,
        "built_at": NOW.strftime(STAMP),
        "ad_mode": (CFG.get("ad_mode") or "none").strip().lower(),
        "results_index_and_ads": RESULTS_LIVE,
        "adsense_client": CFG.get("adsense_client") or "",
        "exams": dash_exams,
    }, ensure_ascii=False))
    rel = ROOT / "data" / "releases.json"
    if rel.exists():
        shutil.copy(rel, SITE / "data" / "releases.json")
    # Owner page: Firebase sign-in and dashboard (processor/owner.html), served at /owner/
    owner_src = ROOT / "processor" / "owner.html"
    if owner_src.exists():
        (SITE / "owner").mkdir(parents=True, exist_ok=True)
        shutil.copy(owner_src, SITE / "owner" / "index.html")
    else:
        print("WARNING: processor/owner.html not found, /owner/ was not built")
    print("built", len(urls), "pages")


if __name__ == "__main__":
    main()
    if (CFG.get("ad_mode") or "").strip().lower() == "adsense":
        blocked = ("adsterra", "bauval.org", "effectivegatecpm", "highperformanceformat", "profitableratecpm", "topcreativeformat")
        for html_file in SITE.rglob("*.html"):
            txt = html_file.read_text(encoding="utf-8", errors="ignore").lower()
            if any(b in txt for b in blocked):
                raise RuntimeError(f"AdSense safety block: Adsterra trace found in {html_file}")
