from collections import Counter
"""Exam Results: release list (/results/, /results/csc/, /results/bar/, /results/dost/, /results/pnpa/),
release hubs (/results/<slug>/), and populated Topnotchers & Performance of Schools pages.
Empty placeholder subpages (without rows or scans) are skipped so every page carries real value.
Empty agency portals, gateway release hubs (/results/<slug>/), and scan-only Topnotchers / Schools pages
carry noindex, follow so only rich, unique content pages enter the index and carry ads."""
import html
from datetime import datetime
from pages import shell, tile, TABLE_CSS, exam_subnav, results_subnav

E = html.escape

GUIDE_CARD_CSS = """.r-guide{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px 20px;margin:20px auto 16px;text-align:left;max-width:780px;line-height:1.68}.r-guide h2{font-size:1.12rem;margin:0 0 8px;color:var(--text)}.r-guide h3{font-size:1rem;margin:14px 0 6px;color:var(--text)}.r-guide p,.r-guide li{font-size:14.5px;color:var(--mu);margin:0 0 8px}.r-guide ul{margin:0 0 10px;padding-left:20px}.r-guide p:last-child,.r-guide ul:last-child{margin-bottom:0}.r-guide a{color:var(--pri,#02344d);font-weight:600;text-decoration:none}.r-guide a:hover{text-decoration:underline}.rg-tw{overflow-x:auto;margin:10px 0 14px}.rg-t{width:100%;border-collapse:collapse;font-size:13.5px}.rg-t th,.rg-t td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left}.rg-t th{color:var(--text);font-weight:700;background:#f7fafc}.rg-t td.num,.rg-t th.num{text-align:right;font-variant-numeric:tabular-nums}.rg-az{display:grid;grid-template-columns:repeat(auto-fill,minmax(54px,1fr));gap:6px;margin:10px 0 14px}.rg-az div{border:1px solid var(--line);border-radius:8px;padding:6px 4px;text-align:center;font-size:12px;background:#fafcfe;color:var(--mu)}.rg-az b{display:block;font-size:14px;color:var(--text);font-variant-numeric:tabular-nums}"""


def _when(m):
    try:
        t = datetime.strptime(m.get("updated", ""), "%Y-%m-%d %H:%M UTC")
        return t.strftime("%d %B, %Y").lstrip("0")
    except ValueError:
        return m.get("updated", "")


def _date_label(m):
    pub = (m.get("published_on") or "").strip()
    if pub:
        return f"Released {pub}"
    w = _when(m)
    return f"Updated {w}" if w else ""


def _has_stat(m):
    return bool(m.get("passed") and m.get("examinees"))


def _stat(m):
    if not _has_stat(m):
        return ""
    pct = m["passed"] / m["examinees"] * 100
    return f'{m["passed"]:,} of {m["examinees"]:,} passed ({pct:.2f}%)'


def _excerpt(m):
    if _has_stat(m):
        pct = m["passed"] / m["examinees"] * 100
        return (f'The Professional Regulation Commission (PRC) announces that {m["passed"]:,} out of '
                f'{m["examinees"]:,} ({pct:.2f}%) passed the {m["exam"]} examination given in {m["month"]} {m["year"]}.')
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
        "empty_title": "Civil Service Examination Portal",
        "empty_body": (
            'Your verification guide and release portal for Philippine Civil Service Examinations. '
            'New passer lists appear here after each release cycle. '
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
        "empty_title": "Supreme Court Bar &amp; Shari'ah Examination Portal",
        "empty_body": (
            'Track Philippine Bar and Shari&#39;ah Special Bar Examination cycles, schedules, and post-release verification steps. '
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
        "empty_title": "DOST-SEI Scholarship Portal",
        "empty_body": (
            'Reference portal for DOST-SEI undergraduate and junior-level STEM scholarship cycles and qualifier verification steps. '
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
        "empty_title": "PNPA Cadet Admission Test Portal",
        "empty_body": (
            'Reference portal for PNPA Cadet Admission Test (PNPACAT) screening stages, timelines, and verification steps. '
            'Official Philippine National Police Academy notices and passers lists are published at '
            '<a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>.'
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
        '<section class="r-guide">'
        '<h2>How to Verify PRC Results and Register After Passing</h2>'
        '<p>Public passer lists published here are organized from official releases of the '
        'Professional Regulation Commission (PRC) to help you search names quickly. Individual subject ratings are '
        'never listed publicly — always verify your official rating and registration status directly at '
        '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> using your '
        'Notice of Admission (NOA) application number.</p>'
        '<ul>'
        '<li><strong>New passers:</strong> Read our <a href="/guides/prc-oath-taking-guide/">PRC Oath-Taking Guide (Face-to-Face vs. e-OATH)</a> '
        'and <a href="/guides/prc-leris-initial-registration/">PRC LERIS Initial Registration Guide</a> for exact documentary requirements.</li>'
        '<li><strong>Post-exam roadmap:</strong> Follow the <a href="/guides/post-exam-timeline-release-to-first-job/">Release Day to First Job Timeline</a> '
        'so you claim your PRC ID and clearances smoothly.</li>'
        '<li><strong>Upcoming examinees:</strong> Check <a href="/guides/prc-allowed-calculators/">PRC Allowed Calculators</a>, '
        '<a href="/guides/board-exam-day-checklist/">Exam-Day Checklist</a>, and <a href="/guides/how-board-passing-rates-work/">How Passing Rates Work</a>.</li>'
        '</ul>'
        '<p>Notice a suspicious link asking for your password or payment to view results? See our '
        '<a href="/guides/how-to-spot-fake-exam-result-links/">Fake Exam Result Link Safety Guide</a>.</p>'
        '</section>'
    ),
    "csc": (
        '<section class="r-guide">'
        '<h2>How to Verify CSC Eligibility and Check OCSERGS Ratings</h2>'
        '<p>Civil Service Commission (CSC) examinations establish eligibility for permanent '
        'career positions in Philippine government agencies. When results are released, official lists of passers '
        'are published per region and examination level (Professional and Subprofessional), typically requiring a '
        'passing rating of <strong>80.00%</strong> or higher.</p>'
        '<ul>'
        '<li><strong>Check your individual score:</strong> Use the official <strong>OCSERGS</strong> (Online Civil Service '
        'Examination Result Generation System) linked at <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>. '
        'Keep your <strong>Examinee Number</strong> handy because OCSERGS requires it to display your rating.</li>'
        '<li><strong>Claiming your Certificate of Eligibility (CoE):</strong> Coordinate with the CSC Regional Office '
        'covering your testing venue using the instructions published with your exam cycle advisory.</li>'
        '<li><strong>Board passers &amp; R.A. 1080:</strong> Already hold a PRC license or Bar admission? Check our '
        '<a href="/guides/prc-vs-csc-ra-1080-eligibility/">PRC vs. CSC Eligibility (R.A. 1080) Guide</a> before taking another civil service test.</li>'
        '<li><strong>Preparing for the next cycle:</strong> Read our full <a href="/guides/csc-exam-guide/">CSC Exam Guide (CSE-PPT, COMEX, and OCSERGS)</a> '
        'and practice with our <a href="/tools/csc-checker/">CSC Score Checker</a>.</li>'
        '</ul>'
        '<h3>Passing Score Rules &amp; Next-Step Tips</h3>'
        '<p>To pass the Career Service Examination (Professional or Subprofessional), an examinee must obtain an overall weighted rating '
        'of at least <strong>80.00%</strong> across all tested competencies: Verbal Ability, Analytical Ability (Professional) or Clerical Operations (Subprofessional), '
        'Numerical Reasoning, and General Information on the Philippine Constitution and Code of Conduct (R.A. 6713). Unlike certain licensure exams, '
        'CSC eligibility does not expire once earned. Always verify announcements directly on <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> '
        'and avoid unofficial pages asking for login details or payment. Browse more walkthroughs in <a href="/guides/">Exam Guides</a>.</p>'
        '</section>'
    ),
    "bar": (
        '<section class="r-guide">'
        '<h2>How Supreme Court Bar &amp; Shari&#39;ah Results Are Verified</h2>'
        '<p>The Philippine Bar Examinations and Shari&#39;ah Special Bar Examinations (SSBE) '
        'are administered directly by the Supreme Court through the Office of the Bar Confidant (OBC). Official Bar '
        'Bulletins, syllabi, roll numbers, and complete passer lists are released exclusively through '
        '<a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>.</p>'
        '<ul>'
        '<li><strong>Core Tested Bar Subjects:</strong> Coverage follows Supreme Court syllabi across Political and Public International Law, Commercial and Taxation Laws, Civil Law, Labor Law and Social Legislation, Criminal Law, and Remedial Law with Legal and Judicial Ethics.</li>'
        '<li><strong>2026 Bar Examinations:</strong> Official results are scheduled for release on <strong>January 8, 2027</strong>. '
        '(For context, the 2025 Bar recorded 5,594 passers out of 11,420 examinees — 48.98%.)</li>'
        '<li><strong>Shari&#39;ah Special Bar (SSBE):</strong> Covers four specialized Islamic legal subjects including '
        'Jurisprudence (<em>Fiqh</em>), Family Relations, Succession, and Shari&#39;ah Court Procedure. The 2026 SSBE recorded '
        '235 passers out of 796 examinees (29.52%).</li>'
        '<li><strong>After passing:</strong> Successful candidates follow official Bar Bulletins for clearances, oath-taking, '
        'and signing the Roll of Attorneys.</li>'
        '</ul>'
        '<h3>Digitalized Exam Format &amp; Verification</h3>'
        '<p>Recent Philippine Bar Examinations are conducted digitally over three non-consecutive days across designated Local Testing Centers nationwide. '
        'Candidates should track official notices exclusively on <a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">sc.judiciary.gov.ph</a> '
        'and never share BARISTA login credentials on unofficial sites. Read our complete <a href="/guides/bar-and-shariah-exam-guide/">Supreme Court Bar &amp; Shari&#39;ah Exam Guide</a> '
        'and <a href="/guides/free-official-syllabi-and-review-references/">Official Syllabi &amp; Open Reference Guide</a> '
        'for exam structure, BARISTA tips, and official verification steps.</p>'
        '</section>'
    ),
    "dost": (
        '<section class="r-guide">'
        '<h2>About DOST-SEI Scholarship Qualifiers &amp; Post-Release Steps</h2>'
        '<p>The Department of Science and Technology – Science Education Institute (DOST-SEI) '
        'awards nationwide scholarships for priority college degrees in Science, Technology, Engineering, and Mathematics (STEM). '
        'Official qualifier lists, program guidelines, and regional orientation notices are published directly at '
        '<a href="https://sei.dost.gov.ph/" rel="noopener" target="_blank">sei.dost.gov.ph</a> and '
        '<a href="https://www.science-scholarships.ph/" rel="noopener" target="_blank">science-scholarships.ph</a>.</p>'
        '<ul>'
        '<li><strong>Undergraduate Scholarships (RA 7687 &amp; Merit):</strong> Open to graduating Grade 12 / senior high school students '
        'who meet household socioeconomic guidelines (RA 7687) or top academic merit rankings regardless of family income (Merit).</li>'
        '<li><strong>Priority Degree Programs Covered:</strong> Eligible tracks span pure and applied sciences, mathematics, engineering disciplines, agricultural and environmental sciences, computer science, and science education programs accredited by CHED or state universities.</li>'
        '<li><strong>Junior Level Science Scholarship (JLSS):</strong> For incoming third-year college students enrolled in '
        'approved STEM programs under RA 7687, Merit, and RA 10612 (which includes a post-graduation science/math teaching track).</li>'
        '<li><strong>Verification &amp; Potential Qualifiers:</strong> Examinees whose names appear with a reminder to resubmit '
        'missing birth certificates, income proof, or school grades should coordinate promptly with their DOST Regional Office before deadlines expire.</li>'
        '<li><strong>After qualifying:</strong> Watch for regional orientation schedules, Scholarship Agreement (SA) signing, '
        'and enrollment requirements covering accredited universities and priority courses.</li>'
        '</ul>'
        '<h3>Helpful Resources for STEM Examinees</h3>'
        '<p>Scholarship benefits typically include tuition subsidies within prescribed limits, monthly living allowances, '
        'annual book allowances, and thesis grants throughout completion of the approved degree program, paired with corresponding '
        'post-graduation service obligations inside the Philippines. Read our complete <a href="/guides/dost-sei-scholarship-guide/">DOST-SEI Scholarship Guide</a> '
        'for coverage across logical reasoning, language, science, and mathematics, review our <a href="/study-tips/">Study Tips</a>, '
        'or search free open-access STEM textbooks in our <a href="/books/">Academic Book Search</a>.</p>'
        '</section>'
    ),
    "pnpa": (
        '<section class="r-guide">'
        '<h2>About PNPA Cadetship (PNPACAT) Results &amp; Screening Stages</h2>'
        '<p>The Philippine National Police Academy (PNPA) trains future commissioned officers '
        'for the Philippine National Police (PNP), Bureau of Fire Protection (BFP), and Bureau of Jail Management and Penology (BJMP) '
        'under a full government scholarship leading to a Bachelor of Science in Public Safety (BSPS) degree. Official announcements, '
        'result folders, and admission notices are issued exclusively at '
        '<a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>.</p>'
        '<ul>'
        '<li><strong>Stage 1 written pass is the first gate:</strong> Passing the written PNPACAT qualifies candidates to advance '
        'through further screening stages—including Psychological and Psychiatric Examination (PPE), Medical and Dental Evaluation, '
        'the Physical Agility Test (PAT), and final panel interviews.</li>'
        '<li><strong>Prepare official documents early:</strong> Gather your PSA birth certificate, transcript or Form 137/138, '
        'clearances, valid government ID, and medical baseline checks well before your assigned regional screening date.</li>'
        '<li><strong>Protect your personal records:</strong> Always access publicly shared academy result folders solely through links '
        'verified on <a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a> and beware of third-party pages charging fees for review clearances.</li>'
        '</ul>'
        '<h3>Preparation &amp; Reference Guides</h3>'
        '<p>Successfully admitted cadets enter a four-year residential leadership program at Camp General Mariano N. Castaneda in Silang, Cavite, '
        'with full government tuition coverage and cadet allowances. Upon graduation, commissionees choose among service tracks in the PNP, BFP, or BJMP. '
        'Read our <a href="/guides/pnpa-cadetship-exam-guide/">PNPA Cadetship Exam Guide</a> for complete age, height, citizenship, '
        'and written coverage rules, check <a href="/guides/csc-exam-guide/">Civil Service Exam Tips</a> for aptitude drills, '
        'or explore <a href="/guides/how-to-spot-fake-exam-result-links/">Fake Link Safety Tips</a>.</p>'
        '</section>'
    ),
}


def results_index(head, FOOT, exams, agency="prc", force_noindex=False, status=None):
    key = agency if agency in AGENCY_META else "prc"
    info = AGENCY_META[key]
    org = info["org"]
    path = info["path"]
    want = info["source_org"]
    filtered = [d for d in exams if (d["meta"].get("source_org") or "PRC").upper() == want]
    if filtered:
        top = filtered[0]["meta"]
        top_stat = _stat(top) or _date_label(top)
        spot = (
            '<div class="spot-banner">'
            '<p class="spot-eye">Latest Release</p>'
            f'<h2>{E(top["exam"])}</h2>'
            f'<p class="spot-sub">{E(top["month"])} {E(str(top["year"]))} &middot; {E(top_stat)}</p>'
            f'<a class="btn" href="/results/{E(top["slug"])}/">View Passers &amp; Stats &rarr;</a>'
            '</div>'
        )
        inner = spot + '<div class="grid">' + "".join(
            tile("list",
                 f'{d["meta"]["exam"]} · {d["meta"]["month"]} {d["meta"]["year"]}',
                 f'{_date_label(d["meta"])}. {_excerpt(d["meta"])}',
                 "View results", f'/results/{d["meta"]["slug"]}/')
            for d in filtered) + "</div>"
    else:
        signage = ""
        upcoming_list_html = ""
        if key == "prc" and isinstance(status, dict):
            from upcoming import next_upcoming
            next_items = next_upcoming(status, limit=4)
            if next_items:
                nx = next_items[0]
                nx_period = " ".join(x for x in [nx.get("month", ""), nx.get("year", "")] if x)
                nx_date = nx.get("release_text") or nx.get("release_date") or ""
                signage = (
                    '<div class="spot-banner" id="next-release-sign">'
                    '<p class="spot-eye">Next Expected PRC Release</p>'
                    f'<h2>{E(nx.get("exam", ""))}</h2>'
                    f'<p class="spot-sub">Expected release: <strong>{E(nx_date)}</strong>'
                    + (f' &middot; {E(nx_period)}' if nx_period else '')
                    + '</p>'
                    '<a class="btn" href="/upcoming/">View Upcoming Schedule &rarr;</a>'
                    '</div>'
                )
                upcoming_rows = []
                for u in next_items:
                    up_period = " ".join(x for x in [u.get("month", ""), u.get("year", "")] if x)
                    up_label = u.get("exam", "") + (f" ({up_period})" if up_period else "")
                    up_date = u.get("release_text") or u.get("release_date") or ""
                    upcoming_rows.append(
                        f'<li><strong>{E(up_label)}</strong> &mdash; expected {E(up_date)}</li>'
                    )
                upcoming_list_html = (
                    '<h3 style="font-size:1.05rem;margin:18px 0 6px;">Upcoming Target Release Dates</h3>'
                    '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.65;color:var(--text);">'
                    + "".join(upcoming_rows)
                    + '</ul>'
                    '<p class="mu" style="font-size:13.5px;margin:0 0 12px;">Target dates are based on official PRC schedules '
                    'and may shift slightly after Commission deliberation. '
                    '<a href="/upcoming/">See full schedule &amp; calendar reminders &rarr;</a></p>'
                )
        bhtml = ""
        if info["bullets"]:
            bhtml = (
                f'<h3 style="font-size:1.05rem;margin:18px 0 6px;">What {E(org)} Results Cover</h3>'
                '<ul style="margin:0 0 12px;padding-left:20px;line-height:1.65;color:var(--text);">'
                + "".join(f"<li>{b}</li>" for b in info["bullets"])
                + "</ul>"
            )
        card_title = "Official Results Appear Here Automatically" if signage else info["empty_title"]
        card_body = (
            'When PRC publishes a new official List of Passers, it appears here automatically. '
            'Check <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> '
            'for official ratings and announcements, or browse the <a href="/upcoming/">Upcoming Releases</a> tracker.'
            if signage else info["empty_body"]
        )
        inner = (
            signage
            + '<div class="card" style="text-align:left;max-width:720px;margin:16px auto;">'
            f'<h2 style="margin-top:0;">{card_title}</h2>'
            f'<p class="mu" style="line-height:1.65;">{card_body}</p>'
            + upcoming_list_html
            + bhtml
            + '<p class="mu" style="margin-bottom:0;line-height:1.6;">Explore our '
              '<a href="/study-tips/">Study Tips</a> or search free references in the '
              '<a href="/books/">Academic Book Search</a> while tracking upcoming announcements.</p>'
            '</div>'
        )
    inner += AGENCY_GUIDES.get(key, "")
    return shell(head, FOOT, f'{info["title"]} – PH Exam Result',
                 f'Recent {org} examination results, official verification links, and passers lists.', path,
                 "", info["title"], "Recent releases and official verification resources.", inner,
                 GUIDE_CARD_CSS, main_page=True, subnav=results_subnav(key), noindex=(not filtered or force_noindex))


def _exam_facts_html(m):
    """Render Official Exam Details from watcher-extracted meta fields (empty on older exams)."""
    items = []
    centers = [str(c).strip() for c in (m.get("testing_centers") or []) if str(c).strip()]
    if centers:
        items.append(f'<li><strong>Testing Centers:</strong> {E(", ".join(centers))}</li>')
    exam_dates = str(m.get("exam_dates") or "").strip()
    if exam_dates:
        items.append(f'<li><strong>Exam Dates:</strong> {E(exam_dates)}</li>')
    bm = m.get("board_members")
    if isinstance(bm, dict):
        parts = []
        chair = str(bm.get("chair") or "").strip()
        members = [str(x).strip() for x in (bm.get("members") or []) if str(x).strip()]
        if chair:
            parts.append(f"{E(chair)} (Chair)")
        if members:
            parts.append(E(", ".join(members)) + (" (Members)" if len(members) > 1 else " (Member)"))
        raw = str(bm.get("raw") or "").strip()
        board_txt = "; ".join(parts) if parts else E(raw)
        if board_txt:
            items.append(f'<li><strong>Board of Examiners:</strong> {board_txt}</li>')
    reg_txt = str(m.get("registration_start_text") or m.get("registration_start") or "").strip()
    if reg_txt:
        items.append(f'<li><strong>Online Registration Opens:</strong> {E(reg_txt)}</li>')
    pdf_url = str(m.get("program_pdf_url") or "").strip()
    if pdf_url.startswith(("https://", "http://")):
        items.append(f'<li><strong>Official Exam Program:</strong> <a href="{E(pdf_url)}" rel="nofollow noopener" target="_blank">Download PRC Program (PDF)</a></li>')
    if not items:
        return ""
    return '<h3>Official Exam Details</h3><ul>' + "".join(items) + '</ul>'


_MONTH_ORD = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


def _surname_of(row):
    if not isinstance(row, (list, tuple)) or len(row) < 2:
        return ""
    raw = str(row[1] or "").strip().upper()
    if not raw or "NOT READABLE" in raw:
        return ""
    sur = raw.split(",", 1)[0].strip()
    return sur if sur and any(ch.isalpha() for ch in sur) else ""


def _passer_roll_insights_html(d):
    # Build unique, exam-specific A-Z counts and top recurring surnames directly from passers[].
    rows = d.get("passers") or []
    m = d["meta"]
    surnames = [s for s in (_surname_of(r) for r in rows) if s]
    total = len(surnames)
    if total < 10:
        return ""
    letters = Counter()
    sur_counts = Counter()
    for s in surnames:
        first = next((ch for ch in s if "A" <= ch <= "Z"), "")
        if first:
            letters[first] += 1
        sur_counts[s] += 1
    unique_count = len(sur_counts)
    top_letter, top_letter_n = letters.most_common(1)[0] if letters else ("", 0)
    top_letter_pct = (top_letter_n / total * 100) if total else 0.0
    covered_letters = sum(1 for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if letters[ch] > 0)

    intro = (
        f'<p>Across <strong>{total:,}</strong> listed passers in the '
        f'<strong>{E(m["month"])} {E(str(m["year"]))} {E(m["exam"])}</strong> roster, '
        f'there are <strong>{unique_count:,}</strong> distinct surnames spanning '
        f'<strong>{covered_letters}</strong> of 26 letters. '
        f'The most frequent starting letter is <strong>{E(top_letter)}</strong> '
        f'({top_letter_n:,} passers, {top_letter_pct:.1f}% of the roll).</p>'
    )
    az_tiles = "".join(
        f'<div><b>{letters[ch]:,}</b>{ch}</div>'
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    )
    az_html = f'<h4>A–Z Passer Count Breakdown</h4><div class="rg-az" aria-label="Passer count by starting letter">{az_tiles}</div>'

    top_rep = [(name, cnt) for name, cnt in sur_counts.most_common(10) if cnt > 1]
    top_html = ""
    if len(top_rep) >= 3:
        top_sum = sum(cnt for _, cnt in top_rep)
        top_pct = top_sum / total * 100
        trs = "".join(
            f'<tr><td class="num">{idx}</td><td>{E(name)}</td><td class="num">{cnt:,}</td><td class="num">{cnt / total * 100:.2f}%</td></tr>'
            for idx, (name, cnt) in enumerate(top_rep, 1)
        )
        top_html = (
            f'<h4>Most Common Surnames in This Release</h4>'
            f'<p>The top {len(top_rep)} recurring surnames account for <strong>{top_sum:,}</strong> passers ({top_pct:.1f}% of this release).</p>'
            f'<div class="rg-tw"><table class="rg-t">'
            f'<thead><tr><th class="num">#</th><th>Surname</th><th class="num">Passers</th><th class="num">Share</th></tr></thead>'
            f'<tbody>{trs}</tbody></table></div>'
        )
    return '<h3>Passer Roll Insights</h3>' + intro + az_html + top_html


def _exam_sort_key(meta):
    yr = int(meta.get("year") or 0) if str(meta.get("year") or "").isdigit() else 0
    mo_txt = str(meta.get("month") or "").lower()
    mo = max((v for k, v in _MONTH_ORD.items() if k in mo_txt), default=0)
    return (yr, mo, str(meta.get("slug") or ""))


def _previous_exams_html(m, all_exams):
    # Build a truthful historical comparison table using matching exams from data/*.json only.
    exam_name = str(m.get("exam") or "").strip().lower()
    org = (m.get("source_org") or "PRC").upper()
    if not exam_name:
        return ""
    matches = []
    seen_slugs = set()
    for d in (all_exams or []):
        om = d.get("meta") or {}
        if (om.get("source_org") or "PRC").upper() != org:
            continue
        if str(om.get("exam") or "").strip().lower() != exam_name:
            continue
        sl = om.get("slug")
        if sl and sl not in seen_slugs:
            seen_slugs.add(sl)
            matches.append(om)
    if m.get("slug") not in seen_slugs:
        matches.append(m)
    matches.sort(key=_exam_sort_key, reverse=True)

    if len(matches) < 2:
        return (
            '<h3>Previous Examinations Archive</h3>'
            f'<p>This <strong>{E(m["month"])} {E(str(m["year"]))} {E(m["exam"])}</strong> release is currently the '
            'only sitting saved in the PH Exam Result archive for this board. Future sittings will be appended here '
            'automatically so examinees can compare examinee turnout and passing rates side by side.</p>'
        )

    rows_html = []
    for i, om in enumerate(matches):
        p = om.get("passed")
        t = om.get("examinees")
        rate = (p / t * 100) if (p and t) else None
        delta_txt = "—"
        if rate is not None and i + 1 < len(matches):
            pm = matches[i + 1]
            pp, pt = pm.get("passed"), pm.get("examinees")
            if pp and pt:
                diff = rate - (pp / pt * 100)
                delta_txt = f"{diff:+.2f} pts"
        lbl = f'{E(str(om.get("month") or ""))} {E(str(om.get("year") or ""))}'
        if om.get("slug") == m.get("slug"):
            lbl = f'<strong>{lbl}</strong> (current)'
        else:
            lbl = f'<a href="/results/{E(om["slug"])}/">{lbl}</a>'
        rows_html.append(
            f'<tr><td>{lbl}</td>'
            f'<td class="num">{f"{t:,}" if t else "—"}</td>'
            f'<td class="num">{f"{p:,}" if p else "—"}</td>'
            f'<td class="num">{f"{rate:.2f}%" if rate is not None else "—"}</td>'
            f'<td class="num">{delta_txt}</td></tr>'
        )
    return (
        '<h3>Previous Examinations Comparison</h3>'
        '<p>Compare recorded sittings for this examination tracked in the PH Exam Result archive (official counts only):</p>'
        '<div class="rg-tw"><table class="rg-t">'
        '<thead><tr><th>Sitting</th><th class="num">Examinees</th><th class="num">Passers</th><th class="num">Passing Rate</th><th class="num">Change</th></tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table></div>'
    )


def _post_release_sections_html(m, org, verify_portal_html):
    # Concise, accurate, agency-aware post-release reference sections (no fabricated dates).
    if org == "CSC":
        return (
            '<h3>How to Verify Your CSC Rating &amp; Claim Eligibility</h3>'
            '<p>Individual ratings for Civil Service examinations are checked strictly through '
            f'{verify_portal_html} using your Examinee Number and test details. Review our '
            '<a href="/guides/csc-exam-guide/">CSC Exam &amp; OCSERGS Guide</a> for Certificate of Eligibility (CoE) '
            'claim requirements, regional appointment rules, and valid ID reminders.</p>'
            '<h3>Disclaimer &amp; Official Contact</h3>'
            '<p>PH Exam Result is an independent educational reference maintained by Abih M. and is not affiliated with '
            'the Civil Service Commission. Always confirm official announcements, rating verifications, and filing deadlines '
            'directly on <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.</p>'
        )
    if org == "SC-BAR":
        return (
            '<h3>Clearance, Oath-Taking &amp; Signing of the Roll</h3>'
            '<p>New Bar passers should monitor official Supreme Court Bar Bulletins on '
            f'{verify_portal_html} for clearance deadlines, oathtaking venue instructions, and Signing of the Roll '
            'requirements. Read our <a href="/guides/bar-and-shariah-exam-guide/">Bar &amp; Shari&#39;ah Exam Guide</a> '
            'for general post-release reminders.</p>'
            '<h3>Disclaimer &amp; Official Contact</h3>'
            '<p>PH Exam Result is an independent educational reference maintained by Abih M. and is not affiliated with '
            'the Supreme Court of the Philippines. Confirm all official notices directly through '
            '<a href="https://sc.judiciary.gov.ph" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>.</p>'
        )
    if org in ("DOST", "PNPA"):
        return (
            '<h3>Official Verification &amp; Next Steps</h3>'
            f'<p>Confirm qualifiers, notices, and next-step schedules strictly via {verify_portal_html}. '
            'PH Exam Result is an independent reference maintained by Abih M. and is not affiliated with '
            f'{E(org)}.</p>'
        )

    reg_txt = str(m.get("registration_start_text") or m.get("registration_start") or "").strip()
    reg_lead = (
        f'<p>According to the official PRC release announcement, online registration for the issuance of the '
        f'Professional Identification Card (PIC) and Certificate of Registration opens on <strong>{E(reg_txt)}</strong>.</p>'
        if reg_txt else
        '<p>Check the official PRC release announcement for the exact opening date of online initial registration '
        'for the issuance of your Professional Identification Card (PIC) and Certificate of Registration.</p>'
    )
    return (
        '<h3>Schedule of Initial Registration &amp; LERIS Checklist</h3>'
        + reg_lead +
        '<p>Register online through the PRC LERIS portal (<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a>), '
        'select your preferred PRC Regional Office and appointment slot, and prepare the standard documentary requirements '
        '(always verify your branch checklist before your appointment):</p>'
        '<ul>'
        '<li>Downloaded and signed <strong>Oath Form</strong> from your LERIS account</li>'
        '<li><strong>Notice of Admission (NOA)</strong> for identification verification</li>'
        '<li>Recent <strong>passport-size ID photos</strong> on a white background with complete name tag</li>'
        '<li><strong>Metered documentary stamps</strong> (available at most PRC offices)</li>'
        '<li>Valid government-issued ID and current Community Tax Certificate (Cedula), if requested by your branch</li>'
        '</ul>'
        '<p>For step-by-step screenshots and fee reminders, read our '
        '<a href="/guides/prc-leris-initial-registration/">PRC LERIS Initial Registration Guide</a>.</p>'
        '<h3>Verification of Rating</h3>'
        f'<p>Individual subject ratings are usually posted on the PRC online verification portal ({verify_portal_html}) '
        'a few working days after the official release. Enter your exam name, exam date, application number, full name, '
        'and birthdate exactly as printed on your Notice of Admission. Never share your NOA number on unverified websites '
        'or social media groups — read our <a href="/guides/how-to-spot-fake-exam-result-links/">Fake Link Safety Guide</a> '
        'and <a href="/guides/how-to-read-prc-rating-sheet/">PRC Rating Sheet Guide</a>.</p>'
        '<h3>Oath-Taking Ceremonies</h3>'
        '<p>Successful examinees who wish to attend either a face-to-face or online (e-OATH) ceremony must register '
        'through <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> before the '
        'published cutoff date for their session. Venue dates, ticket rules, and formal attire notices are released separately '
        'by the concerned Professional Regulatory Board. See our '
        '<a href="/guides/prc-oath-taking-guide/">PRC Oath-Taking Guide</a> for preparation tips.</p>'
        '<h3>Official PRC Contact &amp; Disclaimer</h3>'
        '<p>For official licensing inquiries, name corrections, or scheduling questions, visit '
        '<a href="https://www.prc.gov.ph" rel="noopener" target="_blank">prc.gov.ph</a> or contact the PRC Licensure '
        'Division through the official directory on PRC&#39;s website. PH Exam Result is an independent educational resource '
        'maintained by Abih M. and is not affiliated with or endorsed by the Professional Regulation Commission. '
        'Always verify names, scores, and deadlines directly against the official signed Commission notice.</p>'
    )


def release_hub(head, FOOT, d, force_noindex=False, all_exams=None):
    m = d["meta"]
    slug = m["slug"]
    exam = m["exam"]
    month = m["month"]
    year = m["year"]
    org = m.get("source_org") or "PRC"
    is_csc = org == "CSC"
    topn = m.get("topnotchers") or []
    schools = m.get("schools") or []
    has_topn = bool(topn or m.get("topnotchers_scans"))
    has_schools = bool(schools or m.get("schools_scans"))
    archived = bool(m.get("scans_archived"))
    verify_host = {
        "CSC": "csc.gov.ph",
        "SC-BAR": "sc.judiciary.gov.ph",
        "DOST": "sei.dost.gov.ph",
        "PNPA": "pnpa.edu.ph",
    }.get(org, "prc.gov.ph")
    verify_portal_html = {
        "CSC": '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> for OCSERGS',
        "SC-BAR": '<a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>',
        "DOST": '<a href="https://sei.dost.gov.ph/" rel="noopener" target="_blank">sei.dost.gov.ph</a>',
        "PNPA": '<a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>',
    }.get(org, '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> for PRC LERIS')
    missing_lbl = f"Official PDF scans archived — verify at {verify_host}" if archived else "Not released for this board"
    extra_cards = "" if is_csc else (
        (tile("star", "Topnotchers", f"{len(topn)} ranked" if topn else "Official scans available",
              "Open", f"/results/{slug}/topnotchers/") if has_topn
         else tile("star", "Topnotchers", missing_lbl))
        + (tile("school", "Performance of Schools", f"{len(schools)} schools" if schools else "Official scans available",
                "Open", f"/results/{slug}/schools/") if has_schools
           else tile("school", "Performance of Schools", missing_lbl))
    )
    cards = (
        '<div class="grid">'
        + tile("list", "List of Successful Examinees", f'{len(d["passers"]):,} names', "Open", f"/{slug}/")
        + extra_cards
        + "</div>")
    sub = f'{month} {year}.' + (f' {_stat(m)}.' if _has_stat(m) else "") + (f' {_date_label(m)}.' if _date_label(m) else "")

    passed = m.get("passed") or len(d["passers"])
    examinees = m.get("examinees")
    rel_title = m.get("title") or f"{month} {year} {exam} Examination Results"
    if passed and examinees:
        pct = passed / examinees * 100
        stats_line = (f'Out of <strong>{examinees:,}</strong> total examinees, <strong>{passed:,}</strong> '
                      f'successfully passed—reflecting a national passing percentage of <strong>{pct:.2f}%</strong>.')
    else:
        stats_line = (f'A total of <strong>{passed:,}</strong> successful examinees appear in the official '
                      f'release roster for <strong>{E(month)} {E(str(year))}</strong>.')
    brief = (
        '<section class="r-guide">'
        f'<h2>{E(exam)} ({E(month)} {E(str(year))}) Release Summary &amp; Next Steps</h2>'
        f'<p>Reference official announcement: <em>{E(rel_title)}</em>. {stats_line} '
        'Official rosters are organized alphabetically so you can search any surname cleanly on mobile or desktop '
        'and view official document pages while archived scans remain available.</p>'
        + _exam_facts_html(m)
        + _passer_roll_insights_html(d)
        + _previous_exams_html(m, all_exams)
        + _post_release_sections_html(m, org, verify_portal_html)
        + '<h3>Frequently Asked Questions for This Release</h3>'
        '<ul>'
        '<li><strong>Are individual subject ratings listed on this page?</strong> No. Official agencies do not publish examinee grades publicly; sign in to ' + verify_portal_html + ' using your NOA or Examinee Number.</li>'
        '<li><strong>How can I create a celebration graphic?</strong> Open the alphabetical <a href="/' + E(slug) + '/">List of Successful Examinees</a> to check your entry, or create a privacy-safe card in <a href="/tools/share-card/">Share Card Maker</a>.</li>'
        '</ul>'
        f'<p>Primary source: <a href="{E(m["source"])}" rel="nofollow noopener" target="_blank">Official {E(org)} announcement</a>. '
        'Need a spelling correction or entry removal? Visit <a href="/contact/">Contact Us</a>.</p>'
        '</section>'
    )
    inner = cards + brief + '<a class="btn" href="/results/">Back to Exam Results</a>'
    return shell(head, FOOT, f'{exam} Results · {month} {year} – PH Exam Result',
                 f'Complete passers list, passing rate, and post-exam verification steps for {exam} ({month} {year}).',
                 f"results/{slug}/", "RELEASE", exam, sub, inner, GUIDE_CARD_CSS, noindex=True)


GALLERY_CSS = """.scanlist{margin-top:12px}.scanlist figure{margin:0 0 14px;padding:6px;background:#2b2b2b;border-radius:8px}.scanlist img{width:100%;height:auto;display:block;background:#fff}"""


def _gallery(paths, alt):
    """Full-resolution page images, in order, one under another."""
    return f'<style>{GALLERY_CSS}</style><div class="scanlist">' + "".join(
        f'<figure><img src="{E(u)}" alt="{E(alt)}, page {i} of {len(paths)}" loading="lazy" decoding="async"></figure>'
        for i, u in enumerate(paths, 1)) + "</div>"


def topnotchers_page(head, FOOT, d, force_noindex=False):
    m = d["meta"]
    slug = m["slug"]
    exam = m["exam"]
    month = m["month"]
    year = m["year"]
    org = m.get("source_org") or "PRC"
    rows = m.get("topnotchers") or []
    scans = m.get("topnotchers_scans") or []
    has_schools = bool(m.get("schools") or m.get("schools_scans"))
    if scans:
        main_content = _gallery(scans, f"{exam} Topnotchers")
    else:
        trs = "".join(
            f'<tr><td>{E(str(r.get("rank", "")))}</td><td>{E(str(r.get("name", "")))}</td>'
            f'<td>{E(str(r.get("school", "")))}</td></tr>' for r in rows)
        main_content = ('<div class="tablecard"><table><thead><tr><th>Rank</th><th>Name</th><th>School</th></tr></thead>'
                        f'<tbody>{trs}</tbody></table></div>')
    passed = m.get("passed")
    examinees = m.get("examinees")
    stat_txt = f" Out of {examinees:,} examinees, {passed:,} passed ({passed/examinees*100:.2f}%)." if (passed and examinees) else ""
    brief = (
        '<section class="r-guide">'
        f'<h2>How {E(exam)} Topnotchers &amp; Highest Places Are Ranked</h2>'
        f'<p>The list above presents the official examinees who garnered the highest weighted general averages in the '
        f'<strong>{E(month)} {E(str(year))} {E(exam)}</strong> examination.{stat_txt} '
        'Under Professional Regulation Commission (PRC) board rules, top places (typically Top 1 through Top 10) '
        'are ranked based on the official weighted average computed across all subjects prescribed by the Board&#39;s Examination Program.</p>'
        '<ul>'
        '<li><strong>Tied Rankings:</strong> When two or more examinees earn identical weighted percentages to the hundredth of a decimal point, they share the same rank in the official resolution.</li>'
        '<li><strong>Minimum General Average:</strong> Even among top ranks, examinees must satisfy all subject-floor passing thresholds required by their specific professional regulatory law.</li>'
        '<li><strong>Verifying Institutional Honors:</strong> Universities, review centers, and alumni associations use official Highest Places notices to award academic commendations, scholarships, or institutional incentives—always verify spellings and ranks directly against the signed Commission announcement.</li>'
        '<li><strong>Inspecting Your Own Rating:</strong> Examinees looking for their own percentile and subject grades can view them exclusively via '
        '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> using their Notice of Admission (NOA).</li>'
        '</ul>'
        '<h3>Post-Release Steps &amp; Related Resources</h3>'
        '<p>Both topnotchers and passers complete the same initial registration workflow through PRC LERIS: attend your oath-taking ceremony (face-to-face or e-OATH as scheduled), prepare documentary stamps and valid IDs, and book an appointment to claim your Professional Identification Card (PIC) and Certificate of Registration.</p>'
        f'<p>Check the full <a href="/{E(slug)}/">alphabetical List of Passers</a>, review <a href="/guides/how-board-passing-rates-work/">How Board Exam Passing Rates Work</a>, '
        'read our <a href="/guides/prc-leris-initial-registration/">PRC LERIS Registration Guide</a> and <a href="/guides/prc-oath-taking-guide/">Oath-Taking Guide</a>, '
        'read <a href="/guides/how-to-read-prc-rating-sheet/">How to Read Your PRC Rating Sheet</a>, or test weighted percentages in the '
        '<a href="/tools/rating-calculator/">Board Exam Rating Calculator</a>. '
        f'Official reference: <a href="{E(m["source"])}" rel="nofollow noopener" target="_blank">Official {E(org)} announcement</a>.</p>'
        '</section>'
    )
    inner = main_content + brief + f'<a class="btn" href="/results/{slug}/">Back to {E(exam)} Hub</a>'
    return shell(head, FOOT, f'Topnotchers · {exam} {month} {year} – PH Exam Result',
                 f'Official topnotchers and highest-ranking examinees for {exam}, {month} {year}.',
                 f"results/{slug}/topnotchers/", "TOPNOTCHERS", "Topnotchers", f'{exam}, {month} {year}',
                 inner, TABLE_CSS + GUIDE_CARD_CSS,
                 subnav=exam_subnav(slug, "topnotchers", has_topn=True, has_schools=has_schools),
                 noindex=(bool(scans and not rows) or force_noindex))


def schools_page(head, FOOT, d, force_noindex=False):
    m = d["meta"]
    slug = m["slug"]
    exam = m["exam"]
    month = m["month"]
    year = m["year"]
    org = m.get("source_org") or "PRC"
    rows = m.get("schools") or []
    scans = m.get("schools_scans") or []
    has_topn = bool(m.get("topnotchers") or m.get("topnotchers_scans"))
    if scans:
        main_content = _gallery(scans, f"{exam} Performance of Schools")
    else:
        trs = "".join(
            f'<tr><td>{E(str(r.get("school", "")))}</td><td>{E(str(r.get("takers", "")))}</td>'
            f'<td>{E(str(r.get("passers", "")))}</td><td>{E(str(r.get("rate", "")))}</td></tr>' for r in rows)
        main_content = ('<div class="tablecard"><table><thead><tr><th>School</th><th>Examinees</th>'
                        '<th>Passers</th><th>Passing rate</th></tr></thead>'
                        f'<tbody>{trs}</tbody></table></div>')

    passed = m.get("passed")
    examinees = m.get("examinees")
    stat_txt = f" Overall national passing rate stood at {passed/examinees*100:.2f}% ({passed:,} passers out of {examinees:,} examinees)." if (passed and examinees) else ""
    brief = (
        '<section class="r-guide">'
        f'<h2>Understanding {E(exam)} Performance of Schools</h2>'
        f'<p>The Performance of Schools report for the <strong>{E(month)} {E(str(year))} {E(exam)}</strong> examination '
        f'tracks institutional passing percentages across participating Philippine colleges and universities.{stat_txt}</p>'
        '<ul>'
        '<li><strong>Top Performing Schools Criteria:</strong> Under standard Commission resolutions, an institution is formally recognized as a Top Performing School '
        'when it fields the minimum examinee threshold set for that profession (commonly 50 or more examinees, or smaller thresholds for specialized boards) and achieves an overall passing percentage of <strong>80.00% or higher</strong>.</li>'
        '<li><strong>First-Timers vs. Repeaters:</strong> Official PRC tables break down first-time examinees separately from repeaters and overall performance. Comparing a school&#39;s first-timer passing rate against the national rate gives prospective students a clearer view of curriculum readiness.</li>'
        '<li><strong>Why Sample Size Varies Across Colleges:</strong> Smaller graduating cohorts with 10 to 25 examinees may hit 100% passing rates yet not meet the minimum taker count (often 50 or more examinees) required by board resolutions for formal Top Performing School ranking.</li>'
        '<li><strong>Independent Verification:</strong> Full institutional counts and official resolutions remain published on <a href="https://www.prc.gov.ph" rel="noopener" target="_blank">prc.gov.ph</a>.</li>'
        '</ul>'
        '<h3>How Future Reviewees Should Interpret School Data</h3>'
        '<p>When choosing a review timeline or evaluating school readiness, combine institutional performance data with official subject syllabi. Consistent strong passing rates reflect curriculum alignment and mock-board discipline, while individual success still hinges on mastering every weighted board subject above the minimum subject floor.</p>'
        '<h3>Helpful Guides for Examinees &amp; Future Takers</h3>'
        f'<p>Search the <a href="/{E(slug)}/">full alphabetical List of Passers</a>, read our <a href="/guides/prc-leris-initial-registration/">PRC LERIS Registration Guide</a>, '
        'explore <a href="/guides/licensure-first-timer-vs-repeater-strategy/">First-Timer vs. Repeater Passing Trends</a>, '
        'understand <a href="/guides/how-board-passing-rates-work/">How Board Passing Rates Work</a>, or browse free academic references in the '
        '<a href="/books/">Academic Book Search</a>. Official reference: '
        f'<a href="{E(m["source"])}" rel="nofollow noopener" target="_blank">Official {E(org)} announcement</a>.</p>'
        '</section>'
    )
    inner = main_content + brief + f'<a class="btn" href="/results/{slug}/">Back to {E(exam)} Hub</a>'
    return shell(head, FOOT, f'Performance of Schools · {exam} {month} {year} – PH Exam Result',
                 f'School performance breakdown and institutional passing rates for {exam}, {month} {year}.',
                 f"results/{slug}/schools/", "PERFORMANCE", "Performance of Schools", f'{exam}, {month} {year}',
                 inner, TABLE_CSS + GUIDE_CARD_CSS,
                 subnav=exam_subnav(slug, "schools", has_topn=has_topn, has_schools=True),
                 noindex=(bool(scans and not rows) or force_noindex))


def exam_results_pages(head, FOOT, d, force_noindex=False, all_exams=None):
    """Returns {relative path: html} for one release: hub, plus populated topnotchers / schools."""
    m = d["meta"]
    slug = m["slug"]
    out = {f"results/{slug}/index.html": release_hub(head, FOOT, d, force_noindex=force_noindex, all_exams=all_exams)}
    if m.get("topnotchers") or m.get("topnotchers_scans"):
        out[f"results/{slug}/topnotchers/index.html"] = topnotchers_page(head, FOOT, d, force_noindex=force_noindex)
    if m.get("schools") or m.get("schools_scans"):
        out[f"results/{slug}/schools/index.html"] = schools_page(head, FOOT, d, force_noindex=force_noindex)
    return out
