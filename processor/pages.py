"""Static pages for PH Exam Result: Home (airy modern landing + Did I Pass search),
About, Mission, Policies, Contact, and shared page shell.
"""
import html
from datetime import datetime

E = html.escape

ICON = {
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><circle cx="12" cy="7.5" r=".8"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "shield": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "headset": '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="1"/><rect x="17" y="14" width="4" height="6" rx="1"/>',
    "cap": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c0 1.5 2.7 3 6 3s6-1.5 6-3v-5"/>',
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
}


def _icon(name):
    return (f'<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[name]}</svg></span>')


def _fb(CFG):
    url = CFG.get("facebook_url")
    return f'<a href="{E(url)}" rel="noopener" target="_blank">our Facebook Page</a>' if url else "our Facebook Page (coming soon)"


LANDING_CSS = """
.lp{text-align:center;font-family:"Plus Jakarta Sans",system-ui,-apple-system,"Segoe UI",sans-serif}
.hero{background:linear-gradient(180deg,rgba(10,124,255,.07),rgba(34,179,94,.04) 70%,transparent);border:1px solid var(--line);border-radius:24px;padding:34px 22px 26px;margin:8px 0 22px;box-shadow:0 8px 30px rgba(16,32,24,.04)}
.eyebrow{display:inline-block;color:#0a7cff;background:rgba(10,124,255,.09);font-weight:700;letter-spacing:.06em;font-size:12px;padding:5px 12px;border-radius:99px;margin:0 0 12px}
.lp h1{margin:4px 0 8px;font-size:clamp(1.75rem,4.5vw,2.4rem);line-height:1.18;letter-spacing:-.02em;color:var(--text)}
.sub{color:var(--mu);margin:0 auto 18px;max-width:620px;line-height:1.6;font-size:15.5px}
.hero-cta{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin:16px 0 4px}
.btn{display:inline-block;background:#0a7cff;color:#fff;padding:11px 20px;border-radius:12px;text-decoration:none;font-weight:700;font-size:14.5px;border:0;cursor:pointer;transition:transform .12s,background-color .15s}
.btn:hover{background:#0667d8;transform:translateY(-1px)}
.btn--ghost{background:var(--card);color:var(--text);border:1px solid var(--line)}
.btn--ghost:hover{background:var(--card);border-color:#0a7cff;color:#0a7cff}
.hsearch{max-width:640px;margin:18px auto 0;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:12px;text-align:left;box-shadow:0 4px 18px rgba(16,32,24,.05)}
.hsearch-row{display:flex;gap:8px;flex-wrap:wrap}
.hsearch select,.hsearch input{flex:1;min-width:170px;padding:11px 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);font:500 14.5px "Plus Jakarta Sans",system-ui,sans-serif}
.hsearch input:focus,.hsearch select:focus{outline:2px solid #0a7cff;outline-offset:1px;border-color:#0a7cff}
.hsearch-res{margin:10px 0 0;padding:0;list-style:none;max-height:240px;overflow-y:auto}
.hsearch-res li{padding:8px 10px;border-bottom:1px solid var(--line);font-size:14px;display:flex;justify-content:space-between;gap:8px}
.hsearch-res li:last-child{border-bottom:none}
.hsearch-res a{color:#0a7cff;font-weight:600;white-space:nowrap}
.hsearch-note{font-size:12.5px;color:var(--mu);margin:8px 2px 0}
.sec-h{text-align:left;margin:24px 0 10px;display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sec-h h2{margin:0;font-size:1.2rem;color:var(--text)}
.sec-h a{font-size:13.5px;color:#0a7cff;font-weight:600}
.relgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;text-align:left}
.relcard{display:block;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;text-decoration:none;color:var(--text);transition:border-color .15s,transform .12s,box-shadow .15s}
.relcard:hover{border-color:#0a7cff;transform:translateY(-2px);box-shadow:0 8px 22px rgba(10,124,255,.08)}
.relcard h3{margin:0 0 4px;font-size:1rem;line-height:1.35;color:var(--text)}
.relmeta{font-size:13px;color:var(--mu);margin:0 0 10px}
.rbar{height:7px;border-radius:99px;background:var(--line);overflow:hidden;margin:8px 0 4px}
.rbar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#0a7cff,#22b35e)}
.rstat{display:flex;justify-content:space-between;font-size:12.5px;color:var(--mu)}
.agrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;text-align:left}
.acard{display:block;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;text-decoration:none;color:var(--text);transition:border-color .15s,transform .12s}
.acard:hover{border-color:#0a7cff;transform:translateY(-1px)}
.acard h3{margin:6px 0 4px;font-size:.98rem;color:var(--text)}
.acard p{margin:0;font-size:13.5px;color:var(--mu);line-height:1.5}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.tile{display:block;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px 16px;text-decoration:none;color:var(--text);transition:border-color .15s,transform .12s}
.tile:hover{border-color:#0a7cff;transform:translateY(-1px)}
.ic{display:inline-flex;align-items:center;justify-content:center;width:48px;height:48px;border-radius:14px;background:rgba(10,124,255,.1);color:#0a7cff;margin-bottom:8px}
.ic svg{width:24px;height:24px}
.tile h2{margin:0 0 6px;font-size:1.1rem;color:var(--text)}
.tile p{margin:0 0 8px;color:var(--mu);font-size:14.5px;line-height:1.55}
.go{color:#0a7cff;font-weight:700;font-size:14px}
.brandcard{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px 16px;margin-top:18px;text-align:center}
.brandcard h2{margin:6px 0 4px;color:var(--text)}
.brandcard p{margin:0;color:var(--mu);font-size:14px}
.brandcard hr{border:0;border-top:1px solid var(--line);margin:14px 0 10px}
.copy{color:var(--mu);font-size:12.5px;margin:0}
@media(max-width:720px){.agrid{grid-template-columns:1fr 1fr}.relgrid{grid-template-columns:1fr}}
@media(max-width:480px){.grid,.agrid{grid-template-columns:1fr}.hero{padding:24px 14px 20px}}
@media(prefers-color-scheme:dark){
  .hero{background:linear-gradient(180deg,rgba(10,124,255,.14),rgba(47,199,110,.06) 75%,transparent)}
  .eyebrow{color:#7cb8ff;background:rgba(10,124,255,.18)}
  .ic{background:rgba(10,124,255,.18);color:#7cb8ff}
}
"""

HOME_JS = """
(function(){
  var sel = document.getElementById("hsel"), inp = document.getElementById("hsq"),
      out = document.getElementById("hsres"), note = document.getElementById("hsnote"),
      rel = document.getElementById("relbox"), cache = {}, exams = [];
  if (!sel || !inp || !rel) return;
  function mk(t, txt, c) { var e = document.createElement(t); if (txt != null) e.textContent = txt; if (c) e.className = c; return e; }
  function renderLatest() {
    rel.replaceChildren();
    if (!exams.length) {
      rel.appendChild(mk("p", "New official releases will appear here automatically as soon as they are published.", "sub"));
      return;
    }
    exams.slice(0, 6).forEach(function(e) {
      var a = mk("a", null, "relcard");
      a.href = "/results/" + e.slug + "/";
      a.appendChild(mk("h3", e.exam));
      var sub = [e.month + " " + e.year, e.published_on ? "Released " + e.published_on : ""].filter(Boolean).join(" · ");
      a.appendChild(mk("p", sub, "relmeta"));
      if (e.passed && e.examinees) {
        var pct = Math.min(100, Math.round((e.passed / e.examinees) * 1000) / 10);
        var bar = mk("div", null, "rbar");
        var fill = mk("i"); fill.style.width = pct + "%"; bar.appendChild(fill);
        var st = mk("div", null, "rstat");
        st.appendChild(mk("span", e.passed.toLocaleString() + " / " + e.examinees.toLocaleString() + " passed"));
        st.appendChild(mk("strong", pct.toFixed(1) + "%"));
        a.appendChild(bar); a.appendChild(st);
      } else {
        a.appendChild(mk("p", e.count.toLocaleString() + " passers listed · View full list →", "go"));
      }
      rel.appendChild(a);
    });
  }
  async function loadLetter(slug, L) {
    var k = slug + "/" + L;
    if (!cache[k]) {
      try { cache[k] = await (await fetch("/letters/" + slug + "/" + L + ".json")).json(); }
      catch (e) { cache[k] = []; }
    }
    return cache[k];
  }
  async function doSearch() {
    var slug = sel.value, q = inp.value.trim().toUpperCase();
    out.replaceChildren();
    if (!slug || q.length < 2) {
      note.textContent = "Pick an exam and type at least 2 letters of the surname (last name).";
      return;
    }
    note.textContent = "Searching official list…";
    var L = q[0]; if (L === "Ñ") L = "N";
    var list = /^[A-Z]$/.test(L) ? await loadLetter(slug, L) : [];
    var hits = list.filter(function(n) { return n.toUpperCase().indexOf(q) === 0; }).slice(0, 12);
    if (!hits.length) {
      note.textContent = "No matching names starting with “" + inp.value.trim() + "” in this list.";
      return;
    }
    note.textContent = hits.length + " quick match(es) shown:";
    hits.forEach(function(name) {
      var li = mk("li");
      li.appendChild(mk("span", name));
      var a = mk("a", "Full list →"); a.href = "/" + slug + "/";
      li.appendChild(a);
      out.appendChild(li);
    });
  }
  fetch("/data/dashboard.json").then(function(r){ return r.json(); }).then(function(d){
    exams = (d && Array.isArray(d.exams)) ? d.exams : [];
    sel.replaceChildren();
    if (!exams.length) {
      var o = mk("option", "No live results yet"); o.value = ""; sel.appendChild(o);
    } else {
      exams.forEach(function(e) {
        var o = mk("option", e.exam + " · " + e.month + " " + e.year);
        o.value = e.slug; sel.appendChild(o);
      });
    }
    renderLatest();
  }).catch(function(){ renderLatest(); });
  inp.addEventListener("input", doSearch);
  sel.addEventListener("change", doSearch);
})();
"""


def landing_page(head, FOOT, CFG):
    agencies = [
        ("cap", "PRC Licensure", "Board exam passer lists, topnotchers, passing rates, and school performance.", "/results/"),
        ("scale", "Bar & Shari'ah", "Supreme Court Bar and Shari'ah Special Bar announcements & official links.", "/results/bar/"),
        ("gov", "CSC Civil Service", "Career Service Examination advisories, OCSERGS info, and official updates.", "/results/csc/"),
        ("flask", "DOST-SEI Scholars", "Undergraduate and JLSS scholarship announcements and official updates.", "/results/dost/"),
        ("badge", "PNPA Cadetship", "Philippine National Police Academy (PNPACAT) results and official notices.", "/results/pnpa/"),
        ("clock", "Upcoming Releases", "Track scheduled release windows and recent announcements in one place.", "/upcoming/"),
    ]
    agency_html = "".join(
        f'<a class="acard" href="{href}"'
        + (' target="_blank" rel="noopener"' if href.startswith("http") else "")
        + f'>{_icon(ic)}<h3>{title}</h3><p>{desc}</p></a>'
        for ic, title, desc, href in agencies
    )
    tiles = [
        ("book", "Study Tips", "Practical English review strategies for Philippine licensure exams.", "Read guide", "/study-tips/"),
        ("search", "Academic Books", "Search free open-access textbooks from Internet Archive & OAPEN.", "Browse books", "/books/"),
        ("shield", "Our Policies", "Privacy, terms, editorial accuracy, and name removal policy.", "Read policies", "/policies/"),
        ("headset", "Contact Us", "Report errors, ask questions, or request a name correction.", "Get in touch", "/contact/"),
    ]
    tile_html = "".join(
        f'<a class="tile" href="{href}">{_icon(ic)}<h2>{title}</h2><p>{desc}</p><span class="go">{cta} →</span></a>'
        for ic, title, desc, cta, href in tiles
    )
    body = (
        f'<style>{LANDING_CSS}</style><section class="lp">'
        '<div class="hero">'
        '<p class="eyebrow">INDEPENDENT PHILIPPINE EXAM PORTAL</p>'
        '<h1>Find Official Exam Results Fast</h1>'
        '<p class="sub">Search recent Philippine licensure passers, view passing rates and school summaries, '
        'and stay updated on upcoming PRC, CSC, Bar, DOST-SEI, and PNPA releases.</p>'
        '<div class="hsearch" role="search">'
        '<div class="hsearch-row">'
        '<select id="hsel" aria-label="Select examination"><option value="">Loading recent exams…</option></select>'
        '<input id="hsq" type="search" placeholder="Did I pass? Type surname…" autocomplete="off" aria-label="Search passer surname">'
        '</div>'
        '<p class="hsearch-note" id="hsnote">Pick an exam and type at least 2 letters to check quickly.</p>'
        '<ul class="hsearch-res" id="hsres"></ul>'
        '</div>'
        '<div class="hero-cta">'
        '<a class="btn" href="/results/">Browse Exam Results</a>'
        '<a class="btn btn--ghost" href="/upcoming/">Upcoming Releases</a>'
        '</div></div>'
        '<div class="sec-h"><h2>Latest Releases</h2><a href="/results/">View all results →</a></div>'
        '<div class="relgrid" id="relbox"><p class="sub">Loading latest results…</p></div>'
        '<div class="sec-h"><h2>Exam Agencies</h2></div>'
        f'<div class="agrid">{agency_html}</div>'
        '<div class="sec-h"><h2>Featured Guides &amp; Free Tools</h2><a href="/guides/">All guides →</a></div>'
        '<div class="grid">'
        f'<a class="tile" href="/tools/rating-calculator/">{_icon("target")}<h2>Board Exam Rating Calculator</h2><p>Estimate your PRC weighted general average and check minimum subject score floors right in your browser.</p><span class="go">Open tool →</span></a>'
        f'<a class="tile" href="/tools/csc-checker/">{_icon("list")}<h2>CSC Score Checker</h2><p>Check mock test scores using the official 150 (Pro) and 145 (Subpro) scored items or OCSERGS weights.</p><span class="go">Open tool →</span></a>'
        f'<a class="tile" href="/guides/prc-leris-initial-registration/">{_icon("book")}<h2>PRC LERIS Registration Guide</h2><p>Step-by-step walkthrough for online appointments, required documents, fees, and claiming your PRC ID.</p><span class="go">Read guide →</span></a>'
        f'<a class="tile" href="/guides/prc-oath-taking-guide/">{_icon("cap")}<h2>Oath-Taking Guide</h2><p>What to bring, dress code tips, online vs. face-to-face schedules, and how to book your oath slot early.</p><span class="go">Read guide →</span></a>'
        f'<a class="tile" href="/guides/how-board-passing-rates-work/">{_icon("star")}<h2>How Passing Rates Work</h2><p>Understand national passing percentages, conditional status, and top-performing school rankings clearly.</p><span class="go">Read guide →</span></a>'
        f'<a class="tile" href="/guides/how-to-spot-fake-exam-result-links/">{_icon("shield")}<h2>Spot Fake Result Links</h2><p>Protect your personal details from scam pages, phishing forms, and misleading social media announcements.</p><span class="go">Read guide →</span></a>'
        '</div>'
        '<div class="sec-h"><h2>Guides &amp; Transparency</h2><a href="/about/">About Us →</a></div>'
        f'<div class="grid">{tile_html}</div>'
        '<div class="brandcard">' + _icon("cap") + '<h2>PH Exam Result</h2>'
        '<p>Independent educational directory. Always verify official results directly on the issuing government agency website.</p><hr>'
        f'<p class="copy">© {datetime.now().year} PH Exam Result · <a href="/about/">About</a> · <a href="/mission/">Mission</a> · <a href="/policies/">Policies</a> · <a href="/contact/">Contact</a></p></div>'
        f'<script>{HOME_JS}</script>'
        '</section>'
    )
    return head("PH Exam Result – Philippine Board & Licensure Exam Results",
                "Search official Philippine licensure passer lists, passing rates, schedules, and guides for PRC, CSC, Bar, DOST-SEI, and PNPA exams.") + body + FOOT


def _card(inner):
    return f'<section class="card">{inner}</section>'


def static_pages(head, FOOT, CFG):
    fb = _fb(CFG)
    pages = {}

    pages["about/index.html"] = (
        head("About Us – PH Exam Result", "About PH Exam Result, an independent directory of Philippine examination results.", "about/")
        + '<h1>About Us</h1>'
        + _card(f"""
<p>PH Exam Result is an independent online directory that helps Filipino examinees, students, and professionals access and check PRC licensure examination results and CSC civil service examination results in the Philippines.</p>
<p>Our platform provides alphabetical lists of passers, board passing rates, topnotchers, and school performance summaries. We aim to make examination information accessible through a fast, clean, and mobile-friendly website.</p>
<p>PH Exam Result is not affiliated with, associated with, or officially connected to the Professional Regulation Commission (PRC), the Civil Service Commission (CSC), or any government agency. All official examination results, statistics, and announcements remain the property of their respective government agencies. Visitors are encouraged to verify their results and complete official requirements through government websites.</p>
<p>For questions, suggestions, name removal requests, or corrections, please email <a href="mailto:phexamresult@gmail.com">phexamresult@gmail.com</a> or message us at {fb}.</p>
""")
        + FOOT)

    pages["mission/index.html"] = (
        head("Our Mission – PH Exam Result", "The mission and educational purpose of PH Exam Result.", "mission/")
        + '<h1>Our Mission</h1>'
        + _card("""
<p>PH Exam Result exists to make public licensure and civil service examination information easy to find. We publish official passer lists in alphabetical order, clearly labelled and kept up to date, so examinees can check their results quickly on any device.</p>
<p>Our goal is accuracy, speed, and respect for the people whose names appear on these lists. We want every examinee, student, and professional to have clear, reliable information when it matters most.</p>
""")
        + FOOT)

    pages["policies/index.html"] = (
        head("Our Policies – PH Exam Result", "Privacy policy and terms of service for PH Exam Result.", "policies/")
        + '<h1>Our Policies</h1>'
        + _card("""
<h2 id="privacy">Privacy Policy</h2>
<p>PH Exam Result respects the privacy of its visitors. This Privacy Policy explains how we collect, use, and protect information when visitors access our website.</p>
<p>We may collect non-personally identifiable information through standard log files and analytics tools, including IP addresses, browser types, internet service providers, dates and times of visits, referring pages, and website activity. This information helps us monitor website performance, understand visitor behavior, and improve our services.</p>
<p>Our website uses cookies to remember visitor preferences, improve browsing experiences, and customize website content. Third-party advertising partners, including Google AdSense, may also use cookies and web beacons to display relevant advertisements based on visitors' browsing activities.</p>
<p>Google may use advertising cookies, including technologies described in its advertising policies, to serve ads to visitors. Visitors can learn more about Google's advertising practices and manage their advertising preferences through <a href="https://policies.google.com/technologies/ads" rel="noopener" target="_blank">Google's official website</a>.</p>
<p>PH Exam Result's Privacy Policy does not cover third-party websites or advertising services. Visitors are encouraged to review the privacy policies of those third parties to understand their data collection and usage practices.</p>
<p>By accessing and using our website, visitors acknowledge and agree to this Privacy Policy.</p>
<p>For questions or concerns regarding this Privacy Policy, please email <a href="mailto:phexamresult@gmail.com">phexamresult@gmail.com</a> or message us at {fb}.</p>
""".replace("{fb}", fb))
        + _card("""
<h2 id="terms">Terms of Service</h2>
<p>By accessing and using PH Exam Result, visitors agree to comply with these Terms of Service.</p>
<p>All examination results, passing rates, schedules, announcements, and educational guides published on this website are provided strictly for general informational purposes. Although we make reasonable efforts to ensure accuracy and provide updated information, we do not guarantee that all published content is complete, accurate, or free from errors or delays.</p>
<p>Visitors are strongly encouraged to verify examination results, official ratings, schedules, and other important information directly through the Professional Regulation Commission (PRC) at <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> or the Civil Service Commission (CSC) at <a href="https://csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.</p>
<p>Official examination results and lists of passers are public records issued by the respective Philippine government agencies. However, original articles, editorial content, statistical summaries, website design, and other original materials published on PH Exam Result belong to this website.</p>
<p>PH Exam Result shall not be held responsible for any losses, damages, errors, omissions, or delays resulting from the use of information published on this website. Visitors use the information provided at their own discretion and responsibility.</p>
""")
        + _card("""
<h2 id="editorial">Editorial &amp; Accuracy Policy</h2>
<p>All examination result listings on PH Exam Result are compiled directly from official public releases issued by the relevant Philippine government agency. When discrepancies are reported, we cross-check against the official source and update the page as quickly as possible.</p>
<p>Our study guides and exam preparation articles are written independently to help examinees plan their review and understand post-exam requirements. Guides are reviewed periodically and updated when official rules or schedules change.</p>
<h2 id="disclaimer">Disclaimer</h2>
<p>PH Exam Result is an independent educational and informational website. We are not affiliated with, endorsed by, or connected to the Professional Regulation Commission (PRC), the Civil Service Commission (CSC), the Supreme Court of the Philippines, DOST-SEI, PNPA, or any Philippine government agency. All official results, passing rates, schedules, and rules must be verified directly on the issuing agency's official website.</p>
<h2 id="removal">Correction &amp; Name Removal Policy</h2>
<p>If you spot an error or wish to request a correction or removal of a published entry, please reach out through our <a href="/contact/">Contact Us</a> page with your full name, the exam name and release date, and the exact page link. Valid correction requests are prioritized promptly.</p>
<p><em>Last updated: December 2026</em></p>
""")
        + FOOT)

    pages["contact/index.html"] = (
        head("Contact Us – PH Exam Result", "Contact PH Exam Result for questions, corrections, or name removal requests.", "contact/")
        + '<h1>Contact Us</h1>'
        + _card(f"""
<p>PH Exam Result welcomes questions, suggestions, feedback, and reports regarding examination results and published information. If you find an error, need clarification, or wish to request the correction or removal of a published name, please email us at <a href="mailto:phexamresult@gmail.com">phexamresult@gmail.com</a> or message us directly via Facebook at {fb}.</p>
<p>For name removal or correction requests, please include your full name as published, the examination name and date, and the URL of the page where your name appears. This information will help us identify and review your request promptly.</p>
<p>We appreciate your feedback and are committed to maintaining accurate, reliable, and accessible examination information for our visitors.</p>
""")
        + FOOT)

    return pages


SUBNAV_CSS = """
.snav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:0 0 12px}
.snav--2{grid-template-columns:repeat(2,minmax(0,1fr))}
.snav--5{grid-template-columns:repeat(5,minmax(0,1fr))}
.snav__item{display:flex;align-items:center;justify-content:center;gap:8px;padding:9px 10px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--text);text-decoration:none;font-size:13.5px;font-weight:600;line-height:1.25;text-align:center;transition:border-color .15s,background-color .15s,color .15s}
.snav__item:hover{border-color:#0a7cff;color:#0a7cff}
.snav__ic{flex:0 0 auto;width:30px;height:30px;border-radius:9px;background:rgba(10,124,255,.1);color:#0a7cff;display:inline-flex;align-items:center;justify-content:center}
.snav__ic svg{width:17px;height:17px}
.snav__lbl{min-width:0}
.snav__item[aria-current="page"]{background:rgba(10,124,255,.1);border-color:#0a7cff;color:#0667d8;font-weight:700}
.snav__item[aria-current="page"] .snav__ic{background:#0a7cff;color:#fff}
.snav__item:focus-visible{outline:3px solid #0a7cff;outline-offset:2px}
@media(max-width:720px){
  .snav--5{display:flex;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}
  .snav--5::-webkit-scrollbar{display:none}
  .snav--5 .snav__item{flex:0 0 auto;min-width:112px}
}
@media(max-width:600px){
  .snav{gap:6px}
  .snav__item{flex-direction:column;gap:5px;padding:8px 6px;font-size:12px}
  .snav__ic{width:32px;height:32px}
}
@media(prefers-color-scheme:dark){
  .snav__ic{background:rgba(10,124,255,.2);color:#7cb8ff}
  .snav__item:hover{border-color:#5b92ff;color:#8bb4ff}
  .snav__item[aria-current="page"]{background:rgba(10,124,255,.22);border-color:#5b92ff;color:#e6efff}
  .snav__item[aria-current="page"] .snav__ic{background:#0a7cff;color:#fff}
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


def exam_subnav(slug, active):
    """Quick icon navigation placed between the main menu and the page heading."""
    s = E(slug)
    tabs = [
        ("passers", "list", "Successful Examinees", f"/{s}/"),
        ("topnotchers", "star", "Topnotchers", f"/results/{s}/topnotchers/"),
        ("schools", "school", "Performance of Schools", f"/results/{s}/schools/"),
    ]
    out = []
    for key, icon, label, href in tabs:
        cur = ' aria-current="page"' if key == active else ""
        svg = (f'<span class="snav__ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               f'{ICON[icon]}</svg></span>')
        out.append(f'<a class="snav__item" href="{href}"{cur}>{svg}<span class="snav__lbl">{E(label)}</span></a>')
    return '<nav class="snav" aria-label="Exam sections">' + "".join(out) + "</nav>"


TABLE_CSS = """
.tablecard{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:8px 16px;margin-top:14px;text-align:left}
.tablecard table{width:100%;border-collapse:collapse}
.tablecard th,.tablecard td{padding:10px 6px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}
.tablecard th{color:var(--mu);font-weight:600}
.tablecard tr:last-child td{border-bottom:none}
"""


def tile(icon, title, desc, cta="", href=None):
    inner = (f'{_icon(icon)}<h2>{E(title)}</h2><p>{E(desc)}</p>'
             + (f'<span class="go">{E(cta)} →</span>' if cta else ""))
    return f'<a class="tile" href="{E(href)}">{inner}</a>' if href else f'<div class="tile">{inner}</div>'


def shell(head, FOOT, title, desc, path, eyebrow, heading, sub, inner, extra_css="", main_page=False, subnav=""):
    """main_page=True: no eyebrow, no brand card (Upcoming Release and Exam Results main pages)."""
    eyebrow_html = "" if main_page else f'<p class="eyebrow">{E(eyebrow)}</p>'
    card_html = "" if main_page else (
        '<div class="brandcard">' + _icon("cap") + '<h2>PH Exam Result</h2>'
        '<p>Connecting students with the information they need.</p><hr>'
        f'<p class="copy">© {datetime.now().year} PH Exam Result. All rights reserved.</p></div>')
    sub_css = SUBNAV_CSS if subnav else ""
    body = (f'<style>{LANDING_CSS}{sub_css}{extra_css}</style>{subnav}<section class="lp">'
            f'{eyebrow_html}<h1>{E(heading)}</h1><p class="sub">{E(sub)}</p>'
            f'{inner}{card_html}</section>')
    return head(title, desc, path) + body + FOOT
