# PREREG — Audit batch 2026-12-17, STEP 2: R247 engulfing-only retest (written before any outcome)

Watch-only. No orders, no broker login.

## Data
IC Markets MT5 BID XAUUSD M5, data/ic-mt5-2026-10-10/csv/XAUUSD_M5.csv, 2025-05-14..2026-10-09 (label = server-3h). ALL DEVELOPMENT data. audit.md does not ask for Dukascopy, so IC only. No post-2026-10-10 data.

## Entry (original R247 definition, EMA9/21, engulfing only) — frozen
Signal bar i (completed), EMAf = EMA9, EMAs = EMA21 of close (ewm adjust=False):
- SHORT: EMA9_i < EMA21_i; H_i >= min(EMA9,EMA21)_i - $1; C_i < min(EMA9,EMA21)_i; bearish engulfing: C_i<O_i, C_{i-1}>O_{i-1}, O_i>=C_{i-1}, C_i<=O_{i-1}.
- LONG mirror: EMA9>EMA21; L_i <= max(EMA9,EMA21)_i + $1; C_i > max(EMA9,EMA21)_i; bullish engulfing.
- Stars/hammers removed. i from 60, valid bars as original (i < n-26).
- Entry = open of i+1. SL = signal low - $0.30 (long) / signal high + $0.30 (short). Skip if SL is on the wrong side of entry (R <= 0).

## Arms (counted cells: 2)
A. BASE exit: SL, no TP, time exit at close of the 6th bar counting the entry bar (entry+5). One position at a time.
B. FAILED-FOLLOW-THROUGH exit (audit.md section A) on IDENTICAL entries as arm A (the trades accepted by arm A's one-position rule):
   keep the original SL; if neither of the first two completed bars (entry bar, entry+1) closes favourably relative to entry
   (long: close > entry; short: close < entry), exit at the next executable price = open of entry+2; otherwise keep the 6-bar exit.
   SL hit on entry, entry+1 or entry+2 is checked before the FFT exit (SL first within a bar). Same entries, paired comparison.

## Controls (descriptive, not counted)
1. MA-context control (audit): bars with the same trend + touch + close-beyond context but WITHOUT engulfing, same side, same SL rule (signal extreme ± $0.30), same exits, engine one-position. Compared by weekly bootstrap of treatment vs control.
2. Matched random: for each executed treatment trade, random bar on the same UTC date and hour, same side, same SL distance in $, same exit, engine one-position; 500 draws.

## Split
60/40 by server day, cut 2026-03-18: IS = server day <= 2026-03-18, OOS = server day >= 2026-03-19.

## Metrics
Per arm and side (ALL/LONG/SHORT): n, win%, PF, E $ and E in R (R = SL distance), t, weekly ISO-week block bootstrap 95% CI, p vs 0, p vs matched random, max DD $ and % at 1% risk, worst losing streak, trades/day, per quarter, IS/OOS. Costs $0.25 base and $0.65 stress per 0.01 lot; $0.28 noted.
Paired FFT vs BASE on identical entries: mean difference, weekly bootstrap CI and p.

## Trials
N_TRIALS 6996 -> 6998. Bonferroni Z_BONF = norm.isf(0.05/6998).

## Verdict (fixed now)
- EDGE: arm A ALL: OOS and IS E>0 at $0.25, E>0 at $0.65 OOS, PF>=1.2, beats MA-context control and matched random (p<0.05), t >= Z_BONF.
- PROMISING, NEEDS FORWARD TEST: OOS E>0 at $0.25 with PF>=1.1, IS E>=0, beats controls, but fails a stricter item.
- NO EDGE: otherwise. FFT is reported as improving only if paired difference > 0 with bootstrap p < 0.05.
