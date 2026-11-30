import json
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file, Response

from . import db, portfolio as portfolio_mod, corrections as corrections_mod
from . import scoring, search, llm, thesis as thesis_mod, scheduling

bp = Blueprint("api", __name__, url_prefix="/api")


def _load_applications():
    out = {}
    for path in sorted(Path(current_app.config["APPLICATIONS_DIR"]).glob("*.json")):
        with open(path) as f:
            data = json.load(f)
        out[data["id"]] = data
    return out


def _run_pipeline(applicant):
    case_dir = current_app.config["CASE_DIR"]
    portfolio_data = portfolio_mod.load_portfolio(case_dir)
    research = search.research_applicant(applicant)

    def corrections_lookup(criterion_id, text):
        return corrections_mod.matching_corrections(criterion_id, text)

    result = scoring.score_applicant(
        applicant, portfolio_data=portfolio_data, corrections_lookup=corrections_lookup, research=research
    )
    result["narrative"] = llm.narrate(result)
    return result


@bp.get("/applicants")
def list_applicants():
    apps = _load_applications()
    out = []
    for aid, applicant in apps.items():
        cached = db.get_cached_result(aid)
        if not cached:
            cached = _run_pipeline(applicant)
            db.cache_result(aid, cached)
        out.append(
            {
                "id": aid,
                "company": applicant["company"],
                "sector_selected": applicant.get("sector_selected"),
                "ask_inr_cr": applicant.get("ask_inr_cr"),
                "recommendation": cached["recommendation"],
                "rationale": cached["rationale"],
            }
        )
    return jsonify(out)


@bp.get("/applicants/<aid>")
def get_applicant(aid):
    apps = _load_applications()
    applicant = apps.get(aid)
    if not applicant:
        return jsonify({"error": "not found"}), 404
    cached = db.get_cached_result(aid)
    if not cached:
        cached = _run_pipeline(applicant)
        db.cache_result(aid, cached)
    return jsonify({"applicant": applicant, "result": cached})


@bp.post("/applicants/<aid>/rescore")
def rescore_applicant(aid):
    apps = _load_applications()
    applicant = apps.get(aid)
    if not applicant:
        return jsonify({"error": "not found"}), 404
    result = _run_pipeline(applicant)
    db.cache_result(aid, result)
    return jsonify(result)


@bp.post("/applicants/<aid>/correct")
def correct_applicant(aid):
    apps = _load_applications()
    applicant = apps.get(aid)
    if not applicant:
        return jsonify({"error": "not found"}), 404
    body = request.get_json(force=True)
    criterion_id = body["criterion_id"]
    new_value = body["new_value"]
    reason = body["reason"]

    cached = db.get_cached_result(aid) or _run_pipeline(applicant)
    old = next((c for c in cached["criteria"] if c["criterion_id"] == criterion_id), None)
    old_value = old["value"] if old else None

    text = " ".join([applicant.get("one_line", ""), applicant.get("deck_text", ""), applicant.get("form_text", "")])
    corrections_mod.record_correction(criterion_id, applicant["company"], text, old_value, new_value, reason)

    result = _run_pipeline(applicant)
    db.cache_result(aid, result)
    return jsonify(result)


@bp.get("/applicants/<aid>/schedule.ics")
def schedule_ics(aid):
    apps = _load_applications()
    applicant = apps.get(aid)
    if not applicant:
        return jsonify({"error": "not found"}), 404
    is_deeptech = "deeptech" in (applicant.get("sector_selected") or "").lower()
    slot = scheduling.next_call_slot()
    ics = scheduling.build_ics(applicant["company"], slot, is_deeptech)
    return Response(
        ics,
        mimetype="text/calendar",
        headers={"Content-Disposition": f"attachment; filename={aid}_call.ics"},
    )


@bp.get("/applicants/<aid>/draft-email")
def draft_email_route(aid):
    apps = _load_applications()
    applicant = apps.get(aid)
    if not applicant:
        return jsonify({"error": "not found"}), 404
    import re

    m = re.search(r"Founder\s*\d?\s+([A-Z][a-zA-Z.]+)", applicant.get("form_text", ""))
    founder_first_name = m.group(1) if m else None
    slot = scheduling.next_call_slot()
    return jsonify(scheduling.draft_email(applicant["company"], founder_first_name, slot))


@bp.get("/thesis")
def get_thesis():
    case_dir = current_app.config["CASE_DIR"]
    results_dir = current_app.config["EVALS_RESULTS_DIR"]
    stated = thesis_mod.load_stated_thesis(case_dir)
    revealed = thesis_mod.load_revealed_thesis(results_dir)
    return jsonify({"stated": stated, "revealed": revealed})


@bp.get("/trust")
def get_trust():
    results_dir = current_app.config["EVALS_RESULTS_DIR"]
    path = results_dir / "latest.json"
    if not path.exists():
        return jsonify({"error": "Harness has not been run yet. Run `python evals/harness.py`."}), 404
    with open(path) as f:
        return jsonify(json.load(f))
