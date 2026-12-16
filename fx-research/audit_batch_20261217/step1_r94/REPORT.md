# REPORT — Audit batch 2026-12-17, STEP 1: R94 PDH/PWH breakout exact replication on IC BID (watch-only)

PREREG sha256 cb0c0595676584a63e98abb9852a922349c479e7728e5ca6fa326b823f547202 (locked 444 before running).
Data: IC Markets BID XAUUSD M5, 2025-05-14..2026-10-09 (all DEVELOPMENT data). Execution: fixed engine engine.run(). Rules are the original R94 cell MonTue/H24/ATR-any, with no parameter changes: crossing C[i]>L and C[i-1]<=L, first break of the day, 1 trade/day, buy next open, SL $3.50, TP $5.25, max 24 bars, one position.
Counted cells: 2 (UNION, PDH-only). N_TRIALS 6994 -> 6996; Bonferroni Z_BONF (one-sided convention of the ledger) = 4.339.

## Verdict: NO EDGE (ไม่เจอ)

| arm | n | win% | PF $0.25 | E $0.25 | E_R | t | PF $0.65 | E $0.65 | boot 95% CI E $0.25 | p vs 0 | maxDD % @1% risk | worst losing streak | trades/MonTue-day |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| UNION | 90 | 47.8 | 1.198 | +0.387 | +0.111 | 0.84 | 0.994 | -0.013 | [-0.52, +1.29] | 0.219 | 10.0 | 6 | 0.616 |
| PDH | 88 | 47.7 | 1.195 | +0.382 | +0.109 | 0.82 | 0.992 | -0.018 | [-0.57, +1.33] | 0.226 | 11.4 | 6 | 0.603 |

Label: IC Markets BID XAUUSD M5, 2025-05-14..2026-10-09, full period, costs per 0.01 lot.

## Matched random longs ($0.25, 500 draws)

| arm | random same date+hour: mean E | p(treat<=random) | random weekday+hour+vol+trend: mean E | p(treat<=random) |
|---|---:|---:|---:|---:|
| UNION | +1.054 | 0.9535 | -0.052 | 0.1545 |
| PDH | +1.164 | 0.9695 | +0.002 | 0.2025 |

Random longs on the same date and hour did BETTER than the breakout (+1.05 / +1.16 vs +0.39). Against the weekday/hour/vol/trend random, the breakout is higher by about +$0.4, but not significantly (p 0.15 / 0.20). There is no evidence of breakout alpha beyond long exposure on those days.

## 60/40 split by UTC day (cut 2026-03-18), $0.25

- UNION: IS n=59 PF 1.019 E +0.040; OOS n=31 PF 1.619 E +1.048
- PDH: IS n=57 PF 1.009 E +0.019; OOS n=31 PF 1.619 E +1.048

## Per quarter, UNION, $0.25 (IC BID)

| quarter | n | E | PF |
|---|---:|---:|---:|
| 2025Q2 | 7 | +0.000 | 1.0 |
| 2025Q3 | 21 | +1.064 | 1.662 |
| 2025Q4 | 16 | -0.469 | 0.8 |
| 2026Q1 | 18 | -0.833 | 0.667 |
| 2026Q2 | 12 | +2.083 | 2.667 |
| 2026Q3 | 14 | +0.000 | 1.0 |
| 2026Q4 | 2 | +5.000 | inf |

UNION tags at $0.25: BOTH n=11 E +0.23 PF 1.111, PDH n=74 E +0.57 PF 1.305, PWH n=5 E -2.00 PF 0.333.

## Comparison with the original R94
- The original R94 (Dukascopy-like substitute mid M5, 2019-01..2026-10-09, $0.28) is reproduced exactly with the original logic: IS n=303 PF 1.126 E +0.17; OOS (from 2023-09-01) n=213 PF 1.317 E +0.54; OOS at $0.42 PF 1.226.
- The fixed engine gives the same gross result as the original logic (gross sums equal on both datasets), so gap fills and the one-position lock changed nothing here.
- Same period as IC (2025-05-14..2026-10-09), substitute data: n=91, PF 1.231, E +0.451 at $0.28. IC BID: n=90, PF 1.181, E +0.357 at $0.28. The broker feed explains only a small part of the gap.
- The main difference is the period and sample. The original OOS PF 1.317 covers 2023-09..2026-10 (n=213). On the later IC window the IS part is flat (PF about 1.0), and only the 31-trade OOS part is strong (PF 1.62). Full-period t = 0.84, far below Z_BONF 4.339. n=90 is below the original n>=150 screen.

## Confirmation data
Not warranted: the dev result is not promising. Unseen post-2026-10-10 Dukascopy data (substitute) exists and is fetchable for free, but it was not used.

Files: run_r94.py, compare_original.py, results_r94.json, compare_original.json, trades_*_ic.csv (local).
