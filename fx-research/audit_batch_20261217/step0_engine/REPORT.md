# REPORT — Audit batch 2026-12-17, STEP 0: research-engine fix (watch-only)

PREREG sha256 94f09eb562761eda746cd1d6c46693a0231a83329cdc8690cefbbf1d1396a349 (locked 444 before reruns).
All dates up to 2026-10-10 are DEVELOPMENT data (old holdout contaminated). Sanity reruns add no cells: N_TRIALS stays 6994.
Costs are $ per 0.01 lot (1 oz XAUUSD), round trip: $0.25 base, $0.65 stress; old $0.28 shown for comparison.

## What was fixed
Engine module: /workspace/fx-research/engine/
- (a) Causal SIW dedupe: engine/siw_causal.py is a research copy of siw_v2_20261104/siw.py (md5 c7f5067). The forward dedupe (keep-later, shift(-1), old L137-139) is removed from the default path. detect() now returns raw signals (dedupe_mode='causal'); repeats are handled by one position until close in engine.one_position. 'keep_first' (backward, causal) is optional; 'later_BUGGY' exists only to reproduce old numbers.
  The live file siw_v2_20261104/siw.py was NOT modified (md5 unchanged) because xau-plan-watch runs it with --live. Switching live over is a separate decision.
- (b) Walk-forward purge: engine.purge_mask / first_bar_at_or_after. A training signal i is kept only if i + max_hold < cutoff bar (R253 max_hold 24).
- (c) Shared execution: engine.run / simulate. Entry at open of L+1; SL before TP in the same bar; a later bar opening beyond SL/TP fills at the open; time exit at close of entry+T-1; flat cost; one-position lock. Treatment and matched random (same UTC date+hour, same side, same SL/TP/T, same engine, 200 draws) both go through it.
- (d) bootstrap.weekly_bootstrap: ISO-week block bootstrap, 2000 reps, 95% CI for E and PF, p vs zero, p vs matched random.
- (e) tests/test_engine.py: lookahead (append-future) tests, purge, one-position, execution and bootstrap unit tests. Output: tests_output.txt.

## Tests
Final run (tests_output.txt): **27/28 passed**.
- Lookahead, IC BID M5: SIW v6 fixed 10/10, SIW v2 10/10, CM touches 10/10, engine SIW trades 10/10, engine CM trades 10/10 cuts unchanged. Targeted pair boundaries: fixed SIW 0/15 changed.
- Lookahead, Dukascopy-like M5 (last 120k bars): SIW v2, CM touches, engine SIW trades and engine CM trades 10/10 unchanged. SIW v6 fixed 8/10: the 2 misses are a test-margin artifact (non-live detect skips the last input bar; re-check with i <= cut-1 gives 10/10). Not lookahead.
- The old keep-later dedupe is caught: it changed at 15/15 targeted boundary cuts (IC and Dukascopy).
- Unit tests: purge 4/4, one-position 4/4, execution 4/4, bootstrap 2/2.

## Sanity reruns (development data)

### SIW v2 baseline, R249-style — IC Markets BID XAUUSD M5, 2025-05-14..2026-10-09, 60/40 by server day (IS < 2026-03-19), exit v4, dedupe 1
Before = R249 as published (all signals independent). The "before" rerun reproduces R249 at $0.28 exactly (SELL OOS n=4337 E -0.052 PF 0.968; BUY OOS n=3832 E -0.517).
After = same signals through the fixed engine with one position.

| side / period | before n | before E $0.25 (PF) | after n | after E $0.25 (PF) | after E $0.65 | after E $0.28 |
|---|---:|---:|---:|---:|---:|---:|
| SELL OOS | 4337 | -0.022 (0.987) | 3036 | +0.023 (1.014) | -0.377 | -0.007 |
| BUY OOS | 3832 | -0.487 (0.730) | 2697 | -0.533 (0.711) | -0.933 | -0.563 |
| ALL OOS | 8169 | -0.240 (0.859) | 5733 | -0.238 (0.862) | -0.638 | -0.268 |
| ALL FULL | 23754 | -0.226 (0.836) | 16427 | -0.232 (0.835) | -0.632 | -0.262 |

SELL OOS after: weekly-bootstrap 95% CI [-0.145, +0.200], p vs zero 0.40; IS is -0.31. It beats matched random (MR E -0.427, p 0.00) but is not positive vs zero. Not an edge.

### SIW v6 (current siw.py), exit v4, ALL sides, full period
| data | before keep-later (lookahead) n, E $0.25 (PF) | after causal + one position n, E $0.25 (PF) | after E $0.65 | after E $0.28 | MR E $0.25 |
|---|---|---|---:|---:|---:|
| IC BID M5 2025-05-14..2026-10-09 | 5375, -0.529 (0.723) | 5417, -0.318 (0.823) | -0.718 | -0.348 | -0.703 |
| Dukascopy-like M5 (substitute) 2019-01..2026-10-09 | 24714, -0.345 (0.617) | 24856, -0.266 (0.688) | -0.666 | -0.296 | -0.449 |
The causal fix makes SIW v6 less negative, but it stays negative everywhere (bootstrap p vs zero 1.0).

### R253 CM pullback headline — Dukascopy M5 mid (substitute), walk-forward OOS 2021-01..2025-10-09; old holdout window 2025-10-10..2026-10-09 (now development); IC BID 2025-05-14..2026-10-09
Before = original R253 engine; it reproduces the published numbers exactly. After = purge (max_hold 24) + gap fills + shared engine.

| set | before n | before E $0.25 (PF) | after n | after E $0.25 (PF) | after E $0.65 | after E $0.28 | after MR E $0.25 | after boot CI / p vs 0 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| WF OOS | 483 | -0.261 (0.881) | 483 | -0.344 (0.856) | -0.744 | -0.374 | -0.763 | [-0.81, +0.09] / 0.94 |
| old holdout | 853 | -0.644 (0.883) | 853 | -0.689 (0.878) | -1.089 | -0.719 | -1.359 | [-1.41, +0.08] / 0.96 |
| IC BID | 979 | -0.674 (0.869) | 979 | -0.742 (0.859) | -1.142 | -0.772 | -1.280 | [-1.44, -0.07] / 0.985 |

Purge removed 3/5/0/1/2 training touches at the 2021..2025 fold cutoffs. The purge plus gap fills changed the selected cell in folds 2021 (SL 1.165/T12 -> 2.455/T24) and 2024 (SL 1.133 -> 2.362). The verdict is unchanged: NO EDGE.

## Data after 2026-10-10
See data_availability.txt. IC: none on the box after 2026-10-09. Dukascopy: small local files for 2026-10-14/15 (M1 bi5) and 2026-10-23..11-04 (M5 CSV). The free Dukascopy datafeed returns XAUUSD data after 2026-10-10 (checked 2026-10-12 M1 + ticks, 2026-12-15 M1; freeserv up to 2026-12-16 20:10 UTC). Nothing was tested on it.
