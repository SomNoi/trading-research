import json, pandas as pd, numpy as np
D_='$'
S=json.load(open('summary.json')); W=pd.read_csv('wf_folds.csv'); B=pd.read_csv('final_breakdowns.csv'); C=pd.read_csv('arm_touch_compare.csv'); M=pd.read_csv('mfe_mae.csv')
def md(df): return df.to_markdown(index=False)
f=S['final']; comb=S['wf_combined']; ho=S['holdout']; ic=S['ic']; pre=S['pre025']; rc=S['random_ctx']
def row(name, d): return dict(set=name, n=d['n'], win=d['win'], PF=d['PF'], E_usd=d['E'], E_R=d.get('E_R'), t=d['t'], total=d['total'], maxDD_usd=d['maxDD'], maxDD_pct_1pct=d.get('maxDD_pct1'), maxCL=d['maxCL'], tpd=d.get('tpd'))
key=[]
for nm,d in [('WF OOS 2021-2025 combined',comb),('Final holdout 2025-10-10..2026-10-09',ho),('IC BID 2025-05-14..2026-10-09',ic)]:
    for ck,lab in [('c065','0.65'),('c025','0.25'),('c0375','1.5x 0.25')]:
        key.append({**row(nm,d[ck]),'cost_usd':lab})
K=pd.DataFrame(key)[['set','cost_usd','n','win','PF','E_usd','E_R','t','total','maxDD_usd','maxDD_pct_1pct','maxCL','tpd']]
K.to_csv('key_numbers.csv',index=False)
nsig={a:int(M[(M.arm==a)&(M.touch=='all')&(M.period=='ALL')].n.iloc[0]) for a in ['X5','X8','X10','XATR2']}
mm=M[(M.period=='ALL')][['arm','touch','n','MFE6_med','MAE6_med','MFE12_med','MAE12_med','MFE24_med','MAE24_med','MFE12_atr_med','MAE12_atr_med','MFEgtMAE12_pct','close12_mean']]
m26=M[(M.period=='2026')][['arm','touch','n','MFE12_med','MAE12_med','MFEgtMAE12_pct','close12_mean']]
wf=W[['fold','arm','touch','SLk','TPk','T','IS_n','IS_t065','c025_n','c025_win','c025_PF','c025_E','c025_t','c065_E','c0375_E']]
yr=B[B.group=='year'][['key','n','win','PF','E','E_R','t']]
oth=B[B.group.isin(['sidename','touchgrp','session_utc'])][['group','key','n','win','PF','E','t']]
hu=B[B.group=='hour_utc'][['key','n','win','PF','E','t']].rename(columns={'key':'hour_UTC'})
hi=B[B.group=='hour_ict'][['key','n','PF','E','t']].rename(columns={'key':'hour_ICT'})
c025=comb['c025']; c065=comb['c065']; c0375=comb['c0375']; h025=ho['c025']; i025=ic['c025']
rep=f"""# R253 — CM trend-colour pullback (XAUUSD M5) — REPORT

**Verdict: NO EDGE (ไม่เจอ).** Watch-only research. No orders were placed and no EA or live script was written.

- Prereg: PREREG.md, sha256 574b4195fec51c6da5c787ab56e7657c7b9500caa7ea48750e37a12a59d5e44e, chmod 444. It was locked before any outcome was computed.
- N_TRIALS: 6670 + 324 = **6994**. Z_BONF (one-sided, alpha 0.05) = **4.339**.
- Money figures are USD per 0.01 lot (1 oz). Costs are per trade.

## Data and cleaning
- **Primary data: Dukascopy XAUUSD mid (NOT IC Markets).**
  - Source: the M1 parquet built by scripts/build_data.py from Dukascopy BID+ASK. OHLC is the bid/ask average, and zero-bid-volume filler bars were dropped.
  - Resampled to M5 as data/from_parquet_m1/XAUUSD_M5.csv (sha256 b4f61d54…, 551,494 bars).
  - Range: 2019-01-01 23:00 → 2026-10-09 20:55 UTC. Timestamps are true UTC.
  - No further cleaning. The SMA and ATR run continuously across weekend gaps, the same way the chart indicator does.
- **Broker-like check: IC Markets MT5 BID M5**, 2025-05-14 → 2026-10-09.
  - Timestamp fix: time_utc label = server − 3h. Server time = New York time + 7h, so it is UTC+3 in summer and UTC+2 in winter. True UTC was rebuilt from that.
  - ICT = UTC + 7.
- No data after 2026-10-09 exists on the box for either source. No new download was needed because the Dukascopy file already covers 7.8 years.

## Signal logic
- The signal code is a verbatim port of /workspace/cm-touch/signal.py, the CM Touch Watch engine. The spec refers to commit 7d357d1. The local copy is not a git checkout, so the logic was taken from the running file.
- The port was checked against the original code on 20k IC bars: 204/204 signals were identical, with identical touch numbers.
- Rules:
  - Line = SMA30(close). Green if line ≥ line[2]. The flip bar is skipped.
  - Arm = max trend-side close distance since the later of the flip and the last touch ≥ X.
  - Signal = a trend-side touch. Every touch resets the arm.
  - Entry = next bar's open.
- {S['n_touches']:,} trend-side touches in total. Signals by arm (full history): {nsig}.

## Walk-forward scheme
- Expanding in-sample (IS) window starting 2019. Out-of-sample (OOS) windows are non-overlapping calendar years: 2021, 2022, 2023, 2024, and 2025-01-01→2025-10-09.
- Final holdout = the last 12 months, 2025-10-10 → 2026-10-09. It was tested once with the parameters chosen on 2019 → 2025-10-09.
- Grid of 324 cells per window:
  - Arm: 5 / 8 / 10 USD, or 2×ATR14.
  - Touch: all / 1st / later.
  - SL: q50 / q65 / q80 of the IS distribution of MAE12/ATR.
  - TP: q40 / q50 / q60 of the IS distribution of MFE12/ATR.
  - Time exit: 6 / 12 / 24 bars.
- SL and TP are in ATR units because gold's USD volatility roughly tripled from 2019 to 2026. Median ATR14 at the signal bar: {f['atr_med_pre']} pre-holdout vs {f['atr_med_ho']} in the holdout.
- If SL and TP are hit in the same bar, it counts as SL. One position at a time.
- IS selection = highest t-stat at 0.65 cost, with n_IS ≥ 200.
- Costs: 0.65 conservative and 0.25 real IC, each also at 1.5×.

## Key numbers (chosen parameters)
Final pick on 2019→2025-10-09: arm **{f['arm']}**, touch **{f['touch']}**, SL {f['SLk']}×ATR (IS q65), TP {f['TPk']}×ATR (IS q60), time exit {f['T']} bars.
- At today's ATR of about 4.9, that is roughly SL 8 and TP 7.4.
- Its pre-holdout result at 0.25 cost was n={pre['n']}, E={pre['E']}, PF {pre['PF']}, t={pre['t']}, far below the 4.339 Bonferroni bar.
- **No cell in the 324-cell grid had positive IS expectancy at 0.65 cost.** The best IS t-stat was −2.12.

{md(K)}

## Walk-forward folds (the parameters each fold chose on IS, then that fold's OOS result)
{md(wf)}

- OOS windows with E>0 at 0.25: {int((W.c025_E>0).sum())} of 5.
- Across all 1,620 fold×cell OOS results, 177 were positive at 0.25. That is about what chance would produce.

## MFE/MAE: does price move further in the trade direction than against it? (all history, entry → next 6/12/24 bars, USD per oz)
{md(mm)}

Calendar 2026 only, for comparison with the 5-day OANDA prelim (MFE12 median 13.7 / MAE 5.3):
{md(m26)}

- **Over the full history, MFE ≈ MAE.** The share of signals where MFE12 > MAE12 is 47–51%, and the mean close-to-close move after 12 bars is about 0.
- The prelim's MFE/MAE skew of 13.7 vs 5.3 did not hold up in the larger sample.
- Later touches do show slightly larger MFE than 1st touches in 2026, but their MAE is larger too. That is a volatility effect, not a direction effect.

## Final cell: per-year results (pre-holdout + holdout, 0.25 cost)
{md(yr)}

## Final cell: by side, touch group, and session (UTC)
{md(oth)}

- The Roll21-24 UTC subgroup (04–07 ICT) looked positive: n=103, PF 1.47, t=1.62. It is one of about 40 descriptive subgroups and is not significant after correction, so it is noise.

## Arm × touch with the final exits (descriptive, 0.25 cost)
{md(C[['arm','touch','period','n','win','PF','E','t']])}

## Random-in-context baseline
Every 3rd non-flip coloured bar, entered in the trend direction with the same exits, at 0.25 cost:
- Pre-holdout: E {rc['pre']['E']}, PF {rc['pre']['PF']}.
- Holdout: E {rc['ho']['E']}, PF {rc['ho']['PF']}.

The gross result is about 0 per trade, so trading in the colour direction alone has no drift. The touch+arm filter does not beat this baseline in the holdout, where the final cell lost {h025['E']} per trade.

## Hour breakdown (final cell)
UTC:
{md(hu)}

ICT:
{md(hi)}

## Pass/fail vs PREREG
| criterion | result |
|---|---|
| WF-OOS E>0 at 0.65 and at 1.5×0.25 | FAIL ({c065['E']} / {c0375['E']}) |
| PF ≥ 1.2 at 0.25 | FAIL ({c025['PF']}) |
| ≥ 4/5 OOS windows positive | FAIL ({int((W.c025_E>0).sum())}/5) |
| n_OOS ≥ 300 | pass ({c025['n']}) |
| Holdout E>0 at 0.25 | FAIL ({h025['E']}, n={h025['n']}) |
| Selected-cell pre-holdout Z ≥ 4.339 | FAIL ({pre['t']}) |
| IC BID check (same params) | negative ({i025['E']}/trade, PF {i025['PF']}, n={i025['n']}) |

## Caveats
- Fixed-USD arms (8/10) are rare in 2019–2024 because ATR was about 1, and common in 2025–2026. As a result, early-year samples are small: about 0.33 trades/day pre-holdout vs about {h025['tpd']}/day in the holdout. The ATR-scaled arm removes this problem and is clearly negative pre-holdout (t about −8).
- Dukascopy mid is not the IC feed. IC BID gives the same sign, which corroborates the result.
- There are no data after 2026-10-09. The 5-day OANDA prelim falls outside the tested range, and 35 signals is too few to measure an edge.
- Max consecutive losses (reported only): {c025['maxCL']} in WF OOS, {h025['maxCL']} in the holdout.
"""
open('REPORT.md','w').write(rep)
ex=f"""# R253 EXEC SUMMARY — CM trend-colour pullback, XAUUSD M5 — **NO EDGE (ไม่เจอ)**
- Data: Dukascopy mid M5, 2019-01 → 2026-10-09 (7.8 years), plus an IC BID check for 2025-05 → 2026-10. Signal code = CM Touch Watch signal.py, verified 204/204 against the original.
- Test design: walk-forward with yearly OOS windows (2021–2025) and a last-12-month holdout tested once. 324 cells per window: arm 5/8/10 USD or 2×ATR, touch all/1st/later, SL/TP from IS MAE/MFE quantiles, time exit 6/12/24 bars.
- Grid result: none of the 324 cells was positive in-sample at 0.65 cost. The best IS t-stat was −2.12.
- WF OOS combined (n={c025['n']}): E {c025['E']} USD per 0.01 lot at 0.25 cost (PF {c025['PF']}) and {c065['E']} at 0.65. {int((W.c025_E>0).sum())} of 5 years were positive.
- Holdout (n={h025['n']}, {h025['tpd']} trades/day): {h025['E']} per trade at 0.25, PF {h025['PF']}, t {h025['t']}.
- IC BID (n={i025['n']}): {i025['E']} per trade, PF {i025['PF']}.
- Why: MFE ≈ MAE over 6/12/24 bars, and only 47–51% of signals move further in the trade direction than against it. The prelim's 13.7/5.3 skew came from 5 days of data.
- N_TRIALS 6670 → 6994; Z_BONF 4.339. Watch-only; nothing is ready for live trading.
"""
open('EXEC_SUMMARY.md','w').write(ex)
print(K.to_string(index=False)); print(nsig)
