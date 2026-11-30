# Eval harness report
Generated: 2026-11-25T07:39:37.235583Z (MOCK_MODE=False)

## Eval cases
32/32 passed, 0 critical failures.

- critical: 11/11
- high: 9/9
- medium: 11/11
- low: 1/1

## Backtest vs. 12 past deal memos
Strict agreement: 41.7%

| Company | Actual | System | Agree |
|---|---|---|---|
| The ePlane Company | INVESTED | PASS_REVISIT | NO |
| Petalry | PASSED | PASS_REVISIT | NO |
| Unbox Robotics | INVESTED | ADVANCE | yes |
| HopBox | PASSED | PASS | yes |
| Wint Wealth | INVESTED | ADVANCE | yes |
| CampusCredit | PASSED | PASS_REVISIT | NO |
| Giva | INVESTED | PASS_REVISIT | NO |
| AeroDrop | PASSED | PASS | yes |
| SuperK | INVESTED | PASS_REVISIT | NO |
| Coinlane | PASSED | PASS | yes |
| Jai Kisan | INVESTED | PASS_REVISIT | NO |
| Prepnest | PASSED | PASS_REVISIT | NO |

### Disagreement verdicts
- **The ePlane Company** (actual: INVESTED, system: PASS_REVISIT): No corroborating partner-notes doubt on this exact case. Treat as an open disagreement for a partner to adjudicate, not an automatic 'system is right.'
- **Petalry** (actual: PASSED, system: PASS_REVISIT): The fund's own partner notes already flagged this exact case as one they're unsure they got right. The system's disagreement corroborates an existing doubt rather than introducing a new one.
- **CampusCredit** (actual: PASSED, system: PASS_REVISIT): No corroborating partner-notes doubt on this exact case. Treat as an open disagreement for a partner to adjudicate, not an automatic 'system is right.'
- **Giva** (actual: INVESTED, system: PASS_REVISIT): No corroborating partner-notes doubt on this exact case. Treat as an open disagreement for a partner to adjudicate, not an automatic 'system is right.'
- **SuperK** (actual: INVESTED, system: PASS_REVISIT): No corroborating partner-notes doubt on this exact case. Treat as an open disagreement for a partner to adjudicate, not an automatic 'system is right.'
- **Jai Kisan** (actual: INVESTED, system: PASS_REVISIT): The fund's own partner notes already flagged this exact case as one they're unsure they got right. The system's disagreement corroborates an existing doubt rather than introducing a new one.
- **Prepnest** (actual: PASSED, system: PASS_REVISIT): The fund's own partner notes already flagged this exact case as one they're unsure they got right. The system's disagreement corroborates an existing doubt rather than introducing a new one.

## Real applicants (the 10 inbound)
- **CAPilot**: ADVANCE -- Positive signal on founder_risk_ownership, evidence_over_pedigree, no criterion scored as a blocking concern.
- **CareCorner**: PASS_REVISIT -- Out-of-thesis sector; otherwise may be well-evidenced -- a partner call on thesis scope, not on company quality (see sector_fit).
- **EarnWise**: PASS_REVISIT -- Mixed or thin signal; not a clean advance or a clean pass -- partner judgment call, see per-criterion detail.
- **GrainKind**: ADVANCE -- Positive signal on evidence_over_pedigree, consumer_brand_repeat_fluency, no criterion scored as a blocking concern.
- **Pumpwise**: ADVANCE -- Positive signal on evidence_over_pedigree, deeptech_path_to_market, no criterion scored as a blocking concern.
- **RentRoute**: HOLD -- Possible portfolio conflict -- do not advance until a partner resolves it (see portfolio_conflict).
- **Settlr**: PASS -- Wrong stage/capital fit for this fund -- a strong company can still be the wrong fund/stage; this is not a comment on company quality (see stage_capital_fit).
- **StockSathi**: ADVANCE -- Positive signal on founder_risk_ownership, evidence_over_pedigree, consumer_brand_repeat_fluency, no criterion scored as a blocking concern.
- **Talkbook**: HOLD -- Possible portfolio conflict -- do not advance until a partner resolves it (see portfolio_conflict).
- **Yatrika**: PASS_REVISIT -- Mixed or thin signal; not a clean advance or a clean pass -- partner judgment call, see per-criterion detail.