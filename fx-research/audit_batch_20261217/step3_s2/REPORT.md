# REPORT — Audit batch 2026-12-17, Step 3a: S2 Variance Concentration Switch (XAUUSD)

**Verdict: REJECT_NET** (verdict rules in PREREG.md). Research only: not a trading system, not a demo candidate.
PREREG.md sha256 `d352e6a36b9f1cf31eb25ad276e434e265a69f43c7339b0c140ccb1704f770aa` (chmod 444, locked before any P&L was computed).

## Data and method
- **Data:** Dukascopy XAUUSD M1 bid/ask candles. This is **substitute data, not IC**. Files: data/raw/XAUUSD/{bid,ask}_YYYY-MM.parquet. Note: these are M1 candles, not raw ticks. The step-2 HANDOFF wrongly called them "tick parquet".
- **Cleaning:** bid and ask inner-joined on timestamp. No crossed or NaN rows were found, so the incidents file is empty. Mid = (bid+ask)/2. The data is cached per month in cache/mid_YYYY-MM.parquet.
- **Development period:** 2024-01-01 to 2026-10-09 (the last local bar). The batch rule overrides the Jan 2024–Nov 2026 window in new_systems.md. The confirmation set after 2026-10-10 was **not touched**, because S2 failed.
- **Execution:** fixed engine `run()` on M1 mid bars. Entry is at the open of minute T. The stop is checked first, with gap fill. The time exit is at the close of the 15th bar. One position at a time. This deviates from the spec's tick replay: a test of the Dukascopy tick endpoint got HTTP 429 and timeouts around 05:23 UTC+7 (PREREG says ~05:35 by mistake).
- **Signal test:** the append-future-bars and prefix-invariance test passed on 6 cut points plus a future-price perturbation. Results are in tests/invariance_result.json.
- **Walk-forward:** S2 has no fitted parameters, so each year is an independent out-of-sample (OOS) window. Purge does not apply. IS = 2024, WF OOS = 2025–2026.
- **Coverage:** 99.6% of scheduled slots (717 days × 52). Skip counts: small_move 18,143; mid_C 8,899; missing_minutes 139; no_entry_bar 5.

## Results (per 0.01 lot = 1 oz)
| ledger | n | win% | PF | E $ | E R | t | weekly-mean bounds (1-0.05/7) |
|---|---|---|---|---|---|---|---|
| gross | 10098 | 43.6 | 1.063 | +0.094 | +0.017 | 1.92 | [-1.82, +15.88] |
| base $0.25 | 10098 | 41.0 | 0.905 | -0.156 | -0.089 | -3.18 | [-19.30, **-1.54**] |
| stress $0.65 | 10098 | 36.4 | 0.704 | -0.556 | -0.259 | -11.35 | [-47.4, -29.4] |
| executable (Duka spread + $0.18) | 10098 | 36.3 | 0.669 | -0.640 | -0.267 | -13.1 | [-53.9, -35.5] |

- **Base risk:** max DD at 1% risk was 928%. The worst losing streak was 15 trades. There were 14.1 trades per day, active in 145 of 145 weeks.
- **Base bootstrap** (engine, 2000 reps): CI95 [-0.254, -0.052]; p vs 0 = 0.998.
- **Matched random** (500 draws, same engine): E -0.249. S2 minus random = +0.093, CI95 [-0.003, +0.193], p = 0.028. This is far from the Bonferroni level (Z_BONF 4.339).
- **Controls (base):**
  - CONT: E -0.320. Incremental S2−CONT weekly bounds [+0.07, +22.9].
  - FADE: E -0.127. Incremental S2−FADE weekly bounds [-11.1, +6.9]. **The switch does not beat plain fading.**
- **Branches:** cont n=4815, E -0.199; fade n=5283, E -0.116.
- **Per year (base):**

| year | n | E $ | PF |
|---|---|---|---|
| 2024 | 3659 | -0.287 | 0.70 |
| 2025 | 3686 | -0.198 | 0.87 |
| 2026 | 2753 | +0.075 | 1.03 |

- **IS vs WF OOS:** IS 2024 E -0.287. WF OOS 2025–26: n=6439, E -0.081, PF 0.96.
- **Per regime (base):**
  - ADX trend: n 5081, E -0.097.
  - ADX range: n 2953, E -0.161.
  - ADX mid: n 2064, E -0.294.
  - High volatility: n 4680, E -0.109.
  - Normal volatility: n 5418, E -0.196.
- **Exits:** 6084 time exits, 4014 stop-loss exits.

## Pass bar
Failed on several counts:
- Base PF 0.905, below 1.10.
- Base upper bound below 0, which gives REJECT_NET.
- Stress and executable expectancy both negative.
- The incremental lower bound vs FADE is not above 0.

## Multiple testing
+1 cell. N_TRIALS went from 6998 to 6999. Z_BONF is 4.339.

## Files
- s2.py: resumable cache, signal function, ledgers, bootstrap, verdict.
- tests/test_invariance.py
- results.json, bounds.csv, weekly.csv, signals.parquet, trades.parquet
