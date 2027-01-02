"""Generates data-grounded, structured HTML briefing sections (800-1,500 words)
for live exam result pages from live PRC metadata, historical releases, and
saved profession info sheets in processor/content/exam_profiles.json.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

E = html.escape
PROFILES_PATH = Path(__file__).resolve().parent / "content" / "exam_profiles.json"

_PROFILES_CACHE: dict[str, Any] | None = None


def _load_profiles() -> dict[str, Any]:
    global _PROFILES_CACHE
    if _PROFILES_CACHE is None:
        if PROFILES_PATH.exists():
            _PROFILES_CACHE = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
        else:
            _PROFILES_CACHE = {}
    return _PROFILES_CACHE


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def _match_profile(exam_name: str, slug: str = "") -> dict[str, Any] | None:
    profiles = _load_profiles()
    hay = f"{slug} {_slugify(exam_name)}"
    for key, profile in profiles.items():
        if key in hay:
            return profile
    return None


def _clean_exam_name(raw_name: str) -> str:
    cleaned = re.sub(
        r"\s*\((?:the\s+)?[^)]*licensure\s+examination\)\s*$",
        "",
        raw_name or "",
        flags=re.I,
    ).strip()
    if cleaned == "Radiologic Technologists (Radiologic Technologists)":
        return "Radiologic Technologists"
    return cleaned or "Licensure Examination"


def _fmt_int(val: Any) -> str:
    try:
        return f"{int(val):,}"
    except Exception:
        return "—"


def _calc_rate(passed: Any, examinees: Any) -> float | None:
    try:
        p = int(passed)
        t = int(examinees)
        if t > 0 and 0 <= p <= t:
            return (p / t) * 100.0
    except Exception:
        pass
    return None


def _build_default_profile(exam_name: str) -> dict[str, Any]:
    return {
        "display_name": exam_name,
        "short_name": exam_name,
        "board_name": f"Professional Regulatory Board for {exam_name}",
        "governing_law": "applicable PRC professional regulation law",
        "passing_rule": "Refer to the official PRC board resolution for the current general weighted average and minimum per-subject rating rules.",
        "overview": (
            f"The {exam_name} Licensure Examination is administered by the Professional Regulation Commission (PRC) "
            f"to assess whether graduates meet the technical knowledge, safety standards, and ethical responsibilities "
            f"required to practice legally in the Philippines."
        ),
        "subjects": [],
        "next_steps": [
            "Monitor the official PRC announcement for initial registration dates and online LERIS appointment windows.",
            "Prepare your printed Oath Form, valid government ID, passport-size colored photos with plain white background and name tag, and documentary stamps.",
            "Complete the scheduled oathtaking ceremony (face-to-face or virtual) before claiming your license.",
            "Claim your PRC Professional Identification Card (PIC) and Certificate of Registration at your chosen PRC Regional Office.",
            "Use the PRC Verification of Rating portal (online.prc.gov.ph/Verification) a few days after release to review your subject scores.",
        ],
        "career_paths": [
            f"Licensed practice in accredited Philippine hospitals, firms, or institutions requiring {exam_name} credentials",
            "Public sector positions that require active PRC registration and civil service eligibility equivalence",
            "Teaching, supervision, compliance, and specialized continuing professional development (CPD) tracks",
        ],
        "faqs": [
            {
                "q": f"How do I verify my individual {exam_name} board exam rating?",
                "a": "PRC activates the Verification of Rating portal at online.prc.gov.ph/Verification several days after publishing passers. Enter the exam name, exam date, application number, full name, and birthdate.",
            },
            {
                "q": "Is checking exam results on PH Exam Result official and free?",
                "a": "PH Exam Result is an independent educational reference and is completely free to read. Always cross-check final legal records, oath schedules, and registration fees directly at online.prc.gov.ph.",
            },
            {
                "q": "When can I start practicing professionally after seeing my name on the list?",
                "a": "Passing the written exam is step one. Under PRC rules, you must take your oath and complete initial registration before legally practicing or signing regulated documents.",
            },
        ],
    }


def _build_history_rows(current_meta: dict[str, Any], all_exams: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not all_exams:
        return []
    target = _clean_exam_name(current_meta.get("exam", "")).lower()
    target_slug = current_meta.get("slug", "")
    rows = []
    for item in all_exams:
        m = item.get("meta", item) if isinstance(item, dict) else {}
        if not isinstance(m, dict):
            continue
        if _clean_exam_name(m.get("exam", "")).lower() != target:
            continue
        rate = _calc_rate(m.get("passed"), m.get("examinees"))
        rows.append({
            "slug": m.get("slug", ""),
            "label": f"{m.get('month', '')} {m.get('year', '')}".strip(),
            "passed": m.get("passed"),
            "examinees": m.get("examinees"),
            "rate": rate,
            "is_current": m.get("slug", "") == target_slug,
        })
    return rows[:8]


def _rate_comparison_sentence(rate: float | None, history: list[dict[str, Any]]) -> str:
    if rate is None:
        return (
            "The complete national passing percentage will appear as soon as PRC posts the final "
            "examinee total alongside the official passer roll."
        )
    prior = [h["rate"] for h in history if not h["is_current"] and h["rate"] is not None]
    if not prior:
        return (
            f"This cycle recorded a national passing rate of {rate:.2f}%. Because this is the first "
            f"archived release for this exam in our current window, future releases will be compared "
            f"directly against this baseline."
        )
    avg_prior = sum(prior) / len(prior)
    diff = rate - avg_prior
    direction = "higher than" if diff > 0.1 else ("lower than" if diff < -0.1 else "right in line with")
    return (
        f"This cycle recorded a national passing rate of {rate:.2f}%, which is {abs(diff):.2f} "
        f"percentage points {direction} the {avg_prior:.2f}% average across the previous {len(prior)} "
        f"archived release{'s' if len(prior) != 1 else ''}."
    )


def build_exam_briefing_html(
    meta: dict[str, Any],
    all_exams: list[dict[str, Any]] | None = None,
) -> str:
    """Return a rich, AdSense-friendly editorial briefing HTML block for one exam page."""
    exam_name = _clean_exam_name(meta.get("exam", ""))
    month = str(meta.get("month", "")).strip()
    year = str(meta.get("year", "")).strip()
    period = f"{month} {year}".strip()
    passed = meta.get("passed")
    examinees = meta.get("examinees")
    rate = _calc_rate(passed, examinees)
    updated = str(meta.get("updated", "")).strip()
    source_url = str(meta.get("source", "https://online.prc.gov.ph")).strip() or "https://online.prc.gov.ph"

    profile = _match_profile(exam_name, meta.get("slug", "")) or _build_default_profile(exam_name)
    history = _build_history_rows(meta, all_exams)

    top_schools_html = ""
    top_schools = meta.get("schools") or []
    if isinstance(top_schools, list) and top_schools:
        items = []
        for s in top_schools[:5]:
            if isinstance(s, dict):
                sname = E(str(s.get("name", s.get("school", ""))))
                srate = s.get("rate", s.get("percentage", ""))
                sinfo = f" ({E(str(srate))})" if srate else ""
                if sname:
                    items.append(f"<li>{sname}{sinfo}</li>")
            elif isinstance(s, str) and s.strip():
                items.append(f"<li>{E(s.strip())}</li>")
        if items:
            top_schools_html = (
                "<h3>Highlighted Top-Performing Schools</h3>"
                "<ul>" + "".join(items) + "</ul>"
            )

    summary_cards = [
        ("Exam Period", E(period or "Official Release")),
        ("Total Passers", E(_fmt_int(passed))),
        ("Total Examinees", E(_fmt_int(examinees))),
        ("Passing Rate", f"{rate:.2f}%" if rate is not None else "Pending official total"),
    ]
    cards_html = "".join(
        f'<div class="ed-stat"><span class="ed-stat__label">{lbl}</span>'
        f'<strong class="ed-stat__val">{val}</strong></div>'
        for lbl, val in summary_cards
    )

    history_html = ""
    if len(history) >= 2:
        tr_parts = []
        for h in history:
            cls = ' class="is-current"' if h["is_current"] else ""
            rstr = f"{h['rate']:.2f}%" if h["rate"] is not None else "—"
            tr_parts.append(
                f"<tr{cls}>"
                f"<td>{E(h['label'])}</td>"
                f"<td>{E(_fmt_int(h['passed']))}</td>"
                f"<td>{E(_fmt_int(h['examinees']))}</td>"
                f"<td>{rstr}</td>"
                "</tr>"
            )
        trows = "".join(tr_parts)
        history_html = (
            "<h2>Historical Passing Rate Comparison</h2>"
            "<p>Comparing multiple examination cycles shows whether overall difficulty, cohort size, "
            "or pass ratios shifted over time rather than viewing a single release in isolation.</p>"
            '<div class="ed-table-wrap"><table class="ed-table">'
            "<thead><tr><th>Exam Date</th><th>Passers</th><th>Examinees</th><th>Passing Rate</th></tr></thead>"
            f"<tbody>{trows}</tbody></table></div>"
        )

    subjects_html = ""
    if profile.get("subjects"):
        srows = "".join(
            "<tr>"
            f"<td><strong>{E(s['name'])}</strong></td>"
            f"<td>{E(s.get('weight', '—'))}</td>"
            f"<td>{E(s.get('focus', ''))}</td>"
            "</tr>"
            for s in profile["subjects"]
        )
        subjects_html = (
            f"<h2>{E(exam_name)} Exam Coverage &amp; Subject Weights</h2>"
            f"<p>{E(profile['passing_rule'])}</p>"
            '<div class="ed-table-wrap"><table class="ed-table">'
            "<thead><tr><th>Subject Area</th><th>Weight</th><th>Core Topics Tested</th></tr></thead>"
            f"<tbody>{srows}</tbody></table></div>"
        )

    steps_html = "".join(f"<li>{E(step)}</li>" for step in profile.get("next_steps", []))
    careers_html = "".join(f"<li>{E(c)}</li>" for c in profile.get("career_paths", []))
    faqs_html = "".join(
        f'<details class="ed-faq"><summary>{E(f["q"])}</summary><p>{E(f["a"])}</p></details>'
        for f in profile.get("faqs", [])
    )

    byline_date = f" &middot; Updated {E(updated)}" if updated else ""

    return f"""
<section class="edcard exam-briefing" aria-label="Exam briefing and guide">
  <p class="ed-byline">
    Compiled by <strong>Abih M.</strong> &middot; PH Exam Result{byline_date}
    &middot; Official source: <a href="{E(source_url)}" rel="noopener noreferrer" target="_blank">PRC Official Release</a>
  </p>

  <h2>{E(period)} {E(exam_name)} Release Summary</h2>
  <div class="ed-stats">{cards_html}</div>
  <p>{E(_rate_comparison_sentence(rate, history))}</p>
  <p>{E(profile['overview'])}</p>
  <p>
    This examination is overseen by the <strong>{E(profile['board_name'])}</strong> under
    {E(profile['governing_law'])}. Examinees should verify their official name spelling,
    application number, and oathtaking schedule directly through the Professional Regulation
    Commission portal (<a href="https://online.prc.gov.ph" rel="noopener noreferrer" target="_blank">online.prc.gov.ph</a>)
    before booking travel or printing registration documents.
  </p>
  {top_schools_html}

  {history_html}

  {subjects_html}

  <h2>What Passers Should Do Next (Oathtaking &amp; Registration)</h2>
  <p>
    Seeing your name in the official roll of passers confirms you cleared the written licensure
    examination, but lawful practice begins only after completing your professional oath and
    initial registration with PRC. Follow this checklist carefully to avoid rescheduling delays:
  </p>
  <ol>{steps_html}</ol>

  <h2>Career Paths for Licensed {E(profile['display_name'])}</h2>
  <p>
    Newly registered professionals entering the workforce can apply their PRC license across
    clinical, technical, public-sector, and academic opportunities:
  </p>
  <ul>{careers_html}</ul>

  <h2>Tips If You Did Not Pass This Cycle</h2>
  <p>
    Missing the cutoff on one exam sitting is common across competitive Philippine board exams.
    Once PRC opens the Verification of Rating portal, record your score for every subject area
    and prioritize the lowest-weighted or weakest module first rather than re-reading every
    handout equally. Check PRC's official re-filing window early so you have time to request
    updated documentary requirements and avoid peak LERIS traffic.
  </p>

  <h2>Frequently Asked Questions</h2>
  {faqs_html}

  <p class="ed-note">
    <strong>Editorial Note:</strong> PH Exam Result is an independent educational reference
    and is not affiliated with the Professional Regulation Commission (PRC) or any government
    agency. Summary figures and profession notes are checked against published PRC releases;
    spot a typo or outdated rule? Contact <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a>.
  </p>
</section>
""".strip()
