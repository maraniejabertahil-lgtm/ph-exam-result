"""Academic book search page for /books/.
Uses the site's shared layout (shell in pages.py) so it matches Home, About and Contact.
Search runs in the visitor's browser using the public OAPEN Library open-access API (linked to source).
No keys, no accounts, nothing stored on the server. Books are never copied or hosted by this site."""
from pages import shell

SUBJECTS = ["Health Sciences", "Engineering", "Computer Science", "Mathematics", "Natural Sciences",
            "Education", "Business and Accountancy", "Social Sciences", "Humanities", "Law",
            "Agriculture", "General Academic"]

PAGE_CSS = """
.sr{position:absolute;left:-9999px}
.mu{color:var(--mu);font-size:14px}
.bsearch{display:flex;gap:8px;margin:12px 0}
.bsearch input{flex:1;min-width:0;min-height:46px;padding:10px 14px;border:1px solid var(--line);border-radius:999px;background:#fff;color:var(--text);font:inherit;font-size:16px}
.bsearch button{min-height:46px;padding:10px 20px;border:0;border-radius:999px;background:linear-gradient(135deg,#091936,#02344d);color:#fff;font-weight:700;font-size:15px;cursor:pointer;box-shadow:0 6px 16px rgba(9,25,54,.16)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.chips button{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:99px;padding:5px 12px;cursor:pointer;font:600 13px system-ui}
.chips button:hover{border-color:var(--pri,#02344d)}
.bk{display:flex;gap:12px;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:14px;margin:10px 0;text-align:left;box-shadow:var(--shadow-sm)}
.bkph{width:60px;height:90px;border-radius:6px;background:var(--soft,#f3f4f6);border:1px solid var(--line);color:var(--pri,#02344d);display:flex;align-items:center;justify-content:center;font:700 12px system-ui;text-align:center;flex:0 0 auto}
.bk h3{margin:0 0 2px;font-size:1rem;color:var(--text)}
.bk p{margin:2px 0;color:var(--mu);font-size:14px}
.tag{display:inline-block;font-size:12px;border-radius:99px;padding:2px 8px;background:var(--gbg);color:var(--g2);margin:0 4px 4px 0}
.actions{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:6px}
.actions a{display:inline-flex;align-items:center;min-height:38px;padding:6px 14px;border-radius:999px;background:linear-gradient(135deg,#091936,#02344d);color:#fff;font-weight:700;font-size:13.5px;text-decoration:none}
.actions a:hover{opacity:.92}
.note{color:var(--mu);font-size:13px;text-align:left;margin-top:16px}
.bguide{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px 20px;margin:22px 0 6px;text-align:left;line-height:1.68;box-shadow:var(--shadow-sm)}
.bguide h2{font-size:1.15rem;margin:0 0 8px;color:var(--text)}
.bguide h3{font-size:1rem;margin:16px 0 6px;color:var(--text)}
.bguide p{margin:0 0 10px;color:var(--mu);font-size:14.5px}
.bguide ul{margin:0 0 12px;padding-left:20px;color:var(--mu);font-size:14.5px}
.bguide li{margin:4px 0}
.bguide a{color:var(--pri,#02344d);font-weight:600}
"""

BOOKS_JS = """
const RES = document.getElementById("bres"), ST = document.getElementById("bstatus"), Q = document.getElementById("bq");
const LIMIT = 20;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function meta(item, key) {
  return (item.metadata || []).filter(x => x.key === key).map(x => x.value).filter(Boolean);
}

function fromOAPEN(item) {
  const isbn = meta(item, "dc.identifier.isbn")[0] || "";
  const digits = isbn.replace(/[^0-9Xx]/g, "");
  const issued = meta(item, "dc.date.issued")[0] || "";
  return {
    title: meta(item, "dc.title")[0] || item.name || "Untitled",
    authors: meta(item, "dc.contributor.author").join(", "),
    year: issued.slice(0, 4),
    isbn13: digits.length === 13 ? digits : null,
    link: item.handle ? "https://library.oapen.org/handle/" + item.handle : "https://library.oapen.org",
    source: "OAPEN Library",
    tags: ["Open access"]
  };
}

function card(b) {
  const li = el("article", null, "bk");
  const badge = el("div", "OPEN\nBOOK", "bkph");
  const body = el("div");
  body.append(el("h3", b.title));
  body.append(el("p", [b.authors, b.year].filter(Boolean).join(" · ") || "Author unknown"));
  const tags = el("p");
  for (const t of b.tags) tags.append(el("span", t, "tag"));
  if (b.isbn13) tags.append(el("span", "ISBN " + b.isbn13, "tag"));
  tags.append(el("span", b.source, "tag"));
  body.append(tags);
  const actions = el("div", null, "actions");
  const src = el("a", "Open on OAPEN →");
  src.href = b.link;
  src.target = "_blank";
  src.rel = "noopener noreferrer";
  actions.append(src);
  body.append(actions);
  li.append(badge, body);
  return li;
}

async function run(raw) {
  const q = (raw || "").trim();
  RES.replaceChildren();
  if (q.length < 2) { ST.textContent = "Please type at least 2 characters."; return; }
  if (q.length > 100) { ST.textContent = "Please use fewer than 100 characters."; return; }
  ST.textContent = "Searching OAPEN Library…";
  const enc = encodeURIComponent(q);
  const oa = "https://library.oapen.org/rest/search?query=" + enc + "&expand=metadata&limit=" + LIMIT;
  try {
    const r = await fetch(oa, { headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(r.status);
    const data = await r.json();
    const books = (Array.isArray(data) ? data : []).map(fromOAPEN);
    ST.textContent = books.length
      ? books.length + " open-access result(s) for \u201c" + q + "\u201d"
      : "No books found for \u201c" + q + "\u201d. Try another keyword or subject.";
    RES.replaceChildren(...books.map(card));
  } catch (e) {
    ST.textContent = "Could not reach OAPEN Library right now. Please try again in a moment.";
  }
}

document.getElementById("bf").addEventListener("submit", e => { e.preventDefault(); run(Q.value); });
document.querySelectorAll(".subj").forEach(btn => btn.addEventListener("click", () => {
  Q.value = btn.dataset.q;
  run(btn.dataset.q);
}));
"""


def books_page(head, FOOT):
    chips = "".join(f'<button type="button" class="subj" data-q="{s}">{s}</button>' for s in SUBJECTS)
    inner = (
        f"<style>{PAGE_CSS}</style>"
        '<form class="bsearch" id="bf" role="search">'
        '<label for="bq" class="sr">Search books, authors, ISBN, or subjects</label>'
        '<input id="bq" type="search" placeholder="Search books, authors, ISBN, or subjects…" autocomplete="off">'
        '<button type="submit">Search Books</button>'
        "</form>"
        f'<div class="chips" aria-label="Subjects">{chips}</div>'
        '<p class="mu" id="bstatus" role="status" aria-live="polite"></p>'
        '<div id="bres"></div>'
        '<p class="note">Results are queried directly from the <a href="https://library.oapen.org/" rel="noopener" target="_blank">OAPEN Library</a> open-access repository. '
        '"Open on OAPEN" opens the publisher&#39;s official open-access record in a new tab.</p>'
        '<section class="bguide">'
        '<h2>How to Use This Free Academic Library</h2>'
        '<p>This search tool helps Philippine board exam reviewees, college students, and self-learners locate peer-reviewed, '
        'open-access academic monographs and textbooks directly through the OAPEN Library without creating an account or paying a fee.</p>'
        '<h3>Search Tips for Better Results</h3>'
        '<ul>'
        '<li><strong>Use broad subject terms first:</strong> Try core concepts such as &ldquo;human anatomy,&rdquo; '
        '&ldquo;structural analysis,&rdquo; &ldquo;organic chemistry,&rdquo; &ldquo;thermodynamics,&rdquo; or &ldquo;educational psychology.&rdquo;</li>'
        '<li><strong>Combine topic + author or ISBN:</strong> Tap any subject button above to start with foundational references, '
        'then narrow results with an author surname, discipline keyword, or 13-digit ISBN.</li>'
        '<li><strong>Cross-check against current Philippine syllabi:</strong> Tax laws, Philippine Financial Reporting Standards (PFRS), '
        'medical clinical guidelines, and national building codes update over time. Always verify older textbook editions against the '
        'latest official Table of Specifications (TOS) from PRC or Supreme Court Bar syllabi.</li>'
        '</ul>'
        '<h3>Recommended Keywords by Philippine Exam Track</h3>'
        '<ul>'
        '<li><strong>Allied Health &amp; Medical Boards (Nursing, MedTech, PT/OT, RadTech, Pharmacy):</strong> Search &ldquo;anatomy physiology,&rdquo; '
        '&ldquo;microbiology,&rdquo; &ldquo;pharmacology,&rdquo; &ldquo;kinesiology,&rdquo; or &ldquo;medical biochemistry.&rdquo;</li>'
        '<li><strong>Engineering &amp; Architecture (CE, ME, EE, ECE, ChE, Architects):</strong> Search &ldquo;fluid mechanics,&rdquo; '
        '&ldquo;strength of materials,&rdquo; &ldquo;electric circuits,&rdquo; &ldquo;thermodynamics,&rdquo; &ldquo;calculus,&rdquo; or &ldquo;architectural design.&rdquo;</li>'
        '<li><strong>Accountancy, Business &amp; Criminology:</strong> Search &ldquo;financial accounting,&rdquo; &ldquo;cost accounting,&rdquo; '
        '&ldquo;managerial economics,&rdquo; &ldquo;criminology,&rdquo; or &ldquo;forensic science.&rdquo;</li>'
        '<li><strong>Education (LET), Civil Service &amp; DOST-SEI Scholarship:</strong> Search &ldquo;child development,&rdquo; '
        '&ldquo;curriculum assessment,&rdquo; &ldquo;college algebra,&rdquo; &ldquo;statistics probability,&rdquo; or &ldquo;reading comprehension.&rdquo;</li>'
        '</ul>'
        '<h3>About Open-Access Licensing</h3>'
        '<p>PH Exam Result does not host, copy, or redistribute book files. All titles are queried live from the '
        'OAPEN Library repository of peer-reviewed open-access books. '
        'Looking for official Philippine syllabi and curriculum guides? Read our guide on '
        '<a href="/guides/free-official-syllabi-and-review-references/">Where to Find Official Exam Syllabi &amp; Legitimate Free References</a> '
        'or explore our <a href="/study-tips/">Board Exam Study Tips</a>.</p>'
        '</section>'
        f"<script>{BOOKS_JS}</script>"
    )
    return shell(
        head, FOOT,
        "Academic Book Search – PH Exam Result",
        "Search free open-access academic books by title, author, ISBN, or subject from OAPEN Library for Philippine board exam review.",
        "books/",
        "ACADEMIC LIBRARY",
        "Academic Book Search",
        "Search peer-reviewed open-access academic books from the OAPEN Library. No account needed.",
        inner,
    )
