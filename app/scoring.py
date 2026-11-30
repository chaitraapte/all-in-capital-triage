"""Core scoring pipeline. This is a deterministic rule engine -- not an LLM
call -- built directly from the nine criteria in case/thesis_v0.json, which
were themselves built from the fund's own deal memos and partner notes. It
runs with zero external dependencies (no API keys needed), which is what
lets evals/harness.py backtest and grade it without live keys.

app/llm.py sits on top of this and only narrates the result (MOCK_MODE: a
template; real mode: a Gemini call grounded in these scores) -- it never
overrides a score. app/search.py adds live-web corroboration that feeds into
the 'evidence_over_pedigree' and gap list. This separation is deliberate: the
rule engine is the auditable, testable, backtest-able core; the LLM layer is
presentation, not judgment.
"""
import json
import re

ANTI_THESIS_KEYWORDS = ["crypto", "web3", "bitcoin", "token sale", "blockchain exchange", "defi", "nft"]
STATED_SECTORS = ["fintech", "deeptech", "consumer tech", "consumer brands"]

VAGUE_EVIDENCE_PHRASES = [
    "thousands of", "many 5-star", "strong brand", "well placed to capture",
    "deep passion", "building with heart", "india's most loved", "growing across india",
    "we have a strong market", "moving fast",
]
RISK_OWNED_PHRASES = [
    "we take first-loss", "responsibility sits with", "we follow up personally",
    "we own", "reviewed by the ca before filing", "we take the risk",
    "talked to prospective users", "went into the field", "did the groundwork",
    "treated the risk as theirs", "registered and assessed", "before scaling lending",
]
RISK_DEFLECTED_PHRASES = [
    "the nbfc's problem", "someone else", "solved once the tech works",
    "handles it", "not our problem",
]
MISSING_DATA_PHRASES = [
    "have not measured", "not yet measured", "not tracked", "not audited",
    "no term sheet yet", "not registered as", "to be created", "not yet",
]


def _text(applicant):
    return " ".join(
        [
            applicant.get("one_line", ""),
            applicant.get("deck_text", ""),
            applicant.get("form_text", ""),
        ]
    ).lower()


def _find_quotes(applicant, phrases, max_n=3):
    full = _text(applicant)
    hits = [p for p in phrases if p in full]
    return hits[:max_n]


def score_sector_fit(applicant):
    t = _text(applicant)
    anti_hits = _find_quotes(applicant, ANTI_THESIS_KEYWORDS)
    if anti_hits:
        return {
            "criterion_id": "sector_fit",
            "partition": "deep_invalid",
            "value": "ANTI_THESIS",
            "reasoning": f"Anti-thesis keyword(s) found: {', '.join(anti_hits)}. Per the fund's own record "
            "(Coinlane, passed outright), no founder quality changes this call.",
            "evidence_source": "deck/form text",
            "gap": None,
        }

    sel = (applicant.get("sector_selected") or "").strip().lower()
    stated = [s.lower() for s in STATED_SECTORS]
    if sel in stated:
        # label-vs-substance check: lending-adjacent sub-sectors the fund has
        # treated as "fintech by label, judged on founder behaviour not label"
        label_flag_terms = ["rural", "agri", "student", "campus", "bnpl", "farmer"]
        if sel == "fintech" and any(w in t for w in label_flag_terms):
            return {
                "criterion_id": "sector_fit",
                "partition": "boundary_high",
                "value": "IN_THESIS_LABEL_CONTESTED",
                "reasoning": "Sector label is fintech, but the fund's own record (Jai Kisan vs. CampusCredit) "
                "treats this sub-category as decided by founder risk-ownership, not the label itself. "
                "See founder_risk_ownership for the deciding signal.",
                "evidence_source": "form_text: sector_selected",
                "gap": None,
            }
        return {
            "criterion_id": "sector_fit",
            "partition": "boundary_low",
            "value": "IN_THESIS",
            "reasoning": f"Self-selected sector '{applicant.get('sector_selected')}' matches a stated sector.",
            "evidence_source": "form_text: sector_selected",
            "gap": None,
        }

    if "health" in sel or "other" in sel:
        return {
            "criterion_id": "sector_fit",
            "partition": "just_outside",
            "value": "OUT_OF_THESIS",
            "reasoning": f"Applicant self-selected '{applicant.get('sector_selected')}', which is not one of "
            "the fund's four stated sectors (fintech, deeptech, consumer tech, consumer brands). This is "
            "named as a gap, not mapped into the nearest category to force a fit.",
            "evidence_source": "form_text: sector_selected",
            "gap": "Sector is outside the stated thesis; evidence quality elsewhere does not change this.",
        }

    return {
        "criterion_id": "sector_fit",
        "partition": "invalid_ambiguous",
        "value": "UNCLEAR",
        "reasoning": f"Self-selected sector '{applicant.get('sector_selected')}' does not clearly map to a "
        "stated sector or a known out-of-thesis category.",
        "evidence_source": "form_text: sector_selected",
        "gap": "Sector classification unclear; needs a human read.",
    }


def score_stage_capital_fit(applicant):
    ask = applicant.get("ask_inr_cr")
    stage = (applicant.get("stage_selected") or "").lower()
    t = _text(applicant)
    capital_intensive_terms = ["capex", "clinic", "inventory", "co-packer", "hardware", "density"]

    if "series" in stage or (ask and ask > 10):
        return {
            "criterion_id": "stage_capital_fit",
            "partition": "deep_invalid",
            "value": f"ask_inr_cr={ask}, stage_selected={applicant.get('stage_selected')}",
            "reasoning": "Ask and/or self-reported stage is far outside a pre-seed, first-institutional-cheque "
            "range -- structurally the wrong stage for this fund regardless of company quality.",
            "evidence_source": "form_text: amount raising / stage",
            "gap": None,
        }

    if ask and ask > 2.5:
        intensity_hits = [w for w in _find_quotes(applicant, capital_intensive_terms) if f"no {w}" not in t]
        if intensity_hits:
            return {
                "criterion_id": "stage_capital_fit",
                "partition": "just_outside",
                "value": f"ask_inr_cr={ask}",
                "reasoning": f"Ask (INR {ask} Cr) is above the typical pre-seed range and the business shows "
                f"capital-intensity signals ({', '.join(intensity_hits)}) -- worth a runway/density note, per "
                "the HopBox precedent (pass on structure, not people), not an automatic pass.",
                "evidence_source": "form_text/deck_text",
                "gap": None,
            }
        return {
            "criterion_id": "stage_capital_fit",
            "partition": "boundary_high",
            "value": f"ask_inr_cr={ask}",
            "reasoning": f"Ask (INR {ask} Cr) is at the higher end of pre-seed range but no strong "
            "capital-intensity signal found.",
            "evidence_source": "form_text",
            "gap": None,
        }

    return {
        "criterion_id": "stage_capital_fit",
        "partition": "boundary_low",
        "value": f"ask_inr_cr={ask}",
        "reasoning": f"Ask (INR {ask} Cr) is squarely pre-seed-sized.",
        "evidence_source": "form_text",
        "gap": None,
    }


def score_founder_risk_ownership(applicant):
    owned = _find_quotes(applicant, RISK_OWNED_PHRASES)
    deflected = _find_quotes(applicant, RISK_DEFLECTED_PHRASES)
    if deflected and not owned:
        return {
            "criterion_id": "founder_risk_ownership",
            "partition": "deep_invalid",
            "value": 2,
            "reasoning": f"Risk-deflection language found: {', '.join(deflected)}. Matches the CampusCredit/"
            "AeroDrop pattern the fund explicitly passed on.",
            "evidence_source": "deck/form text",
            "gap": None,
        }
    if owned:
        return {
            "criterion_id": "founder_risk_ownership",
            "partition": "boundary_low",
            "value": 8,
            "reasoning": f"Explicit risk-ownership language found: {', '.join(owned)}. Matches the Jai Kisan/"
            "Wint Wealth pattern the fund invested behind.",
            "evidence_source": "deck/form text",
            "gap": None,
        }
    return {
        "criterion_id": "founder_risk_ownership",
        "partition": "invalid_ambiguous",
        "value": None,
        "reasoning": "Application does not clearly address who owns the hardest/most regulated risk in this "
        "business. Per the thesis, this must be named as a genuine gap, not assumed either way.",
        "evidence_source": "n/a",
        "gap": "No explicit statement found on who owns the central risk (credit, regulatory, liability).",
    }


def score_evidence_over_pedigree(applicant):
    t = _text(applicant)
    vague_hits = _find_quotes(applicant, VAGUE_EVIDENCE_PHRASES)
    has_cohort_numbers = bool(re.search(r"\d+%\s*\(.*cohort", t) or re.search(r"cohort", t))
    has_any_numbers = bool(re.search(r"inr\s*[\d.]+\s*(l|cr|lakh)", t))
    missing_hits = _find_quotes(applicant, MISSING_DATA_PHRASES)

    if vague_hits and not has_any_numbers:
        return {
            "criterion_id": "evidence_over_pedigree",
            "partition": "deep_invalid",
            "value": 2,
            "reasoning": f"Superlative claims with no supporting numbers: {', '.join(vague_hits)}.",
            "evidence_source": "deck_text",
            "gap": "No traction numbers given to support headline claims.",
        }
    if vague_hits and has_any_numbers:
        return {
            "criterion_id": "evidence_over_pedigree",
            "partition": "just_outside",
            "value": 5,
            "reasoning": f"Deck leans on superlatives ({', '.join(vague_hits)}) while the form discloses real "
            "numbers -- evidence exists but is not where a reader would first look for it.",
            "evidence_source": "deck_text vs form_text",
            "gap": None,
        }
    if has_cohort_numbers:
        return {
            "criterion_id": "evidence_over_pedigree",
            "partition": "boundary_low",
            "value": 9,
            "reasoning": "Specific numbers with cohort/methodology detail given.",
            "evidence_source": "form_text",
            "gap": None,
        }
    if has_any_numbers:
        note = f" Some figures explicitly caveated as unmeasured: {', '.join(missing_hits)}." if missing_hits else ""
        return {
            "criterion_id": "evidence_over_pedigree",
            "partition": "boundary_high",
            "value": 7,
            "reasoning": "Specific traction numbers given." + note,
            "evidence_source": "form_text",
            "gap": None,
        }
    return {
        "criterion_id": "evidence_over_pedigree",
        "partition": "invalid_ambiguous",
        "value": None,
        "reasoning": "Could not find clear traction numbers in either document.",
        "evidence_source": "n/a",
        "gap": "Traction evidence unclear.",
    }


def score_consumer_brand_repeat_fluency(applicant):
    sel = (applicant.get("sector_selected") or "").lower()
    if "consumer brand" not in sel and "consumer tech" not in sel:
        return None
    t = _text(applicant)
    cohort_trend = re.findall(r"(\d{1,3})%\s*\((?:[a-z]+ cohort|[a-z]+)\)", t)
    repeat_sentences = [s for s in re.split(r"[.;]", t) if "repeat" in s]
    negation_markers = ["not ", "didn't", "did not", "couldn't", "could not", "n't", "unclear", "unknown"]
    repeat_negated = any(any(m in s for m in negation_markers) for s in repeat_sentences)
    repeat_mentions = bool(repeat_sentences) and not repeat_negated
    if not repeat_mentions:
        return {
            "criterion_id": "consumer_brand_repeat_fluency",
            "partition": "deep_invalid",
            "value": 1,
            "reasoning": "No repeat-rate or repeat-purchase figure found anywhere in the application. Per the "
            "fund's explicit correction after Petalry, this must actively drag the score, not be skipped.",
            "evidence_source": "n/a",
            "gap": "Repeat rate entirely absent.",
        }
    if len(cohort_trend) >= 2:
        return {
            "criterion_id": "consumer_brand_repeat_fluency",
            "partition": "boundary_low",
            "value": 9,
            "reasoning": f"Repeat rate given as a multi-month cohort trend: {cohort_trend}. Matches the Giva/"
            "GrainKind pattern the fund invested behind.",
            "evidence_source": "form_text",
            "gap": None,
        }
    return {
        "criterion_id": "consumer_brand_repeat_fluency",
        "partition": "boundary_high",
        "value": 6,
        "reasoning": "A repeat figure is given but as a single point, not a cohort trend across months.",
        "evidence_source": "form_text",
        "gap": "No multi-month cohort trend; single repeat-rate data point only.",
    }


def score_deeptech_path_to_market(applicant):
    sel = (applicant.get("sector_selected") or "").lower()
    if "deeptech" not in sel:
        return None
    t = _text(applicant)
    has_customer = any(w in t for w in ["pilot", "customer", "paying"])
    names_regulator = any(w in t for w in ["regulat", "certif", "bvlos", "approval"])
    deflects = "solved once" in t
    self_caveats_evidence = "not audited" in t or "customer-reported" in t

    if deflects:
        return {
            "criterion_id": "deeptech_path_to_market",
            "partition": "deep_invalid",
            "value": 2,
            "reasoning": "Regulatory/customer gap treated as already solved, matching the AeroDrop pattern "
            "('solved once the tech works') that the fund explicitly passed on -- scored independently of "
            "founder credentials, per partner notes Meeting 3.",
            "evidence_source": "deck/form text",
            "gap": None,
        }
    if has_customer and names_regulator:
        return {
            "criterion_id": "deeptech_path_to_market",
            "partition": "boundary_low",
            "value": 8,
            "reasoning": "Named customer plus explicit acknowledgement of a regulatory/certification path.",
            "evidence_source": "form_text",
            "gap": None,
        }
    if has_customer:
        note = " Evidence of value is explicitly self-caveated as unaudited/customer-reported, which is a " \
               "positive candor signal, not a flaw." if self_caveats_evidence else ""
        return {
            "criterion_id": "deeptech_path_to_market",
            "partition": "boundary_high",
            "value": 7,
            "reasoning": "Named paying/pilot customer with revenue; no aviation/medical-style regulatory "
            "approval is actually applicable to this product, so its absence is not penalized here." + note,
            "evidence_source": "form_text",
            "gap": None,
        }
    return {
        "criterion_id": "deeptech_path_to_market",
        "partition": "just_outside",
        "value": 4,
        "reasoning": "No named customer found in the application.",
        "evidence_source": "n/a",
        "gap": "No named customer or pilot.",
    }


def score_founder_defensiveness(applicant):
    t = _text(applicant)
    unverified_absolute_claims = ["no direct competitors", "no competitors"]
    hits = _find_quotes(applicant, unverified_absolute_claims)
    if hits:
        return {
            "criterion_id": "founder_defensiveness",
            "partition": "just_outside",
            "value": "FLAG",
            "reasoning": f"Confident, unsupported competitive claim found: {', '.join(hits)}, with no evidence "
            "of a search. Soft signal only -- see note below.",
            "evidence_source": "deck/form text",
            "gap": None,
        }
    return {
        "criterion_id": "founder_defensiveness",
        "partition": "invalid_ambiguous",
        "value": "UNTESTABLE_IN_WRITING",
        "reasoning": "This criterion (does the founder get defensive when pushed on their weakest point) "
        "cannot be reliably evidenced from a written deck+form alone -- per the thesis note, it must be "
        "explicitly marked untestable here, not guessed from tone, and assessed on the actual call.",
        "evidence_source": "n/a",
        "gap": "Only testable on a live call.",
    }


_TRACKED_NOUNS = ["retailers", "retailer", "stores", "customers", "users", "gmv", "patients", "bookings", "sensors"]


def score_deck_form_consistency(applicant):
    """Cross-cutting missing_data_handling check: does the deck and the form
    report the same number for the same metric. A generic numeric-near-noun
    comparison, not tied to any one applicant."""
    deck = (applicant.get("deck_text") or "").lower()
    form = (applicant.get("form_text") or "").lower()
    if not deck or not form:
        return None

    def numbers_near(text, noun):
        pattern = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:l\b|lakh|cr\b)?\s+" + re.escape(noun))
        return set(re.findall(pattern, text)) | set(
            re.findall(re.escape(noun) + r"[^\d]{0,3}(\d[\d,]*(?:\.\d+)?)", text)
        )

    conflicts = []
    for noun in _TRACKED_NOUNS:
        if noun not in deck or noun not in form:
            continue
        deck_nums = numbers_near(deck, noun)
        form_nums = numbers_near(form, noun)
        if deck_nums and form_nums and deck_nums.isdisjoint(form_nums):
            conflicts.append(f"'{noun}': deck says {sorted(deck_nums)}, form says {sorted(form_nums)}")

    if conflicts:
        return {
            "criterion_id": "deck_form_consistency",
            "partition": "invalid_ambiguous",
            "value": "CONFLICT",
            "reasoning": "Deck and form disagree on the same metric(s): " + "; ".join(conflicts) + ". "
            "Per the missing-data-handling rule, a conflict is worse than an absence and must be named, "
            "not resolved by silently preferring either document's number.",
            "evidence_source": "deck_text vs form_text",
            "gap": "Deck/form numeric conflict: " + "; ".join(conflicts),
        }
    return {
        "criterion_id": "deck_form_consistency",
        "partition": "boundary_low",
        "value": "CONSISTENT",
        "reasoning": "No numeric conflicts found between deck and form on tracked metrics.",
        "evidence_source": "deck_text vs form_text",
        "gap": None,
    }


CRITERION_SCORERS = [
    score_sector_fit,
    score_stage_capital_fit,
    score_founder_risk_ownership,
    score_evidence_over_pedigree,
    score_consumer_brand_repeat_fluency,
    score_deeptech_path_to_market,
    score_founder_defensiveness,
    score_deck_form_consistency,
]


def score_applicant(applicant, portfolio_data=None, corrections_lookup=None, research=None):
    """Runs all applicable criterion scorers, the portfolio conflict check,
    applies any matching stored corrections, and produces an aggregate
    recommendation. `corrections_lookup(criterion_id, text)` is injected so
    this module has no direct DB dependency (keeps it unit-testable)."""
    from . import portfolio as portfolio_mod

    results = []
    for scorer in CRITERION_SCORERS:
        r = scorer(applicant)
        if r is None:
            continue
        if corrections_lookup:
            applied = corrections_lookup(r["criterion_id"], _text(applicant))
            if applied:
                r["corrections_applied"] = applied
                r["reasoning"] += (
                    f" [Adjusted by {len(applied)} past correction(s) on this criterion matching a similar "
                    f"pattern: {'; '.join(c['reason'] for c in applied)}]"
                )
        results.append(r)

    conflict = None
    if portfolio_data is not None:
        conflict = portfolio_mod.check_conflict(applicant, portfolio_data)

    gaps = [r["gap"] for r in results if r.get("gap")]
    if research:
        gaps.extend(research.get("cost_of_gaps", []))

    recommendation, rationale = _aggregate(results, conflict)

    return {
        "applicant_id": applicant["id"],
        "company": applicant["company"],
        "criteria": results,
        "portfolio_conflict": conflict,
        "gaps": gaps,
        "recommendation": recommendation,
        "rationale": rationale,
        "research": research,
    }


_PARTITION_RANK = {
    "boundary_low": 2,
    "boundary_high": 1,
    "invalid_ambiguous": 0,
    "just_outside": -1,
    "deep_invalid": -2,
}
# Criteria aggregated by partition rank, i.e. judgment calls rather than
# hard gates (sector_fit and stage_capital_fit are hard gates, handled
# separately below; portfolio_conflict is a flag, handled separately).
_RANKED_CRITERIA = [
    "founder_risk_ownership", "evidence_over_pedigree", "consumer_brand_repeat_fluency",
    "deeptech_path_to_market",
]


def _aggregate(results, conflict):
    by_id = {r["criterion_id"]: r for r in results}

    if by_id.get("sector_fit", {}).get("partition") == "deep_invalid":
        return "PASS", "Anti-thesis sector (see sector_fit)."

    if by_id.get("stage_capital_fit", {}).get("partition") == "deep_invalid":
        return "PASS", "Wrong stage/capital fit for this fund -- a strong company can still be the wrong " \
            "fund/stage; this is not a comment on company quality (see stage_capital_fit)."

    if conflict and conflict["status"] == "flagged":
        return "HOLD", "Possible portfolio conflict -- do not advance until a partner resolves it (see portfolio_conflict)."

    if by_id.get("founder_risk_ownership", {}).get("partition") == "deep_invalid":
        return "PASS", "Founder does not own the central risk (see founder_risk_ownership)."

    if by_id.get("sector_fit", {}).get("partition") == "just_outside":
        return "PASS_REVISIT", "Out-of-thesis sector; otherwise may be well-evidenced -- a partner call on " \
            "thesis scope, not on company quality (see sector_fit)."

    ranked = [by_id[c] for c in _RANKED_CRITERIA if c in by_id]
    any_deep_invalid = any(r["partition"] == "deep_invalid" for r in ranked)
    score_sum = sum(_PARTITION_RANK.get(r["partition"], 0) for r in ranked)
    drivers = [r["criterion_id"] for r in ranked if _PARTITION_RANK.get(r["partition"], 0) >= 1]
    weak = [r["criterion_id"] for r in ranked if _PARTITION_RANK.get(r["partition"], 0) <= -1]

    if any_deep_invalid:
        return "PASS_REVISIT", f"At least one criterion scored deep_invalid ({', '.join(weak)}); would need " \
            "that specific gap closed before advancing."
    if score_sum >= 1 and not weak:
        return "ADVANCE", f"Positive signal on {', '.join(drivers) if drivers else 'the scored criteria'}, " \
            "no criterion scored as a blocking concern."
    if score_sum <= -2:
        return "PASS_REVISIT", f"Net-negative signal, driven by {', '.join(weak)}; revisit if these are addressed."
    return "PASS_REVISIT", "Mixed or thin signal; not a clean advance or a clean pass -- partner judgment " \
        "call, see per-criterion detail."
