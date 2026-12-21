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

AGENCY_GUIDES = {
    "prc": (
        '<section class="card" style="text-align:left;max-width:780px;margin:22px auto 0;">'
        '<h2 style="margin-top:0;font-size:1.15rem;">How to Verify PRC Results and Register After Passing</h2>'
        '<p style="line-height:1.68;">Public passer lists published here are organized from official releases of the '
        'Professional Regulation Commission (PRC) to help you search names quickly. Individual subject ratings are '
        'never listed publicly — always verify your official rating and registration status directly at '
        '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> using your '
        'Notice of Admission (NOA) application number.</p>'
        '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.68;">'
        '<li><strong>New passers:</strong> Read our <a href="/guides/prc-oath-taking-guide/">PRC Oath-Taking Guide (Face-to-Face vs. e-OATH)</a> '
        'and <a href="/guides/prc-leris-initial-registration/">PRC LERIS Initial Registration Guide</a> for exact documentary requirements.</li>'
        '<li><strong>Post-exam roadmap:</strong> Follow the <a href="/guides/post-exam-timeline-release-to-first-job/">Release Day to First Job Timeline</a> '
        'so you claim your PRC ID and clearances smoothly.</li>'
        '<li><strong>Upcoming examinees:</strong> Check <a href="/guides/prc-allowed-calculators/">PRC Allowed Calculators</a>, '
        '<a href="/guides/board-exam-day-checklist/">Exam-Day Checklist</a>, and <a href="/guides/how-board-passing-rates-work/">How Passing Rates Work</a>.</li>'
        '</ul>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;line-height:1.6;">'
        'Notice a suspicious link asking for your password or payment to view results? See our '
        '<a href="/guides/how-to-spot-fake-exam-result-links/">Fake Exam Result Link Safety Guide</a>.</p>'
        '</section>'
    ),
    "csc": (
        '<section class="card" style="text-align:left;max-width:780px;margin:22px auto 0;">'
        '<h2 style="margin-top:0;font-size:1.15rem;">How to Verify CSC Eligibility and Check OCSERGS Ratings</h2>'
        '<p style="line-height:1.68;">Civil Service Commission (CSC) examinations establish eligibility for permanent '
        'career positions in Philippine government agencies. When results are released, official lists of passers '
        'are published per region and examination level (Professional and Subprofessional), typically requiring a '
        'passing rating of <strong>80.00%</strong> or higher.</p>'
        '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.68;">'
        '<li><strong>Check your individual score:</strong> Use the official <strong>OCSERGS</strong> (Online Civil Service '
        'Examination Result Generation System) linked at <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>. '
        'Keep your <strong>Examinee Number</strong> handy because OCSERGS requires it to display your rating.</li>'
        '<li><strong>Claiming your Certificate of Eligibility (CoE):</strong> Coordinate with the CSC Regional Office '
        'covering your testing venue using the instructions published with your exam cycle advisory.</li>'
        '<li><strong>Preparing for the next cycle:</strong> Read our full <a href="/guides/csc-exam-guide/">CSC Exam Guide (CSE-PPT, COMEX, and OCSERGS)</a> '
        'covering strict 7:45 AM gate cutoffs, transparent bags, black ballpens, and prohibited calculators.</li>'
        '</ul>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;line-height:1.6;">'
        'Always verify civil service announcements directly on <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> '
        'and avoid unofficial pages asking for login details or payment. Browse more in <a href="/guides/">Exam Guides</a>.</p>'
        '</section>'
    ),
    "bar": (
        '<section class="card" style="text-align:left;max-width:780px;margin:22px auto 0;">'
        '<h2 style="margin-top:0;font-size:1.15rem;">How Supreme Court Bar &amp; Shari&#39;ah Results Are Verified</h2>'
        '<p style="line-height:1.68;">The Philippine Bar Examinations and Shari&#39;ah Special Bar Examinations (SSBE) '
        'are administered directly by the Supreme Court through the Office of the Bar Confidant (OBC). Official Bar '
        'Bulletins, syllabi, roll numbers, and complete passer lists are released exclusively through '
        '<a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>.</p>'
        '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.68;">'
        '<li><strong>2026 Bar Examinations:</strong> Official results are scheduled for release on <strong>January 8, 2027</strong>. '
        '(For context, the 2025 Bar recorded 5,594 passers out of 11,420 examinees — 48.98%.)</li>'
        '<li><strong>Shari&#39;ah Special Bar (SSBE):</strong> Covers four specialized Islamic legal subjects including '
        'Jurisprudence (<em>Fiqh</em>), Family Relations, Succession, and Shari&#39;ah Court Procedure. The 2026 SSBE recorded '
        '235 passers out of 796 examinees (29.52%).</li>'
        '<li><strong>After passing:</strong> Successful candidates follow official Bar Bulletins for clearances, oath-taking, '
        'and signing the Roll of Attorneys.</li>'
        '</ul>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;line-height:1.6;">'
        'Read our complete <a href="/guides/bar-and-shariah-exam-guide/">Supreme Court Bar &amp; Shari&#39;ah Exam Guide</a> '
        'for digitalized exam structure, BARISTA application tips, and official verification links.</p>'
        '</section>'
    ),
    "dost": (
        '<section class="card" style="text-align:left;max-width:780px;margin:22px auto 0;">'
        '<h2 style="margin-top:0;font-size:1.15rem;">About DOST-SEI Scholarship Qualifiers &amp; Next Steps</h2>'
        '<p style="line-height:1.68;">The Department of Science and Technology – Science Education Institute (DOST-SEI) '
        'awards nationwide scholarships for priority degrees in Science, Technology, Engineering, and Mathematics (STEM). '
        'Official qualifier lists, program guidelines, and notices are published directly at '
        '<a href="https://sei.dost.gov.ph/" rel="noopener" target="_blank">sei.dost.gov.ph</a> and '
        '<a href="https://www.science-scholarships.ph/" rel="noopener" target="_blank">science-scholarships.ph</a>.</p>'
        '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.68;">'
        '<li><strong>Undergraduate Scholarships:</strong> Open to graduating Grade 12 / senior high school students under '
        'the <strong>RA 7687</strong> and <strong>Merit</strong> tracks.</li>'
        '<li><strong>Junior Level Science Scholarship (JLSS):</strong> For incoming third-year college students enrolled in '
        'approved STEM programs under RA 7687, Merit, and RA 10612.</li>'
        '<li><strong>After qualifying:</strong> Watch for regional orientation schedules, scholarship agreement signing, '
        'and enrollment requirements directly from your DOST Regional Office.</li>'
        '</ul>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;line-height:1.6;">'
        'Read our <a href="/guides/dost-sei-scholarship-guide/">DOST-SEI Scholarship Guide</a> for exam coverage in '
        'reasoning, language, science, and math, or browse free open textbooks in the <a href="/books/">Academic Book Search</a>.</p>'
        '</section>'
    ),
    "pnpa": (
        '<section class="card" style="text-align:left;max-width:780px;margin:22px auto 0;">'
        '<h2 style="margin-top:0;font-size:1.15rem;">About PNPA Cadetship (PNPACAT) Results &amp; Screening Stages</h2>'
        '<p style="line-height:1.68;">The Philippine National Police Academy (PNPA) trains future commissioned officers '
        'for the PNP, BFP, and BJMP under a full government scholarship leading to a Bachelor of Science in Public Safety '
        '(BSPS) degree. Official announcements, result folders, and admission notices are issued exclusively at '
        '<a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>.</p>'
        '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.68;">'
        '<li><strong>Stage 1 is only the beginning:</strong> Passing the written PNPACAT qualifies candidates to advance '
        'through medical and physical health exams, neuro-psychiatric screening, the Physical Agility Test (PAT), and final interviews.</li>'
        '<li><strong>Prepare documents early:</strong> Keep your PSA birth certificate, academic records, valid ID, and '
        'medical clearance requirements ready so you never miss regional screening dates.</li>'
        '<li><strong>Verify links carefully:</strong> Always open publicly shared result folders directly through links posted '
        'by <a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>.</li>'
        '</ul>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;line-height:1.6;">'
        'Read our <a href="/guides/pnpa-cadetship-exam-guide/">PNPA Cadetship Exam Guide</a> for full eligibility rules, '
        'height and GWA requirements, written test coverage, and preparation tips.</p>'
        '</section>'
    ),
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
    inner += AGENCY_GUIDES.get(key, "")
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
