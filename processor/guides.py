"""Guides hub (/guides/) and article pages (/guides/<slug>/).
Reads Markdown files with simple frontmatter from processor/content/guides/*.md.
Zero external dependencies. Keeps HTML escaped and links safe."""
import html
import re
from pathlib import Path
from pages import shell

E = html.escape
GUIDES_DIR = Path(__file__).resolve().parent / "content" / "guides"

CSS = """.g-intro{max-width:760px;margin:0 auto 22px;color:var(--mu);font-size:15.5px;line-height:1.68;text-align:center}
.g-cat{font-size:1.18rem;margin:28px 0 12px;color:var(--text);font-weight:700;padding-bottom:6px;border-bottom:2px solid var(--line)}
.g-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;margin-bottom:8px}
.g-card{display:flex;flex-direction:column;gap:6px;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .15s}
.g-card:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}
.g-card__meta{font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--pri,#02344d)}
.g-card__title{font-size:1.05rem;font-weight:700;line-height:1.35;margin:0;color:var(--text)}
.g-card__desc{font-size:14px;line-height:1.55;color:var(--mu);margin:0;flex:1}
.g-card__go{font-size:13.5px;font-weight:700;color:var(--pri,#02344d);margin-top:6px}
.g-article{max-width:780px;margin:0 auto;text-align:left}
.g-back{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:600;color:var(--pri,#02344d);text-decoration:none;margin:2px 0 12px}
.g-back:hover{text-decoration:underline}
.g-meta-bar{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:13.5px;color:var(--mu);margin:-6px 0 18px;padding-bottom:14px;border-bottom:1px solid var(--line)}
.g-body h2{font-size:1.3rem;margin:26px 0 10px;color:var(--text);line-height:1.3}
.g-body h3{font-size:1.08rem;margin:20px 0 8px;color:var(--text);line-height:1.35}
.g-body p{margin:0 0 14px;line-height:1.72;color:var(--text);font-size:15.5px}
.g-body ul,.g-body ol{margin:0 0 16px;padding-left:24px;line-height:1.7;font-size:15.5px}
.g-body li{margin:5px 0}
.g-body blockquote{margin:16px 0;padding:12px 16px;border-left:4px solid var(--pri,#02344d);background:var(--bg);border-radius:0 10px 10px 0;color:var(--text)}
.g-body blockquote p{margin:0}
.g-body hr{border:0;border-top:1px solid var(--line);margin:24px 0}
.g-body a{color:var(--pri,#02344d);text-decoration:none;font-weight:600}
.g-body a:hover{text-decoration:underline}
.g-tbl-wrap{overflow-x:auto;margin:16px 0}
.g-body table{width:100%;border-collapse:collapse;font-size:14.5px}
.g-body th,.g-body td{padding:9px 11px;border:1px solid var(--line);text-align:left;vertical-align:top}
.g-body th{background:var(--bg);font-weight:700;color:var(--text)}
.g-verify{margin-top:26px;padding:14px 16px;border-radius:12px;background:var(--bg);border:1px solid var(--line);font-size:14px;color:var(--mu);line-height:1.6}
.g-verify a{color:var(--pri,#02344d);font-weight:600}
.g-related{margin-top:26px}
.g-related h2{font-size:1.12rem;margin:0 0 12px;color:var(--text)}"""


def _safe_href(url):
    u = url.strip()
    if u.startswith("/") or u.startswith("https://") or u.startswith("http://"):
        return u
    return "#"


def _inline(text):
    """Escapes text and formats **bold**, *italic*, `code`, and [label](url)."""
    tokens = []

    def _stash(html_part):
        tokens.append(html_part)
        return f"\x00{len(tokens) - 1}\x00"

    def _link_repl(m):
        label = E(m.group(1))
        href = _safe_href(m.group(2))
        ext = ' rel="noopener" target="_blank"' if href.startswith(("http://", "https://")) else ""
        return _stash(f'<a href="{E(href)}"{ext}>{label}</a>')

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link_repl, text)
    s = E(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
    for i, part in enumerate(tokens):
        s = s.replace(f"\x00{i}\x00", part)
    return s


def _render_table(lines):
    rows = []
    for ln in lines:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        rows.append(cells)
    if len(rows) >= 2 and all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in rows[1]):
        header, body = rows[0], rows[2:]
    else:
        header, body = [], rows
    out = ['<div class="g-tbl-wrap"><table>']
    if header:
        out.append("<thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in header) + "</tr></thead>")
    out.append("<tbody>")
    for r in body:
        out.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def render_markdown(text):
    """Converts clean subset of Markdown into safe semantic HTML."""
    lines = text.replace("\r\n", "\n").split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s == "---":
            out.append("<hr>")
            i += 1
            continue
        m_h = re.match(r"^(#{2,4})\s+(.+)$", s)
        if m_h:
            lvl = len(m_h.group(1))
            out.append(f"<h{lvl}>{_inline(m_h.group(2).strip())}</h{lvl}>")
            i += 1
            continue
        if s.startswith("|") and s.endswith("|"):
            tbl = []
            while i < n and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                tbl.append(lines[i].strip())
                i += 1
            out.append(_render_table(tbl))
            continue
        if s.startswith("> "):
            bq = []
            while i < n and lines[i].strip().startswith("> "):
                bq.append(lines[i].strip()[2:])
                i += 1
            out.append("<blockquote><p>" + " ".join(_inline(x) for x in bq) + "</p></blockquote>")
            continue
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            out.append("<ul>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + "</ul>")
            continue
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + "</ol>")
            continue
        para = []
        while i < n:
            cur = lines[i].strip()
            if (not cur or cur == "---" or cur.startswith(("#", "> ", "|"))
                    or re.match(r"^[-*]\s+", cur) or re.match(r"^\d+\.\s+", cur)):
                break
            para.append(cur)
            i += 1
        out.append("<p>" + " ".join(_inline(x) for x in para) + "</p>")
    return "\n".join(out)


def _parse_guide(path):
    raw = path.read_text(encoding="utf-8")
    meta = {
        "slug": path.stem,
        "title": path.stem.replace("-", " ").title(),
        "description": "",
        "category": "Exam Guides",
        "updated": "December 2026",
        "order": 99,
    }
    body = raw
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if m:
        fm, body = m.group(1), m.group(2)
        for line in fm.splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k, v = k.strip().lower(), v.strip().strip('"').strip("'")
            if k == "order":
                try:
                    meta["order"] = int(v)
                except ValueError:
                    pass
            elif k in meta or k == "read_time":
                meta[k] = v
    words = len(re.findall(r"[A-Za-z0-9]+", body))
    if not meta.get("read_time"):
        mins = max(2, round(words / 200))
        meta["read_time"] = f"{mins} min read"
    meta["words"] = words
    meta["body_html"] = render_markdown(body)
    return meta


def load_guides():
    if not GUIDES_DIR.exists():
        return []
    guides = [_parse_guide(p) for p in sorted(GUIDES_DIR.glob("*.md"))]
    guides.sort(key=lambda g: (g["order"], g["title"]))
    return guides


def _card_html(g):
    return (
        f'<a class="g-card" href="/guides/{E(g["slug"])}/">'
        f'<span class="g-card__meta">{E(g["category"])} &middot; {E(g["read_time"])}</span>'
        f'<h3 class="g-card__title">{E(g["title"])}</h3>'
        f'<p class="g-card__desc">{E(g["description"])}</p>'
        f'<span class="g-card__go">Read guide &rarr;</span>'
        f'</a>'
    )


def guide_pages(head, FOOT):
    """Returns {relative_output_path: html_string} for /guides/ and every /guides/<slug>/ page."""
    guides = load_guides()
    out = {}

    if not guides:
        idx_inner = (
            '<section class="card"><p class="g-intro">'
            'Step-by-step English guides for PRC, CSC, Bar, DOST-SEI, and PNPA applicants '
            'are being prepared. In the meantime, browse our '
            '<a href="/study-tips/">Study Tips</a> and <a href="/results/">Exam Results</a>.'
            '</p></section>'
        )
    else:
        cats = {}
        for g in guides:
            cats.setdefault(g["category"], []).append(g)
        sections = [
            '<p class="g-intro">'
            'Original, plain-English walkthroughs for Philippine licensure, civil service, '
            'Bar, scholarship, and cadetship examinees. Use these guides to prepare requirements, '
            'avoid common mistakes, register online after passing, and verify official updates '
            'directly with government agencies.'
            '</p>'
        ]
        for cat, items in cats.items():
            sections.append(f'<h2 class="g-cat">{E(cat)}</h2><div class="g-grid">'
                            + "".join(_card_html(g) for g in items) + '</div>')
        idx_inner = "".join(sections)

    out["guides/index.html"] = shell(
        head,
        FOOT,
        "Philippine Exam Guides & Requirements – PH Exam Result",
        "Step-by-step English guides on PRC LERIS registration, oath-taking, allowed calculators, CSC, Bar, DOST-SEI, PNPA exams, and scam prevention.",
        "guides/",
        "APPLICANT HANDBOOK",
        "Exam Guides",
        "Clear, practical guides from exam-day prep to oath-taking and license claiming.",
        idx_inner,
        CSS,
        main_page=True,
    )

    for g in guides:
        related = [x for x in guides if x["slug"] != g["slug"]]
        same_cat = [x for x in related if x["category"] == g["category"]]
        other_cat = [x for x in related if x["category"] != g["category"]]
        picks = (same_cat + other_cat)[:3]
        rel_html = ""
        if picks:
            rel_html = (
                '<section class="g-related"><h2>More Helpful Guides</h2>'
                '<div class="g-grid">' + "".join(_card_html(x) for x in picks) + '</div></section>'
            )
        inner = (
            '<div class="g-article">'
            '<a class="g-back" href="/guides/">&larr; All Exam Guides</a>'
            '<article class="card g-body">'
            f'<div class="g-meta-bar"><span>{E(g["category"])}</span>'
            f'<span>{E(g["read_time"])}</span>'
            f'<span>Last updated: {E(g["updated"])}</span></div>'
            f'{g["body_html"]}'
            '<div class="g-verify">'
            '<strong>Official Verification Reminder:</strong> PH Exam Result is an independent informational website. '
            'Requirements, fees, and schedules can change by resolution or advisory. Always confirm final details directly at '
            '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a>, '
            '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>, '
            '<a href="https://sc.judiciary.gov.ph" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>, '
            '<a href="https://sei.dost.gov.ph" rel="noopener" target="_blank">sei.dost.gov.ph</a>, or '
            '<a href="https://www.pnpa.edu.ph" rel="noopener" target="_blank">pnpa.edu.ph</a>.'
            '</div></article>'
            f'{rel_html}'
            '</div>'
        )
        out[f'guides/{g["slug"]}/index.html'] = shell(
            head,
            FOOT,
            f'{g["title"]} – PH Exam Result',
            g["description"] or f'{g["title"]} — practical guide for Philippine examinees.',
            f'guides/{g["slug"]}/',
            g["category"].upper(),
            g["title"],
            g["description"],
            inner,
            CSS,
            main_page=False,
        )
    return out
