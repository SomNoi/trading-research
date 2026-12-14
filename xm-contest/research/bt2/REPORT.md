# Strategy pick 2026-12-15 (owner: SIW off, >= ~1 trade/hour, plausible edge after spread)

**Verdict: nothing passed the bar.** Live candidate TPF_v1 was chosen under the fallback rule (best IS candidate, OOS net > 0). Its OOS edge is statistically zero (t 0.2-0.9). A backtest is not a proven edge.

## Data / costs
- XM terminal GOLD M5 BID, 50,000 bars (terminal max): 2026-04-01 22:35 .. 2026-12-14 21:25 server time (UTC+2/+3). M1 only 50k bars (from 2026-10-23), not used for selection.
- Ticks 7 days (1.94M): spread mean $0.559, median $0.55, p90 $0.57 per oz (data/gold_tick_spread_by_hour.csv).
- Cost per trade at 0.01 lot (1 oz): spread $0.55 + slippage $0.10 = **$0.65**. SL checked before TP in the same bar. Shorts stop on ASK (bt_final.py).
- IS = 2026-04-01..08-31, OOS = 2026-09-01..12-14. Selection on IS only.

## Variants tried: 98
- Round 1 (bt.py, 64): body momentum/fade (k 1.0/1.5 ATR), Donchian 6/12/24 breakout/fade, EMA21/55 pullback, EMA8/21 cross, Bollinger fade/breakout, 3-bar run/fade x 4 exit grids. **All 64 OOS negative** (best OOS -$0.24/trade). Gross edge ~0, cost $0.65 dominates.
- Round 2 (bt_round2.py, 28): same with H1-trend filter (close vs EMA252 on M5), wider exits. Best IS: fade-body1.0 + trend, SL2/TP3 ATR, 12 bars: IS +$0.95 PF 1.22 (n 380), OOS +$0.20 PF 1.05 (n 247), only 0.36 trades/active hour.
- Round 3 (bt_round3.py, 4): body threshold 0.5/0.75 for frequency. k0.75: IS +$0.45 PF 1.10 (n 617), OOS +$0.18 PF 1.05 (n 434), 0.60/h. k0.5: OOS negative.
- Final (bt_final.py, 2 execution variants, uses the live module src/xmc/pbfade.py): see final_tpf.json.

## TPF_v1 (live) final numbers, $ per 0.01-lot trade, net of $0.65
| version | trades | trades/active h | win% | PF | exp $ | net $ | max DD $ | t |
|---|---|---|---|---|---|---|---|---|
| raw rules ALL | 1063 | 0.61 | 49.1 | 1.06 | +0.26 | +281 | 266 | 0.79 |
| raw IS / OOS | 622 / 441 | | 48.6 / 49.9 | 1.08 / 1.03 | +0.37 / +0.11 | | 231 / 266 | 0.81 / 0.23 |
| **as live (skip if SL > $11, risk guard)** ALL | 659 | 0.39 | 48.6 | 1.02 | +0.08 | +55 | 257 | 0.26 |
| as live IS / OOS | 346 / 313 | | 46.8 / 50.5 | 0.94 / 1.12 | -0.22 / +0.42 | -76 / +131 | 257 / 139 | -0.5 / 0.9 |
| SL capped $10 (not used) IS / OOS | 657 / 464 | 0.64 | | 0.98 / 1.07 | -0.07 / +0.27 | | 333 / 164 | |

Fails: trades/hour (0.4-0.6 < 1), OOS PF (1.03-1.12, t < 1), max DD $230-330 = 23-33% of $1,000 at 0.01 lot (> the 15% day-stop / 20% XM limit). Cost x2 ($1.30) wipes the raw edge (exp +$0.004).
