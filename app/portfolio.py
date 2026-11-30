"""Portfolio conflict check. Deliberately conservative: an applicant that
doesn't match a named portfolio company is reported as UNCHECKED, not
CLEAR -- the fund's own portfolio list is known to be incomplete (see
case/portfolio.json's coverage_caveat), and Kushal was explicit that a false
alarm is preferable to a missed real conflict."""
import json
import re

_STOPWORDS = {
    "the", "a", "an", "for", "and", "to", "of", "with", "in", "on", "our",
    "is", "are", "app", "platform", "technologies", "india", "indian", "ai",
}


def _tokens(text):
    words = re.findall(r"[a-zA-Z]+", (text or "").lower())
    return {w for w in words if w not in _STOPWORDS and len(w) > 2}


def load_portfolio(case_dir):
    with open(case_dir / "portfolio.json") as f:
        return json.load(f)


def check_conflict(applicant, portfolio_data):
    """Returns a dict: status (clear_high_confidence | adjacent | flagged |
    unchecked_low_coverage), matches: [{company, overlap_score, reason}]."""
    app_tokens = _tokens(applicant.get("one_line", "")) | _tokens(applicant.get("company", ""))
    own_name = (applicant.get("company") or "").strip().lower()
    matches = []
    for co in portfolio_data["companies"]:
        if co["name"].strip().lower() == own_name:
            # Backtesting an already-invested memo against the portfolio
            # list it is itself part of would be a self-match, not a
            # conflict -- skip it rather than flag a company as
            # conflicting with itself.
            continue
        co_tokens = _tokens(co["description"]) | _tokens(co["name"])
        overlap = app_tokens & co_tokens
        if overlap:
            score = len(overlap) / max(len(app_tokens), 1)
            matches.append(
                {
                    "company": co["name"],
                    "overlap_tokens": sorted(overlap),
                    "overlap_score": round(score, 2),
                    "conflict_relevance": co.get("conflict_relevance", "low"),
                }
            )
    matches.sort(key=lambda m: m["overlap_score"], reverse=True)

    top = matches[0] if matches else None
    if top and (
        (top["overlap_score"] >= 0.25 and top["conflict_relevance"] in ("high", "medium"))
        or (top["overlap_score"] >= 0.12 and top["conflict_relevance"] == "high")
    ):
        # Kushal's explicit preference (Partner Meeting Notes, Meeting 4):
        # "I would rather get a flag on a false alarm than miss a real
        # conflict" -- so the bar for a high-relevance match is deliberately
        # low.
        status = "flagged"
    elif matches:
        status = "adjacent"
    else:
        status = "unchecked_low_coverage"

    return {
        "status": status,
        "matches": matches[:3],
        "coverage_note": portfolio_data.get("coverage_caveat", ""),
    }
