# PREREG — R253 CM trend-colour pullback (XAUUSD M5) — written 2026-12-16 ~15:20 ICT, BEFORE any outcome was computed

Watch-only research. No orders, no EA, no live script.

## Hypothesis
After a CM line (SMA30 close, M5) colour segment has "armed" (a trend-side close >= X from the line since the later of the flip and the last trend-side touch), the next trend-side touch candle (green: low<=line & close>line -> BUY; red: high>=line & close<line -> SELL) gives positive after-cost expectancy entering at the next bar open.

## Signal logic (verbatim reuse of /workspace/cm-touch/signal.py, the CM Touch Watch engine; spec commit 7d357d1)
- line = SMA30(close); colour green if line >= line.shift(2) else red; flip bar not evaluated (resets touch count and max_dist).
- max_dist = max trend-side close distance since later of flip / last trend-side touch (any trend-side touch resets it, signal or not).
- Signal = trend-side touch with max_dist >= X. Close through the line = no touch. touch_number tracked since flip.
- Entry = open of bar i+1. Bars processed sequentially; no lookahead.

## Data
- PRIMARY: Dukascopy XAUUSD M1 **mid** (bid/ask average, built by scripts/build_data.py, zero-bid-volume filler bars dropped) resampled to M5 -> data/from_parquet_m1/XAUUSD_M5.csv (sha256 b4f61d54…, 551,494 bars, 2019-01-01 23:00 → 2026-10-09 20:55 UTC; timestamps true UTC). NOT IC Markets.
- BROKER-LIKE CHECK: IC Markets MT5 BID M5, data/ic-mt5-2026-10-10/csv/XAUUSD_M5.csv (2025-05-14 → 2026-10-09). time_utc label = server−3h; true UTC = (label+3h as server time) − (America/New_York offset + 7h). ICT = UTC+7.
- No new download (Dukascopy file already covers 2019→2026-10-09; nothing after 2026-10-09 is on the box for either source).

## Split (fixed now)
- Pre-holdout: 2019-01-01 → 2025-10-09 (UTC, by signal bar time).
- FINAL HOLDOUT (last 12 months of data): 2025-10-10 → 2026-10-09. Tested ONCE with the parameters chosen on the full pre-holdout set.
- Walk-forward (expanding IS, non-overlapping yearly OOS): OOS 2021, 2022, 2023, 2024, 2025-01-01→2025-10-09; IS = all pre-holdout data before each OOS window (first IS = 2019–2020). Parameters chosen on IS only.

## Grid (324 cells, counted into N_TRIALS: 6670 → 6994)
- arm X: $5, $8, $10, 2.0×ATR14 (Wilder, at the touch bar)  [4]
- touch filter: all, 1st touch only, later touches (#>=2)  [3]
- SL (in ATR14 at signal bar): IS quantiles q50, q65, q80 of MAE12/ATR (all-signals, X=$8 reference set within that IS)  [3]
- TP (in ATR14): IS quantiles q40, q50, q60 of MFE12/ATR  [3]
- time exit: close of bar 6, 12, 24 counted from the entry bar (entry bar = bar 1)  [3]
- SL/TP derived per IS window from that window's data only. ATR units are used (not fixed $) because XAU $ volatility roughly tripled 2019→2026; $ equivalents are reported.
- Exit rules: SL/TP checked on bar high/low from the entry bar on; if both hit in the same bar → SL. Otherwise close at time exit. One position at a time (signals while in a trade are skipped).
- Selection rule on IS: highest t-stat of net $ per trade at $0.65 cost, with n_IS >= 200 (else drop cell).

## Costs (per trade, per 0.01 lot = 1 oz; P&L $ = price move)
- $0.65 (conservative), $0.25 (real IC approx), plus 1.5× ($0.975, $0.375).

## Metrics
n, win%, PF, E $/0.01 lot, E in R (R = SL distance in $), t-stat, max DD ($ at 0.01 lot and % at 1% risk/trade, non-compounded), trades/day, max consecutive losses (report only), per-year, per side, Bonferroni Z.
Descriptive (not counted): MFE/MAE at 6/12/24 bars ($ and ATR) by year, 1st vs later touch, arm; per session/hour in UTC and ICT; random-in-context baseline (every non-flip bar of the same colour, trend-direction entry, same exit).

## Verdict rules (fixed now). Z_BONF at N=6994 = 4.339
- EDGE: WF-OOS combined E>0 at $0.65 AND at 1.5×$0.25; PF>=1.2 at $0.25; PF>1.0 at 1.5×$0.25; >=4/5 OOS windows E>0 at $0.25; n_OOS>=300; holdout E>0 at $0.25; AND the finally selected cell's pre-holdout t-stat (at $0.25) >= Z_BONF.
- PROMISING, NEEDS FORWARD TEST: WF-OOS E>0 at $0.25 with PF>=1.1, >=3/5 windows positive, holdout E>0, but fails a stricter EDGE item.
- NO EDGE: anything else.
