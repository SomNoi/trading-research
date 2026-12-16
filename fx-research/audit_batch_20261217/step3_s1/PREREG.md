# PREREG — Audit batch 2026-12-17, Step 3b: S1 USD Consensus Lag (XAUUSD)

Locked before any S1 P&L is computed. Watch-only research. Source: /workspace/outside-review/new_systems.md (XAUUSD-PREREG-v1, "System 1 — USD Consensus Lag" plus the shared registration, cost-ledger, pass/fail and bootstrap sections). Rules are frozen as written. The deviations below are forced and fixed now. S1 trades XAUUSD only; the FX pairs are signal inputs, so there are no FX legs and no FX commission.

## Data (SUBSTITUTE, not IC)
- Dukascopy M1 bid and ask candles for XAUUSD, EURUSD, GBPUSD and USDJPY: /workspace/fx-research/data/raw/<SYM>/{bid,ask}_YYYY-MM.parquet (public freeserv feed, true UTC).
- Read with /workspace/fx-research/.venv-ticks/bin/python.
- Cleaning: inner-join bid/ask per minute; drop rows with NaN or crossed prices (ask<bid); mid = (bid+ask)/2; spread = ask-bid at open and close.
- Cache: per symbol and month in cache/<SYM>_mid_YYYY-MM.parquet (resumable).
- Warm-up loads from 2023-10.

## Tick attempt and DEVIATIONS (fixed in advance)
1. Tick download attempt, as ordered: polite sequential probe of Dukascopy XAUUSD hourly tick files (2s sleep, exponential backoff), started ~05:37 UTC+7.
   - Result: 3 files in 308 s, with HTTP 503, read timeouts and SSL EOF errors. Log: tests/tick_probe.json.
   - The minimum span is gold ticks for 07:00–20:00 UTC on ~717 development days, about 9,300 hourly files. At the observed rate (~0.6 files/min) that is about 260 hours, far beyond the ~20-minute cap.
   - Fallback is local M1 bid/ask. The spec's tick replay ("first executable quote >=2 s after decision", "no reconstructed OHLC execution paths") is therefore NOT met.
2. Execution: fixed shared engine (engine/engine.py run()) on XAUUSD M1 MID bars.
   - Signal bar = minute T-1; entry = mid OPEN of minute T.
   - SL checked on mid high/low, SL first if both hit; gap fill at open.
   - Time exit = mid CLOSE of minute T+14 (~T+15:00, vs the spec's 14:30 after decision).
3. Period: DEVELOPMENT = 2024-01-01 .. 2026-10-10 (local data ends 2026-10-09).
   - Start: the window start in new_systems.md ("January 2024–November 2026").
   - End: the batch rule overrides November 2026.
   - Data after 2026-10-10 is the unseen confirmation set. It is used ONCE, only if S1 passes the dev bar (free download then); otherwise it is never touched.
4. Minute midpoint prices come from M1 mid closes. "Preceding five-minute" = closes of minutes T-6 -> T-1.

## Signal (exact)
- **Decision times T:** every 15 min, 07:00..19:45 UTC (52 slots), Mon–Fri.
- **FX returns:** for EURUSD, GBPUSD and USDJPY, r5 = ln(mid_close[T-1] / mid_close[T-6]).
- **Normalisation:** each r5 is divided by the median |r5| at the same slot over the previous 40 weekdays (calendar Mon–Fri strictly before date(T); missing days count as missing; need >=30 valid observations, else ref_short).
- **Consensus scores:** A = -n(EURUSD), B = -n(GBPUSD), C = +n(USDJPY); positive = USD strength.
- **Strength:** mag = median(|A|, |B|, |C|) >= 1.25.
- **Gold filter:** gm5 = gold mid_close[T-1] - mid_close[T-6]. Require 0 < |gm5| <= 0.75 × median |gm5| (same slot, previous 40 weekdays, >=30 valid).
- **Direction:** SELL gold if A, B, C > 0. BUY gold if A, B, C < 0 (mirror).
- **Stop:** SL = max(1.5 × median |gold 15-min move| (closes T-16 -> T-1, same slot, previous 40 weekdays), $1.00). TP none. One position at a time (engine causal lock).
- **Skips:** if any needed minute of any of the 4 symbols is missing -> missing_minutes; if minute T of gold is missing -> no_entry_bar.

## Controls
- **Matched baseline (spec):** at the same entry timestamps (all qualifying S1 signals), trade gold in the direction of its own preceding 5-min move (sign gm5). Same SL, exit, engine and lock.
- **Matched random:** engine.matched_random, 500 draws, seed 20261217, same UTC date+hour. Eligible = 07:00–19:59 minutes with a contiguous 15-bar hold. Same side and SL.

## Ledgers (per 0.01 lot = 1 oz)
- gross = side × (exit_mid - entry_mid)
- base = gross - 0.25
- stress = gross - 0.65
- executable = gross - 0.5 × (spread_entry_open + spread_exit_close) - 0.08 - 0.10. This uses Dukascopy spreads, which are wider than IC.
- R = SL distance. Max DD at 1% risk = max drawdown of cumulative R, in %.

## Statistics
- **Spec bootstrap:** ISO weeks 2024-W01 .. week of 2026-10-09, weekly totals including zero weeks; PCG64(2532027); 50,000 reps; bounds at the 0.05/7 and 1-0.05/7 quantiles of the mean weekly P&L. For the incremental test, the weekly(S1) - weekly(control) difference is taken BEFORE resampling.
- **Also reported:** engine weekly_bootstrap (2000 reps) CI95, p vs 0, and p vs matched random. Bonferroni Z at the ledger N.
- **Walk-forward:** no fitted parameters, so each calendar year is an independent OOS window. IS = 2024, WF OOS = 2025–2026. Purge does not apply, because only past-day features and no outcomes enter any reference.
- **Regimes:** H1 mid gold bars; last completed H1 bar before T.
  - ADX(14) Wilder: >25 trend, <20 range, otherwise mid.
  - ATR(14) above its trailing-365-day 80th percentile = high-vol.
- **Invariance test:** signals() on data truncated at 6 cuts must equal the full run for every decision before the cut. Perturbing future prices must not change past decisions. It must pass before any P&L.

## Multiple testing
+1 cell (S1 base). N goes from 6999 to 7000. Bonferroni Z is reported.

## Pass bar (new_systems.md; all required on DEV)
- Coverage >= 90%.
- Trades >= 300.
- Active weeks >= 40.
- Base PF >= 1.10.
- Base weekly-mean lower bound > 0.
- Stress E > 0.
- Executable E > 0.
- Incremental vs gold-continuation lower bound > 0.
- Zero future-information violations.
- Zero unresolved incidents.
- A frequency class of >=2 trades/weekday is recorded only; it does not count toward passing.

## Verdict order (first that applies)
1. DATA_REVIEW: coverage < 90%, or invariance fails.
2. INSUFFICIENT: trades < 300 or weeks < 40.
3. REJECT_MECHANISM: incremental upper bound <= 0.
4. REJECT_NET: base upper bound < 0.
5. FAIL_ROBUSTNESS: base lower bound > 0, but stress or executable E <= 0.
6. INSUFFICIENT: base lower bound <= 0.
7. PASS: all criteria met.
8. INCONCLUSIVE: anything else.

No parameter changes after results. No extra variants.
