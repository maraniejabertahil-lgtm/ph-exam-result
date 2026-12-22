"""Study Tips page. Displays the English study guide for Philippine board examinees."""
import html
import re
from pathlib import Path
from pages import shell

E = html.escape
CONTENT = Path(__file__).resolve().parent / "content"
GUIDE_FILE = "study-tips-en.txt"

CSS = """
.tip-body{text-align:left}
.tip-body h2{font-size:1.25rem;margin:22px 0 8px;color:var(--text)}
.tip-body h3{font-size:1.06rem;margin:18px 0 6px;color:var(--text)}
.tip-body p{margin:0 0 12px;line-height:1.68;color:var(--text)}
.tip-body ul{margin:0 0 14px;padding-left:22px;line-height:1.65}
.tip-body li{margin:4px 0}
.tip-note{margin-top:20px;padding:14px 16px;border-radius:12px;background:var(--bg);border:1px solid var(--line);font-size:14px;color:var(--mu);line-height:1.6}
.tip-note a{color:var(--pri,#02344d);text-decoration:none;font-weight:600}
.tip-note a:hover{text-decoration:underline}
"""


def _heading(block):
    """Returns 'h2' for ALL-CAPS section titles, 'h3' for numbered tip titles, else None."""
    if "\n" in block:
        return None
    t = block.strip().rstrip("*").strip()
    if len(t) < 100 and re.fullmatch(r"[A-Z0-9 ,.:'()&\-–—!?]+", t) and re.search(r"[A-Z]", t):
        return "h2"
    if len(t) < 100 and re.match(r"^\d+\.\s", t) and not t.endswith("."):
        return "h3"
    return None


def _render(text):
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        block = block.strip()
        if not block:
            continue
        # "* 3. HAVE A WORK PLAN" is a section title, not a bullet
        if re.match(r"^\* \d+\.\s", block):
            block = block[2:]
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        h = _heading(block)
        if h:
            out.append(f"<{h}>{E(block.rstrip('*').strip())}</{h}>")
        elif all(l.startswith("* ") for l in lines):
            out.append("<ul>" + "".join(f"<li>{E(l[2:])}</li>" for l in lines) + "</ul>")
        else:
            out.append("<p>" + "<br>".join(E(l) for l in lines) + "</p>")
    return "\n".join(out)


def study_tips_page(head, FOOT):
    f = CONTENT / GUIDE_FILE
    text = f.read_text(encoding="utf-8") if f.exists() else "Study guide content is being prepared."
    inner = (
        f'<section class="card tip-body">{_render(text)}'
        '<div class="tip-note">'
        'Looking for free open-access textbooks and review references? '
        'Browse our <a href="/books/">Academic Book Search</a> or check recent '
        '<a href="/results/">Exam Results</a> and <a href="/upcoming/">Upcoming Releases</a>.'
        '</div></section>'
    )
    return shell(
        head,
        FOOT,
        "Study Tips for Philippine Board Exams – PH Exam Result",
        "Practical English study tips, review planning advice, and exam-day preparation for PRC and Philippine licensure examinees.",
        "study-tips/",
        "EXAM PREPARATION",
        "Study Tips",
        "Practical review strategies for Philippine licensure and board examinations.",
        inner,
        CSS,
        main_page=True,
    )
