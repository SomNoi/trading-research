#!/bin/bash
# Idempotent: make sure Xvfb, MT5 terminal and the runner are alive. Safe to run every minute.
# Runner sends orders only if state/GO_LIVE exists (created manually after the test trade); otherwise dry-run.
source /workspace/xm-contest/scripts/env.sh
export DISPLAY=${XMC_DISPLAY:-:4}
xdpyinfo -display $DISPLAY >/dev/null 2>&1 || { export DISPLAY=:99; pgrep -f "Xvfb :99" >/dev/null || { nohup Xvfb :99 -screen 0 1920x1200x24 >/dev/null 2>&1 & sleep 1; }; }
scripts/check_perms.sh >/dev/null 2>&1; L=$XMC/logs; mkdir -p $XMC/state
ts() { date '+%F %T'; }
if ! pgrep -f 'XM Global MT5.terminal64.exe|XM Global MT5\\terminal64.exe' >/dev/null && ! pgrep -f terminal64.exe >/dev/null; then
  echo "$(ts) terminal down -> start on $DISPLAY" >> $L/watchdog.log
  (setsid -f nohup wine "$WINEPREFIX/drive_c/Program Files/XM Global MT5/terminal64.exe" </dev/null >> $L/terminal_stdout.log 2>&1)
  sleep 25
fi
# heartbeat staleness
age=999999
if [ -f $XMC/state/heartbeat.json ]; then age=$(( $(date +%s) - $(stat -c %Y $XMC/state/heartbeat.json) )); fi
if ! pgrep -f 'xmc.runner' >/dev/null || [ $age -gt 180 ]; then
  pkill -f 'xmc.runner' 2>/dev/null; sleep 1
  extra=""; if [ -f $XMC/state/GO_LIVE ]; then extra="--live"; export XMC_LIVE=1; fi
  echo "$(ts) runner down/stale (age=$age) -> start $extra" >> $L/watchdog.log
  (cd $XMC && PYTHONPATH=$XMC/src setsid -f nohup wine 'C:\\Python311\\python.exe' -m xmc.runner --strategy ${XMC_STRATEGY:-tpf} --loop $extra </dev/null >> $L/runner.log 2>&1)
fi
