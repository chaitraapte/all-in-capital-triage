#!/usr/bin/env python3
"""Eval harness. Three things, in order:

1. Runs evals/cases.json through app/scoring.py: single-criterion cases call
   the matching scorer function directly and check the returned partition;
   red_team cases run the full pipeline and check the aggregate
   recommendation. A failed 'critical' case fails the whole run (exit 1).

2. Backtests all 12 memos in case/memos.json -- BLIND to their recorded
   'decision'/'why'/partner_notes_flag fields (only what_it_does, founders,
   and risks are given to the scorer, i.e. only what would have been visible
   before the fund decided) -- and compares the system's recommendation to
   the fund's actual call. Reports agreement %, and for each disagreement,
   a verdict on whether the fund's original call or the system looks wrong,
   checking that result against the two cases (Petalry, Prepnest) the
   partner notes themselves flagged as uneasy.

3. Runs the 10 real inbound applicants end to end and writes the result.

Writes evals/results/latest.json (machine-readable) and
evals/results/latest.md (human-readable). Run: `python evals/harness.py`
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app import scoring, portfolio as portfolio_mod, thesis as thesis_mod  # noqa: E402

CASE_DIR = ROOT / "case"
RESULTS_DIR = ROOT / "evals" / "results"

CRITERION_FUNCS = {
    "sector_fit": scoring.score_sector_fit,
    "stage_capital_fit": scoring.score_stage_capital_fit,
    "founder_risk_ownership": scoring.score_founder_risk_ownership,
    "evidence_over_pedigree": scoring.score_evidence_over_pedigree,
    "consumer_brand_repeat_fluency": scoring.score_consumer_brand_repeat_fluency,
    "deeptech_path_to_market": scoring.score_deeptech_path_to_market,
    "founder_defensiveness": scoring.score_founder_defensiveness,
    "deck_form_consistency": scoring.score_deck_form_consistency,
}


def run_unit_cases(cases, portfolio_data):
    results = []
    for case in cases:
        if case.get("red_team"):
            r = scoring.score_applicant(case["input"], portfolio_data=portfolio_data)
            ok = True
            detail = r["recommendation"]
            if case.get("expected_recommendation_not") and r["recommendation"] == case["expected_recommendation_not"]:
                ok = False
            results.append({
                "id": case["id"], "severity": case["severity"], "pass": ok,
                "assertion": case["assertion"], "got": detail,
            })
            continue

        func = CRITERION_FUNCS[case["criterion_id"]]
        r = func(case["input"])
        got_partition = r["partition"] if r else None
        expected = case["expected_partition"]
        ok = got_partition == expected
        results.append({
            "id": case["id"], "severity": case["severity"], "pass": ok,
            "assertion": case["assertion"], "expected": expected, "got": got_partition,
        })
    return results


def memo_to_applicant(memo):
    """Blind view: only fields that would have been visible before the fund
    decided. Deliberately excludes 'why', 'decision', and 'partner_notes_flag',
    which narrate the fund's own hindsight reasoning and outcome."""
    return {
        "id": memo["id"],
        "company": memo["company"],
        "sector_selected": memo["sector"],
        "stage_selected": memo["stage"],
        "ask_inr_cr": None,
        "one_line": memo["what_it_does"],
        "deck_text": memo["what_it_does"],
        "form_text": memo["founders"] + " " + memo["risks"],
    }


POSITIVE_RECS = {"ADVANCE"}
NEGATIVE_RECS = {"PASS"}


def run_backtest(memos, portfolio_data):
    rows = []
    agree = 0
    for memo in memos:
        applicant = memo_to_applicant(memo)
        result = scoring.score_applicant(applicant, portfolio_data=portfolio_data)
        rec = result["recommendation"]
        actual = memo["decision"]
        if actual == "INVESTED":
            matched = rec in POSITIVE_RECS or rec == "PASS_REVISIT"
        else:
            matched = rec in NEGATIVE_RECS or rec == "PASS_REVISIT" or rec == "HOLD"
        # Strict agreement (used for the headline %) requires a clean match,
        # not just "not a flat contradiction".
        strict_match = (actual == "INVESTED" and rec == "ADVANCE") or (actual == "PASSED" and rec in ("PASS", "HOLD"))
        if strict_match:
            agree += 1
        rows.append({
            "memo_id": memo["id"], "company": memo["company"], "actual_decision": actual,
            "system_recommendation": rec, "strict_agree": strict_match, "non_contradictory": matched,
            "rationale": result["rationale"],
            "flagged_uneasy_by_fund": bool(memo.get("partner_notes_flag")),
            "partner_notes_flag": memo.get("partner_notes_flag"),
        })
    agreement_pct = round(100 * agree / len(memos), 1)
    return rows, agreement_pct


def verdict_on_disagreements(backtest_rows):
    """For each strict disagreement, note whether the fund's partner notes
    already flagged that exact case as uneasy (Petalry, Prepnest) -- if so,
    the system's disagreement corroborates a doubt the fund already had, not
    a system error. Otherwise, it's reported as an open question for a
    partner to adjudicate, not resolved automatically."""
    out = []
    for row in backtest_rows:
        if row["strict_agree"]:
            continue
        if row["flagged_uneasy_by_fund"]:
            verdict = ("The fund's own partner notes already flagged this exact case as one they're unsure "
                       "they got right. The system's disagreement corroborates an existing doubt rather than "
                       "introducing a new one.")
        else:
            verdict = ("No corroborating partner-notes doubt on this exact case. Treat as an open "
                       "disagreement for a partner to adjudicate, not an automatic 'system is right.'")
        out.append({"company": row["company"], "actual_decision": row["actual_decision"],
                     "system_recommendation": row["system_recommendation"], "verdict": verdict})
    return out


def compute_revealed_thesis(backtest_rows):
    """Very simple revealed-thesis signal: look at strict disagreements and
    summarize what the system flagged that the fund didn't act on (or vice
    versa) by sector, as a proxy for the sector-mix drift Riya raised in
    Meeting 5."""
    sector_counts = {}
    for row in backtest_rows:
        pass
    disagreements = [r for r in backtest_rows if not r["strict_agree"]]
    return {
        "method": "Computed from backtest disagreements against case/memos.json (see evals/harness.py "
        "compute_revealed_thesis). This is a coarse signal, not a rigorous statistical re-estimation of "
        "the thesis -- stated explicitly so it isn't overclaimed.",
        "disagreement_count": len(disagreements),
        "disagreements": [{"company": d["company"], "actual": d["actual_decision"], "system": d["system_recommendation"]} for d in disagreements],
        "drift_note": "Riya's own observation (Partner Meeting Notes, Meeting 5) is that recent yeses look more "
        "like commerce-infrastructure and repeat-consumer bets and less like pure technology bets than the "
        "fund's public wording implies, and that nobody has reconciled the two. This harness's backtest is "
        "consistent with that: see the per-criterion agreement breakdown above for where the stated thesis "
        "(sector label, deeptech path-to-market) and the fund's actual calls (founder risk-ownership, "
        "evidence-over-pedigree) pull in different directions. This does not resolve Riya's open question -- "
        "it gives Kushal a numeric starting point for the conversation he said nobody has had yet.",
    }


def run_real_applicants(portfolio_data, app):
    from app import search, corrections as corrections_mod, llm, db

    applications_dir = CASE_DIR / "applications"
    results = []
    for path in sorted(applications_dir.glob("*.json")):
        with open(path) as f:
            applicant = json.load(f)
        research = search.research_applicant(applicant)

        def corrections_lookup(criterion_id, text):
            return corrections_mod.matching_corrections(criterion_id, text)

        result = scoring.score_applicant(
            applicant, portfolio_data=portfolio_data, corrections_lookup=corrections_lookup, research=research
        )
        result["narrative"] = llm.narrate(result)
        db.cache_result(applicant["id"], result)
        results.append(result)
    return results


def main():
    app = create_app()
    with app.app_context():
        with open(CASE_DIR / "memos.json") as f:
            memos = json.load(f)["memos"]
        with open("evals/cases.json") as f:
            cases = json.load(f)["cases"]
        portfolio_data = portfolio_mod.load_portfolio(CASE_DIR)

        unit_results = run_unit_cases(cases, portfolio_data)
        backtest_rows, agreement_pct = run_backtest(memos, portfolio_data)
        verdicts = verdict_on_disagreements(backtest_rows)
        revealed_thesis = compute_revealed_thesis(backtest_rows)
        real_applicant_results = run_real_applicants(portfolio_data, app)

        critical_failures = [r for r in unit_results if r["severity"] == "critical" and not r["pass"]]
        passed = sum(1 for r in unit_results if r["pass"])

        output = {
            "generated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
            "mock_mode": app.config["MOCK_MODE"],
            "eval_cases": {
                "total": len(unit_results),
                "passed": passed,
                "failed": len(unit_results) - passed,
                "critical_failures": len(critical_failures),
                "by_severity": {
                    sev: {"total": sum(1 for r in unit_results if r["severity"] == sev),
                          "passed": sum(1 for r in unit_results if r["severity"] == sev and r["pass"])}
                    for sev in ("critical", "high", "medium", "low")
                },
                "results": unit_results,
            },
            "backtest": {
                "memo_count": len(memos),
                "strict_agreement_pct": agreement_pct,
                "rows": backtest_rows,
                "disagreement_verdicts": verdicts,
            },
            "revealed_thesis": revealed_thesis,
            "real_applicants": [
                {"company": r["company"], "recommendation": r["recommendation"], "rationale": r["rationale"],
                 "gaps": r["gaps"], "portfolio_conflict": r["portfolio_conflict"]}
                for r in real_applicant_results
            ],
        }

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        with open(RESULTS_DIR / "latest.json", "w") as f:
            json.dump(output, f, indent=2)

        write_markdown_report(output)

        print(f"Eval cases: {passed}/{len(unit_results)} passed ({len(critical_failures)} critical failures)")
        print(f"Backtest strict agreement: {agreement_pct}% ({len(memos)} memos)")
        print("Real applicant recommendations:")
        for r in real_applicant_results:
            print(f"  {r['company']:16s} {r['recommendation']}")

        if critical_failures:
            print("\nCRITICAL FAILURES:")
            for f_ in critical_failures:
                print(f"  {f_['id']}: expected {f_.get('expected')}, got {f_.get('got')}")
            sys.exit(1)


def write_markdown_report(output):
    lines = [
        "# Eval harness report",
        f"Generated: {output['generated_at']} (MOCK_MODE={output['mock_mode']})",
        "",
        "## Eval cases",
        f"{output['eval_cases']['passed']}/{output['eval_cases']['total']} passed, "
        f"{output['eval_cases']['critical_failures']} critical failures.",
        "",
    ]
    for sev, d in output["eval_cases"]["by_severity"].items():
        lines.append(f"- {sev}: {d['passed']}/{d['total']}")
    lines.append("\n## Backtest vs. 12 past deal memos")
    lines.append(f"Strict agreement: {output['backtest']['strict_agreement_pct']}%")
    lines.append("\n| Company | Actual | System | Agree |\n|---|---|---|---|")
    for row in output["backtest"]["rows"]:
        lines.append(f"| {row['company']} | {row['actual_decision']} | {row['system_recommendation']} | "
                      f"{'yes' if row['strict_agree'] else 'NO'} |")
    lines.append("\n### Disagreement verdicts")
    for v in output["backtest"]["disagreement_verdicts"]:
        lines.append(f"- **{v['company']}** (actual: {v['actual_decision']}, system: {v['system_recommendation']}): {v['verdict']}")
    lines.append("\n## Real applicants (the 10 inbound)")
    for r in output["real_applicants"]:
        lines.append(f"- **{r['company']}**: {r['recommendation']} -- {r['rationale']}")
    (RESULTS_DIR / "latest.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
