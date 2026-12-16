# R253 — CM trend-colour pullback (XAUUSD M5) — REPORT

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
- 53,638 trend-side touches in total. Signals by arm (full history): {'X5': 6137, 'X8': 3450, 'X10': 2545, 'XATR2': 11008}.

## Walk-forward scheme
- Expanding in-sample (IS) window starting 2019. Out-of-sample (OOS) windows are non-overlapping calendar years: 2021, 2022, 2023, 2024, and 2025-01-01→2025-10-09.
- Final holdout = the last 12 months, 2025-10-10 → 2026-10-09. It was tested once with the parameters chosen on 2019 → 2025-10-09.
- Grid of 324 cells per window:
  - Arm: 5 / 8 / 10 USD, or 2×ATR14.
  - Touch: all / 1st / later.
  - SL: q50 / q65 / q80 of the IS distribution of MAE12/ATR.
  - TP: q40 / q50 / q60 of the IS distribution of MFE12/ATR.
  - Time exit: 6 / 12 / 24 bars.
- SL and TP are in ATR units because gold's USD volatility roughly tripled from 2019 to 2026. Median ATR14 at the signal bar: 1.17 pre-holdout vs 4.91 in the holdout.
- If SL and TP are hit in the same bar, it counts as SL. One position at a time.
- IS selection = highest t-stat at 0.65 cost, with n_IS ≥ 200.
- Costs: 0.65 conservative and 0.25 real IC, each also at 1.5×.

## Key numbers (chosen parameters)
Final pick on 2019→2025-10-09: arm **X10**, touch **first**, SL 1.625×ATR (IS q65), TP 1.515×ATR (IS q60), time exit 24 bars.
- At today's ATR of about 4.9, that is roughly SL 8 and TP 7.4.
- Its pre-holdout result at 0.25 cost was n=691, E=0.003, PF 1.001, t=0.01, far below the 4.339 Bonferroni bar.
- **No cell in the 324-cell grid had positive IS expectancy at 0.65 cost.** The best IS t-stat was −2.12.

| set                                  | cost_usd   |   n |   win |    PF |   E_usd |    E_R |     t |   total |   maxDD_usd |   maxDD_pct_1pct |   maxCL |   tpd |
|:-------------------------------------|:-----------|----:|------:|------:|--------:|-------:|------:|--------:|------------:|-----------------:|--------:|------:|
| WF OOS 2021-2025 combined            | 0.65       | 483 |  48.2 | 0.723 |  -0.661 | -0.184 | -2.92 |  -319.1 |       369.5 |             92.4 |      11 |  0.33 |
| WF OOS 2021-2025 combined            | 0.25       | 483 |  49.7 | 0.881 |  -0.261 | -0.062 | -1.15 |  -125.9 |       192.3 |             35.9 |       9 |  0.33 |
| WF OOS 2021-2025 combined            | 1.5x 0.25  | 483 |  48.9 | 0.828 |  -0.386 | -0.1   | -1.71 |  -186.3 |       247.7 |             53.4 |      11 |  0.33 |
| Final holdout 2025-10-10..2026-10-09 | 0.65       | 853 |  48.4 | 0.818 |  -1.044 | -0.123 | -2.44 |  -890.3 |       936.5 |            111.6 |      11 |  2.73 |
| Final holdout 2025-10-10..2026-10-09 | 0.25       | 853 |  48.5 | 0.883 |  -0.644 | -0.079 | -1.5  |  -549.1 |       625.7 |             78.2 |      11 |  2.73 |
| Final holdout 2025-10-10..2026-10-09 | 1.5x 0.25  | 853 |  48.4 | 0.862 |  -0.769 | -0.093 | -1.8  |  -655.7 |       720.4 |             88.6 |      11 |  2.73 |
| IC BID 2025-05-14..2026-10-09        | 0.65       | 979 |  48.7 | 0.8   |  -1.074 | -0.131 | -2.89 | -1051   |      1106.5 |            136.7 |      11 |  2.23 |
| IC BID 2025-05-14..2026-10-09        | 0.25       | 979 |  48.8 | 0.869 |  -0.674 | -0.083 | -1.81 |  -659.4 |       734.8 |             91.4 |      11 |  2.23 |
| IC BID 2025-05-14..2026-10-09        | 1.5x 0.25  | 979 |  48.7 | 0.847 |  -0.799 | -0.098 | -2.15 |  -781.8 |       850.8 |            105.4 |      11 |  2.23 |

## Walk-forward folds (the parameters each fold chose on IS, then that fold's OOS result)
|   fold | arm   | touch   |   SLk |   TPk |   T |   IS_n |   IS_t065 |   c025_n |   c025_win |   c025_PF |   c025_E |   c025_t |   c065_E |   c0375_E |
|-------:|:------|:--------|------:|------:|----:|-------:|----------:|---------:|-----------:|----------:|---------:|---------:|---------:|----------:|
|   2021 | X10   | all     | 1.165 | 1.499 |  12 |    220 |     -2    |      111 |       43.2 |     0.714 |   -0.427 |    -1.51 |   -0.827 |    -0.552 |
|   2022 | X8    | later   | 1.123 | 1.442 |  24 |    200 |     -1.73 |       77 |       50.6 |     1.079 |    0.122 |     0.31 |   -0.278 |    -0.003 |
|   2023 | X8    | later   | 1.143 | 1.449 |  24 |    277 |     -1.79 |       56 |       41.1 |     0.576 |   -0.695 |    -1.97 |   -1.095 |    -0.82  |
|   2024 | X10   | later   | 1.133 | 1.458 |  24 |    206 |     -2.02 |       69 |       50.7 |     1.113 |    0.195 |     0.41 |   -0.205 |     0.07  |
|   2025 | X10   | later   | 2.38  | 1.439 |  24 |    275 |     -2.07 |      170 |       55.9 |     0.888 |   -0.367 |    -0.67 |   -0.767 |    -0.492 |

- OOS windows with E>0 at 0.25: 2 of 5.
- Across all 1,620 fold×cell OOS results, 177 were positive at 0.25. That is about what chance would produce.

## MFE/MAE: does price move further in the trade direction than against it? (all history, entry → next 6/12/24 bars, USD per oz)
| arm   | touch   |     n |   MFE6_med |   MAE6_med |   MFE12_med |   MAE12_med |   MFE24_med |   MAE24_med |   MFE12_atr_med |   MAE12_atr_med |   MFEgtMAE12_pct |   close12_mean |
|:------|:--------|------:|-----------:|-----------:|------------:|------------:|------------:|------------:|----------------:|----------------:|-----------------:|---------------:|
| X5    | all     |  6137 |       2.56 |       2.77 |        3.6  |        3.83 |        5.09 |        5.42 |            1.3  |            1.35 |             48.8 |          0.04  |
| X5    | first   |  3586 |       2.43 |       2.59 |        3.37 |        3.62 |        4.81 |        5.15 |            1.3  |            1.32 |             49   |         -0.067 |
| X5    | later   |  2551 |       2.8  |       3.03 |        3.91 |        4.12 |        5.49 |        5.87 |            1.29 |            1.38 |             48.5 |          0.189 |
| X8    | all     |  3450 |       3.3  |       3.44 |        4.66 |        4.88 |        6.45 |        6.84 |            1.25 |            1.29 |             48.7 |          0.011 |
| X8    | first   |  2058 |       3.13 |       3.23 |        4.53 |        4.73 |        6.23 |        6.5  |            1.25 |            1.28 |             48.8 |         -0.116 |
| X8    | later   |  1392 |       3.46 |       3.74 |        4.85 |        5.16 |        6.77 |        7.31 |            1.26 |            1.33 |             48.4 |          0.199 |
| X10   | all     |  2545 |       3.62 |       3.97 |        5.21 |        5.59 |        7.13 |        7.78 |            1.23 |            1.29 |             47.6 |          0.092 |
| X10   | first   |  1547 |       3.55 |       3.8  |        5.21 |        5.32 |        7.06 |        7.38 |            1.22 |            1.28 |             48.1 |         -0.04  |
| X10   | later   |   998 |       3.75 |       4.13 |        5.2  |        6.04 |        7.22 |        8.67 |            1.23 |            1.34 |             46.9 |          0.297 |
| XATR2 | all     | 11008 |       1.34 |       1.34 |        1.92 |        1.9  |        2.82 |        2.77 |            1.41 |            1.41 |             50   |          0     |
| XATR2 | first   |  6853 |       1.34 |       1.3  |        1.91 |        1.86 |        2.78 |        2.72 |            1.42 |            1.39 |             50.3 |          0.05  |
| XATR2 | later   |  4155 |       1.34 |       1.41 |        1.95 |        1.99 |        2.88 |        2.87 |            1.4  |            1.44 |             49.3 |         -0.081 |

Calendar 2026 only, for comparison with the 5-day OANDA prelim (MFE12 median 13.7 / MAE 5.3):
| arm   | touch   |    n |   MFE12_med |   MAE12_med |   MFEgtMAE12_pct |   close12_mean |
|:------|:--------|-----:|------------:|------------:|-----------------:|---------------:|
| X5    | all     | 1723 |        7.76 |        8.39 |             47.7 |          0.032 |
| X5    | first   |  935 |        7.52 |        8.01 |             48.8 |         -0.403 |
| X5    | later   |  788 |        8.17 |        8.91 |             46.4 |          0.548 |
| X8    | all     | 1323 |        7.96 |        8.65 |             47   |         -0.086 |
| X8    | first   |  770 |        7.67 |        8.32 |             47.9 |         -0.658 |
| X8    | later   |  553 |        8.59 |        9.43 |             45.8 |          0.71  |
| X10   | all     | 1117 |        8.18 |        8.99 |             46.3 |         -0.055 |
| X10   | first   |  678 |        7.86 |        8.59 |             46.6 |         -0.729 |
| X10   | later   |  439 |        9    |        9.71 |             45.8 |          0.987 |
| XATR2 | all     | 1063 |        7.25 |        7.78 |             47.2 |         -0.385 |
| XATR2 | first   |  678 |        7.29 |        7.88 |             48.8 |         -0.204 |
| XATR2 | later   |  385 |        7.2  |        7.65 |             44.4 |         -0.706 |

- **Over the full history, MFE ≈ MAE.** The share of signals where MFE12 > MAE12 is 47–51%, and the mean close-to-close move after 12 bars is about 0.
- The prelim's MFE/MAE skew of 13.7 vs 5.3 did not hold up in the larger sample.
- Later touches do show slightly larger MFE than 1st touches in 2026, but their MAE is larger too. That is a volatility effect, not a direction effect.

## Final cell: per-year results (pre-holdout + holdout, 0.25 cost)
|   key |   n |   win |    PF |      E |    E_R |     t |
|------:|----:|------:|------:|-------:|-------:|------:|
|  2019 |  20 |  25   | 0.283 | -1.532 | -0.512 | -2.7  |
|  2020 | 118 |  48.3 | 0.73  | -0.74  | -0.125 | -1.55 |
|  2021 |  69 |  53.6 | 1.012 |  0.018 | -0.041 |  0.04 |
|  2022 |  68 |  52.9 | 1.079 |  0.133 | -0.008 |  0.27 |
|  2023 |  63 |  57.1 | 1.207 |  0.311 |  0.059 |  0.64 |
|  2024 | 135 |  45.9 | 0.761 | -0.552 | -0.122 | -1.43 |
|  2025 | 395 |  55.2 | 1.086 |  0.282 |  0.024 |  0.74 |
|  2026 | 676 |  47.6 | 0.874 | -0.734 | -0.093 | -1.44 |

## Final cell: by side, touch group, and session (UTC)
| group       | key         |    n |   win |    PF |      E |     t |
|:------------|:------------|-----:|------:|------:|-------:|------:|
| sidename    | BUY         |  773 |  49.5 | 0.842 | -0.659 | -1.92 |
| sidename    | SELL        |  771 |  50.6 | 0.987 | -0.049 | -0.13 |
| touchgrp    | 1st         | 1544 |  50.1 | 0.912 | -0.354 | -1.41 |
| session_utc | Asia00-07   |  364 |  47.3 | 0.928 | -0.315 | -0.55 |
| session_utc | London07-12 |  281 |  48.8 | 0.952 | -0.181 | -0.34 |
| session_utc | LdnNY12-16  |  369 |  48.2 | 0.841 | -0.711 | -1.38 |
| session_utc | NYlate16-21 |  427 |  51.8 | 0.836 | -0.618 | -1.3  |
| session_utc | Roll21-24   |  103 |  63.1 | 1.472 |  1.4   |  1.62 |

- The Roll21-24 UTC subgroup (04–07 ICT) looked positive: n=103, PF 1.47, t=1.62. It is one of about 40 descriptive subgroups and is not significant after correction, so it is noise.

## Arm × touch with the final exits (descriptive, 0.25 cost)
| arm   | touch   | period   |    n |   win |    PF |      E |     t |
|:------|:--------|:---------|-----:|------:|------:|-------:|------:|
| X5    | all     | pre      | 3911 |  51.1 | 0.878 | -0.223 | -3.57 |
| X5    | all     | ho       | 1960 |  49   | 0.889 | -0.567 | -2.16 |
| X5    | first   | pre      | 2382 |  51.3 | 0.879 | -0.213 | -2.77 |
| X5    | first   | ho       | 1172 |  49.6 | 0.914 | -0.42  | -1.27 |
| X5    | later   | pre      | 1546 |  50.6 | 0.874 | -0.245 | -2.32 |
| X5    | later   | ho       |  905 |  48.2 | 0.844 | -0.865 | -2.11 |
| X8    | all     | pre      | 1778 |  52.2 | 0.959 | -0.085 | -0.77 |
| X8    | all     | ho       | 1580 |  48.9 | 0.87  | -0.72  | -2.3  |
| X8    | first   | pre      | 1078 |  52.2 | 0.964 | -0.074 | -0.53 |
| X8    | first   | ho       |  969 |  49.7 | 0.905 | -0.497 | -1.29 |
| X8    | later   | pre      |  702 |  52   | 0.947 | -0.117 | -0.64 |
| X8    | later   | ho       |  657 |  47   | 0.797 | -1.274 | -2.4  |
| X10   | all     | pre      | 1135 |  51.5 | 0.97  | -0.069 | -0.46 |
| X10   | all     | ho       | 1363 |  47.8 | 0.855 | -0.841 | -2.39 |
| X10   | first   | pre      |  691 |  52   | 1.001 |  0.003 |  0.01 |
| X10   | first   | ho       |  853 |  48.5 | 0.883 | -0.644 | -1.5  |
| X10   | later   | pre      |  445 |  50.6 | 0.925 | -0.185 | -0.73 |
| X10   | later   | ho       |  534 |  46.1 | 0.791 | -1.377 | -2.23 |
| XATR2 | all     | pre      | 9575 |  51.5 | 0.814 | -0.223 | -8.22 |
| XATR2 | all     | ho       | 1387 |  48.6 | 0.87  | -0.66  | -2.13 |
| XATR2 | first   | pre      | 5952 |  51.6 | 0.816 | -0.215 | -6.41 |
| XATR2 | first   | ho       |  887 |  49.2 | 0.904 | -0.469 | -1.24 |
| XATR2 | later   | pre      | 3642 |  51.3 | 0.81  | -0.237 | -5.21 |
| XATR2 | later   | ho       |  503 |  47.5 | 0.814 | -1.007 | -1.88 |

## Random-in-context baseline
Every 3rd non-flip coloured bar, entered in the trend direction with the same exits, at 0.25 cost:
- Pre-holdout: E -0.251, PF 0.794.
- Holdout: E -0.25, PF 0.947.

The gross result is about 0 per trade, so trading in the colour direction alone has no drift. The touch+arm filter does not beat this baseline in the holdout, where the final cell lost -0.644 per trade.

## Hour breakdown (final cell)
UTC:
|   hour_UTC |   n |   win |    PF |      E |     t |
|-----------:|----:|------:|------:|-------:|------:|
|          0 |  49 |  38.8 | 0.471 | -3.43  | -1.84 |
|          1 |  60 |  40   | 0.664 | -1.979 | -1.24 |
|          2 |  57 |  43.9 | 0.848 | -0.695 | -0.47 |
|          3 |  59 |  54.2 | 1.411 |  1.195 |  1.01 |
|          4 |  51 |  70.6 | 3.451 |  4.881 |  3.11 |
|          5 |  46 |  45.7 | 0.923 | -0.266 | -0.25 |
|          6 |  42 |  35.7 | 0.573 | -2.271 | -1.6  |
|          7 |  56 |  46.4 | 0.81  | -0.74  | -0.72 |
|          8 |  60 |  46.7 | 0.935 | -0.232 | -0.21 |
|          9 |  64 |  56.2 | 1.392 |  1.189 |  1.07 |
|         10 |  51 |  49   | 1.075 |  0.292 |  0.21 |
|         11 |  50 |  44   | 0.636 | -1.727 | -1.39 |
|         12 |  57 |  50.9 | 0.828 | -0.813 | -0.57 |
|         13 | 101 |  53.5 | 0.992 | -0.032 | -0.04 |
|         14 | 111 |  48.6 | 0.879 | -0.583 | -0.57 |
|         15 | 100 |  41   | 0.66  | -1.479 | -1.59 |
|         16 | 129 |  50.4 | 0.848 | -0.552 | -0.7  |
|         17 | 106 |  54.7 | 0.858 | -0.539 | -0.52 |
|         18 |  70 |  42.9 | 0.733 | -1.01  | -1.01 |
|         19 |  67 |  49.3 | 0.64  | -1.416 | -1.39 |
|         20 |  55 |  63.6 | 1.144 |  0.549 |  0.32 |
|         21 |  10 |  80   | 3.38  |  3.715 |  1.46 |
|         22 |  54 |  61.1 | 1.28  |  0.929 |  0.71 |
|         23 |  39 |  61.5 | 1.515 |  1.459 |  1.16 |

ICT:
|   hour_ICT |   n |    PF |      E |     t |
|-----------:|----:|------:|-------:|------:|
|          0 | 106 | 0.858 | -0.539 | -0.52 |
|          1 |  70 | 0.733 | -1.01  | -1.01 |
|          2 |  67 | 0.64  | -1.416 | -1.39 |
|          3 |  55 | 1.144 |  0.549 |  0.32 |
|          4 |  10 | 3.38  |  3.715 |  1.46 |
|          5 |  54 | 1.28  |  0.929 |  0.71 |
|          6 |  39 | 1.515 |  1.459 |  1.16 |
|          7 |  49 | 0.471 | -3.43  | -1.84 |
|          8 |  60 | 0.664 | -1.979 | -1.24 |
|          9 |  57 | 0.848 | -0.695 | -0.47 |
|         10 |  59 | 1.411 |  1.195 |  1.01 |
|         11 |  51 | 3.451 |  4.881 |  3.11 |
|         12 |  46 | 0.923 | -0.266 | -0.25 |
|         13 |  42 | 0.573 | -2.271 | -1.6  |
|         14 |  56 | 0.81  | -0.74  | -0.72 |
|         15 |  60 | 0.935 | -0.232 | -0.21 |
|         16 |  64 | 1.392 |  1.189 |  1.07 |
|         17 |  51 | 1.075 |  0.292 |  0.21 |
|         18 |  50 | 0.636 | -1.727 | -1.39 |
|         19 |  57 | 0.828 | -0.813 | -0.57 |
|         20 | 101 | 0.992 | -0.032 | -0.04 |
|         21 | 111 | 0.879 | -0.583 | -0.57 |
|         22 | 100 | 0.66  | -1.479 | -1.59 |
|         23 | 129 | 0.848 | -0.552 | -0.7  |

## Pass/fail vs PREREG
| criterion | result |
|---|---|
| WF-OOS E>0 at 0.65 and at 1.5×0.25 | FAIL (-0.661 / -0.386) |
| PF ≥ 1.2 at 0.25 | FAIL (0.881) |
| ≥ 4/5 OOS windows positive | FAIL (2/5) |
| n_OOS ≥ 300 | pass (483) |
| Holdout E>0 at 0.25 | FAIL (-0.644, n=853) |
| Selected-cell pre-holdout Z ≥ 4.339 | FAIL (0.01) |
| IC BID check (same params) | negative (-0.674/trade, PF 0.869, n=979) |

## Caveats
- Fixed-USD arms (8/10) are rare in 2019–2024 because ATR was about 1, and common in 2025–2026. As a result, early-year samples are small: about 0.33 trades/day pre-holdout vs about 2.73/day in the holdout. The ATR-scaled arm removes this problem and is clearly negative pre-holdout (t about −8).
- Dukascopy mid is not the IC feed. IC BID gives the same sign, which corroborates the result.
- There are no data after 2026-10-09. The 5-day OANDA prelim falls outside the tested range, and 35 signals is too few to measure an edge.
- Max consecutive losses (reported only): 9 in WF OOS, 11 in the holdout.
