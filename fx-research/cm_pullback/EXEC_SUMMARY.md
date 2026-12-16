# R253 EXEC SUMMARY — CM trend-colour pullback, XAUUSD M5 — **NO EDGE (ไม่เจอ)**
- Data: Dukascopy mid M5, 2019-01 → 2026-10-09 (7.8 years), plus an IC BID check for 2025-05 → 2026-10. Signal code = CM Touch Watch signal.py, verified 204/204 against the original.
- Test design: walk-forward with yearly OOS windows (2021–2025) and a last-12-month holdout tested once. 324 cells per window: arm 5/8/10 USD or 2×ATR, touch all/1st/later, SL/TP from IS MAE/MFE quantiles, time exit 6/12/24 bars.
- Grid result: none of the 324 cells was positive in-sample at 0.65 cost. The best IS t-stat was −2.12.
- WF OOS combined (n=483): E -0.261 USD per 0.01 lot at 0.25 cost (PF 0.881) and -0.661 at 0.65. 2 of 5 years were positive.
- Holdout (n=853, 2.73 trades/day): -0.644 per trade at 0.25, PF 0.883, t -1.5.
- IC BID (n=979): -0.674 per trade, PF 0.869.
- Why: MFE ≈ MAE over 6/12/24 bars, and only 47–51% of signals move further in the trade direction than against it. The prelim's 13.7/5.3 skew came from 5 days of data.
- N_TRIALS 6670 → 6994; Z_BONF 4.339. Watch-only; nothing is ready for live trading.
