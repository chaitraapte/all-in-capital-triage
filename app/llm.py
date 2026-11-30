"""Narration layer only. The scoring in app/scoring.py is the source of
truth (the auditable, backtest-able rule engine); this module turns that
structured result into readable prose for a partner. It never changes a
score or a recommendation -- it is handed the finished result and writes
about it. In MOCK_MODE (or with no OPENROUTER_API_KEY) it uses a template;
with a real key it asks a Gemini model (via OpenRouter's OpenAI-compatible
API) to write the same content in better prose, explicitly instructed not
to alter any score."""
from flask import current_app


def narrate(result):
    if current_app.config["MOCK_MODE"] or not current_app.config["OPENROUTER_API_KEY"]:
        return _template_narrative(result)
    try:
        return _llm_narrative(result)
    except Exception as exc:  # noqa: BLE001 - narration is best-effort, never fatal
        current_app.logger.warning("LLM narration failed, falling back to template: %s", exc)
        return _template_narrative(result)


def _template_narrative(result):
    lines = [f"## {result['company']} -- {result['recommendation']}", "", result["rationale"], ""]
    for c in result["criteria"]:
        lines.append(f"**{c['criterion_id']}** ({c['partition']}): {c['reasoning']}")
        if c.get("gap"):
            lines.append(f"  - Gap: {c['gap']}")
        if c.get("corrections_applied"):
            lines.append(f"  - Correction applied: {len(c['corrections_applied'])} past override(s).")
    if result.get("portfolio_conflict"):
        pc = result["portfolio_conflict"]
        lines.append(f"\n**Portfolio conflict check**: {pc['status']}")
        for m in pc["matches"]:
            lines.append(f"  - vs. {m['company']}: overlap tokens {m['overlap_tokens']}")
        lines.append(f"  - {pc['coverage_note']}")
    if result.get("gaps"):
        lines.append("\n**What we don't know:**")
        for g in result["gaps"]:
            lines.append(f"  - {g}")
    return "\n".join(lines)


def _llm_narrative(result):  # pragma: no cover - requires real API key
    from openai import OpenAI

    client = OpenAI(
        api_key=current_app.config["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )
    prompt = (
        "You are writing a one-page partner-facing summary of a VC applicant scorecard. "
        "You must not change, soften, or omit any score, partition, recommendation, or gap below -- "
        "only write clearer prose around the same facts, and keep every source citation. "
        "Structured result (JSON):\n\n" + str(result)
    )
    resp = client.chat.completions.create(
        model=current_app.config["OPENROUTER_MODEL"],
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1200,
    )
    return resp.choices[0].message.content
