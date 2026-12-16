#!/usr/bin/env bash
# CM Touch Watch control: start | stop | restart | status. Watch-only, no trading.
# The runner reads /workspace/cm-touch/.env itself (re-read on every POST), so a restart
# or a watchdog relaunch always picks up the webhook settings. It is also exported here.
set -u
[ $# -eq 0 ] && set -- status
D=/workspace/cm-touch
cd "$D"
PY="$D/.venv/bin/python"
RUN_PID="$D/run.pid"; SUP_PID="$D/supervisor.pid"
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
start_runner() {
  if [ -f "$D/.env" ]; then set -a; . "$D/.env"; set +a; fi
  nohup "$PY" "$D/cm_touch.py" >> "$D/logs/runner.out" 2>&1 &
  echo $! > "$RUN_PID"
}
supervise() {   # watchdog loop: relaunch runner if pid dead, or no successful fetch for 10 min
  echo $$ > "$SUP_PID"
  while true; do
    if ! alive "$RUN_PID"; then
      echo "$(date '+%F %T') ICT watchdog: runner dead, restarting" >> "$D/logs/watchdog.log"; start_runner
    elif [ -f "$D/state.json" ] && [ $(( $(date +%s) - $(stat -c %Y "$D/state.json") )) -gt 600 ]; then
      echo "$(date '+%F %T') ICT watchdog: state stale >10min, restarting runner" >> "$D/logs/watchdog.log"
      kill "$(cat "$RUN_PID")" 2>/dev/null; sleep 2; start_runner
    fi
    sleep 30
  done
}
case "$1" in
  start)
    mkdir -p "$D/logs"
    if alive "$SUP_PID"; then echo "already running (supervisor $(cat "$SUP_PID"))"; exit 0; fi
    alive "$RUN_PID" || start_runner
    nohup "$0" _supervise >> "$D/logs/watchdog.log" 2>&1 &
    sleep 1; "$0" status ;;
  stop)
    alive "$SUP_PID" && kill "$(cat "$SUP_PID")"; alive "$RUN_PID" && kill "$(cat "$RUN_PID")"
    rm -f "$SUP_PID" "$RUN_PID"; echo stopped ;;
  restart) "$0" stop; sleep 2; "$0" start ;;
  _supervise) supervise ;;
  status)
    if alive "$SUP_PID"; then echo "supervisor: running pid $(cat "$SUP_PID")"; else echo "supervisor: DOWN"; fi
    if alive "$RUN_PID"; then echo "runner: running pid $(cat "$RUN_PID")"; else echo "runner: DOWN"; fi
    [ -f "$D/state.json" ] && "$PY" -c "import json;s=json.load(open('$D/state.json'));print('last_ok',s.get('last_ok'),'line',s.get('last_line'),s.get('last_color'));print(s.get('last_feed'))" ;;
esac
