# XM contest trader - HANDOFF (2026-12-15; LIVE on demo 169927823 with TPF_v1, see last section)

DEMO accounts only. Strategies are UNPROVEN (FX-Research R252: every SIW K-tag/side negative IS and OOS, E -0.19..-0.99 USD per 0.01-lot trade; engulfing/classic candles: no edge). Default = dry-run.

## State
| piece | status |
|---|---|
| Wine | **wine 11.23** (Kron4ek build, no root) in `wine-bin/` (not in git), prefix `wine11/`. Debian apt wine 10.0 is installed too but **fails**: XM installer and terminal64.exe show "A debugger has been found running in your system". Always `source scripts/env.sh` (wine 11 + Xvfb :99). |
| XM MT5 | official `xmglobal5setup.exe` (xm.global.limited, from download.mql5.com) installed silently (`/auto`): `C:\Program Files\XM Global MT5\terminal64.exe`, build 6411. Launches headless; log line: "XM Global MT5 x64 build 6411 started for XM Global Limited" (terminal log dir `wine11/drive_c/Program Files/XM Global MT5/logs/`). A generic MetaQuotes terminal is also in the prefix (unused). |
| Windows Python | 3.11.9 at `C:\Python311`, `MetaTrader5` 5.0.6231 + numpy + pandas. `import MetaTrader5` OK (scripts/wpy.sh src/import_check.py). |
| MT5 Python IPC | **NOT verified.** `mt5.initialize(path=...)` returns (-10005, 'IPC timeout') while no account is logged in / the "Open account" dialog is up. Re-test after login (see below). |
| Scaffold | src/xmc: config, guard, risk, strategies, broker, runner, trade_log; tests/ (7 pass, `venv/bin/python -m pytest tests`); trades.csv header is created on first log. |
| SIW rule v6 | strategies.siw_* reproduces the FX-Research verification list exactly (K10: 19:00B 23:45S 23:55S 01:05S 01:45B 04:30B 14:10B; K5: 22:30S 01:30B 02:25B 06:00B 06:35B 11:40B on duka_v6_verify.csv, MT5 server time). Exit v4 default (SL 10 / TP 20 / time exit L+15min); `XMC_EXIT=v7` = structural SL, skip if > 8 USD. Engulf variant = `--strategy engulf`. |

## Guard (guard.py) - every order goes through safe_order_send
account_info() each time; refuse unless trade_mode == DEMO **and** server contains Demo/Contest, SL present & on correct side, no open position on symbol (no averaging/grid), no size-up after a loss (no martingale), risk can_open. Refusals write state/ALERT.flag + trades.csv row.
**Open issue:** the new demo account's server is `XMGlobal-MT5 5` (no "Demo"), so the guard will REFUSE it. Mechanism added: `demo_allowlist.json` (ships empty) with exact {login, server}; still needs trade_mode==DEMO. Adding the entry needs dr eggbot's approval (rule change).
The Demo Weekly competition account is auto-created by XM on entry (see terms below): expect a server with Contest/Demo in the name, not guaranteed.

## Risk (risk.py, state/risk_state.json)
peak equity tracked; DD>=12% -> half size; >=15% -> no new trades today + state/ALERT.flag (daily routine / dr eggbot must read it); >=20% logged as DISQUALIFY. Risk per trade 1% of equity at the SL (0.01 lot min; refuse if min lot risks > 2x budget).

## Login design
secrets/demo.json (chmod 600, git-ignored; template demo.json.example): {login, server, password?}. config.load_demo_secret() refuses a non-600 file. broker.connect(): with password -> mt5.initialize(login, password, server); without -> attaches to the session already logged in in the terminal (log in once via terminal GUI/Xvfb, then it persists). Password never printed. Vault: no Vault tool reachable from this agent; secrets/ was empty at 17:23.

## Run
```
source scripts/env.sh; scripts/start_terminal.sh            # terminal headless
scripts/wpy.sh src/login_check.py                          # read-only: login/server/trade_mode + guard verdict
scripts/wpy.sh -m xmc.runner --strategy siw                # dry-run once (set PYTHONPATH=src); --loop to repeat
XMC_LIVE=1 scripts/wpy.sh -m xmc.runner --strategy siw --live   # sends DEMO orders: only after approval
```
(runner needs `PYTHONPATH=src`; wpy.sh runs from repo root.)

## Contest terms (XM Global, xm.com) - see research/terms_summary.md
**EAs / MT4 / MT5 are NOT allowed in Demo Weekly** per XM Competitions Program T&C v6 (D.3: "All trading happens exclusively on the Company's dedicated competitions' portal ... No use of other trading platforms is allowed (e.g., MT4, MT5, EAs, etc.)"; C.9: automated trading prohibited unless the specific competition rules say otherwise). Contrary: XMTrading (Japan site) says MT5 + EA allowed. So this infra = practice demo only unless the in-app Demo Weekly card says otherwise. Do not run EA on the contest account before reading its card.

## Left to do
1. Verify MT5 IPC after login (login_check.py); fix timeout if it persists (try terminal /portable, start terminal via python initialize, or MetaTrader5 older version).
2. Decide allowlist entry for the practice account.
3. Warm-up dry-run on live bars, then approve live-demo.
4. Daily routine: read state/ALERT.flag + trades.csv + risk_state.json, report to dr eggbot.

## Update 18:10 (ICT)
- Guard now: login not blocked AND trade_mode==DEMO AND exact (login, server) in secrets/allowlist.json (git-ignored). Real-account login is hard-blocked by sha256 in config.py (+ secrets/blocked_logins.json). 11 tests pass.
- MT5 Python IPC: works when no modal dialog is open (initialize without password returned -7 "authorization needed" = terminal reachable). With the GUI Login dialog open it times out (-10005).
- Terminal runs on the visible desktop DISPLAY=:4 (the session's noVNC desktop) with File > Login to Trade Account open: Login 108966080, Server "XMGlobal-MT5 5", Password empty+focused, "Save password" ticked.
- Runner: scripts/start_supervisor.sh (nohup loop, 60 s) -> watchdog_once.sh relaunches terminal/runner (heartbeat > 180 s stale). Runner is DRY-RUN unless state/GO_LIVE exists (create it only after src/test_trade.py passes: XMC_LIVE=1 wpy.sh src/test_trade.py --yes).
- No cron on the box: after a box restart run scripts/start_supervisor.sh.


## Update 18:25 (ICT) - LIVE on demo 169927823
- Account: login 169927823, server "XMGlobal-MT5 2", DEMO (trade_mode 0), USD 1,000, 1:500. Terminal logged in, password saved in the terminal; password file only in secrets/new_demo_password.txt (chmod 600, git-ignored). Allowlist (secrets/allowlist.json) = that exact login+server; real login 317782211 stays hard-blocked. Old demo 108966080 removed.
- Toolbar "Algo Trading" must be ON in the terminal (else retcode 10027 AutoTrading disabled by client). It was toggled on via the GUI on DISPLAY :4; if the terminal restarts and it is off again, press Ctrl+E in the terminal window.
- Test trade passed 18:23: BUY 0.01 GOLD @3685.73, SL 3675.73, TP 3705.73, ticket 2408384213, closed @3685.12, P/L -0.61 USD (spread ~0.55). GOLD contract 100 oz -> 0.01 lot = 1 oz, SL $10 = $10 = 1% of $1,000.
- state/GO_LIVE exists; runner runs SIW v4 (SL 10 / TP 20 / time exit L+2), 0.01 lot, max 1 position, --live + XMC_LIVE=1 (set by watchdog_once.sh when GO_LIVE exists). DD rules in risk.py (12% half size, 15% stop new trades for day + state/ALERT.flag).
- Supervisor: scripts/start_supervisor.sh (setsid nohup watchdog_loop.sh, 60 s). Logs: logs/watchdog.log, logs/runner.log, state/heartbeat.json (mode LIVE). Trades CSV: trades.csv.
- After a box reboot: cd /workspace/xm-contest && scripts/start_supervisor.sh (starts terminal+runner), then check Algo Trading is on.
- No strategy here has a proven edge (R252: SIW negative IS and OOS).



## Update 2026-12-15 02:30 (ICT) - strategy switched: SIW OFF, TPF_v1 ON
- Owner order via dr eggbot: stop SIW v4, own technique, >= ~1 trade/hour in active hours, plausible edge after spread.
- Backtest: research/bt2/REPORT.md (98 variants, XM GOLD M5 2026-04-01..12-14, cost $0.65/trade at 0.01). **Nothing passed the bar.** TPF_v1 picked under the fallback (best IS, OOS net > 0); OOS t < 1 = statistically no edge; ~0.4-0.6 trades per active hour, not 1.
- TPF_v1 = Trend-Pullback Fade, src/xmc/pbfade.py, runner --strategy tpf (now the default; watchdog uses XMC_STRATEGY, default tpf):
  - BUY if close > EMA252(M5) and bar body <= -0.75*ATR14; SELL if close < EMA252 and body >= +0.75*ATR14 (signal on closed bar, market entry right after close).
  - SL 2*ATR, TP 3*ATR, time exit 60 min after entry (close of L+12). Session: entry bar Mon-Fri server hour 10-21 (~15:00-03:00 ICT in winter).
  - Unchanged guards: exact allowlist + DEMO before each order, real-login hard block, 0.01 lot via risk.lot_size (signals with SL > ~$11 are skipped as too risky for 1%), SL on every order, max 1 position, no martingale/grid/averaging, 12% half / 15% day stop.
- Tests: 16 pass (tests/test_tpf.py adds rule + live-window/full-history parity checks).
- data/ (exported history, git-ignored): src/export_history.py re-dumps it read-only from the terminal.
- To go back to SIW: XMC_STRATEGY=siw in the watchdog env, or edit scripts/watchdog_once.sh, then pkill -f xmc.runner.
