"""Shared layout (shell, subnavs, tiles) and content pages: Home, About, Mission, Privacy Policy, Terms, Disclaimer, Legal Hub, Contact, 404."""

import html
from datetime import datetime

E = html.escape

ICON = {
    "cap": '<path d="M12 4L3 8.5l9 4.5 9-4.5-9-4.5z"/><path d="M7 10.5v5c0 1.8 2.2 3 5 3s5-1.2 5-3v-5"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "shield": '<path d="M12 3l8 3v5c0 5-3.4 9.2-8 10-4.6-.8-8-5-8-10V6l8-3z"/>',
    "headset": '<path d="M4 13v-1a8 8 0 0 1 16 0v1"/><rect x="2" y="13" width="4" height="6" rx="1"/><rect x="18" y="13" width="4" height="6" rx="1"/><path d="M20 19v1a2 2 0 0 1-2 2h-4"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    "star": '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
    "school": '<path d="M3 10l9-5 9 5-9 5z"/><path d="M7 12v5c0 1 2.2 2.5 5 2.5s5-1.5 5-2.5v-5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "gov": '<path d="M3 21h18M3 10h18M5 6l7-3 7 3M4 10v11M20 10v11M8 14v4M12 14v4M16 14v4"/>',
    "scale": '<path d="M12 3v18M5 7h14M6 7l-3 6h6l-3-6zm12 0l-3 6h6l-3-6zM8 21h8"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>',
    "badge": '<path d="M12 2l3 6 6 .9-4.5 4.3 1 6.3L12 16.5 6.5 19.5l1-6.3L3 8.9 9 8z"/>',
    "flask": '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/><path d="M8 15h8"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "calc": '<rect x="5" y="3" width="14" height="18" rx="2"/><rect x="8" y="6" width="8" height="4" rx="1"/><path d="M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01M16 18h.01"/>',
    "check": '<path d="M20 6L9 17l-5-5"/>',
    "doc": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h6"/>',
    "spark": '<path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"/>',
}


def _icon(name):
    return (f'<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[name]}</svg></span>')


def _fb(CFG):
    url = CFG.get("facebook_url")
    return f'<a href="{E(url)}" rel="noopener" target="_blank">the PH Exam Result Facebook Page</a>' if url else "the PH Exam Result Facebook Page"


LANDING_CSS = """.lp{text-align:center;font-family:"Sofia Sans",system-ui,-apple-system,"Segoe UI",sans-serif}.hero{background:linear-gradient(135deg,#091936 0%,#02344d 100%);color:#fff;border-radius:26px;padding:30px 18px 24px;margin:6px 0 22px;box-shadow:0 22px 46px -14px rgba(9,25,54,.30)}.hero .eyebrow{display:inline-block;color:var(--cyan,#a6e5ff);background:rgba(255,255,255,.11);border:1px solid rgba(166,229,255,.26);font:700 11.5px/1.2 "Sofia Sans",sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:6px 13px;border-radius:999px;margin:0 0 12px}.eyebrow{display:inline-block;color:var(--pri,#02344d);background:rgba(2,52,77,.09);font:700 11.5px/1.2 "Sofia Sans",sans-serif;letter-spacing:.10em;text-transform:uppercase;padding:6px 13px;border-radius:999px;margin:0 0 12px}.lp h1{font-family:"Sofia Sans Condensed",system-ui,sans-serif;font-weight:800;margin:4px 0 10px;font-size:clamp(2rem,7.2vw,3rem);line-height:1.06;letter-spacing:.01em;text-transform:uppercase;color:var(--ink,#091936)}.hero h1{color:#fff;max-width:760px;margin:4px auto 12px}.sub{color:var(--mu);margin:0 auto 16px;max-width:630px;line-height:1.62;font-size:15.8px}.hero .sub{color:rgba(255,255,255,.9)}.hero-cta{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin:18px 0 10px}.hero-note{font-size:13.5px;color:rgba(255,255,255,.78);margin:10px 0 0}.hero-note a{color:var(--cyan,#a6e5ff);text-decoration:underline;font-weight:600}.btn{display:inline-flex;align-items:center;justify-content:center;min-height:46px;background:#fff;color:var(--ink,#091936);padding:11px 22px;border-radius:999px;text-decoration:none;font-weight:700;font-size:15px;border:1.5px solid #fff;cursor:pointer;transition:transform .14s,background-color .15s,color .15s;box-shadow:0 8px 20px rgba(0,0,0,.14)}.btn:hover{background:var(--cream,#eef0df);color:var(--ink,#091936);transform:translateY(-1px)}.btn--ghost{background:transparent;color:#fff;border:1.5px solid rgba(255,255,255,.5);box-shadow:none}.btn--ghost:hover{background:rgba(255,255,255,.14);border-color:#fff;color:#fff}.lp > .btn,.card .btn,.sec-cta .btn{background:linear-gradient(135deg,#091936,#02344d);color:#fff;border-color:#091936;box-shadow:0 8px 20px rgba(9,25,54,.18)}.sec-cta{margin-top:16px;text-align:center}.lp > .btn--ghost,.card .btn--ghost{background:#fff;color:var(--ink,#091936);border:1.5px solid var(--ink,#091936);box-shadow:none}.lp > .btn--ghost:hover,.card .btn--ghost:hover{background:linear-gradient(135deg,#091936,#02344d);color:#fff}.sec-h{text-align:left;margin:28px 0 10px;display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}.sec-h h2{margin:0;font-family:"Sofia Sans Condensed",sans-serif;font-weight:800;font-size:1.5rem;text-transform:uppercase;letter-spacing:.01em;color:var(--ink,#091936)}.sec-h a{font-size:14px;color:var(--pri,#02344d);font-weight:700}.sec-intro{text-align:left;margin:-4px 0 14px;color:var(--mu);font-size:15px;line-height:1.58;max-width:720px}.statstrip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:0 0 14px}.statbox{background:linear-gradient(135deg,#091936 0%,#02344d 100%);color:#fff;border-radius:18px;padding:14px 10px;text-align:center;box-shadow:var(--shadow-sm)}.statbox strong{display:block;font-family:"Sofia Sans Condensed",sans-serif;font-size:1.85rem;font-weight:800;line-height:1.05;color:var(--cyan,#a6e5ff)}.statbox span{display:block;font-size:12.8px;color:rgba(255,255,255,.88);margin-top:4px;font-weight:600}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.grid--4{grid-template-columns:repeat(2,minmax(0,1fr))}.agrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;text-align:left}.acard{display:block;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .14s}.acard:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}.acard .cat{display:inline-block;font-size:11.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--pri,#02344d);background:var(--soft,#f3f4f6);padding:3px 9px;border-radius:999px;margin:0 0 6px}.acard h3{margin:4px 0 6px;font-size:1.02rem;font-weight:700;color:var(--ink,#091936);line-height:1.3}.acard p{margin:0;font-size:13.8px;color:var(--mu);line-height:1.52}.tiprow{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px;text-align:left}.tipcard{display:flex;align-items:flex-start;gap:12px;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:20px;padding:16px 18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .14s}.tipcard:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}.tipcard .ic{margin-bottom:0;flex:0 0 auto}.tipcard h3{margin:0 0 4px;font-size:1rem;font-weight:700;color:var(--ink,#091936);line-height:1.3}.tipcard p{margin:0;font-size:13.5px;color:var(--mu);line-height:1.5}.tile{display:block;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:20px 18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .14s;text-align:left}.tile:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}.ic{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:14px;background:var(--soft,#f3f4f6);color:var(--pri,#02344d);margin-bottom:8px}.ic svg{width:22px;height:22px}.tile h2,.tile h3{margin:0 0 6px;font-family:"Sofia Sans",sans-serif;font-weight:700;font-size:1.08rem;color:var(--ink,#091936)}.tile p{margin:0 0 8px;color:var(--mu);font-size:14.3px;line-height:1.55}.go{color:var(--pri,#02344d);font-weight:700;font-size:14px}.res-bar{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;background:#fff;border:1px solid rgba(9,25,54,.08);border-radius:18px;padding:15px 18px;margin-top:24px;text-align:left;box-shadow:var(--shadow-sm)}.res-bar p{margin:0;font-size:14px;color:var(--mu);line-height:1.5}.res-bar strong{color:var(--ink,#091936)}.res-bar-links{display:flex;gap:12px;flex-wrap:wrap;font-size:13.8px;font-weight:700;white-space:nowrap}.res-bar-links a{color:var(--pri,#02344d);text-decoration:none}.res-bar-links a:hover{text-decoration:underline}.trustcard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:24px;padding:22px;margin-top:22px;text-align:left;box-shadow:var(--shadow-sm)}.trustcard h2{margin:0 0 10px;font-family:"Sofia Sans Condensed",sans-serif;font-size:1.45rem;text-transform:uppercase;color:var(--ink,#091936)}.trustlist{list-style:none;margin:0 0 14px;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.trustlist li{background:var(--soft,#f3f4f6);border-radius:14px;padding:12px 14px;font-size:14px;color:var(--text);line-height:1.5}.trustlist strong{display:block;color:var(--ink,#091936);margin-bottom:3px}.trustlinks{font-size:14px;color:var(--mu)}.trustlinks a{color:var(--pri,#02344d);font-weight:700}.faqcard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:24px;padding:22px;margin-top:20px;text-align:left;box-shadow:var(--shadow-sm)}.faqcard h2{margin:0 0 12px;font-family:"Sofia Sans Condensed",sans-serif;font-size:1.45rem;text-transform:uppercase;color:var(--ink,#091936)}.faqitem{border-top:1px solid var(--line);padding:13px 0}.faqitem:first-of-type{border-top:none;padding-top:4px}.faqitem:last-of-type{padding-bottom:2px}.faqitem h3{margin:0 0 5px;font-size:1.02rem;font-weight:700;color:var(--ink,#091936)}.faqitem p{margin:0;color:var(--mu);font-size:14.5px;line-height:1.62}.edcard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:24px;padding:22px;margin-top:20px;text-align:left;line-height:1.68;box-shadow:var(--shadow-sm)}.edcard h2{margin:0 0 8px;font-family:"Sofia Sans Condensed",sans-serif;font-size:1.45rem;text-transform:uppercase;color:var(--ink,#091936)}.edcard h3{margin:16px 0 6px;font-size:1.05rem;color:var(--ink,#091936)}.edcard p,.edcard li{margin:0 0 10px;color:var(--mu);font-size:15px}.edcard ul{margin:0 0 10px;padding-left:20px}.edcard a{color:var(--pri,#02344d);font-weight:700}.brandcard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:22px 16px;margin-top:18px;text-align:center;box-shadow:var(--shadow-sm)}.brandcard h2{margin:6px 0 4px;color:var(--ink,#091936)}.brandcard p{margin:0;color:var(--mu);font-size:14px}.brandcard hr{border:0;border-top:1px solid var(--line);margin:14px 0 10px}.copy{color:var(--mu);font-size:13px;margin:0}.spot-banner{background:linear-gradient(135deg,#091936 0%,#02344d 100%);color:#fff;border-radius:26px;padding:26px 18px;margin:10px 0 18px;box-shadow:0 22px 46px -14px rgba(9,25,54,.28);text-align:center}.spot-banner .spot-eye{font:700 11.5px/1.2 "Sofia Sans",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#d7e8f2;margin:0 0 8px}.spot-banner h2{font-family:"Sofia Sans Condensed",sans-serif;font-weight:800;font-size:clamp(1.75rem,7.2vw,2.8rem);line-height:1.02;text-transform:uppercase;color:#fff;margin:0 0 8px}.spot-banner .spot-sub{color:var(--cream,#eef0df);font-size:15px;margin:0 0 14px}@media(max-width:740px){.agrid{grid-template-columns:1fr 1fr}.statstrip{grid-template-columns:repeat(2,minmax(0,1fr))}.trustlist{grid-template-columns:1fr}.tiprow{grid-template-columns:1fr}}@media(max-width:520px){.grid,.grid--4,.agrid{grid-template-columns:1fr}.hero{padding:24px 14px 20px;border-radius:22px}.hero-cta .btn{width:100%}.edcard,.trustcard,.faqcard{padding:18px 16px}.res-bar{flex-direction:column;align-items:flex-start}}"""


def landing_page(head, FOOT, CFG, exams=None, results_live=False):
    site_url = CFG["site_url"].rstrip("/")
    faqs = [
        (
            "Are the CSC Reviewer, guides, and browser tools really free?",
            "Yes. All 94 Civil Service Exam lessons, 6 cheat sheets, 94 explained practice questions, 15 timed mock exams, "
            "20 written guides, and browser calculators are free to use with no account, login, or paywall.",
        ),
        (
            "Is PH Exam Result affiliated with PRC or CSC?",
            "No. PH Exam Result is an independent educational website published by Abih M. It is not connected to, endorsed by, "
            "or operated by the Professional Regulation Commission (PRC), the Civil Service Commission (CSC), the Supreme Court "
            "of the Philippines, DOST-SEI, PNPA, or any Philippine government agency.",
        ),
        (
            "How do you verify exam schedules and release updates?",
            "Every release date, schedule note, and public archive entry is cross-checked directly against official agency "
            "announcements before posting. Official ratings, appointments, and certificates always remain on government portals "
            "such as online.prc.gov.ph and csc.gov.ph.",
        ),
        (
            "How can I request a name correction or report a bug?",
            "Visit the Contact page or email contact@phexamresult.com with the page URL and exact details. Valid spelling "
            "corrections, privacy/name removal requests, and broken-link fixes are reviewed within 24 to 72 hours.",
        ),
        (
            "Where should I start if my board or civil service exam is 3 months away?",
            "Start by picking your target topics in our Free CSC Reviewer (if taking CSE) or checking the official syllabus guide "
            "and reading the study plan articles under Study Tips. Track weighted practice scores with the Rating Calculator or "
            "CSC Score Checker, then bookmark the Exam-Day Checklist two weeks before test day.",
        ),
    ]
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{site_url}/#org",
                "name": "PH Exam Result",
                "url": f"{site_url}/",
                "logo": f"{site_url}/favicon-512.png",
                "founder": {"@type": "Person", "name": "Abih M."},
                "sameAs": [CFG["facebook_url"]] if CFG.get("facebook_url") else [],
            },
            {
                "@type": "WebSite",
                "@id": f"{site_url}/#site",
                "name": "PH Exam Result",
                "url": f"{site_url}/",
                "publisher": {"@id": f"{site_url}/#org"},
                "inLanguage": "en-PH",
            },
            {
                "@type": "FAQPage",
                "@id": f"{site_url}/#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in faqs
                ],
            },
        ],
    }

    guide_cards = [
        ("Post-Exam Steps", "PRC LERIS Initial Registration",
         "Step-by-step guide to booking your slot, preparing documentary stamps, and claiming your license.",
         "/guides/prc-leris-initial-registration/"),
        ("Exam-Day Prep", "Board Exam Day Checklist",
         "What to bring, attire rules, permitted items, and how to confirm your room assignment early.",
         "/guides/board-exam-day-checklist/"),
        ("Exam Preparation", "How Board Passing Rates Work",
         "Understand weighted subject floors, general averages, conditional status, and retake planning.",
         "/guides/how-board-passing-rates-work/"),
        ("Agency Guides", "CSC Exam & OCSERGS Guide",
         "Plain-English walkthrough of CSE-PPT, COMEX, CSDEx eligibility, and checking official ratings.",
         "/guides/csc-exam-guide/"),
        ("Safety & Verification", "Spot Fake Exam Result Links",
         "Protect your Notice of Admission and personal details from look-alike sites and scam posts.",
         "/guides/how-to-spot-fake-exam-result-links/"),
        ("Career & Eligibility", "PRC vs. CSC (R.A. 1080)",
         "See when a PRC board license grants Civil Service eligibility and what documents agencies ask for.",
         "/guides/prc-vs-csc-ra-1080-eligibility/"),
    ]

    faq_html = "".join(
        f'<div class="faqitem"><h3>{E(q)}</h3><p>{E(a)}</p></div>'
        for q, a in faqs
    )

    hero_note_html = (
        '<p class="hero-note">Looking for a specific release? <a href="/results/">Browse exam result archives &rarr;</a></p>'
        if results_live else
        '<p class="hero-note">Checking upcoming schedules? <a href="/upcoming/">View upcoming exam schedules &rarr;</a></p>'
    )
    res_results_link = '<a href="/results/">Exam Results &rarr;</a>' if results_live else ''
    body = (
        f'<style>{LANDING_CSS}</style>'
        '<section class="lp">'

        '<div class="hero">'
        '<p class="eyebrow">Independent Philippine Exam Prep Hub</p>'
        '<h1>Prepare Smarter for Philippine Board &amp; Civil Service Exams</h1>'
        '<p class="sub">Free illustrated reviewers, step-by-step licensure guides, study plans, and fast browser tools '
        'built for Filipino examinees on mobile data—no login required.</p>'
        '<div class="hero-cta">'
        '<a class="btn" href="/cscreviewer/">Start CSC Reviewer (94 Lessons)</a>'
        '<a class="btn btn--ghost" href="/guides/">Browse 20 Exam Guides</a>'
        '</div>'
        + hero_note_html +
        '</div>'

        '<div class="sec-h"><h2>Free Civil Service Exam (CSC) Reviewer</h2><a href="/cscreviewer/">Open reviewer &rarr;</a></div>'
        '<p class="sec-intro">Built for self-paced review on slow mobile connections. Track progress privately right in your '
        'browser—no account, email, or password required.</p>'
        '<div class="statstrip">'
        '<div class="statbox"><strong>94</strong><span>Illustrated Lessons</span></div>'
        '<div class="statbox"><strong>28</strong><span>Structured Chapters</span></div>'
        '<div class="statbox"><strong>6</strong><span>Cheat Sheets</span></div>'
        '<div class="statbox"><strong>15</strong><span>Timed Mock Exams</span></div>'
        '</div>'
        '<div class="grid grid--4">'
        f'<a class="tile" href="/cscreviewer/lectures/">{_icon("book")}<h3>Illustrated Lectures</h3>'
        '<p>Plain-English lessons covering Numerical, Verbal, Analytical Reasoning, General Info, and Clerical topics.</p>'
        '<span class="go">Browse lectures &rarr;</span></a>'
        f'<a class="tile" href="/cscreviewer/cheat-sheets/">{_icon("doc")}<h3>Quick Cheat Sheets</h3>'
        '<p>Printable formula references, grammar traps, and Philippine Constitution summaries for final-week recall.</p>'
        '<span class="go">View cheat sheets &rarr;</span></a>'
        f'<a class="tile" href="/cscreviewer/practice/">{_icon("check")}<h3>Practice Q&amp;A with Explanations</h3>'
        '<p>94 explained practice questions with instant step-by-step reasoning so you learn from every mistake.</p>'
        '<span class="go">Start practicing &rarr;</span></a>'
        f'<a class="tile" href="/cscreviewer/mock/">{_icon("clock")}<h3>Timed Mock Exams</h3>'
        '<p>15 randomized timed practice sets that build pacing and exam-day confidence across all subtests.</p>'
        '<span class="go">Take a mock exam &rarr;</span></a>'
        '</div>'

        '<div class="sec-h"><h2>Step-by-Step Exam Guides &amp; Study Plans</h2><a href="/guides/">All 20 guides &rarr;</a></div>'
        '<p class="sec-intro">Practical, jargon-free articles spanning every stage of a Philippine board or Civil Service exam—from '
        'building a review plan to post-exam registration and spotting fake links.</p>'
        '<div class="agrid">'
        + "".join(
            f'<a class="acard" href="{E(href)}"><span class="cat">{E(cat)}</span><h3>{E(title)}</h3><p>{E(desc)}</p></a>'
            for cat, title, desc, href in guide_cards
        )
        + '</div>'
        '<div class="tiprow">'
        f'<a class="tipcard" href="/study-tips/">{_icon("target")}<div>'
        '<h3>5 Tips on How to Study for the Board Examination</h3>'
        '<p>Turn exam pressure into momentum, pick a clear goal, and use diagnostic exams properly.</p>'
        '</div></a>'
        f'<a class="tipcard" href="/study-tips/">{_icon("spark")}<div>'
        '<h3>How to Build an Effective Work Plan</h3>'
        '<p>Break down an official syllabus into daily study goals you can stick to alongside school or work.</p>'
        '</div></a>'
        '</div>'
        '<div class="sec-cta"><a class="btn" href="/guides/">View All 20 Guides &rarr;</a></div>'

        '<div class="sec-h"><h2>Free Tools for Examinees</h2><a href="/tools/">Open all tools &rarr;</a></div>'
        '<p class="sec-intro">Every utility runs locally inside your browser with zero logins and zero uploaded personal data.</p>'
        '<div class="grid grid--4">'
        f'<a class="tile" href="/tools/rating-calculator/">{_icon("calc")}<h3>Board Exam Rating Calculator</h3>'
        '<p>Test unequal board subject weights and minimum subject floors before final pre-board week.</p>'
        '<span class="go">Calculate rating &rarr;</span></a>'
        f'<a class="tile" href="/tools/csc-checker/">{_icon("target")}<h3>CSC Score Checker</h3>'
        '<p>Estimate Civil Service Exam scores using official subtest weights or run a quick mock check.</p>'
        '<span class="go">Check score &rarr;</span></a>'
        f'<a class="tile" href="/tools/share-card/">{_icon("star")}<h3>I Passed! Share Card Maker</h3>'
        '<p>Create a clean, privacy-safe celebration PNG card for Facebook or MyDay straight on your phone.</p>'
        '<span class="go">Create card &rarr;</span></a>'
        f'<a class="tile" href="/books/">{_icon("book")}<h3>Academic Book Search</h3>'
        '<p>Search free, open-access textbooks and references from the OAPEN library to support deep review.</p>'
        '<span class="go">Search books &rarr;</span></a>'
        '</div>'

        '<div class="res-bar" aria-label="Supporting exam result archives">'
        '<p><strong>Supporting Reference:</strong> Looking for an official release archive for PRC, CSC, Bar &amp; Shari&#39;ah, DOST-SEI, or PNPA?</p>'
        '<div class="res-bar-links">'
        + res_results_link +
        '<a href="/upcoming/">Upcoming Schedules &rarr;</a>'
        '</div>'
        '</div>'

        '<section class="trustcard" aria-label="Editorial standards and publisher">'
        '<h2>Independent, Free &amp; Built by a Solo Filipino Creator</h2>'
        '<ul class="trustlist">'
        '<li><strong>Published by Abih M.</strong>Written, structured, and maintained independently for Filipino board and Civil Service examinees.</li>'
        '<li><strong>Anchored to Official Notices</strong>Every guide and schedule note points back to issuing government agencies—no leaked guesses or rumor threads.</li>'
        '<li><strong>Fast &amp; Zero Logins</strong>Lightweight static HTML designed for mobile data, with browser-only progress saving and zero forced sign-ups.</li>'
        '</ul>'
        '<p class="trustlinks">'
        '<a href="/about/">About Me</a> &middot; '
        '<a href="/mission/">Editorial Standards</a> &middot; '
        '<a href="/contact/">Contact</a>'
        '</p>'
        '</section>'

        '<section class="faqcard" aria-label="Frequently asked questions">'
        '<h2>Frequently Asked Questions</h2>'
        f'{faq_html}'
        '</section>'

        '</section>'
    )
    return head(
        "PH Exam Result – Philippine Board & Civil Service Exam Guides, Reviewers & Study Tools",
        "Free Philippine exam preparation hub featuring a 94-lesson Civil Service Exam reviewer, step-by-step licensure guides, study plans, browser tools, open-access books, and verified exam result archives.",
        jsonld=jsonld,
    ) + body + FOOT


def _card(inner):
    return f'<section class="card" style="line-height:1.68">{inner}</section>'


def static_pages(head, FOOT, CFG):
    fb = _fb(CFG)
    pages = {}

    pages["about/index.html"] = (
        head(
            "About – PH Exam Result",
            "Meet Abih M., the solo Filipino creator behind PH Exam Result, and see how I build free reviewers, guides, and examinee tools.",
            "about/",
        )
        + "<h1>About PH Exam Result</h1>"
        + _card(f"""
<h2>Why I Started This Site</h2>
<p>Hi, I&#39;m <strong>Abih M.</strong> I run PH Exam Result as an independent solo project in the Philippines. I built it after watching friends and younger relatives wait for heavy government PDFs to load on prepaid mobile data while trying to figure out what documents to prepare next.</p>
<p>Preparing for a Philippine board or Civil Service exam is stressful enough without broken links, clickbait posts, or forced sign-ups. My goal is to keep clear reviewers, practical guides, and lightweight browser tools together in one calm, free place.</p>
<h2>What I Built Here</h2>
<ul>
<li><strong>Free CSC Visual Reviewer:</strong> A self-paced <a href="/cscreviewer/">Civil Service Exam reviewer</a> with 94 illustrated lessons across 28 chapters, 6 cheat sheets, 94 explained practice questions, and 15 timed mock exams.</li>
<li><strong>Original Prep &amp; Post-Exam Guides:</strong> I wrote <a href="/guides/">20 plain-English guides</a> covering LERIS initial registration, oath-taking steps, CPD renewal, R.A. 1080 eligibility, reading PRC rating sheets, approved calculators, and spotting fake links, plus longer <a href="/study-tips/">Study Tips</a>.</li>
<li><strong>Free Browser Tools &amp; Books:</strong> Client-side utilities under <a href="/tools/">Free Tools</a> (Rating Calculator, CSC Score Checker, and I Passed! Share Card Maker) and an <a href="/books/">Academic Book Search</a> powered by open-access OAPEN titles.</li>
<li><strong>Supporting Public Release Archives:</strong> Verified reference pages for PRC, CSC, Bar &amp; Shari&#39;ah, DOST-SEI, and PNPA announcements, always linking straight back to the issuing agency.</li>
</ul>
<h2>How I Verify Information</h2>
<p>I cross-check schedules, policy rules, and public announcements directly against official Philippine government sources before posting or updating a page. When rules change—such as allowed calculators or registration steps—I update the guide right away.</p>
<h2>Independent Status &amp; Corrections</h2>
<p>PH Exam Result is an independent educational website published by <strong>Abih M.</strong> I&#39;m not connected to, endorsed by, or part of the PRC, CSC, the Supreme Court of the Philippines, DOST-SEI, PNPA, or any government office. Official ratings, LERIS slots, and certificates only happen on government portals.</p>
<p>Notice a typo, outdated rule, or want a correction? Email me at <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> or message {fb}.</p>
""")
        + FOOT)

    pages["mission/index.html"] = (
        head(
            "Editorial Standards & Mission – PH Exam Result",
            "Editorial standards and core mission followed by Abih M. on every PH Exam Result guide, reviewer, tool, and release note.",
            "mission/",
        )
        + "<h1>Editorial Standards &amp; Mission</h1>"
        + _card("""
<h2>Keeping Exam Preparation Calm, Fast, and Free</h2>
<p>My mission at PH Exam Result is simple: give Filipino examinees a quiet, reliable place to review core topics, understand official exam steps in plain language, and check supporting public releases without clutter or clickbait.</p>
<h2>Four Standards I Follow on Every Page</h2>
<ul>
<li><strong>Built for Slow Mobile Connections:</strong> Many examinees and parents browse from the provinces on prepaid mobile data. Every page is lightweight static HTML so guides, tools, and lessons open quickly even on weak signal.</li>
<li><strong>Anchored to Official Releases:</strong> I don&#39;t post leaked guesses, prediction threads, or rumor posts. Confirmed schedule facts and official requirements stay separated from personal study advice, and every official reference points back to the issuing agency website.</li>
<li><strong>Practical Value First:</strong> Whether you&#39;re 3 months away from exam day or figuring out LERIS registration after passing, I focus on clear, actionable steps—written and maintained directly by <strong>Abih M.</strong></li>
<li><strong>Zero Passwords or Personal Data Required:</strong> You never need an account to read a guide, take a CSC mock test, or use the calculators. I&#39;ll never ask for your PRC LERIS password, Notice of Admission copy, or payment.</li>
</ul>
<h2>Corrections &amp; Update Policy</h2>
<p>I review guides, calculator weights, and study resources periodically whenever PRC, CSC, or other agency policies change. If you spot an outdated detail or error, please reach out through the <a href="/contact/">Contact</a> page so I can verify and fix it promptly.</p>
<p><em>Published by Abih M. &middot; Last reviewed: December 2026</em></p>
""")
        + FOOT)

    privacy_html = """
<h2>Privacy Policy</h2>
<p>I respect your privacy whenever you browse PH Exam Result (published by <strong>Abih M.</strong>). Because I don&#39;t require logins or accounts, my reviewer and browser tools keep your quiz progress, bookmarks, and calculations inside your own browser instead of uploading them to a user database.</p>
<h2>Technical Logs &amp; Security</h2>
<p>Like most websites, my hosting provider (Cloudflare) and basic analytics process standard technical logs such as IP addresses, browser type, visited pages, and timestamps so the site stays fast and protected against automated abuse.</p>
<h2>Cookies &amp; Google AdSense</h2>
<p>I use cookies to remember basic preferences and may work with advertising partners, including Google AdSense, to help keep study guides, reviewers, and tools free. Third-party vendors, including Google, use cookies to serve ads based on your prior visits to this website or other websites on the internet.</p>
<p>You can read how Google handles advertising cookies and opt out of personalized ads anytime on <a href="https://policies.google.com/technologies/ads" rel="noopener" target="_blank">Google&#39;s Advertising Policy page</a> or through <a href="https://myadcenter.google.com/" rel="noopener" target="_blank">Google My Ad Center</a>.</p>
<h2>External Links &amp; Scope</h2>
<p>This Privacy Policy only applies to PH Exam Result and doesn&#39;t cover external government portals or partner websites linked from our guides and archive notes. Please check each external website&#39;s own privacy policy before entering personal information.</p>
<h2>Contact About Privacy</h2>
<p>By using PH Exam Result, you agree to this Privacy Policy. If you have any privacy questions or data removal requests, please email me at <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> (contact [at] phexamresult.com) or message {fb}.</p>
<p><em>Last updated: December 2026</em></p>
""".replace("{fb}", fb)

    pages["privacy-policy/index.html"] = (
        head(
            "Privacy Policy – PH Exam Result",
            "How PH Exam Result handles browser storage, cookies, Cloudflare logs, Google AdSense advertising disclosures, and privacy requests.",
            "privacy-policy/",
        )
        + "<h1>Privacy Policy</h1>"
        + _card(privacy_html)
        + FOOT)

    pages["terms/index.html"] = (
        head(
            "Terms of Use – PH Exam Result",
            "Terms of use for accessing free reviewers, exam guides, browser tools, and supporting reference pages on PH Exam Result.",
            "terms/",
        )
        + "<h1>Terms of Use</h1>"
        + _card("""
<h2>Acceptance of Terms</h2>
<p>By visiting and using PH Exam Result (published by <strong>Abih M.</strong>), you agree to use the reviewers, guides, study tips, browser tools, and supporting archive pages responsibly for personal, non-commercial educational reference.</p>
<h2>Accuracy &amp; Official Verification</h2>
<p>Although I cross-check every guide, schedule note, passing-rate summary, and formula carefully against official notices, typos or delays can still happen. I don&#39;t guarantee that every page is complete or error-free at all times.</p>
<p>Please always confirm final examination results, individual ratings, room assignments, fees, and official deadlines directly on the issuing agency&#39;s website, such as <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> for PRC or <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> for Civil Service.</p>
<h2>Intellectual Property</h2>
<p>Original articles, study guides, illustrated CSC lessons, tool layouts, and site code published on PH Exam Result belong to PH Exam Result and may not be copied, scraped, or resold as commercial packages. Official lists of passers referenced in archive pages are public records issued by Philippine government agencies.</p>
<h2>Changes to These Terms</h2>
<p>I may update these terms occasionally to reflect new features or policy changes. Continued use of the site after updates means you accept the revised terms. See also my <a href="/privacy-policy/">Privacy Policy</a> and <a href="/disclaimer/">Disclaimer</a>.</p>
<p><em>Last updated: December 2026</em></p>
""")
        + FOOT)

    pages["disclaimer/index.html"] = (
        head(
            "Disclaimer & Name Removal Policy – PH Exam Result",
            "Non-affiliation disclaimer, accuracy notes, and name correction or removal policy for PH Exam Result.",
            "disclaimer/",
        )
        + "<h1>Disclaimer &amp; Name Removal Policy</h1>"
        + _card("""
<h2 id="disclaimer">Independent Non-Affiliation Disclaimer</h2>
<p>PH Exam Result is an independent educational website published by <strong>Abih M.</strong> It is <strong>not</strong> affiliated with, endorsed by, sponsored by, or connected to the Professional Regulation Commission (PRC), the Civil Service Commission (CSC), the Supreme Court of the Philippines, DOST-SEI, PNPA, or any Philippine government agency.</p>
<h2 id="editorial">Accuracy &amp; Educational Purpose</h2>
<p>Reviewers, score calculators, cheat sheets, and study guides are provided for general educational preparation only. Always cross-check official requirements, filing dates, individual ratings, and appointment schedules directly on official government portals (<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> and <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>).</p>
<h2 id="removal">Name Correction &amp; Removal Policy</h2>
<p>If your name appears on a supporting archive page with a spelling typo compared to the official release, or if you&#39;d like an entry removed for privacy reasons, send me your full name, exam title, and page URL via the <a href="/contact/">Contact</a> page or email <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a>. I prioritize genuine correction and privacy requests within 24 to 72 hours.</p>
<p><em>Last updated: December 2026</em></p>
""")
        + FOOT)

    pages["policies/index.html"] = (
        head(
            "Legal Policies Hub – PH Exam Result",
            "Links to PH Exam Result's Privacy Policy, Terms of Use, Disclaimer, and Name Removal Policy.",
            "policies/",
        )
        + "<h1>Legal Policies Hub</h1>"
        + _card("""
<p>All legal and transparency documents for PH Exam Result (published by <strong>Abih M.</strong>) live on standalone pages so they&#39;re easy to read and link directly:</p>
<ul>
<li><a href="/privacy-policy/"><strong>Privacy Policy</strong></a> — Browser-only tool storage, Cloudflare technical logs, cookies, Google AdSense &amp; My Ad Center disclosures.</li>
<li><a href="/terms/"><strong>Terms of Use</strong></a> — Personal educational use, official verification reminder, and content ownership rules.</li>
<li><a href="/disclaimer/"><strong>Disclaimer &amp; Name Removal Policy</strong></a> — Non-affiliation notice with PRC/CSC/government agencies and accuracy standards.</li>
</ul>
<h2 id="removal">Quick Name Correction &amp; Removal Note</h2>
<p>To request a spelling correction or privacy removal from any supporting release archive page, send your full name, exam title, and page URL via the <a href="/contact/">Contact</a> page or email <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a>.</p>
<p><em>Last updated: December 2026</em></p>
""")
        + FOOT)

    pages["contact/index.html"] = (
        head(
            "Contact – PH Exam Result",
            "Contact Abih M. for study guide feedback, tool bug reports, name corrections, or removal requests on PH Exam Result.",
            "contact/",
        )
        + "<h1>Contact Me</h1>"
        + _card(f"""
<h2>How to Reach Me</h2>
<p>I&#39;m <strong>Abih M.</strong>, the solo creator behind PH Exam Result. I welcome accuracy corrections, broken-link reports, reviewer typos, calculator feedback, name removal requests, and study guide topic suggestions from examinees, teachers, and parents.</p>
<p>You can email me directly at <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> (write it as contact [at] phexamresult.com) or send a message via {fb}. I read every message myself and usually reply within 24 to 72 hours.</p>
<h2>Name Correction or Removal Requests</h2>
<p>If a name on a supporting archive page has a spelling mismatch compared to the official government PDF, or if you&#39;d like an entry removed from an archive page, please include these three details so I can verify and update it quickly:</p>
<ul>
<li><strong>Full name shown on the page</strong> (plus the corrected spelling, if asking for a fix)</li>
<li><strong>Exam title, month, and year</strong> (for example, Licensure Examination for Dentists, November 2026)</li>
<li><strong>Exact page URL</strong> where the name appears</li>
</ul>
<p>I check every correction and privacy request against the official agency release and process valid updates within 24 to 72 hours. For full policy details, see the <a href="/disclaimer/#removal">Disclaimer &amp; Name Removal Policy</a>.</p>
<h2>Reporting Reviewer Typos, Missing Schedules, or Tool Bugs</h2>
<p>Spot a typo in a CSC Visual Reviewer lesson, an outdated PRC requirement, a calculator rounding hiccup, or a broken link? Email the page URL and a short description of what you noticed so I can test and fix it right away.</p>
<h2>Before You Message</h2>
<p>Remember that PH Exam Result is an independent educational website, <strong>not</strong> the PRC, CSC, Supreme Court, DOST-SEI, or PNPA. I can&#39;t look up private subject grades, reset LERIS passwords, issue rating certificates, or reschedule oath slots. Please <strong>never send</strong> your LERIS login, NOA copy, payment receipts, or government ID photos. For official account support, go straight to <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> or <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.</p>
""")
        + FOOT)

    return pages


def not_found_page(head, FOOT):
    inner = (
        '<section class="edcard" style="text-align:center;max-width:680px;margin:24px auto;">'
        '<p class="eyebrow">404 NOT FOUND</p>'
        '<h1 style="margin:6px 0 10px;">Page Not Found</h1>'
        '<p style="max-width:540px;margin:0 auto 18px;">The page you requested could not be found. It may have been moved, '
        'had a typo in the address, or expired past our active retention window.</p>'
        '<div class="hero-cta" style="margin-bottom:18px;">'
        '<a class="btn" href="/">Go to Homepage</a>'
        '<a class="btn btn--ghost" href="/cscreviewer/">Open CSC Reviewer</a>'
        '<a class="btn btn--ghost" href="/guides/">Read Exam Guides</a>'
        '</div>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;">Looking for a specific board release or want to report a broken link? '
        'Visit <a href="/results/">Exam Results</a>, <a href="/upcoming/">Upcoming Releases</a>, or <a href="/contact/">Contact Us</a>.</p>'
        '</section>'
    )
    return head("Page Not Found (404) – PH Exam Result",
                "The requested page was not found on PH Exam Result.", "404.html", noindex=True) + f'<style>{LANDING_CSS}</style>{inner}' + FOOT


SUBNAV_CSS = """
.snav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:0 0 14px}
.snav--2{grid-template-columns:repeat(2,minmax(0,1fr))}
.snav--5{grid-template-columns:repeat(5,minmax(0,1fr))}
.snav__item{display:flex;align-items:center;justify-content:center;gap:8px;min-height:46px;padding:9px 12px;border:1.5px solid rgba(9,25,54,.14);border-radius:999px 14px 999px 14px;background:#fff;color:var(--ink,#091936);text-decoration:none;font-size:13.8px;font-weight:700;line-height:1.2;text-align:center;box-shadow:var(--shadow-sm);transition:border-color .15s,background-color .15s,color .15s,transform .12s}
.snav__item:hover{border-color:var(--ink,#091936);transform:translateY(-1px)}
.snav__ic{flex:0 0 auto;width:28px;height:28px;border-radius:50%;background:var(--soft,#f3f4f6);color:var(--pri,#02344d);display:inline-flex;align-items:center;justify-content:center}
.snav__ic svg{width:16px;height:16px}
.snav__lbl{min-width:0}
.snav__item[aria-current="page"]{background:linear-gradient(135deg,#091936,#02344d);border-color:#091936;color:#fff;box-shadow:0 10px 22px rgba(9,25,54,.22)}
.snav__item[aria-current="page"] .snav__ic{background:rgba(255,255,255,.16);color:#a6e5ff}
.snav__item:focus-visible{outline:3px solid var(--pri,#02344d);outline-offset:2px}
@media(max-width:720px){
  .snav,.snav--5{display:flex;overflow-x:auto;gap:8px;padding:2px 2px 6px;scrollbar-width:none;-webkit-overflow-scrolling:touch}
  .snav::-webkit-scrollbar,.snav--5::-webkit-scrollbar{display:none}
  .snav__item,.snav--5 .snav__item{flex:0 0 auto;min-width:auto;padding:8px 14px;white-space:nowrap}
}
"""


def results_subnav(active="prc"):
    """Icon selector across /results/ pages to switch between all 5 exam agencies."""
    tabs = [
        ("prc", "cap", "PRC", "/results/"),
        ("csc", "gov", "CSC", "/results/csc/"),
        ("bar", "scale", "Bar & Shari'ah", "/results/bar/"),
        ("dost", "flask", "DOST-SEI", "/results/dost/"),
        ("pnpa", "badge", "PNPA", "/results/pnpa/"),
    ]
    out = []
    for key, icon, label, href in tabs:
        cur = ' aria-current="page"' if key == active else ""
        svg = (f'<span class="snav__ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               f'{ICON[icon]}</svg></span>')
        out.append(f'<a class="snav__item" href="{href}"{cur}>{svg}<span class="snav__lbl">{E(label)}</span></a>')
    return '<nav class="snav snav--5" aria-label="Exam agency">' + "".join(out) + "</nav>"


def exam_subnav(slug, active, has_topn=True, has_schools=True):
    """Quick icon navigation placed between the main menu and the page heading.
    Only renders tabs that actually exist so no dead 404 links are emitted."""
    s = E(slug)
    tabs = [("passers", "list", "Successful Examinees", f"/{s}/")]
    if has_topn:
        tabs.append(("topnotchers", "star", "Topnotchers", f"/results/{s}/topnotchers/"))
    if has_schools:
        tabs.append(("schools", "school", "Performance of Schools", f"/results/{s}/schools/"))
    if len(tabs) <= 1:
        return ""
    out = []
    for key, icon, label, href in tabs:
        cur = ' aria-current="page"' if key == active else ""
        svg = (f'<span class="snav__ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               f'{ICON[icon]}</svg></span>')
        out.append(f'<a class="snav__item" href="{href}"{cur}>{svg}<span class="snav__lbl">{E(label)}</span></a>')
    cls = "snav snav--2" if len(tabs) == 2 else "snav"
    return f'<nav class="{cls}" aria-label="Exam sections">' + "".join(out) + "</nav>"


TABLE_CSS = """.tablecard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:10px 16px;margin-top:14px;text-align:left;box-shadow:var(--shadow-sm)}.tablecard table{width:100%;border-collapse:collapse}.tablecard th,.tablecard td{padding:10px 6px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}.tablecard th{color:var(--mu);font-weight:600}.tablecard tr:last-child td{border-bottom:none}"""


def tile(icon, title, desc, cta="", href=None):
    inner = (f'{_icon(icon)}<h2>{E(title)}</h2><p>{E(desc)}</p>'
             + (f'<span class="go">{E(cta)} →</span>' if cta else ""))
    return f'<a class="tile" href="{E(href)}">{inner}</a>' if href else f'<div class="tile">{inner}</div>'


def shell(head, FOOT, title, desc, path, eyebrow, heading, sub, inner, extra_css="", main_page=False, subnav="", noindex=False):
    """main_page=True: no eyebrow, no brand card (Upcoming Release and Exam Results main pages)."""
    eyebrow_html = "" if main_page else f'<p class="eyebrow">{E(eyebrow)}</p>'
    card_html = "" if main_page else (
        '<div class="brandcard">' + _icon("cap") + '<h2>PH Exam Result</h2>'
        '<p>Independent Philippine exam preparation hub.</p><hr>'
        f'<p class="copy">&copy; {datetime.now().year} PH Exam Result &middot; Published by Abih M.</p></div>')
    sub_css = SUBNAV_CSS if subnav else ""
    body = (f'<style>{LANDING_CSS}{sub_css}{extra_css}</style>{subnav}<section class="lp">'
            f'{eyebrow_html}<h1>{E(heading)}</h1><p class="sub">{E(sub)}</p>'
            f'{inner}{card_html}</section>')
    return head(title, desc, path, noindex=noindex) + body + FOOT
