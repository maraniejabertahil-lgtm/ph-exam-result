RELEASE_SIGNAL_RE = re.compile(
    r"\b(?:release\s+(?:of\s+)?(?:the\s+)?results?|will\s+be\s+released|"
    r"scheduled\s+(?:for|on)|set\s+(?:for|on)|afternoon\s+of|clearance\s+procedure)\b",
    re.I,
)
TRAP_SIGNAL_RE = re.compile(
    r"\b(?:deadline|filing|application|payment|held\s+on|conducted\s+on|"
    r"examinations?\s+on|deferred|submitted\s+on)\b",
    re.I,
)


def extract_release_date_auto(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return {
            "expected_release_date": None,
            "date_confidence": "none",
            "matched_keyword": None,
            "evidence": None,
        }

    sentences = re.split(r"(?<=[.!?])\s+|\s+(?=(?:NOTE|REMINDER|VENUE|GUIDELINES):)", cleaned)
    scored: list[tuple[int, str, str, str]] = []

    for sent in sentences:
        kw_match = RELEASE_SIGNAL_RE.search(sent)
        if not kw_match:
            continue
        for dm in PDF_DATE_RE.finditer(sent):
            raw_date = dm.group(1)
            try:
                iso_date = datetime.strptime(raw_date, "%B %d, %Y").strftime("%Y-%m-%d")
            except ValueError:
                continue

            score = 10
            if re.search(r"release\s+(?:of\s+)?(?:the\s+)?results?", sent, re.I):
                score += 6
            if re.search(r"\b(?:afternoon|12:00|p\.?m\.?)\b", sent, re.I):
                score += 3
            if TRAP_SIGNAL_RE.search(sent):
                score -= 8
            if re.search(r"\bpostpon", sent, re.I):
                score += 2  # Still a real schedule change, just flag it in logs

            scored.append((score, iso_date, kw_match.group(0), sent[:180]))

    if not scored:
        return {
            "expected_release_date": None,
            "date_confidence": "none",
            "matched_keyword": None,
            "evidence": None,
        }

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best_date, best_kw, best_sent = scored[0]
    confidence = "high" if best_score >= 14 else ("medium" if best_score >= 8 else "low")

    return {
        "expected_release_date": best_date,
        "date_confidence": confidence,
        "matched_keyword": best_kw,
        "evidence": best_sent,
    }
