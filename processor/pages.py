"""Shared layout (shell, subnavs, tiles) and content pages: Home, About, Mission, Policies, Contact, 404."""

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
}


def _icon(name):
    return (f'<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[name]}</svg></span>')


def _fb(CFG):
    url = CFG.get("facebook_url")
    return f'<a href="{E(url)}" rel="noopener" target="_blank">the PH Exam Result Facebook Page</a>' if url else "the PH Exam Result Facebook Page"


LANDING_CSS = """.lp{text-align:center;font-family:"Sofia Sans",system-ui,-apple-system,"Segoe UI",sans-serif}.hero{background:linear-gradient(135deg,#091936 0%,#02344d 100%);color:#fff;border-radius:26px;padding:28px 16px 24px;margin:6px 0 20px;box-shadow:0 22px 46px -14px rgba(9,25,54,.30)}.hero .eyebrow{display:inline-block;color:var(--cyan,#a6e5ff);background:rgba(255,255,255,.11);border:1px solid rgba(166,229,255,.26);font:700 11.5px/1.2 "Sofia Sans",sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:6px 13px;border-radius:999px;margin:0 0 12px}.eyebrow{display:inline-block;color:var(--pri,#02344d);background:rgba(2,52,77,.09);font:700 11.5px/1.2 "Sofia Sans",sans-serif;letter-spacing:.10em;text-transform:uppercase;padding:6px 13px;border-radius:999px;margin:0 0 12px}.lp h1{font-family:"Sofia Sans Condensed",system-ui,sans-serif;font-weight:800;margin:4px 0 8px;font-size:clamp(2rem,8vw,3.1rem);line-height:1.05;letter-spacing:.01em;text-transform:uppercase;color:var(--ink,#091936)}.hero h1{color:#fff}.hero h1 span{display:block;color:var(--cream,#eef0df);font-size:.72em;margin-top:4px}.sub{color:var(--mu);margin:0 auto 16px;max-width:620px;line-height:1.6;font-size:15.5px}.hero .sub{color:rgba(255,255,255,.88)}.hero-cta{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin:16px 0 2px}.btn{display:inline-flex;align-items:center;justify-content:center;min-height:46px;background:#fff;color:var(--ink,#091936);padding:11px 22px;border-radius:999px;text-decoration:none;font-weight:700;font-size:15px;border:1.5px solid #fff;cursor:pointer;transition:transform .14s,background-color .15s,color .15s;box-shadow:0 8px 20px rgba(0,0,0,.14)}.btn:hover{background:var(--cream,#eef0df);color:var(--ink,#091936);transform:translateY(-1px)}.btn--ghost{background:transparent;color:#fff;border:1.5px solid rgba(255,255,255,.5);box-shadow:none}.btn--ghost:hover{background:rgba(255,255,255,.14);border-color:#fff;color:#fff}.lp > .btn,.card .btn{background:linear-gradient(135deg,#091936,#02344d);color:#fff;border-color:#091936;box-shadow:0 8px 20px rgba(9,25,54,.18)}.lp > .btn--ghost,.card .btn--ghost{background:#fff;color:var(--ink,#091936);border:1.5px solid var(--ink,#091936);box-shadow:none}.lp > .btn--ghost:hover,.card .btn--ghost:hover{background:linear-gradient(135deg,#091936,#02344d);color:#fff}.hsearch{max-width:650px;margin:16px auto 0;background:#fff;border-radius:20px;padding:12px;text-align:left;box-shadow:0 14px 32px rgba(9,25,54,.24);color:var(--text)}.hsearch-row{display:flex;gap:8px;flex-wrap:wrap}.hsearch select,.hsearch input{flex:1;min-width:170px;padding:11px 12px;border:1px solid var(--line);border-radius:12px;background:var(--soft,#f3f4f6);color:var(--text);font:500 16px "Sofia Sans",system-ui,sans-serif;min-height:46px}.hsearch input:focus,.hsearch select:focus{outline:2px solid var(--pri,#02344d);outline-offset:1px;border-color:var(--pri,#02344d);background:#fff}.hsearch-res{margin:10px 0 0;padding:0;list-style:none;max-height:240px;overflow-y:auto}.hsearch-res li{padding:10px;border-bottom:1px solid var(--line);font-size:14.5px;display:flex;justify-content:space-between;gap:8px;align-items:center}.hsearch-res li:last-child{border-bottom:none}.hsearch-res a{color:var(--pri,#02344d);font-weight:700;white-space:nowrap}.hsearch-note{font-size:13px;color:var(--mu);margin:8px 2px 0}.sec-h{text-align:left;margin:24px 0 10px;display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}.sec-h h2{margin:0;font-family:"Sofia Sans Condensed",sans-serif;font-weight:800;font-size:1.45rem;text-transform:uppercase;letter-spacing:.01em;color:var(--ink,#091936)}.sec-h a{font-size:14px;color:var(--pri,#02344d);font-weight:700}.relgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;text-align:left}.relcard{display:block;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .14s,box-shadow .15s}.relcard:hover{border-color:var(--pri,#02344d);transform:translateY(-2px);box-shadow:var(--shadow)}.relcard h3{margin:0 0 4px;font-size:1.05rem;font-weight:700;line-height:1.3;color:var(--ink,#091936)}.relmeta{font-size:13.5px;color:var(--mu);margin:0 0 10px}.rbar{height:8px;border-radius:99px;background:var(--soft,#f3f4f6);overflow:hidden;margin:8px 0 5px}.rbar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#091936,#02344d 65%,#2f6f30)}.rstat{display:flex;justify-content:space-between;font-size:13px;color:var(--mu)}.agrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;text-align:left}.acard{display:block;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .14s}.acard:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}.acard h3{margin:8px 0 4px;font-size:1.02rem;font-weight:700;color:var(--ink,#091936)}.acard p{margin:0;font-size:14px;color:var(--mu);line-height:1.52}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.tile{display:block;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:20px 18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .14s;text-align:left}.tile:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}
.ic{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:14px;background:var(--soft,#f3f4f6);color:var(--pri,#02344d);margin-bottom:8px}.ic svg{width:22px;height:22px}.tile h2{margin:0 0 6px;font-family:"Sofia Sans",sans-serif;font-weight:700;font-size:1.08rem;color:var(--ink,#091936)}.tile p{margin:0 0 8px;color:var(--mu);font-size:14.5px;line-height:1.55}.go{color:var(--pri,#02344d);font-weight:700;font-size:14px}.edcard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:24px;padding:22px;margin-top:20px;text-align:left;line-height:1.68;box-shadow:var(--shadow-sm)}.edcard h2{margin:0 0 8px;font-family:"Sofia Sans Condensed",sans-serif;font-size:1.45rem;text-transform:uppercase;color:var(--ink,#091936)}.edcard h3{margin:16px 0 6px;font-size:1.05rem;color:var(--ink,#091936)}.edcard p,.edcard li{margin:0 0 10px;color:var(--mu);font-size:15px}.edcard ul{margin:0 0 10px;padding-left:20px}.edcard a{color:var(--pri,#02344d);font-weight:700}.brandcard{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:22px 16px;margin-top:18px;text-align:center;box-shadow:var(--shadow-sm)}.brandcard h2{margin:6px 0 4px;color:var(--ink,#091936)}.brandcard p{margin:0;color:var(--mu);font-size:14px}.brandcard hr{border:0;border-top:1px solid var(--line);margin:14px 0 10px}.copy{color:var(--mu);font-size:13px;margin:0}.spot-banner{background:linear-gradient(135deg,#091936 0%,#02344d 100%);color:#fff;border-radius:26px;padding:26px 18px;margin:10px 0 18px;box-shadow:0 22px 46px -14px rgba(9,25,54,.28);text-align:center}.spot-banner .spot-eye{font:700 11.5px/1.2 "Sofia Sans",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#d7e8f2;margin:0 0 8px}.spot-banner h2{font-family:"Sofia Sans Condensed",sans-serif;font-weight:800;font-size:clamp(1.75rem,7.2vw,2.8rem);line-height:1.02;text-transform:uppercase;color:#fff;margin:0 0 8px}.spot-banner .spot-sub{color:var(--cream,#eef0df);font-size:15px;margin:0 0 14px}@media(max-width:720px){.agrid{grid-template-columns:1fr 1fr}.relgrid{grid-template-columns:1fr}}@media(max-width:520px){
  .grid,.agrid{grid-template-columns:1fr}
  .hero{padding:22px 14px 20px;border-radius:22px}
  .hero-cta .btn{width:100%}
  .hsearch-row{flex-direction:column}
  .hsearch select,.hsearch input{width:100%;min-width:0}
  .edcard{padding:18px 16px}
}"""


HOME_JS = """(function(){
  var sel = document.getElementById("hsel"), inp = document.getElementById("hsq"),
      out = document.getElementById("hsres"), note = document.getElementById("hsnote"),
      rel = document.getElementById("relbox"), cache = {}, exams = [];
  if (!sel || !inp || !rel) return;
  function mk(t, txt, c) { var e = document.createElement(t); if (txt != null) e.textContent = txt; if (c) e.className = c; return e; }
  function renderLatest() {
    if (!exams.length) return;
    rel.replaceChildren();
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
    if (exams.length) {
      sel.replaceChildren();
      exams.forEach(function(e) {
        var o = mk("option", e.exam + " · " + e.month + " " + e.year);
        o.value = e.slug; sel.appendChild(o);
      });
    }
    renderLatest();
  }).catch(function(){ renderLatest(); });
  inp.addEventListener("input", doSearch);
  sel.addEventListener("change", doSearch);
})();"""


def _ssr_exam_options(exams):
    if not exams:
        return '<option value="">No live results listed yet</option>'
    return "".join(
        f'<option value="{E(d["meta"]["slug"], quote=True)}">'
        f'{E(d["meta"]["exam"])} &middot; {E(d["meta"]["month"])} {E(str(d["meta"]["year"]))}</option>'
        for d in exams
    )


def _ssr_latest_cards(exams):
    if not exams:
        return '<p class="sub">New official releases appear here automatically as soon as they are published by official agencies.</p>'
    cards = []
    for d in exams[:6]:
        m = d["meta"]
        slug = E(m["slug"], quote=True)
        sub = f'{E(m["month"])} {E(str(m["year"]))}'
        if m.get("published_on"):
            sub += f' &middot; Released {E(m["published_on"])}'
        passed, examinees = m.get("passed"), m.get("examinees")
        if passed and examinees:
            pct = min(100.0, round((passed / examinees) * 1000) / 10)
            stat = (
                f'<div class="rbar"><i style="width:{pct:.1f}%"></i></div>'
                f'<div class="rstat"><span>{passed:,} / {examinees:,} passed</span>'
                f'<strong>{pct:.1f}%</strong></div>'
            )
        else:
            cnt = len(d.get("passers") or [])
            stat = f'<p class="go">{cnt:,} passers listed &middot; View full list →</p>'
        cards.append(f'<a class="relcard" href="/results/{slug}/"><h3>{E(m["exam"])}</h3><p class="relmeta">{sub}</p>{stat}</a>')
    return "".join(cards)


def landing_page(head, FOOT, CFG, exams=None):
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
        ("search", "Academic Books", "Search free open-access academic textbooks and monographs from OAPEN.", "Browse books", "/books/"),
        ("shield", "Privacy Policy & Terms", "Privacy policy, terms of use, accuracy notes, and name removal requests.", "Read privacy policy", "/policies/"),
        ("headset", "Contact Us", "Report errors, ask questions, or request a name correction.", "Get in touch", "/contact/"),
    ]
    tile_html = "".join(
        f'<a class="tile" href="{href}">{_icon(ic)}<h2>{title}</h2><p>{desc}</p><span class="go">{cta} →</span></a>'
        for ic, title, desc, cta, href in tiles
    )
    ssr_opts = _ssr_exam_options(exams or [])
    ssr_cards = _ssr_latest_cards(exams or [])
    site_url = (CFG.get("site_url") or "https://phexamresult.com").rstrip("/")
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": "PH Exam Result",
            "url": site_url + "/",
            "logo": site_url + "/favicon-512.png",
            "email": "contact@phexamresult.com",
            "description": "Independent Philippine examination results directory, post-exam guides, and free student review tools.",
        },
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "PH Exam Result",
            "url": site_url + "/",
        },
    ]
    body = (
        f'<style>{LANDING_CSS}</style><section class="lp">'
        '<div class="hero">'
        '<p class="eyebrow">INDEPENDENT PHILIPPINE EXAM PORTAL</p>'
        '<h1>Find Official Exam Results<span>Fast &amp; Verified in One Place</span></h1>'
        '<p class="sub">Search recent Philippine licensure passers, view passing rates and school summaries, '
        'and stay updated on upcoming PRC, CSC, Bar, DOST-SEI, and PNPA releases.</p>'
        '<div class="hsearch" role="search">'
        '<div class="hsearch-row">'
        f'<select id="hsel" aria-label="Select examination">{ssr_opts}</select>'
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
        f'<div class="relgrid" id="relbox">{ssr_cards}</div>'
        '<div class="sec-h"><h2>Exam Agencies</h2></div>'
        f'<div class="agrid">{agency_html}</div>'
        '<div class="sec-h"><h2>Featured Guides &amp; Free Tools</h2><a href="/guides/">All guides →</a></div>'
        '<div class="grid">'
        f'<a class="tile" href="/cscreviewer/">{_icon("cap")}<h2>CSC Visual Reviewer</h2><p>94 plain-English lessons, 6 cheat sheets, 36 explained Q&amp;A, and 15 timed mock exams.</p><span class="go">Start reviewing →</span></a>'
        f'<a class="tile" href="/tools/rating-calculator/">{_icon("target")}<h2>Board Exam Rating Calculator</h2><p>Estimate your PRC weighted general average and check minimum subject score floors right in your browser.</p><span class="go">Open tool →</span></a>'
        f'<a class="tile" href="/tools/csc-checker/">{_icon("list")}<h2>CSC Score Checker</h2><p>Check mock test scores using the official 150 (Pro) and 145 (Subpro) scored items or OCSERGS weights.</p><span class="go">Open tool →</span></a>'
        f'<a class="tile" href="/guides/prc-leris-initial-registration/">{_icon("book")}<h2>PRC LERIS Registration Guide</h2><p>Step-by-step walkthrough for online appointments, required documents, fees, and claiming your PRC ID.</p><span class="go">Read guide →</span></a>'
        f'<a class="tile" href="/guides/prc-oath-taking-guide/">{_icon("cap")}<h2>Oath-Taking Guide</h2><p>What to bring, dress code tips, online vs. face-to-face schedules, and how to book your oath slot early.</p><span class="go">Read guide →</span></a>'
        f'<a class="tile" href="/guides/how-board-passing-rates-work/">{_icon("star")}<h2>How Passing Rates Work</h2><p>Understand national passing percentages, conditional status, and top-performing school rankings clearly.</p><span class="go">Read guide →</span></a>'
        f'<a class="tile" href="/guides/how-to-spot-fake-exam-result-links/">{_icon("shield")}<h2>Spot Fake Result Links</h2><p>Protect your personal details from scam pages, phishing forms, and misleading social media announcements.</p><span class="go">Read guide →</span></a>'
        '</div>'
        '<div class="sec-h"><h2>Guides &amp; Transparency</h2><a href="/about/">About Us →</a></div>'
        f'<div class="grid">{tile_html}</div>'
        '<section class="edcard" aria-label="How PH Exam Result verifies information and frequently asked questions">'
        '<h2>How PH Exam Result Verifies Public Announcements</h2>'
        '<p>Every exam summary published on PH Exam Result is checked directly against official public announcements issued by Philippine government authorities—including the '
        '<a href="https://www.prc.gov.ph" rel="noopener" target="_blank">Professional Regulation Commission (PRC)</a>, '
        '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">Civil Service Commission (CSC)</a>, '
        'the <a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">Supreme Court of the Philippines</a>, '
        '<a href="https://sei.dost.gov.ph/" rel="noopener" target="_blank">DOST-SEI</a>, and the '
        '<a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">Philippine National Police Academy</a>. '
        'Along with fast alphabetical lookup, recent PDF releases include viewable official document page scans whenever publicly released.</p>'
        '<h3>Frequently Asked Questions</h3>'
        '<ul>'
        '<li><strong>Does PH Exam Result show individual subject grades?</strong> No. Official agencies keep personal subject ratings private. To inspect your official scores after passing or failing, sign in to the issuing portal such as PRC LERIS or CSC OCSERGS using your examinee number or Notice of Admission (NOA).</li>'
        '<li><strong>Why are my guides and tools free without sign-in?</strong> All 20 <a href="/guides/">exam guides</a>, the <a href="/books/">Academic Book Search</a>, and client-side tools like our Rating Calculator run directly in your browser without accounts or paywalls.</li>'
        '<li><strong>Can I request a name correction or removal?</strong> Yes. Visit the <a href="/contact/">Contact</a> page or read the <a href="/policies/#removal">Name Removal Policy</a> to send your exam title and page URL.</li>'
        '</ul>'
        '</section>'
        '<div class="brandcard">' + _icon("cap") + '<h2>PH Exam Result</h2>'
        '<p>Independent educational directory. Always verify official results directly on the issuing government agency website.</p><hr>'
        f'<p class="copy">© {datetime.now().year} PH Exam Result · <a href="/about/">About</a> · <a href="/mission/">Mission</a> · <a href="/policies/">Privacy Policy</a> · <a href="/contact/">Contact</a></p></div>'
        f'<script>{HOME_JS}</script>'
        '</section>'
    )
    return head("PH Exam Result – Philippine Board & Licensure Exam Results",
                "Search official Philippine licensure passer lists, passing rates, schedules, and guides for PRC, CSC, Bar, DOST-SEI, and PNPA exams.",
                jsonld=jsonld) + body + FOOT


def _card(inner):
    return f'<section class="card" style="line-height:1.68">{inner}</section>'


def static_pages(head, FOOT, CFG):
    fb = _fb(CFG)
    pages = {}
    pages["about/index.html"] = (
        head("About – PH Exam Result", "Meet the Filipino solo creator behind PH Exam Result and see how I check public exam releases, write guides, and build free examinee tools.", "about/")
        + "<h1>About PH Exam Result</h1>"
        + _card(f"""
<h2>Why I Started This Site</h2>
<p>Hi! I run PH Exam Result as an independent solo project in the Philippines. I started building it after watching friends and younger relatives spend hours waiting for heavy government PDFs to finish loading on prepaid mobile data on release day.</p>
<p>When a major board exam comes out, you usually just want a fast answer to two questions: did I make the list, and what do I do next? Instead of making you scroll through 80-page files or guesswork posts on social media, I organize public announcements into clean A to Z pages paired with simple guides on registration, oath-taking, and rating checks.</p>
<h2>What I Built Here</h2>
<ul>
<li><strong>Fast, Searchable Passers Lists:</strong> Alphabetical rosters, Topnotchers summaries, and School Performance breakdowns from official Professional Regulation Commission (PRC) releases, plus agency hubs for the Civil Service Commission (CSC), Supreme Court Bar and Shari&#39;ah exams, DOST-SEI Scholarships, and the PNPA Cadet Admission Test.</li>
<li><strong>Original Review &amp; Post-Exam Guides:</strong> I wrote <a href="/guides/">20 plain-English guides</a> covering LERIS initial registration, oath-taking steps, CPD renewal, R.A. 1080 eligibility, reading PRC rating sheets, approved calculators, and spotting fake links.</li>
<li><strong>Free Browser Tools &amp; CSC Reviewer:</strong> Client-side utilities under <a href="/tools/">Free Tools</a> (Rating Calculator, CSC Score Checker, and I Passed! Share Card Maker), an <a href="/books/">Academic Book Search</a>, and a full <a href="/cscreviewer/">CSC Visual Reviewer</a> with 94 lessons and timed mocks.</li>
</ul>
<h2>How I Verify Every Release</h2>
<p>I cross-check each list directly against the official public announcement from the issuing Philippine government agency before publishing it. When the agency posts official PDF pages, I keep page-scan references and direct source links so you can double-check any entry yourself.</p>
<h2>Independent Status &amp; Corrections</h2>
<p>PH Exam Result is a personal, independent website. I&#39;m not connected to, endorsed by, or part of the PRC, CSC, the Supreme Court of the Philippines, DOST-SEI, PNPA, or any government office. Official ratings, LERIS slots, and certificates only happen on government portals.</p>
<p>Notice a spelling typo or want a name updated or removed? Email me at <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> (contact [at] phexamresult.com) or message {fb}.</p>
""")
        + FOOT)
    pages["mission/index.html"] = (
        head("Mission – PH Exam Result", "Why I run PH Exam Result without sign-ups, paywalls, or clickbait during stressful exam release weeks.", "mission/")
        + "<h1>My Mission</h1>"
        + _card("""
<h2>Keeping Exam Information Calm, Fast, and Free</h2>
<p>Waiting for national exam results is nerve-racking enough without broken links, confusing pop-ups, or clickbait posts. My goal with PH Exam Result is simple: give Filipino examinees a quiet, fast place to check public releases and understand their next steps in plain language.</p>
<h2>Four Standards I Follow on Every Page</h2>
<ul>
<li><strong>Built for Slow Mobile Connections:</strong> Lots of examinees and parents check lists from the provinces on mobile data. Every results page here is lightweight static HTML with A to Z filtering, so you don&#39;t have to download huge PDFs just to find one surname.</li>
<li><strong>Anchored to Official Releases:</strong> I don&#39;t post leaked guesses or rumor threads. Confirmed release facts stay separated from general review tips, and every schedule or result points straight back to the official agency website.</li>
<li><strong>Useful Context After You Search:</strong> Finding your name (or coming up short) leads right into questions about LERIS slots, oath-taking dress codes, OCSERGS ratings, or refresher rules. That&#39;s why I link directly to my <a href="/guides/">20 guides</a> and <a href="/study-tips/">Study Tips</a> right beside the lists.</li>
<li><strong>Zero Passwords or Personal Data Required:</strong> You never need an account to read a guide, take a CSC mock test, or use the calculators. I&#39;ll never ask for your PRC LERIS password, Notice of Admission copy, or payment, and I share tips on staying safe in my <a href="/guides/how-to-spot-fake-exam-result-links/">Fake Result Link Safety Guide</a>.</li>
</ul>
<h2>Why Written Guidance Matters to Me</h2>
<p>A raw wall of names leaves newly minted professionals guessing what happens next. Whether you need to book your initial PRC registration, plan a retake with the Rating Calculator, or review Civil Service topics from scratch, I want you to leave with clear, honest answers.</p>
<h2>Keeping Pages Up to Date</h2>
<p>I regularly update my guides, calculator formulas, and review notes whenever PRC or CSC rules change. If something looks outdated or you spot a mistake, please let me know through the <a href="/contact/">Contact</a> page so I can fix it right away.</p>
""")
        + FOOT)
    pages["policies/index.html"] = (
        head("Privacy Policy & Terms – PH Exam Result", "Privacy policy, terms of use, accuracy notes, and name removal policy for PH Exam Result.", "policies/")
        + "<h1>Privacy Policy &amp; Terms</h1>"
        + _card("""
<h2 id="privacy">Privacy Policy</h2>
<p>I respect your privacy whenever you browse PH Exam Result. Because I don&#39;t require logins or accounts, my tools keep your quiz progress, bookmarks, and calculations inside your own browser instead of uploading them to a user database.</p>
<p>Like most websites, my hosting provider (Cloudflare) and basic analytics process standard technical logs such as IP addresses, browser type, visited pages, and timestamps so the site stays fast and protected against automated abuse.</p>
<p>I use cookies to remember basic preferences and may work with advertising partners, including Google AdSense, to help keep study guides and tools free. Third-party vendors, including Google, use cookies to serve ads based on your prior visits to this website or other websites on the internet.</p>
<p>You can read how Google handles advertising cookies and opt out of personalized ads anytime on <a href="https://policies.google.com/technologies/ads" rel="noopener" target="_blank">Google&#39;s Advertising Policy page</a> or through <a href="https://myadcenter.google.com/" rel="noopener" target="_blank">Google My Ad Center</a>. This Privacy Policy only applies to PH Exam Result and doesn&#39;t cover external government or partner websites.</p>
<p>By using PH Exam Result, you agree to this Privacy Policy. If you have any privacy questions, please email me at <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> (contact [at] phexamresult.com) or message {fb}.</p>
""".replace("{fb}", fb))
        + _card("""
<h2 id="terms">Terms of Use</h2>
<p>By visiting PH Exam Result, you agree to use the information and study tools responsibly for personal, non-commercial reference.</p>
<p>Although I cross-check every release, schedule, passing rate, and guide carefully against official notices, typos or delays can still happen. I don&#39;t guarantee that every page is complete or error-free.</p>
<p>Please always confirm final examination results, individual ratings, room assignments, and official schedules directly on the issuing agency&#39;s website, such as <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> for PRC or <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> for Civil Service.</p>
<p>Official lists of passers are public records issued by Philippine government agencies. Original articles, study guides, tool layouts, and code published here belong to PH Exam Result and may not be scraped or resold as commercial packages.</p>
""")
        + _card("""
<h2 id="editorial">Accuracy &amp; Updates</h2>
<p>All passer lists and score summaries here come from public releases posted by Philippine examination agencies. Whenever a reader points out a formatting slip or broken link, I re-check the official source and correct it as soon as I can.</p>
<h2 id="disclaimer">Independent Disclaimer</h2>
<p>PH Exam Result is an independent educational website run by a solo creator. It is not affiliated with, endorsed by, or connected to the Professional Regulation Commission (PRC), the Civil Service Commission (CSC), the Supreme Court of the Philippines, DOST-SEI, PNPA, or any Philippine government agency.</p>
<h2 id="removal">Name Correction &amp; Removal Policy</h2>
<p>If your name appears with a spelling typo or you&#39;d like your entry removed from a hosted release page, please send me your full name, exam title, and page URL via the <a href="/contact/">Contact</a> page. I prioritize genuine correction and privacy requests right away.</p>
<p><em>Last updated: December 2026</em></p>
""")
        + FOOT)
    pages["contact/index.html"] = (
        head("Contact – PH Exam Result", "Contact me for name corrections, removal requests, broken link reports, or guide suggestions on PH Exam Result.", "contact/")
        + "<h1>Contact Me</h1>"
        + _card(f"""
<h2>How to Reach Me</h2>
<p>I welcome accuracy corrections, broken-link reports, name removal requests, and study guide suggestions from examinees, teachers, and parents. You can email me directly at <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> (write it as contact [at] phexamresult.com) or send a message via {fb}.</p>
<h2>Name Correction or Removal Requests</h2>
<p>If a name on this site has a spelling mismatch compared to the official government PDF, or if you&#39;d like an entry removed from a results page, please include these three details so I can verify and update it fast:</p>
<ul>
<li><strong>Full name shown on the page</strong> (plus the corrected spelling, if asking for a fix)</li>
<li><strong>Exam title, month, and year</strong> (for example, Physical Therapists Licensure Examination, December 2026)</li>
<li><strong>Exact page URL</strong> where the name appears</li>
</ul>
<p>I check correction and privacy requests against the official agency release and usually process valid updates within 24 to 72 hours.</p>
<h2>Reporting Missing Releases or Tool Bugs</h2>
<p>Spot a calculator hiccup, an outdated schedule item, or a newly posted exam that isn&#39;t up yet? Email the official announcement link or a short note to <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a> and I&#39;ll inspect it.</p>
<h2>Before You Message</h2>
<p>Remember that PH Exam Result is an independent site, <strong>not</strong> the PRC, CSC, Supreme Court, DOST-SEI, or PNPA. I can&#39;t look up private subject grades, reset LERIS passwords, issue rating certificates, or reschedule oath slots. Please <strong>never send</strong> your LERIS login, NOA copy, payment receipts, or government ID photos. For official account support, go straight to <a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> or <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.</p>
""")
        + FOOT)
    return pages


def not_found_page(head, FOOT):
    inner = (
        '<section class="edcard" style="text-align:center;max-width:680px;margin:24px auto;">'
        '<p class="eyebrow">404 NOT FOUND</p>'
        '<h1 style="margin:6px 0 10px;">Page Not Found</h1>'
        '<p style="max-width:540px;margin:0 auto 18px;">The page you requested could not be found. It may have been moved, '
        'had a typo in the address, or expired past our active exam retention window.</p>'
        '<div class="hero-cta" style="margin-bottom:18px;">'
        '<a class="btn" href="/">Go to Homepage</a>'
        '<a class="btn btn--ghost" href="/results/">Browse Exam Results</a>'
        '<a class="btn btn--ghost" href="/guides/">Read Exam Guides</a>'
        '</div>'
        '<p class="mu" style="margin-bottom:0;font-size:13.5px;">Looking for a specific board release or want to report a broken link? '
        'Visit <a href="/upcoming/">Upcoming Releases</a> or <a href="/contact/">Contact Us</a>.</p>'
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
        '<p>Connecting students with the information they need.</p><hr>'
        f'<p class="copy">© {datetime.now().year} PH Exam Result. All rights reserved.</p></div>')
    sub_css = SUBNAV_CSS if subnav else ""
    body = (f'<style>{LANDING_CSS}{sub_css}{extra_css}</style>{subnav}<section class="lp">'
            f'{eyebrow_html}<h1>{E(heading)}</h1><p class="sub">{E(sub)}</p>'
            f'{inner}{card_html}</section>')
    return head(title, desc, path, noindex=noindex) + body + FOOT
