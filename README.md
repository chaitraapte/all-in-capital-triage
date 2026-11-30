# All In Capital -- Applicant Triage & Eval System

MESA Term 2, Case 3. See `TRUST.md` for what this system gets right, what it
gets wrong, and the numbers behind both.

## What this is

A working triage pipeline for All In Capital's inbound pre-seed applications,
plus a real eval harness, built from:

- `case/thesis_v0.json` -- the fund's reconstructed thesis (public research +
  the fund's own deal memos and partner notes), as 9 explicit, testable
  criteria.
- `case/memos.json` -- the fund's 12 past deal memos (6 invested, 6 passed).
- `case/applications/*.json` -- the 10 real inbound applicants.
- `app/` -- a deterministic rule-based scoring pipeline (no LLM required to
  run or to backtest), a portfolio-conflict check, a corrections-memory
  store, and a Flask API.
- `public/` -- a plain HTML/JS frontend (applicant list + scorecards, thesis
  page, trust page).
- `evals/` -- 32 hand-written eval cases (partitions/boundaries per criterion
  + red-team cases) and a harness that backtests against the 12 memos and
  scores the 10 real applicants.

## Quickstart (no API keys needed)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # MOCK_MODE=1 by default -- runs with no API keys at all
python evals/harness.py
python wsgi.py          # serves at http://127.0.0.1:5050
```

Open `http://127.0.0.1:5050/index.html`.

## Running for real (live web search + LLM narration)

Set in `.env`:

```
OPENROUTER_API_KEY=sk-or-v1-...
TAVILY_API_KEY=tvly-...
MOCK_MODE=0
```

With real keys: `app/search.py` does live Tavily searches for founder/company
background (every result keeps its source URL; anything not found is named
as a gap with its cost), and `app/llm.py` calls a Gemini model through
OpenRouter's OpenAI-compatible API (`OPENROUTER_MODEL`, default
`google/gemini-2.5-flash`) to narrate the (unchanged) scoring result in
better prose. The scoring logic itself (`app/scoring.py`) is identical in
both modes -- MOCK_MODE only stubs the research and narration layers, not
the judgment.

## Re-running the evals

```bash
python evals/harness.py
```

Writes `evals/results/latest.json` and `evals/results/latest.md`. The Flask
app's Thesis and Trust pages read `latest.json` directly -- re-run the
harness after any change to `app/scoring.py` or `case/thesis_v0.json` before
checking those pages.

## Scheduling

For an "ADVANCE" recommendation, the applicant page offers a downloadable
`.ics` file (Tue/Thu 3pm, 30 minutes, per partner notes) and a draft outreach
email shown in the UI. **Nothing is sent and no calendar event is created
automatically** -- a human reviews and sends it themselves. This is a
deliberate scope boundary, not an oversight: wiring live email/calendar
sends would need a connected mailbox and explicit per-message approval
regardless of what this tool does.

## Corrections

On any applicant's scorecard, correcting a criterion with a reason stores it
(`app/corrections.py`) and future applicants are checked against stored
corrections by keyword overlap on that same criterion -- see `TRUST.md` for
the precision/recall tradeoffs of that approach.

## What's deliberately out of scope

- No real emails sent, no real calendar events created, no accounts created
  anywhere.
- No live Gmail/Calendar API integration.
- The portfolio list (`case/portfolio.json`) is a best-effort public
  reconstruction (14 named companies against a reported 73 total) -- the app
  says this explicitly on every conflict check rather than implying full
  coverage.
