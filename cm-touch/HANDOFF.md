# CM Touch Watch — HANDOFF

Updated: 2026-12-16 14:15 ICT. **Watch-only.** It never places orders, never touches MT5 or any trading account, and never prints secrets.

## What it does
Every 60 s (about 3 s after each minute boundary) it pulls XAUUSD M5 candles from TradingView's own websocket feed, computes the CM_Ultimate_MA_MTF_V2 MA1 line, and checks the **last closed** and the **forming** M5 candle for a wick touch:

- **Touch:** `low <= line <= high`, where the line value is the one for that candle.
- **Side:** "from above" if the candle open > line, otherwise "from below". If open == line exactly, it uses the previous close instead. The wick extreme is the low for "from above" and the high for "from below".
- **Color:** green if `line >= line[2]` (2 M5 bars back), otherwise red. This is the indicator's own `ma_up = out1 >= out1[smoothe]` with smoothe = 2.
- **EMA21:** `ema(close,21)` on M5. `dist_ema21_usd = close - EMA21` (signed $).
- **De-dupe:** one alert per candle, keyed on the candle open time and stored in `state.json`. A restart does not re-alert, and a forming-candle alert is not repeated when that candle closes.

## Formula decisions (source: reference/CM_Ultimate_MA_MTF_V2.pine.txt)
Source: ChrisMoody's public script (https://www.tradingview.com/script/8KVcQiJM-CM-Ultimate-MA-MTF-V2/), from the mirror at https://c.mql5.com/21/296/CM_Ultimate_MA_MTF_V2.txt. The V1 source is saved for comparison.

TradingView's status line shows only the **non-boolean** inputs, in declaration order. So `D 30 7 1 2 55 7 1` means:

| # | value | input | meaning |
|---|---|---|---|
| 1 | D | resCustom | custom TF = Daily. It is only used when useCurrentRes = false. |
| 2 | 30 | len | MA1 length 30 |
| 3 | 7 | factorT3 | Tilson T3 factor 0.7 (unused unless atype = 8) |
| 4 | 1 | atype | **1 = SMA** (1 SMA, 2 EMA, 3 WMA, 4 Hull, 5 VWMA, 6 RMA, 7 TEMA, 8 Tilson T3) |
| 5 | 2 | smoothe | color compares to 2 bars back |
| 6 | 55 | len2 | MA2 length 55 (2nd MA not watched) |
| 7 | 7 | sfactorT3 | MA2 T3 factor |
| 8 | 1 | atype2 | MA2 = SMA |

The "7" is **not** the MA type. It is the T3 factor, and type = 1 (SMA). Hidden booleans: useCurrentRes, spc, cc, doma2, spc2, cc2, warn, warn2, sd.

**Resolution:** at 14:00 ICT on 2026-12-16 the user's chart showed a RED line near 3,685. M5 SMA30 on OANDA:XAUUSD = 3684.78, red, which matches. Daily SMA30 = 3764.58 and daily TEMA30 = 3649.43 do not match, and M5 TEMA30 = 3680.36 is about $4.6 off. So useCurrentRes = true and the line is **SMA(close, 30) on the chart TF (M5)**. The "D" is inactive.

## Data
- Feed: `tvfeed.py`, a minimal anonymous TradingView websocket client using the same protocol as tvdatafeed. The rongardF/tvdatafeed GitHub repo returns "not found" and there is no PyPI package. It also opens a quote session to read `update_mode` (streaming = live) and `lp_time`.
- Symbol: **OANDA:XAUUSD**, interval "5", 600 bars. FX:XAUUSD and TVC:GOLD also work. ICMARKETS:XAUUSD responds, but its last bar was stamped at a non-5-minute time (14:07), so it is not used. Override with env `CM_TOUCH_SYMBOL`.
- Latency label: `last-trade lag` = now − lp_time (typically 0–2 s), plus `bar-open age` = now − the forming bar's open.
- The user should eyeball one line value against his chart now and then (the OANDA feed vs his chart's broker can differ by a few cents).

## Alerts
- Appends a JSON line to `alerts.jsonl` with: candle_open_ict, candle_state (forming/closed), side, line, line_color, close, wick_extreme, high, low, ema21, dist_ema21_usd, source{label,symbol,timeframe,update_mode,live,quote_lag_s,bar_age_s}, alert_time_ict.
- Webhook: if `CM_TOUCH_WEBHOOK_URL` is set in `.env` (chmod 600, gitignored, **never commit or print**), it POSTs the exact JSON bytes with `Content-Type: application/json` and a Stripe-style signature header `${CM_TOUCH_SIGNATURE_HEADER:-X-CM-Signature}: t=<unix>,v1=<hex HMAC-SHA256(CM_TOUCH_SIGNING_SECRET, "<t>.<raw_body>")>`. `.env` is re-read on every POST, and `ctl.sh` also exports it on each (re)start. Only the HTTP status is logged.
- Backfill (`--backfill-hours N`) only prints and writes `logs/backfill.jsonl`. It **never POSTs**.
- `--test-webhook` sends one dummy `{"test": true, ...}` POST. On 2026-12-16 at 14:09 ICT it returned 200.

## Run / stop / restart
```
cd /workspace/cm-touch
./ctl.sh start      # runner (nohup) + watchdog supervisor loop
./ctl.sh status     # pids + last_ok, line, color, feed label
./ctl.sh restart    # stop both, start both (reloads code and .env)
./ctl.sh stop
.venv/bin/python cm_touch.py --backfill-hours 24   # history check, no POST
.venv/bin/python cm_touch.py --test-webhook        # one dummy signed POST
```
Setup on a fresh box: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`, then recreate `.env`.

## Watchdog
The box has no cron, so `ctl.sh _supervise` (started by `ctl.sh start`) runs a bash loop every 30 s. It relaunches the runner if its pid is dead, or kills and relaunches it if `state.json` has not been updated for more than 10 min (no successful fetch). It was tested by killing the runner: it restarted within 30 s. **Limitation:** if the box itself is restarted or replaced, run `./ctl.sh start` again. Nothing starts at boot. The runner retries errors with backoff of 60 s, doubling up to 600 s.

## Files
- `cm_touch.py`: runner (logic above)
- `tvfeed.py`: TradingView websocket client
- `ctl.sh`: start/stop/restart/status + watchdog
- `reference/`: Pine sources (V2 and V1)
- Not committed (gitignored): `.env`, `.venv/`, `logs/` (cm_touch.log rotating, watchdog.log, runner.out, backfill.jsonl), `state.json`, `alerts.jsonl`, `*.pid`

## Last 24 h backfill (run at 14:09 ICT on 2026-12-16)
67 touch candles were found from 14:10 ICT on 2026-12-15 to 14:05 ICT on 2026-12-16 on OANDA:XAUUSD M5. SMA30 sits close to price in ranges, so touches are frequent; each candle alerts at most once.
