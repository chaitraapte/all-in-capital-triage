"""Live public-web research for one applicant: founder background + company
public presence. Every fact kept has a source URL; anything not found is
recorded as NOT_FOUND with a note on what that absence costs the read -- per
the case brief's instruction to say what an absence costs the system, not
silently fill it in."""
from flask import current_app


def _client():
    from tavily import TavilyClient

    return TavilyClient(api_key=current_app.config["TAVILY_API_KEY"])


def research_applicant(applicant):
    """Returns {founders: [{name, query, status, results:[{title,url,snippet}]}],
    company: {query, status, results}, cost_of_gaps: [str]}."""
    if current_app.config["MOCK_MODE"] or not current_app.config["TAVILY_API_KEY"]:
        return _mock_research(applicant)

    client = _client()
    out = {"founders": [], "company": None, "cost_of_gaps": [], "mode": "live"}

    founder_names = _extract_founder_names(applicant)
    for name in founder_names:
        query = f"{name} {applicant['company']} founder India"
        try:
            resp = client.search(query=query, max_results=3)
            results = [
                {"title": r.get("title"), "url": r.get("url"), "snippet": r.get("content", "")[:280]}
                for r in resp.get("results", [])
            ]
            status = "found" if results else "not_found"
        except Exception as exc:  # pragma: no cover - network path
            results, status = [], f"error: {exc}"
        out["founders"].append({"name": name, "query": query, "status": status, "results": results})
        if status != "found":
            out["cost_of_gaps"].append(
                f"No public footprint found for {name}: cannot corroborate claimed prior roles "
                "independently of the application itself."
            )

    company_query = f"{applicant['company']} startup India {applicant.get('location', '')}"
    try:
        resp = client.search(query=company_query, max_results=3)
        results = [
            {"title": r.get("title"), "url": r.get("url"), "snippet": r.get("content", "")[:280]}
            for r in resp.get("results", [])
        ]
        status = "found" if results else "not_found"
    except Exception as exc:  # pragma: no cover
        results, status = [], f"error: {exc}"
    out["company"] = {"query": company_query, "status": status, "results": results}
    if status != "found":
        out["cost_of_gaps"].append(
            f"No independent public presence found for {applicant['company']}: traction numbers in "
            "the application cannot be cross-checked against any third-party mention, review, or news item."
        )
    return out


def _extract_founder_names(applicant):
    """Best-effort: look for 'Founder N <Name>' patterns already present in
    our transcribed form_text fields."""
    import re

    text = applicant.get("form_text", "") + " " + applicant.get("deck_text", "")
    names = re.findall(r"Founder\s*\d?\s+([A-Z][a-zA-Z.]+(?:\s[A-Z][a-zA-Z.]+){0,2})", text)
    # de-dupe, keep order
    seen = []
    for n in names:
        n = n.strip().rstrip(",")
        if n and n not in seen:
            seen.append(n)
    return seen[:3]


def _mock_research(applicant):
    """Deterministic stand-in used when no TAVILY_API_KEY / MOCK_MODE=1. Does
    not fabricate specific facts about real people -- it reports every
    founder and the company itself as NOT_FOUND, which is an honest
    worst-case (not a guess) and exercises the exact same 'cost of gaps'
    code path real search failures would hit."""
    founder_names = _extract_founder_names(applicant)
    cost_of_gaps = []
    founders = []
    for name in founder_names:
        founders.append(
            {
                "name": name,
                "query": f"{name} {applicant['company']} founder India",
                "status": "not_found_mock_mode",
                "results": [],
            }
        )
        cost_of_gaps.append(
            f"[MOCK_MODE] No live search performed for {name}. In a real run, this would cost: "
            "inability to independently corroborate claimed prior roles, or surface any adverse public "
            "information (litigation, prior company failures) not disclosed in the application."
        )
    cost_of_gaps.append(
        f"[MOCK_MODE] No live search performed for {applicant['company']}. In a real run, this would "
        "cost: no cross-check of traction claims against any third-party source, review, or news mention."
    )
    return {
        "founders": founders,
        "company": {
            "query": f"{applicant['company']} startup India",
            "status": "not_found_mock_mode",
            "results": [],
        },
        "cost_of_gaps": cost_of_gaps,
        "mode": "mock",
    }
