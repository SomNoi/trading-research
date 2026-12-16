# CM Touch Watch — HANDOFF

Updated: 2026-12-16 14:35 ICT. **Watch-only.** It never places orders, never touches MT5 or any trading account, and never prints secrets.

## What it does (logic v2: pullback signal, closed candles only)
Every 60 s (about 3 s after each minute boundary) it pulls XAUUSD M5 candles from TradingView's websocket feed and **drops the forming candle**. It then replays the signal engine (\`signal.py\`) over all closed history, about 1500 bars. The replay is deterministic, so the tracker is rebuilt identically after any restart.

**Trend** = CM line colour: green if \`line >= line[2]\`, otherwise red. A colour change starts a new segment. The flip bar itself is not evaluated.

**Trend-side touch candle:**
- GREEN: \`low <= line AND close > line\` → **BUY setup**
- RED: \`high >= line AND close < line\` → **SELL setup**

A candle that closes through the line is not a signal, and touches against the colour never alert.

**Arming:** after the flip, the price must first move away in the trend direction. That means at least one close, since the later of the flip and the previous trend-side touch, must be at least **X = $8** away on the trend side: \`close - line >= 8\` when green, \`line - close >= 8\` when red. The tracker keeps \`max_dist\`, the max such distance.

**Signal** = an armed trend-side touch, alerted on candle close.

**Resets:** every trend-side touch resets \`max_dist\`, whether or not it was a signal, so the next signal needs a fresh move of at least $8 away. A colour flip resets everything: touch count, max_dist and arming.

**touch_number** = the ordinal of this trend-side touch since the flip, counting touches that did not qualify. **bars_since_flip** = closed bars since the flip bar.

## X selection (OANDA:XAUUSD M5, 2026-11-16 → 2026-12-15, 22 full trading days)
| X | signals/day (22 days) | last 5 days (Dec 10, 11, 14, 15, 16*) |
|---|---|---|
| none (X=0) | 24.3 | 115 |
| 1×ATR14 | 8.8 | 40 |
| 1.5×ATR14 | 7.2 | 32 |
| 2×ATR14 | 5.6 | 27 |
| $3 | 10.1 | 47 |
| $5 | 8.6 | 40 |
| **$8** | **6.9** | **35** |
| $10 | 5.8 | 29 |
| $12 | 5.1 | 26 |

\*Dec 16 is partial, up to about 14:30 ICT. **Pick: fixed $8.** It is the simplest rule inside the 3–8/day target. It is also close to the median ATR14 (about $5.2) × 1.5.

## Alert fields
candle_open_ict, candle_state="closed", direction (BUY/SELL setup), line_color, bars_since_flip, flip_ict, touch_number, line, close, wick_through_usd (line − low for BUY, high − line for SELL), dist_ema21_usd (close − EMA21), max_dist_before_pullback_usd, x_usd, atr14, ema21, high, low, source{label, symbol, timeframe, update_mode, live, quote_lag_s, last_closed_age_s}, alert_time_ict.

## Formula decisions (source: reference/CM_Ultimate_MA_MTF_V2.pine.txt)
\`D 30 7 1 2 55 7 1\` maps to the non-boolean inputs in order:
- resCustom = D (inactive)
- len = 30
- factorT3 = 7
- **atype = 1 = SMA**
- smoothe = 2
- len2 = 55
- sfactorT3 = 7
- atype2 = 1

At 14:00 ICT on 2026-12-16 the user's chart showed a red line near 3,685. M5 SMA30 = 3684.78 red matches it, so MA1 = SMA(close, 30) on M5.

## Data
- \`tvfeed.py\` is a minimal anonymous TradingView websocket client.
- Symbol: **OANDA:XAUUSD**, interval 5, 1500 bars.
- Live/delayed comes from the quote \`update_mode\`.

## Delivery
- Each alert is appended to \`alerts.jsonl\`.
- If \`CM_TOUCH_WEBHOOK_URL\` is in \`.env\` (chmod 600, gitignored), the alert is POSTed as JSON with the header \`X-CM-Signature: t=<unix>,v1=<hex HMAC-SHA256(secret, "<t>.<raw_body>")>\`. \`.env\` is re-read on every send. Only the HTTP status is logged.
- **De-dupe:** one alert per candle open time, stored in \`state.json\`.
- **Seeding:** on the first start of logic v2, all historical signals are marked as seen and not sent. A signal on a candle that closed more than 15 min ago is recorded but not sent.
- Backfill (\`--backfill-days N\`) never POSTs.

## Run / stop / restart
\`\`\`
cd /workspace/cm-touch
./ctl.sh start | status | stop
./ctl.sh restart        # exact restart command
.venv/bin/python cm_touch.py --backfill-days 5 --csv backfill/signals_last5days.csv   # no POST
\`\`\`

## Watchdog
The box has no cron, so \`ctl.sh start\` launches a supervisor loop. Every 30 s it relaunches the runner if the pid is dead, or if \`state.json\` is older than 10 min. After a box restart, run \`./ctl.sh start\` manually. The runner backs off on errors: 60 s, doubling up to 600 s.

## Files
- \`cm_touch.py\`: runner
- \`signal.py\`: signal engine
- \`tvfeed.py\`: data feed
- \`ctl.sh\`: control and watchdog
- \`backfill/\`: backfill CSVs
- \`reference/\`: Pine sources
- Gitignored: \`.env\`, \`.venv/\`, \`logs/\`, \`state.json\`, \`alerts.jsonl\`, \`*.pid\`

## Backfill, last 5 trading days (Dec 10, 11, 14, 15, 16 partial), X = $8
35 signals: 12 / 8 / 4 / 7 / 4 per day. CSV: \`backfill/signals_last5days.csv\`.

MFE/MAE are measured from the signal close over the next 12 bars, in $.
| group | MFE median | MFE p25/p75/p90 | MAE median | MAE p25/p75/p90 |
|---|---|---|---|---|
| all (n=35) | 13.68 | 6.45 / 17.93 / 38.19 | 5.29 | 2.83 / 12.91 / 18.84 |
| 1st touch (n=18) | 7.90 | 4.26 / 15.47 / 24.62 | 4.57 | 2.95 / 11.71 / 20.85 |
| later touch (n=17) | 15.02 | 11.92 / 23.42 / 37.82 | 7.80 | 2.80 / 13.46 / 16.01 |

History of the old logic (v1, any wick touch, including forming candles) is in \`alerts.jsonl\`: 2 alerts at 14:26 ICT.
