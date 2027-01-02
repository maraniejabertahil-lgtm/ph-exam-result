"""Generates agency-aware, data-grounded HTML briefing sections (800-1,200 words)
for live exam result pages from official release metadata, historical releases, and
one-time saved exam profiles in processor/content/exam_profiles.json.

Supports PRC, CSC, SC-BAR (Bar & Shari'ah), DOST-SEI, and PNPA without leaking
PRC wording or links onto non-PRC examinations.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

E = html.escape
PROFILES_DIR = Path(__file__).resolve().parent / "content"

_PROFILES_CACHE: dict[str, Any] | None = None

AGENCY_INFO: dict[str, dict[str, str]] = {
    "PRC": {
        "full_name": "Professional Regulation Commission (PRC)",
        "short_name": "PRC",
        "portal_url": "https://online.prc.gov.ph",
        "portal_label": "online.prc.gov.ph (PRC LERIS)",
        "verify_url": "https://online.prc.gov.ph/Verification",
        "verify_label": "PRC Verification of Rating",
        "source_label": "PRC Official Release",
        "guide_url": "/guides/prc-leris-initial-registration/",
        "guide_label": "PRC LERIS Registration Guide",
        "oath_label": "Oathtaking & Initial Registration",
        "retake_heading": "Planning Your Next Attempt",
    },
    "CSC": {
        "full_name": "Civil Service Commission (CSC)",
        "short_name": "CSC",
        "portal_url": "https://www.csc.gov.ph",
        "portal_label": "csc.gov.ph",
        "verify_url": "https://www.csc.gov.ph",
        "verify_label": "CSC OCSERGS Rating Portal",
        "source_label": "CSC Official Release",
        "guide_url": "/guides/csc-exam-guide/",
        "guide_label": "CSC Exam & OCSERGS Guide",
        "oath_label": "OCSERGS Rating & Certificate of Eligibility",
        "retake_heading": "Next Steps If You Did Not Pass This Sitting",
    },
    "SC-BAR": {
        "full_name": "Supreme Court of the Philippines (Office of the Bar Confidant)",
        "short_name": "Supreme Court",
        "portal_url": "https://sc.judiciary.gov.ph/",
        "portal_label": "sc.judiciary.gov.ph",
        "verify_url": "https://sc.judiciary.gov.ph/",
        "verify_label": "Official Supreme Court Bar Bulletins",
        "source_label": "Supreme Court Official Release",
        "guide_url": "/guides/bar-and-shariah-exam-guide/",
        "guide_label": "Bar & Shari'ah Exam Guide",
        "oath_label": "Clearance, Oath & Signing of the Roll",
        "retake_heading": "Preparing If You Need Another Sitting",
    },
    "DOST": {
        "full_name": "DOST – Science Education Institute (DOST-SEI)",
        "short_name": "DOST-SEI",
        "portal_url": "https://sei.dost.gov.ph/",
        "portal_label": "sei.dost.gov.ph",
        "verify_url": "https://sei.dost.gov.ph/",
        "verify_label": "DOST-SEI Official Scholarship Advisories",
        "source_label": "DOST-SEI Official Release",
        "guide_url": "/guides/dost-sei-scholarship-guide/",
        "guide_label": "DOST-SEI Scholarship Guide",
        "oath_label": "Notice of Award & Scholarship Orientation",
        "retake_heading": "Alternative Scholarship Options",
    },
    "PNPA": {
        "full_name": "Philippine National Police Academy (PNPA)",
        "short_name": "PNPA",
        "portal_url": "https://www.pnpa.edu.ph/",
        "portal_label": "pnpa.edu.ph",
        "verify_url": "https://www.pnpa.edu.ph/",
        "verify_label": "Official PNPA Admission Advisories",
        "source_label": "PNPA Official Release",
        "guide_url": "/guides/pnpa-cadetship-exam-guide/",
        "guide_label": "PNPA Cadetship Exam Guide",
        "oath_label": "Next Screening Stages & Medical Evaluation",
        "retake_heading": "Preparing for the Next Cadetship Intake",
    },
}


def _load_profiles() -> dict[str, Any]:
    global _PROFILES_CACHE
    if _PROFILES_CACHE is None:
        merged: dict[str, Any] = {}
        for path in sorted(PROFILES_DIR.glob("exam_profiles*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                merged.update(data)
        _PROFILES_CACHE = merged
    return _PROFILES_CACHE


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def _detect_org(meta: dict[str, Any], exam_name: str) -> str:
    raw = str(meta.get("source_org") or "").strip().upper()
    if raw in AGENCY_INFO:
        return raw
    hay = f"{meta.get('slug', '')} {exam_name}".lower()
    if any(k in hay for k in ("shari-ah", "shariah", "shari'ah", "bar-exam", "bar examinations")):
        return "SC-BAR"
    if any(k in hay for k in ("civil-service", "cse-ppt", "csc-", "career service")):
        return "CSC"
    if "dost" in hay:
        return "DOST"
    if "pnpa" in hay:
        return "PNPA"
    return "PRC"


def _match_profile(exam_name: str, slug: str = "") -> dict[str, Any] | None:
    profiles = _load_profiles()
    hay = f"{slug} {_slugify(exam_name)}"
    # Check aliases first, then exact key match (longest key wins to avoid partial collisions)
    best_match = None
    best_len = 0
    for key, profile in profiles.items():
        if key.startswith("_"):
            continue
        candidates = [key] + [str(a).lower() for a in profile.get("aliases", [])]
        for cand in candidates:
            cslug = _slugify(cand)
            if cslug and cslug in hay and len(cslug) > best_len:
                best_match = profile
                best_len = len(cslug)
    return best_match


def _clean_exam_name(raw_name: str) -> str:
    cleaned = re.sub(
        r"\s*\((?:the\s+)?[^)]*licensure\s+examination\)\s*$",
        "",
        raw_name or "",
        flags=re.I,
    ).strip()
    if cleaned == "Radiologic Technologists (Radiologic Technologists)":
        return "Radiologic Technologists"
    return cleaned or "Examination Results"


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


def _build_default_profile(exam_name: str, org: str) -> dict[str, Any]:
    ag = AGENCY_INFO.get(org, AGENCY_INFO["PRC"])
    return {
        "agency": org,
        "display_name": exam_name,
        "short_name": exam_name,
        "board_name": ag["full_name"],
        "governing_law": f"official rules issued by the {ag['full_name']}",
        "passing_rule": (
            f"Refer directly to the official {ag['short_name']} announcement for the applicable "
            f"passing threshold and rating requirements for this cycle."
        ),
        "overview": (
            f"This {exam_name} examination is administered by the {ag['full_name']} to evaluate "
            f"candidates under published national standards. Always verify official entries, "
            f"schedules, and documentary instructions directly at {ag['portal_label']}."
        ),
        "context_note": (
            f"Because passing rules, deadlines, and filing procedures can change between exam cycles, "
            f"rely on official {ag['short_name']} advisories before booking appointments or paying fees."
        ),
        "subjects": [],
        "next_steps": [
            f"Watch the official {ag['short_name']} portal ({ag['portal_label']}) for post-release schedules and filing deadlines.",
            "Confirm your exact name spelling and application/examinee number against your official admission document.",
            "Prepare valid government-issued identification and any required forms listed in the official advisory.",
            f"Review our {ag['guide_label']} for a step-by-step plain-English checklist of what to prepare next.",
        ],
        "career_paths": [
            f"Roles and programs requiring qualification under the {ag['short_name']} {exam_name} standards",
            "Further credential verification, training, or career progression tied to this qualification",
        ],
        "retake_advice": (
            f"Once official individual ratings are posted on {ag['verify_label']}, record every section score "
            f"so you can focus future preparation on your lowest-scoring areas rather than rereading every topic equally."
        ),
        "faqs": [
            {
                "q": f"Where do I verify official {exam_name} ratings or notices?",
                "a": f"Use the official {ag['short_name']} portal at {ag['verify_label']} ({ag['verify_url']}) once post-release verification opens.",
            },
            {
                "q": "Is PH Exam Result affiliated with the government agency?",
                "a": f"No. PH Exam Result is an independent educational reference and is not affiliated with the {ag['full_name']}.",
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


def _rate_comparison_sentence(rate: float | None, history: list[dict[str, Any]], short_org: str) -> str:
    if rate is None:
        return (
            f"The national passing percentage will display once {short_org} publishes the final "
            f"total number of examinees alongside the official passer roll."
        )
    prior = [h["rate"] for h in history if not h["is_current"] and h["rate"] is not None]
    if not prior:
        return (
            f"This cycle posted a national passing rate of {rate:.2f}%. Future releases for this "
            f"examination will be benchmarked against this figure."
        )
    avg_prior = sum(prior) / len(prior)
    diff = rate - avg_prior
    direction = "above" if diff > 0.1 else ("below" if diff < -0.1 else "close to")
    return (
        f"This cycle posted a national passing rate of {rate:.2f}% — {abs(diff):.2f} percentage points "
        f"{direction} the {avg_prior:.2f}% average from the prior {len(prior)} archived "
        f"release{'s' if len(prior) != 1 else ''}."
    )


def build_exam_briefing_html(
    meta: dict[str, Any],
    all_exams: list[dict[str, Any]] | None = None,
) -> str:
    """Return an agency-aware, profile-driven editorial briefing HTML block."""
    exam_name = _clean_exam_name(meta.get("exam", ""))
    org = _detect_org(meta, exam_name)
    ag = AGENCY_INFO.get(org, AGENCY_INFO["PRC"])

    month = str(meta.get("month", "")).strip()
    year = str(meta.get("year", "")).strip()
    period = f"{month} {year}".strip()
    passed = meta.get("passed")
    examinees = meta.get("examinees")
    rate = _calc_rate(passed, examinees)
    updated = str(meta.get("updated", "")).strip()
    source_url = str(meta.get("source", ag["portal_url"])).strip() or ag["portal_url"]

    profile = _match_profile(exam_name, meta.get("slug", "")) or _build_default_profile(exam_name, org)
    # Allow profile agency to override if meta omitted source_org
    prof_org = str(profile.get("agency") or "").upper()
    if prof_org in AGENCY_INFO and not meta.get("source_org"):
        org = prof_org
        ag = AGENCY_INFO[org]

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
                "<h3>Top-Performing Schools Highlighted</h3>"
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
        history_html = (
            "<h2>Historical Passing Rate Comparison</h2>"
            '<div class="ed-table-wrap"><table class="ed-table">'
            "<thead><tr><th>Exam Date</th><th>Passers</th><th>Examinees</th><th>Passing Rate</th></tr></thead>"
            f"<tbody>{''.join(tr_parts)}</tbody></table></div>"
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
            f"<h2>{E(profile['display_name'])} Coverage &amp; Subject Weights</h2>"
            f"<p>{E(profile['passing_rule'])}</p>"
            '<div class="ed-table-wrap"><table class="ed-table">'
            "<thead><tr><th>Subject / Area</th><th>Weight</th><th>Core Topics Covered</th></tr></thead>"
            f"<tbody>{srows}</tbody></table></div>"
        )

    context_p = f"<p>{E(profile['context_note'])}</p>" if profile.get("context_note") else ""
    extra_section_html = ""
    if profile.get("special_note_heading") and profile.get("special_note_body"):
        extra_section_html = (
            f"<h2>{E(profile['special_note_heading'])}</h2>"
            f"<p>{E(profile['special_note_body'])}</p>"
        )

    steps_html = "".join(f"<li>{E(step)}</li>" for step in profile.get("next_steps", []))
    careers_html = "".join(f"<li>{E(c)}</li>" for c in profile.get("career_paths", []))
    retake_p = (
        f"<h2>{E(ag['retake_heading'])}</h2><p>{E(profile['retake_advice'])}</p>"
        if profile.get("retake_advice") else ""
    )
    faqs_html = "".join(
        f'<details class="ed-faq"><summary>{E(f["q"])}</summary><p>{E(f["a"])}</p></details>'
        for f in profile.get("faqs", [])
    )

    byline_date = f" &middot; Updated {E(updated)}" if updated else ""

    return f"""
<section class="edcard exam-briefing" aria-label="Exam briefing and guide">
  <p class="ed-byline">
    By <strong>Abih M.</strong> &middot; PH Exam Result{byline_date}
    &middot; Source: <a href="{E(source_url)}" rel="noopener noreferrer" target="_blank">{E(ag['source_label'])}</a>
  </p>

  <h2>{E(period)} {E(profile['display_name'])} Summary</h2>
  <div class="ed-stats">{cards_html}</div>
  <p>{E(_rate_comparison_sentence(rate, history, ag['short_name']))}</p>
  <p>{E(profile['overview'])}</p>
  <p>
    Administered by <strong>{E(profile['board_name'])}</strong> under {E(profile['governing_law'])}.
    Verify official entries at <a href="{E(ag['portal_url'])}" rel="noopener noreferrer" target="_blank">{E(ag['portal_label'])}</a>.
  </p>
  {context_p}
  {top_schools_html}

  {history_html}

  {subjects_html}

  {extra_section_html}

  <h2>{E(ag['oath_label'])}</h2>
  <ol>{steps_html}</ol>
  <p>Full walkthrough: <a href="{E(ag['guide_url'])}">{E(ag['guide_label'])}</a>.</p>

  <h2>Opportunities &amp; Career Pathways</h2>
  <ul>{careers_html}</ul>

  {retake_p}

  <h2>Frequently Asked Questions</h2>
  {faqs_html}

  <p class="ed-note">
    Independent educational reference &mdash; not affiliated with {E(ag['full_name'])}.
    Corrections: <a href="mailto:contact@phexamresult.com">contact@phexamresult.com</a>.
  </p>
</section>
""".strip()
