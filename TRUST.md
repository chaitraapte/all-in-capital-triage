# Trust statement

This is the explicit, numeric, agreed-in-advance answer to Kushal's closing
line in the case brief: *"exactly how far he can trust it and exactly where
it breaks."* Re-generate the numbers below with `python evals/harness.py`;
they are also served live at `/api/trust` and rendered on the Trust page.

## What this system is

A deterministic rule engine (`app/scoring.py`), not an LLM making a judgment
call under the hood. Every score traces to an explicit, inspectable rule
built from the fund's own 12 deal memos and 5 partner-meeting notes (see
`case/thesis_v0.json`). An optional LLM layer (`app/llm.py`) only narrates
the finished result in better prose -- it is explicitly instructed never to
change a score, and in `MOCK_MODE` (the default, no API key needed) it uses a
template instead, so nothing about the actual recommendation depends on
having an OpenRouter key. Live web research (`app/search.py`, via Tavily) adds
corroboration and names what's missing when it's absent; `MOCK_MODE` reports
every founder/company as not-yet-searched rather than fabricating results.

## Numbers, as of the last harness run

- **Eval cases**: 32/32 passing (0 critical failures) across 9 criteria x
  boundary/just-outside/deep-invalid/ambiguous partitions, plus 5 end-to-end
  red-team cases.
- **Backtest strict agreement against the fund's 12 historical calls: 41.7%**
  (5 of 12). This is the headline number to trust least literally and read
  most carefully -- see "Where it breaks" below for why, and the per-company
  table on the Trust page for the detail.
- **10 real inbound applicants scored**: 4 ADVANCE, 2 HOLD (portfolio
  conflict), 1 PASS (wrong stage), 3 PASS_REVISIT. Full detail at `/api/applicants`.

## Where it can be trusted

- **Hard gates are reliable and literal.** Anti-thesis sector (crypto/web3),
  wrong stage/capital fit (Series A asks, INR 20Cr+ raises), and explicit
  risk-deflection language ("the NBFC's problem," "solved once the tech
  works") are detected by direct textual match to the fund's own recorded
  language for exactly these situations (Coinlane, Settlr-shaped, CampusCredit/
  AeroDrop). These will not silently drift and are the least likely category
  of finding to be a false negative.
- **The portfolio conflict check is deliberately biased toward false alarms,
  not misses** -- per Kushal's own stated preference in the case ("I would
  rather get a flag on a false alarm than miss a real conflict"). Expect it to
  over-flag (see Where it breaks); treat every HOLD as "needs a human glance,"
  not "confirmed conflict."
- **Every gap is named, not silently filled.** Missing repeat rate, missing
  risk-ownership language, un-searched founders (in MOCK_MODE), deck/form
  numeric conflicts -- all surface explicitly in "What we don't know" rather
  than defaulting to a neutral or favorable assumption.
- **Corrections are stored and retrieved, auditable end to end.** Every
  applied correction shows exactly which past override produced it and why,
  not a black-box adjustment.

## Where it breaks

- **Recall on paraphrase is weak.** The rule engine matches literal phrases
  and simple regex patterns. It was tuned against first-person applicant
  deck/form language (where it works reasonably well -- see the 10 real
  applicants) and is visibly weaker on third-person historical narrative
  (the deal memos), which is exactly why the backtest agreement (41.7%) is
  lower than the eval-case pass rate (100%): the memos describe the same
  underlying signals (founder risk ownership, evidence quality) in prose that
  doesn't contain the fixed phrases the rules look for. **This is the single
  most important thing to know before trusting a borderline score**: a low
  or ambiguous score on free-form prose may mean "no signal found," not
  "signal found and it's bad." A live LLM call (real mode, not MOCK_MODE)
  would very likely close much of this gap through actual paraphrase
  understanding -- that upgrade path exists (`app/llm.py`/`app/scoring.py`
  can be extended to let the LLM classify partitions with the rule engine's
  definitions as its rubric) but is not implemented here; the current system
  is the auditable floor, not the ceiling.
- **The portfolio conflict check runs on crude keyword overlap against a
  list of 14 named companies, against a reported 73-company real portfolio.**
  It over-flags (RentRoute flags against Jai Kisan on the word "credit" alone,
  which is a stretch) and under-flags (anything resembling one of the ~59
  unnamed portfolio companies is invisible to it, and the UI says so
  explicitly on every result rather than implying a clean check).
- **Deck/form numeric-consistency checking is a simple proximity regex** and
  produces occasional false positives (e.g. matching an unrelated "31 team
  members" near the word "customers"). It reliably catches a clear, large
  conflict (StockSathi's 38-vs-42 retailers, INR 3.8L-vs-9L GMV) but is not a
  robust table-level reconciliation.
- **Founder defensiveness cannot be evaluated from a written application at
  all**, and the system says so explicitly on every applicant rather than
  guessing from tone -- this criterion is a live-call-only signal by design
  (see case/thesis_v0.json's own note on it), not a current gap to be closed.
- **Corrections apply by keyword overlap, not semantic similarity.** A
  correction will generalize to applicants whose text happens to share
  enough distinctive words with the original correction's context, which is
  a real but blunt instrument -- it can both over- and under-generalize, and
  every applied correction is shown with its full overlap so a partner can
  judge whether it was a sensible match.
- **The backtest is not a controlled experiment.** Twelve historical memos,
  six invested/six passed, is a small, curated sample the fund chose to write
  memos for in the first place (likely its more memorable or contentious
  calls) -- the 41.7% figure should inform calibration conversations, not be
  quoted as "the system's accuracy" in any general sense.

## The unresolved question this doesn't answer

Riya's observation (Partner Meeting Notes, Meeting 5) -- that recent yeses
look more like commerce-infrastructure and repeat-consumer bets than the
fund's public wording implies, and that nobody has reconciled the two -- is
not resolved by this system. The `/api/thesis` "revealed thesis" section
gives Kushal a numeric starting point (which historical calls the
stated-thesis criteria would and wouldn't have predicted) for that
conversation, but deciding whether to score future applicants against the
stated thesis or the revealed one is exactly the kind of call the case brief
says is Kushal's to make, not the system's.
