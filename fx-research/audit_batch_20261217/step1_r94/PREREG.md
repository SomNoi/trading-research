# PREREG — Audit batch 2026-12-17, STEP 1: R94 PDH/PWH breakout exact replication on IC BID (written before any outcome)

Watch-only. No orders, no broker login.

## Data
IC Markets MT5 BID XAUUSD M5, data/ic-mt5-2026-10-10/csv/XAUUSD_M5.csv, 2025-05-14..2026-10-09 (label = server-3h; true UTC via engine.load_ic_m5). ALL DEVELOPMENT data.
No post-2026-10-10 data is tested.

## Rules (original R94 run.py, cell MonTue / H24 / ATR any; no parameter changes)
- PDH = high of the previous UTC day present in the data; PWH = high of the previous ISO week present in the data.
- Break at bar i: C[i] > L and C[i-1] <= L (crossing), L in {PDH, PWH}.
- UNION arm: first break of either level on UTC day d; 1 trade/day.
- PDH-only arm: first PDH break on day d (PWH ignored); 1 trade/day.
- Day filter: UTC weekday of the signal bar in {Mon, Tue}.
- Long only; entry = open of i+1; SL $3.50; TP $5.25; time exit after 24 bars (close of entry+23); one position at a time (engine lock). No other filters.
- Execution: fixed engine /workspace/fx-research/engine/engine.py run() (SL before TP in a bar; gap through SL/TP at a later bar open fills at the open).

## Arms
1. UNION PDH-or-PWH. 2. PDH-only. 3. Matched random longs.
Counted cells: 2 (UNION, PDH-only). N_TRIALS 6994 -> 6996. Bonferroni two-sided alpha 0.05: Z = norm.isf(0.025/6996).
Descriptive, not counted: PWH-only-tag split of UNION; 60/40 by-day split (as original) for comparison; Dukascopy-like substitute reproduction of the original R94 numbers (same original code logic) to separate data-source effects.

## Matched random longs (per arm)
Primary (batch spec): for each executed trade draw a random bar on the SAME UTC date and SAME UTC hour; long; same SL/TP/24 bars; same engine incl. one-position. 500 draws, seed 20261217.
Secondary (audit spec, more specific): random long bars matched on weekday + UTC hour + volatility tercile (ATR14 percentile over trailing 2880 bars) + preceding-trend sign (close - close 24 bars earlier), drawn from Mon/Tue bars; same exits/engine; 500 draws.
Eligible random bars: Mon/Tue, with 25 future bars available.

## Metrics per arm
n, win%, PF, E $/trade and E in R (R=$3.50), t-stat, weekly ISO-week block bootstrap (2000 reps) 95% CI of E and PF, p vs 0, p vs matched random, max DD $ and % at 1% risk, worst losing streak, trades/day (per Mon/Tue day), per-quarter breakdown. Costs $0.25 base, $0.65 stress; $0.28 and $0.42 noted for comparison with the original.

## Verdict (fixed now)
- EDGE: E>0 at $0.25 and at $0.65; PF>=1.2 at $0.25; n>=150 (original screen); bootstrap p vs 0 below 0.05/6996 is NOT required for 'promising' but required-level significance is reported; beats matched random (p vs random < 0.05) ; positive in most quarters.
- PROMISING, NEEDS FORWARD TEST: E>0 at $0.25, PF>=1.1, beats matched random, but fails a stricter item (stress cost, significance, n).
- NO EDGE: otherwise. Confirmation on unseen post-2026-10-10 Dukascopy data (substitute) only if dev result is promising or edge.
