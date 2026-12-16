# PREREG — Audit batch 2026-12-17, STEP 0: research-engine fix (written before any step-0 rerun)

Watch-only research. No orders, no broker login, no live script. Steps 1-3 (R94, R247, S2/S1/S3) are NOT part of this prereg.

## Scope
Fix the shared engine per outside audit (/workspace/outside-review/audit.md) and /workspace/siw-audit/REPORT.md:
(a) causal signal selection in siw.py (remove forward dedupe L137-139) + one position at a time;
(b) walk-forward purge of training observations whose outcome window crosses a WF cutoff;
(c) one execution engine for treatment and matched-random baseline;
(d) weekly (ISO week) block bootstrap;
(e) automated lookahead test (appending future bars never changes past signals/trades) + purge and one-position unit tests.
Engine location: /workspace/fx-research/engine/ (engine.py, bootstrap.py, tests/).

## Fixed definitions
- siw.py fix: detect() gets dedupe_mode. Default for research = 'causal': raw signals, then engine one-position-until-close
  (a signal at bar L is taken only if no earlier accepted trade is still open at the close of L; exit bar and exit type known at that close).
  Legacy 'later' (buggy keep-later) stays callable only to reproduce old numbers. Live CLI (--live, used by xau-plan-watch) keeps its
  current behaviour unless explicitly changed; the live script is not modified in this step beyond adding the option (live emits raw signals as before).
- Causal keep-first of consecutive same-side signals is reported as a descriptive variant only.
- Execution: entry = open of L+1. SL checked before TP within a bar (conservative). Gap through SL/TP at a later bar's open fills at that open.
  Time exit = close of bar entry + T - 1. BID bars: long pays cost via round-trip cost; cost is a flat $ per 0.01 lot round trip.
- One position: positions may not overlap; a new entry is allowed at the open after the bar in which the previous trade exited
  (if it exited intrabar on bar j, a signal at close of j is allowed; if it exited at the close of j by time exit, a signal at close of j is allowed).
- Purge: a training signal at bar i (entry i+1) is kept only if i + max_hold_bars < index of the first bar at/after the cutoff
  (i.e. its full outcome window ends strictly before the cutoff). max_hold_bars = system's maximum holding bars (R253: 24; per-cell T also reported).
- Matched random: for each executed treatment trade, draw a random eligible bar with the same UTC date, same UTC hour and same side;
  same exit parameters (same SL/TP distances or ATR multiples, same T); passed through the SAME execution engine incl. one-position.
  200 draws, seed 20261217.
- Weekly block bootstrap: resample ISO weeks (by entry time, UTC) with replacement, 2000 reps, seed 20261217.
  Report 95% CI of expectancy and PF; one-sided p vs zero = share of reps with mean <= 0; p vs matched random = share of reps where
  treatment mean <= matched-random mean (weeks resampled jointly).

## Sanity reruns (development data only; NOT new trials, no new cells)
1. SIW v2 baseline, R249-style: detector = siw.py at commit 888b080 (SIW v2 rules, backward causal dedupe), exit v4 (SL $10, TP $20, close L+2),
   IC Markets BID XAUUSD M5 2025-05-14 -> 2026-10-09 (time_utc label = server-3h), 60/40 split by server day (IS < 2026-03-19).
   Before = all signals independent (R249 as published). After = same signals through fixed engine with one position.
2. SIW v6 (current siw.py, md5 c7f5067): before = keep-later dedupe; after = causal + one position. IC BID M5 same range; Dukascopy-like M5 2019-01 -> 2026-10-09 as substitute.
3. R253 CM pullback headline: Dukascopy M5 (mid, substitute) 2019-01 -> 2026-10-09 walk-forward OOS 2021 -> 2025-10-09 and old holdout window
   2025-10-10 -> 2026-10-09; IC BID check. Before = original run.py. After = same grid/selection with purge + fixed engine (gap fills), plus matched random and bootstrap.
Costs per 0.01 lot (1 oz): $0.25 base, $0.65 stress; old $0.28 noted.

## Data rule
All dates up to 2026-10-10 are DEVELOPMENT data (old holdout contaminated). Nothing after 2026-10-10 is tested in this step; availability only.

## Trials
Engine-fix sanity reruns add no cells. N_TRIALS stays 6994 unless stated otherwise.
