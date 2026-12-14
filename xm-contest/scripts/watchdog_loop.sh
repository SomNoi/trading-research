#!/bin/bash
# Supervisor: runs watchdog_once.sh every 60 s. Started with nohup; its own liveness is re-checked by start_supervisor.sh
# (no cron on this box). Re-run scripts/start_supervisor.sh after a box restart (add to any box startup hook).
while true; do /workspace/xm-contest/scripts/watchdog_once.sh >> /workspace/xm-contest/logs/watchdog_loop.log 2>&1; sleep 60; done
