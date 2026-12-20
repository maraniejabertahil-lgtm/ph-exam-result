"""Exam Results: release list (/results/ and /results/csc/), a hub per release (/results/<slug>/),
and the Topnotchers and Performance of Schools pages. Same look as Home (pages.shell)."""
import html
from datetime import datetime
from pages import shell, tile, TABLE_CSS, exam_subnav, results_subnav

E = html.escape


def _when(m):
    try:
        t = datetime.strptime(m.get("updated", ""), "%Y-%m-%d %H:%M UTC")
        return t.strftime("%d %B, %Y").lstrip("0")
    except ValueError:
        return m.get("updated", "")


def _has_stat(m):
    return bool(m.get("passed") and m.get("examinees"))


def _stat(m):
    return f'{m["passed"]:,} of {m["examinees"]:,} passed' if _has_stat(m) else ""


def _excerpt(m):
    if _has_stat(m):
        return (f'The Professional Regulation Commission (PRC) announces that {m["passed"]:,} out of '
                f'{m["examinees"]:,} passed the {m["exam"]} examination given in {m["month"]} {m["year"]}.')
    return f'Official list of passers for the {m["exam"]} examination, {m["month"]} {m["year"]}.'


AGENCY_META = {
    "prc": {
        "org": "PRC",
        "title": "PRC Exam Results",
        "path": "results/",
        "source_org": "PRC",
        "empty_title": "No Recent PRC Releases Listed",
        "empty_body": (
            'No new PRC results fall within the current display window. '
            'Each new licensure release appears here as soon as it is published officially. '
            'You can also check <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> '
            'or view <a href="/upcoming/">Upcoming Releases</a>.'
        ),
        "bullets": [],
    },
    "csc": {
        "org": "CSC",
        "title": "CSC Exam Results",
        "path": "results/csc/",
        "source_org": "CSC",
        "empty_title": "Civil Service Examination Results",
        "empty_body": (
            'No recent CSC releases are currently listed in this window. '
            'For official passers lists, individual ratings (OCSERGS), and verification of eligibility, '
            'visit the Civil Service Commission directly at '
            '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.'
        ),
        "bullets": [
            "Career Service Examination – Pen and Paper Test (CSE-PPT), Professional and Subprofessional levels",
            "Computerized Examination (COMEX) and Digital Examination (CSDEx)",
            "Other Civil Service eligibility and non-CSE special examinations",
        ],
    },
    "bar": {
        "org": "Bar & Shari'ah",
        "title": "Bar & Shari'ah Exam Results",
        "path": "results/bar/",
        "source_org": "SC-BAR",
        "empty_title": "Supreme Court Bar &amp; Shari'ah Examinations",
        "empty_body": (
            'No Bar or Shari&#39;ah examination release is listed in the current display window yet. '
            'Official Bar bulletins, notices, and passers lists are issued by the Supreme Court of the Philippines at '
            '<a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>.'
        ),
        "bullets": [
            "Philippine Bar Examinations (official roll of successful examinees &amp; topnotchers)",
            "Shari'ah Special Bar Examinations announcements and results",
            "Official Bar bulletins, oath-taking, and clearance notices",
        ],
    },
    "dost": {
        "org": "DOST-SEI",
        "title": "DOST-SEI Scholarship Results",
        "path": "results/dost/",
        "source_org": "DOST",
        "empty_title": "DOST-SEI Scholarship Qualifiers",
        "empty_body": (
            'No DOST-SEI qualifier list is listed in the current display window yet. '
            'Check official scholarship announcements directly at '
            '<a href="https://science-scholarships.ph/" rel="noopener" target="_blank">science-scholarships.ph</a> '
            'and <a href="https://sei.dost.gov.ph/" rel="noopener" target="_blank">sei.dost.gov.ph</a>.'
        ),
        "bullets": [
            "DOST-SEI Undergraduate S&amp;T Scholarship qualifiers (RA 7687 &amp; Merit)",
            "Junior Level Science Scholarship (JLSS) qualifiers",
            "Official qualifying exam schedules and regional notices",
        ],
    },
    "pnpa": {
        "org": "PNPA",
        "title": "PNPA (PNPACAT) Results",
        "path": "results/pnpa/",
        "source_org": "PNPA",
        "empty_title": "PNPA Cadet Admission Test Results",
        "empty_body": (
            'No PNPACAT release is listed in the current display window yet. '
            'Official Philippine National Police Academy notices and passers lists are published at '
            '<a href="https://pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>.'
        ),
        "bullets": [
            "Philippine National Police Academy Cadet Admission Test (PNPACAT) passers",
            "Qualified examinees lists and testing room advisories",
            "Official links to publicly shared academy result folders",
        ],
    },
}


def results_index(head, FOOT, exams, agency="prc"):
    key = agency if agency in AGENCY_META else "prc"
    info = AGENCY_META[key]
    org = info["org"]
    path = info["path"]
    want = info["source_org"]
    filtered = [d for d in exams if (d["meta"].get("source_org") or "PRC").upper() == want]
    if filtered:
        inner = '<div class="grid">' + "".join(
            tile("list",
                 f'{d["meta"]["exam"]} · {d["meta"]["month"]} {d["meta"]["year"]}',
                 f'{_when(d["meta"])}. {_excerpt(d["meta"])}',
                 "View results", f'/results/{d["meta"]["slug"]}/')
            for d in filtered) + "</div>"
    else:
        bhtml = ""
        if info["bullets"]:
            bhtml = (
                f'<h3 style="font-size:1.05rem;margin:18px 0 6px;">What {E(org)} Results Cover</h3>'
                '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.65;color:var(--text);">'
                + "".join(f"<li>{b}</li>" for b in info["bullets"])
                + "</ul>"
            )
        inner = (
            '<div class="card" style="text-align:left;max-width:720px;margin:16px auto;">'
            f'<h2 style="margin-top:0;">{info["empty_title"]}</h2>'
            f'<p class="mu" style="line-height:1.65;">{info["empty_body"]}</p>'
            + bhtml
            + '<p class="mu" style="margin-bottom:0;line-height:1.6;">While waiting for new announcements, '
              'browse our <a href="/study-tips/">Study Tips</a> or search free references in the '
              '<a href="/books/">Academic Book Search</a>.</p>'
            '</div>'
        )
    return shell(head, FOOT, f'{info["title"]} – PH Exam Result',
                 f'Recent {org} examination results, official verification links, and passers lists.', path,
                 "", info["title"], "Recent releases and official verification resources.", inner,
                 main_page=True, subnav=results_subnav(key))


def release_hub(head, FOOT, d):
    m = d["meta"]
    slug = m["slug"]
    org = m.get("source_org") or "PRC"
    is_csc = org == "CSC"
    topn = m.get("topnotchers") or []
    schools = m.get("schools") or []
    has_topn = bool(topn or m.get("topnotchers_scans"))
    has_schools = bool(schools or m.get("schools_scans"))
    extra_cards = "" if is_csc else (
        (tile("star", "Topnotchers", f"{len(topn) or 'Images'} listed" if has_topn else "Not published yet",
              "Open", f"/results/{slug}/topnotchers/") if has_topn
         else tile("star", "Topnotchers", "Not published yet"))
        + (tile("school", "Performance of Schools", f"{len(schools) or 'Images'} schools" if has_schools else "Not published yet",
                "Open", f"/results/{slug}/schools/") if has_schools
           else tile("school", "Performance of Schools", "Not published yet"))
    )
    cards = (
        '<div class="grid">'
        + tile("list", "List of Successful Examinees", f'{len(d["passers"]):,} names', "Open", f"/{slug}/")
        + extra_cards
        + "</div>")
    sub = f'{m["month"]} {m["year"]}.' + (f' {_stat(m)}.' if _has_stat(m) else "") + f' Released {_when(m)}.'
    inner = (cards
             + f'<p class="sub"><a href="{E(m["source"])}" rel="nofollow">Official {E(org)} announcement</a></p>'
             + '<a class="btn" href="/results/">Back to Exam Results</a>')
    return shell(head, FOOT, f'{m["exam"]} Results · {m["month"]} {m["year"]}',
                 f'Results for {m["exam"]}, {m["month"]} {m["year"]}.', f"results/{slug}/",
                 "RELEASE", m["exam"], sub, inner)


GALLERY_CSS = """
.scanlist{margin-top:12px}
.scanlist figure{margin:0 0 14px;padding:6px;background:#2b2b2b;border-radius:8px}
.scanlist img{width:100%;height:auto;display:block;background:#fff}
"""


def _gallery(paths, alt):
    """Full-resolution page images, in order, one under another."""
    return f'<style>{GALLERY_CSS}</style><div class="scanlist">' + "".join(
        f'<figure><img src="{E(u)}" alt="{E(alt)}, page {i} of {len(paths)}" loading="lazy" decoding="async"></figure>'
        for i, u in enumerate(paths, 1)) + "</div>"


def topnotchers_page(head, FOOT, d):
    m = d["meta"]
    slug = m["slug"]
    rows = m.get("topnotchers") or []
    scans = m.get("topnotchers_scans") or []
    if scans:
        inner = _gallery(scans, "Topnotchers")
    elif rows:
        trs = "".join(
            f'<tr><td>{E(str(r.get("rank", "")))}</td><td>{E(str(r.get("name", "")))}</td>'
            f'<td>{E(str(r.get("school", "")))}</td></tr>' for r in rows)
        inner = ('<div class="tablecard"><table><thead><tr><th>Rank</th><th>Name</th><th>School</th></tr></thead>'
                 f'<tbody>{trs}</tbody></table></div>')
    else:
        inner = (f'<p class="sub">The topnotchers list is not on this site yet. Read the '
                 f'<a href="{E(m["source"])}" rel="nofollow">official {E(m.get("source_org") or "PRC")} announcement</a>.</p>')
    inner += f'<a class="btn" href="/results/{slug}/">Back to {E(m["exam"])}</a>'
    return shell(head, FOOT, f'Topnotchers · {m["exam"]} {m["month"]} {m["year"]}',
                 f'Topnotchers: {m["exam"]}, {m["month"]} {m["year"]}.', f"results/{slug}/topnotchers/",
                 "TOPNOTCHERS", "Topnotchers", f'{m["exam"]}, {m["month"]} {m["year"]}', inner, TABLE_CSS,
                 subnav=exam_subnav(slug, "topnotchers"))


def schools_page(head, FOOT, d):
    m = d["meta"]
    slug = m["slug"]
    rows = m.get("schools") or []
    scans = m.get("schools_scans") or []
    if scans:
        inner = _gallery(scans, "Performance of Schools")
    elif rows:
        trs = "".join(
            f'<tr><td>{E(str(r.get("school", "")))}</td><td>{E(str(r.get("takers", "")))}</td>'
            f'<td>{E(str(r.get("passers", "")))}</td><td>{E(str(r.get("rate", "")))}</td></tr>' for r in rows)
        inner = ('<div class="tablecard"><table><thead><tr><th>School</th><th>Examinees</th>'
                 '<th>Passers</th><th>Passing rate</th></tr></thead>'
                 f'<tbody>{trs}</tbody></table></div>')
    else:
        inner = (f'<p class="sub">The performance of schools is not on this site yet. Read the '
                 f'<a href="{E(m["source"])}" rel="nofollow">official {E(m.get("source_org") or "PRC")} announcement</a>.</p>')
    inner += f'<a class="btn" href="/results/{slug}/">Back to {E(m["exam"])}</a>'
    return shell(head, FOOT, f'Performance of Schools · {m["exam"]} {m["month"]} {m["year"]}',
                 f'School performance: {m["exam"]}, {m["month"]} {m["year"]}.', f"results/{slug}/schools/",
                 "PERFORMANCE", "Performance of Schools", f'{m["exam"]}, {m["month"]} {m["year"]}', inner, TABLE_CSS,
                 subnav=exam_subnav(slug, "schools"))


def exam_results_pages(head, FOOT, d):
    """Returns {relative path: html} for one release: hub, topnotchers, schools."""
    slug = d["meta"]["slug"]
    return {
        f"results/{slug}/index.html": release_hub(head, FOOT, d),
        f"results/{slug}/topnotchers/index.html": topnotchers_page(head, FOOT, d),
        f"results/{slug}/schools/index.html": schools_page(head, FOOT, d),
    }
