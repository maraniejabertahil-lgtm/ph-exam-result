"""Academic book search page for /books/.
Uses the site's shared layout (shell in pages.py) so it matches Home, About and Contact.
Search runs in the visitor's browser using two free public sources:
the Internet Archive (embedded reader on this page) and the OAPEN Library (open-access books, linked to source).
No keys, no accounts, nothing stored on the server. Books are never copied or downloaded by this site."""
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
.bk img,.bkph{width:60px;height:90px;object-fit:cover;border-radius:6px;background:var(--line);flex:0 0 auto}
.bk h3{margin:0 0 2px;font-size:1rem;color:var(--text)}
.bk p{margin:2px 0;color:var(--mu);font-size:14px}
.tag{display:inline-block;font-size:12px;border-radius:99px;padding:2px 8px;background:var(--gbg);color:var(--g2);margin:0 4px 4px 0}
.actions{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:6px}
.actions button{min-height:40px;padding:8px 16px;border:0;border-radius:999px;background:linear-gradient(135deg,#091936,#02344d);color:#fff;font-weight:700;cursor:pointer;font-size:14px}
.actions a{font-size:14px}
#reader{margin:12px 0;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:10px}
#reader .rhead{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px}
#reader .rhead strong{font-size:15px;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#reader .rhead button{padding:6px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);cursor:pointer;font:600 13px system-ui;flex:0 0 auto}
#reader iframe{width:100%;height:70vh;min-height:420px;border:0;border-radius:8px;background:var(--bg)}
#reader .rsrc{font-size:13px;color:var(--mu);margin:8px 0 0}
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
const READER = document.getElementById("reader");
const LIMIT = 20;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function fromIA(d) {
  const creator = Array.isArray(d.creator) ? d.creator.join(", ") : (d.creator || "");
  return {
    title: d.title || "Untitled",
    authors: creator,
    year: d.year ? String(d.year) : "",
    isbn13: null,
    cover: d.identifier ? "https://archive.org/services/img/" + encodeURIComponent(d.identifier) : "",
    link: d.identifier ? "https://archive.org/details/" + encodeURIComponent(d.identifier) : "https://archive.org",
    embed: d.identifier ? "https://archive.org/embed/" + encodeURIComponent(d.identifier) : "",
    source: "Internet Archive",
    tags: []
  };
}

function meta(item, key) {
  const m = (item.metadata || []).filter(x => x.key === key).map(x => x.value).filter(Boolean);
  return m;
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
    cover: "",
    link: item.handle ? "https://library.oapen.org/handle/" + item.handle : "https://library.oapen.org",
    embed: "",
    source: "OAPEN Library",
    tags: ["Open access"]
  };
}

// Same ISBN-13 means the same book: merge and show every source. Otherwise keep books separate.
function merge(list) {
  const seen = new Map(), out = [];
  for (const b of list) {
    if (b.isbn13 && seen.has(b.isbn13)) {
      const o = seen.get(b.isbn13);
      o.tags = [...new Set([...o.tags, ...b.tags])];
      o.sources.push(b.source);
      if (!o.embed && b.embed) o.embed = b.embed;
      continue;
    }
    b.sources = [b.source];
    out.push(b);
    if (b.isbn13) seen.set(b.isbn13, b);
  }
  return out;
}

function openReader(b) {
  READER.replaceChildren();
  READER.hidden = false;
  const head = el("div", null, "rhead");
  head.append(el("strong", b.title));
  const close = el("button", "Close reader");
  close.type = "button";
  close.onclick = () => { READER.replaceChildren(); READER.hidden = true; };
  head.append(close);
  const frame = el("iframe");
  frame.src = b.embed;
  frame.title = "Reader: " + b.title;
  frame.loading = "lazy";
  frame.allowFullscreen = true;
  READER.append(head, frame, el("p", "Shown from " + b.sources.join(" & ") + ". The Internet Archive controls what can be viewed.", "rsrc"));
  READER.scrollIntoView({ behavior: "smooth", block: "start" });
}

function card(b) {
  const li = el("article", null, "bk");
  let img;
  if (b.cover) {
    img = el("img");
    img.src = b.cover;
    img.alt = "Cover of " + b.title;
    img.loading = "lazy";
    img.onerror = () => img.replaceWith(el("div", null, "bkph"));
  } else {
    img = el("div", null, "bkph");
  }
  const body = el("div");
  body.append(el("h3", b.title));
  body.append(el("p", [b.authors, b.year].filter(Boolean).join(" · ") || "Author unknown"));
  const tags = el("p");
  for (const t of b.tags) tags.append(el("span", t, "tag"));
  tags.append(el("span", "From " + b.sources.join(" & "), "tag"));
  body.append(tags);
  const actions = el("div", null, "actions");
  if (b.embed) {
    const read = el("button", "Read here");
    read.type = "button";
    read.onclick = () => openReader(b);
    actions.append(read);
  }
  const src = el("a", b.embed ? "Source →" : "Open book →");
  src.href = b.link;
  src.target = "_blank";
  src.rel = "noopener";
  actions.append(src);
  body.append(actions);
  li.append(img, body);
  return li;
}

async function run(raw) {
  const q = (raw || "").trim();
  RES.replaceChildren();
  READER.replaceChildren();
  READER.hidden = true;
  if (q.length < 2) { ST.textContent = "Please type at least 2 characters."; return; }
  if (q.length > 100) { ST.textContent = "Please use fewer than 100 characters."; return; }
  ST.textContent = "Searching…";
  const enc = encodeURIComponent(q);
  const ia = "https://archive.org/advancedsearch.php?q=" + encodeURIComponent("(" + q + ") AND mediatype:texts")
           + "&fl[]=identifier&fl[]=title&fl[]=creator&fl[]=year&rows=" + LIMIT + "&page=1&output=json";
  const oa = "https://library.oapen.org/rest/search?query=" + enc + "&expand=metadata&limit=" + LIMIT;
  const get = (u, json) => fetch(u, json ? { headers: { Accept: "application/json" } } : undefined)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const results = await Promise.allSettled([get(ia), get(oa, true)]);
  const list = [], failed = [];
  if (results[0].status === "fulfilled") list.push(...((results[0].value.response || {}).docs || []).map(fromIA));
  else failed.push("Internet Archive");
  if (results[1].status === "fulfilled") list.push(...(Array.isArray(results[1].value) ? results[1].value : []).map(fromOAPEN));
  else failed.push("OAPEN Library");
  const books = merge(list);
  ST.textContent = books.length
    ? books.length + " result(s) for \u201c" + q + "\u201d"
    : "No books found for \u201c" + q + "\u201d. Try another word or spelling.";
  if (failed.length) ST.textContent += " (" + failed.join(", ") + " did not respond.)";
  RES.replaceChildren(...books.map(card));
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
        '<div id="reader" hidden></div>'
        '<div id="bres"></div>'
        '<p class="note">Results come from the Internet Archive and the OAPEN Library. '
        '"Read here" opens the Internet Archive\'s reader on this page. "Open book" takes you to the OAPEN Library. '
        'Check each source for its current terms.</p>'
        '<section class="bguide">'
        '<h2>How to Use This Free Academic Library</h2>'
        '<p>This search tool helps Philippine board exam reviewees, college students, and self-learners locate open-access textbooks, '
        'classic reference manuals, and peer-reviewed academic volumes directly in the browser without creating an account or paying a fee.</p>'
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
        '<h3>About the Sources &amp; Open Access</h3>'
        '<p>PH Exam Result does not host, copy, or redistribute book files. All titles are queried live from the '
        'Internet Archive and the OAPEN Library, and each platform manages lending rules and licensing. '
        'Looking for official Philippine syllabi and curriculum guides? Read our guide on '
        '<a href="/guides/free-official-syllabi-and-review-references/">Where to Find Official Exam Syllabi &amp; Legitimate Free References</a> '
        'or explore our <a href="/study-tips/">Board Exam Study Tips</a>.</p>'
        '</section>'
        f"<script>{BOOKS_JS}</script>"
    )
    return shell(
        head, FOOT,
        "Academic Book Search – PH Exam Result",
        "Search free academic books by title, author, ISBN, or subject, and read open-access references for Philippine board exams.",
        "books/",
        "ACADEMIC LIBRARY",
        "Academic Book Search",
        "Search open-access academic books from the Internet Archive and the OAPEN Library. No account needed.",
        inner,
    )
