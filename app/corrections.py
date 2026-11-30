"""Corrections memory. When a human overrides a criterion score, the override
is stored as a generalizable (criterion, pattern, direction, reason) record --
not tied only to the one company -- and retrieved by keyword overlap against
future applicants on the same criterion. This is deliberately simple (no
embeddings) so it stays auditable: every applied correction can be traced to
the exact past correction that produced it."""
import re
from . import db


def _keywords(text):
    return {w for w in re.findall(r"[a-zA-Z]+", (text or "").lower()) if len(w) > 3}


def record_correction(criterion_id, company, applicant_text, old_value, new_value, reason):
    pattern = " ".join(sorted(_keywords(applicant_text) | _keywords(reason))[:12])
    db.add_correction(criterion_id, company, pattern, old_value, new_value, reason)


def matching_corrections(criterion_id, applicant_text, min_overlap=2):
    """Return past corrections on this criterion whose stored pattern
    overlaps meaningfully with this applicant's text -- i.e. corrections that
    plausibly generalize to this case, not just the literal same company."""
    app_kw = _keywords(applicant_text)
    out = []
    for c in db.list_corrections(criterion_id):
        pattern_kw = set(c["pattern"].split())
        overlap = app_kw & pattern_kw
        if len(overlap) >= min_overlap:
            out.append({**c, "overlap": sorted(overlap)})
    return out
