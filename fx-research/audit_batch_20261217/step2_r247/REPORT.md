# REPORT — Audit batch 2026-12-17, STEP 2: R247 engulfing-only retest (watch-only)

PREREG sha256 fb12b11dbd1bdfb0069aee53a63be2cf33b5f9d99f6b85c145690006a748d0d1 (locked 444 before running).
Data: IC Markets BID XAUUSD M5, 2025-05-14..2026-10-09 (all DEVELOPMENT data). Dukascopy not requested by audit.md, so not used.
Rules: original R247 pullback context, EMA9/21, engulfing only (stars removed), entry next open, SL = signal extreme ± $0.30, no TP, 6-bar time exit, one position. Execution through the fixed engine run().
Arm B = failed-follow-through exit (audit.md §A) on identical entries: if neither of the first two bars closes in favour of the entry, exit at the open of the 3rd bar; SL kept.
Counted cells: 2. N_TRIALS 6996 -> 6998. Z_BONF 4.339.

## Verdict: NO EDGE (ไม่เจอ). The FFT exit does not improve the base exit.

Costs per 0.01 lot. Split 60/40 by server day, cut 2026-03-18 (IS <= 2026-03-18).

| arm / side / period | n | win% | PF $0.25 | E $0.25 | E_R | t | E $0.65 | boot CI $0.25 | p vs 0 | maxDD % @1% | worst streak | trades/day |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| A ALL FULL | 5956 | 38.3 | 1.023 | +0.055 | -0.026 | 0.56 | -0.345 | [-0.13, +0.26] | 0.28 | 261.9 | 15 | 16.3 |
| A ALL IS | 3520 | 38.0 | 0.992 | -0.018 | -0.046 | -0.15 | -0.418 | [-0.19, +0.16] | 0.59 | 209.9 | 15 | 9.6 |
| A ALL OOS | 2436 | 38.8 | 1.059 | +0.161 | +0.003 | 0.97 | -0.239 | [-0.20, +0.55] | 0.22 | 107.3 | 15 | 6.7 |
| A LONG FULL | 3049 | 39.0 | 1.042 | +0.097 | +0.010 | 0.76 | -0.303 | [-0.18, +0.40] | 0.25 | 99.4 | 13 | 8.4 |
| A SHORT FULL | 2907 | 37.6 | 1.005 | +0.011 | -0.064 | 0.08 | -0.389 | [-0.31, +0.38] | 0.48 | 200.7 | 20 | 8.0 |
| B FFT ALL FULL | 5956 | 33.5 | 1.023 | +0.051 | -0.032 | 0.55 | -0.349 | [-0.12, +0.25] | 0.28 | 280.8 | 20 | 16.3 |
| B FFT ALL IS | 3520 | 33.1 | 0.985 | -0.030 | -0.052 | -0.26 | -0.430 | [-0.21, +0.16] | 0.64 | 221.3 | 20 | 9.6 |
| B FFT ALL OOS | 2436 | 34.2 | 1.067 | +0.169 | -0.002 | 1.06 | -0.231 | [-0.16, +0.52] | 0.19 | 107.5 | 20 | 6.7 |

The trades/day for IS and OOS use all 365 server days as the denominator, so they are understated for those splits.

## Controls ($0.25)
- Arm A matched random (same UTC date + hour, same side, same SL distance, 500 draws): mean E +0.719. Treatment is worse (diff -0.664, p(treat<=random) 1.0).
- Arm A MA-context control (same context, no engulfing, one position): n=16257, E -0.077. Lift +0.132, bootstrap p 0.079 (not significant).
- Arm B matched random: mean E +0.604; treatment worse (p 1.0). Arm B vs context control (with FFT): lift +0.156, p 0.034.
- Paired FFT − base on identical entries: -0.004 $/trade, CI [-0.053, +0.042]. LONG -0.033, SHORT +0.027; none significant. FFT fired on 1119 of 5956 trades (18.7% of trades changed).

## Per quarter, $0.25, E
- A ALL: 2025Q2 +0.03, 2025Q3 -0.27, 2025Q4 +0.17, 2026Q1 +0.53, 2026Q2 -0.25, 2026Q3 +0.27, 2026Q4 -0.19. The sign flips between quarters.
- Full per-side and per-quarter tables: results_r247.json.

## Comparison with original R247
- The original descriptive engulfing OOS figure for EMA9/21, 30-minute exit, was +$0.145 (n=2969, $0.28, no one-position filter).
- My replication without the position lock, $0.28: OOS n=2968, E +0.114; IS n=4258, E +0.013. The count matches; E is about $0.03 lower, probably from gap-through-SL fills in the fixed engine and the R<=0 skip. Not investigated further.
- With one position (the audit requirement), the edge shrinks: OOS E +0.131 at $0.28 (+0.161 at $0.25), IS negative, and negative at $0.65.
- The small positive OOS drift does not beat random entries at the same date and hour, and is not significant (t about 1).

## Confirmation data
Not warranted: the dev result is not promising. No post-2026-10-10 data was used.
