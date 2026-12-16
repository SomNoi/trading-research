# PREREG — Audit batch 2026-12-17, Step 3a: S2 Variance Concentration Switch (XAUUSD)

Locked before any S2 profitability number is computed. Watch-only research. Source spec: /workspace/outside-review/new_systems.md
(XAUUSD-PREREG-v1, "System 2 — Variance Concentration Switch"). Rules frozen as written there; deviations below are forced by data/batch rules and are fixed now.

## Data (SUBSTITUTE, not IC)
- Dukascopy XAUUSD M1 bid and ask candles, /workspace/fx-research/data/raw/XAUUSD/{bid,ask}_YYYY-MM.parquet (public freeserv chart feed, true UTC). Read with /workspace/fx-research/.venv-ticks/bin/python (pyarrow 26).
- Cleaning: inner-join bid/ask on timestamp; drop rows with ask<bid or any NaN; mid = (bid+ask)/2 for o,h,l,c; spread = ask-bid at open and close.
- Loaded from 2023-10-01 (reference warm-up) to the last local bar 2026-10-09 20:59 UTC.

## DEVIATIONS from new_systems.md (fixed in advance)
1. PERIOD (batch rule, owner decision): DEVELOPMENT = 2024-01-01 .. 2026-10-10 (local data ends 2026-10-09). new_systems.md says Jan 2024–Nov 2026; the batch rule overrides it. Data after 2026-10-10 is the unseen confirmation set: touched ONCE and only if S2 passes the dev pass bar below; otherwise never touched. (It is not on the box; it would need a fresh free Dukascopy download.)
2. EXECUTION ON M1 BARS, NOT TICKS: the spec asks for tick replay ("no reconstructed OHLC execution paths"). The Dukascopy tick endpoint returned HTTP 429/timeouts on test (2026-12-17 ~05:35 UTC+7) and ~10k hourly files are not feasible in this run. So execution uses the fixed shared engine (engine/engine.py run()) on M1 MID bars: signal bar = minute T-1 (last completed minute before decision time T), entry = mid OPEN of minute T (~T+0s vs spec T+2s), SL checked on M1 mid high/low with SL-first, gap fill at open, time exit = mid CLOSE of the 15th bar (minute T+14, ~T+15:00 vs spec 14:30 after entry). This is labelled an approximation in the report.
3. Signal input: 1-minute midpoint changes are taken from M1 mid closes (close of minute k minus close of minute k-1) — the midpoint at each minute end, not tick-resampled.

## Signal (exact)
- Decision times T: every 15 min, 07:00..19:45 UTC (52 slots), Mon–Fri.
- r_1..r_15 = mid_close[m] - mid_close[m-1] for minutes m = T-15..T-1 (needs the 16 minutes T-16..T-1 all present; else skip, reason=missing_minutes).
- C = max(r_i^2) / sum(r_i^2) (sum==0 -> skip, reason=zero_var). move = mid_close[T-1] - mid_close[T-16]; A = |move|.
- Reference: for each slot, the previous 40 WEEKDAYS (calendar Mon–Fri strictly before the decision date; holidays count as days with missing value). Need >=30 valid observations, else skip (reason=ref_short). Q25, Q75 = 25th/75th percentile of C (pandas linear interpolation); MED = median of A over the same window.
- Filter: A >= MED (else skip, reason=small_move). A == 0 skip.
- C <= Q25 -> continuation (side = sign(move)); C >= Q75 -> fade (side = -sign(move)); else skip (reason=mid_C).
- SL distance = max(1.5*MED, $1.00). TP none. Max one position (engine one_position lock, causal).
- Entry also requires minute T to exist (else reason=no_entry_bar).

## Controls (identical opportunities = all S2-qualifying signals, before the lock)
- CONT: always continue (side=sign(move)); FADE: always fade (side=-sign(move)); same entry, SL, exit, same engine, same one-position lock.
- Matched random (engine.matched_random, 500 draws, seed 20261217): same UTC date+hour, eligible = minute bars 07:00–19:59 UTC with full 15-bar hold inside the day, same side and SL as the matched trade.

## Ledgers (per 0.01 lot = 1 oz)
- gross = side*(exit_mid-entry_mid); base = gross-0.25; stress = gross-0.65; executable = gross - 0.5*(spread_entry_open + spread_exit_bar_close) - 0.08 - 0.10 (spread NOT also subtracted elsewhere). Dukascopy spreads (~$0.59 median) are wider than IC's; executable ledger is Dukascopy-substitute.
- R = SL distance; max DD at 1% risk = max drawdown of cumulative R, in %.

## Statistics (as spec)
- Weekly paired block bootstrap: ISO weeks of the dev period (2024-W01 .. week of 2026-10-09), weekly totals including zero weeks; 50,000 reps; rng = PCG64(2532027); indices shape (50000, W); bounds at quantiles 0.05/7 and 1-0.05/7 of the bootstrap mean weekly P&L. Incremental tests: weekly(S2) - weekly(control) BEFORE resampling, same indices.
- Also reported: engine bootstrap.weekly_bootstrap (2000 reps) CI95 + p vs zero + p vs matched random; trade t-stat vs Bonferroni Z at the ledger N.
- Walk-forward: S2 has NO fitted parameters; every quantity uses only data before the decision day (quantiles) or before T (C, move). Each calendar year (2024, 2025, 2026-to-10-09) is therefore an independent OOS window; "IS" = 2024, "WF OOS" = 2025 + 2026. Purge: not applicable (no training outcomes are used); stated, not skipped silently.
- Regimes (fixed): H1 mid bars from M1; last COMPLETED H1 bar before T; ADX(14) Wilder >25 trend, <20 range, else mid; ATR(14) H1 > its 80th percentile over trailing 365 days = high-vol.
- Invariance test: signal function on data truncated at random cut points must reproduce every decision (side, C, Q25, Q75, MED) strictly before the cut, and appending future bars never changes past signals. Must pass before any P&L is computed.

## Multiple testing
- results/multiple_testing.json: +1 cell (S2 base, the only counted variant; controls/ledgers/regimes are reporting splits). N 6998 -> 6999. Bonferroni Z for N=6999 reported.

## Pass bar (new_systems.md, all required on DEV)
coverage of valid decisions >=90% (of scheduled weekday slots on days with any data); trades >=300; active weeks >=40; base PF >=1.10; base weekly-mean lower bound >0; stress E >0; executable E >0; incremental vs CONT lower bound >0 AND vs FADE lower bound >0; >=75 trades in each branch (continuation and fade); zero future-information violations; zero unresolved incidents.

## Verdict order (first that applies)
DATA_REVIEW (coverage <90% or unresolved incident or invariance fail) > REJECT_MECHANISM (upper bound of incremental vs CONT or vs FADE <= 0) > REJECT_NET (base upper bound < 0) > FAIL_ROBUSTNESS (base lower bound > 0 but stress or executable E <= 0) > INSUFFICIENT (trades <300, weeks <40, any branch <75, or base lower bound <= 0) > INCONCLUSIVE (anything else short of all-pass) > PASS.
No parameter changes after results. No extra variants. Confirmation set only if PASS.
