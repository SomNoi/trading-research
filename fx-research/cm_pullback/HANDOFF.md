# HANDOFF — R253 CM trend-colour pullback (XAUUSD M5) — 2026-12-16 (ICT)

**What was tested**
- The CM Touch Watch pullback signal, ported exactly from cm-touch/signal.py. The line is SMA30 on M5 with green/red colour. After the line is armed, a trend-side touch is a signal, with entry at the next bar's open.
- Data: 7.8 years of Dukascopy XAUUSD M5 (mid prices, 2019-01 → 2026-10-09), plus an IC BID check for 2025-05 → 2026-10.
- Grid: 324 cells, combining arm 5/8/10 USD or 2×ATR, touch all/1st/later, SL/TP taken from in-sample MAE/MFE quantiles, and time exits of 6/12/24 bars.
- Validation: yearly walk-forward with OOS windows 2021–2025, plus a last-12-month holdout (2025-10-10 → 2026-10-09) tested once.
- Costs: 0.65 and 0.25 USD per 0.01 lot, each also at 1.5×.

**Verdict: NO EDGE (ไม่เจอ).**
- Not one of the 324 cells was profitable in-sample at 0.65 cost.
- Walk-forward OOS: −0.26 USD/trade at 0.25 cost (PF 0.88, n=483).
- Holdout: −0.64 USD/trade (PF 0.88, n=853).
- IC BID: −0.67 USD/trade (PF 0.87, n=979).
- How far price runs for the trade vs against it (MFE vs MAE) is a coin flip, with MFE > MAE on 47–51% of signals. The 5-day prelim skew (13.7 vs 5.3) does not hold up.

**Files**
- Local: /workspace/fx-research/cm_pullback_20261216/
  - Docs: PREREG.md (locked), REPORT.md, EXEC_SUMMARY.md
  - CSVs: key_numbers.csv, wf_folds.csv, mfe_mae.csv, final_breakdowns.csv, arm_touch_compare.csv
  - Large CSVs, local only: wf_all_cells.csv, final_is_grid.csv, final_trades.csv, wf_oos_trades.csv
  - Scripts: engine.py, run.py, make_report.py
- GitHub: SomNoi/trading-research → fx-research/cm_pullback/

**Next step for ส้มน้อย to decide**
- My recommendation is not to trade this setup. If you want to keep CM Touch Watch, treat it as a chart helper or alert only, not as an entry rule.
- A new hypothesis (for example a different exit idea or an extra context filter) would be a new preregistered round, and it would raise N.
- No live script or EA was written.
