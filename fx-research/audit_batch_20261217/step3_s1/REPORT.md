# REPORT — Audit batch 2026-12-17, Step 3b: S1 USD Consensus Lag (XAUUSD)

**Verdict: INSUFFICIENT (by the PREREG verdict order). In practice there is no edge.** Research only: not a trading system and not a demo candidate.
PREREG.md sha256 `035c136854376636e8ded652205dcf7036e4394baa7f2cf4aeea32ceddd4e876` (chmod 444, locked before any P&L).

## Data and method
- **Data:** Dukascopy M1 bid/ask for XAUUSD, EURUSD, GBPUSD and USDJPY. This is **substitute data, not IC**. Bid and ask were inner-joined; there were no crossed or NaN rows, so the incidents file is empty.
- **Tick attempt (as ordered):** a polite sequential probe fetched only 3 hourly files in 308 s, with HTTP 503, timeouts and SSL errors (tests/tick_probe.json). The minimum span is about 9,300 files, roughly 260 hours at that rate. So I used the local M1 fallback, declared in PREREG before any P&L.
- **Execution:** fixed engine on gold M1 mid bars. Entry is at the open of minute T, the stop is checked first, and the time exit is at the close of minute T+14. This is not the spec's tick replay.
- **Period:** development 2024-01-01 (the start in new_systems.md) to 2026-10-09. The confirmation set after 2026-10-10 was **not touched**.
- **Invariance test:** passed on 6 cuts plus a future-price perturbation.
- **Coverage:** 99.4%. Skips: no_consensus 16,988; weak_consensus 9,764; gold_move 6,944; missing_minutes 235.
- **Walk-forward:** each year is an OOS window and there are no fitted parameters, so purge does not apply. IS = 2024, WF OOS = 2025–26.

## Results (per 0.01 lot)
| ledger | n | win% | PF | E $ | E R | t | weekly bounds (0.05/7) |
|---|---|---|---|---|---|---|---|
| gross | 3351 | 45.7 | 1.027 | +0.039 | +0.018 | 0.52 | [-3.74, +6.22] |
| base $0.25 | 3351 | 42.0 | 0.867 | -0.211 | -0.077 | -2.78 | [-9.55, +0.45] |
| stress $0.65 | 3351 | 36.4 | 0.667 | -0.611 | -0.230 | -8.07 | [-18.9, -8.7] |
| executable | 3351 | 36.3 | 0.630 | -0.699 | -0.242 | -9.21 | [-21.2, -10.8] |

- **Base risk and pace:** max DD at 1% risk was 269% and the worst losing streak was 16. There were 4.67 trades per day (above the 2/weekday frequency class). Trades fell in 145 of 145 weeks. Split: BUY 1619, SELL 1732.
- **Bootstrap (engine, 2000 reps):** CI95 [-0.367, -0.023]; p vs 0 = 0.984.
- **Matched random (500 draws):** E -0.232. S1 minus random = +0.021, CI95 [-0.141, +0.215], p = 0.40.
- **Gold-continuation control:** E -0.310. Incremental S1 − control weekly bounds [-2.78, +7.94]. That is not significant, so the mechanism is not shown, though not rejected either.
- **Per year (base E):**

| year | n | E $ |
|---|---|---|
| 2024 | 1046 | -0.125 |
| 2025 | 1295 | -0.297 |
| 2026 | 1010 | -0.190 |

  The base result is negative in every year.
- **IS / WF OOS:** IS 2024 E -0.125. WF OOS 2025–26: n 2305, E -0.250, PF 0.87.
- **Regimes (base E):**

| regime | E $ |
|---|---|
| ADX trend | -0.086 |
| ADX range | -0.297 |
| ADX mid | -0.376 |
| high volatility | -0.167 |
| normal volatility | -0.238 |

## Pass bar
Failed on base PF (0.867, below 1.10), base lower bound, stress, executable, and the incremental lower bound. INSUFFICIENT rather than REJECT_NET only because the base upper bound (+0.45) is not below 0.

## Multiple testing
+1 cell. N_TRIALS went from 6999 to 7000. Z_BONF is 4.339; the best t (gross, 0.52) is far below it.
