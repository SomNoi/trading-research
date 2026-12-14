#!/bin/bash
pgrep -f watchdog_loop.sh >/dev/null && { echo "supervisor already running"; exit 0; }
setsid -f nohup /workspace/xm-contest/scripts/watchdog_loop.sh </dev/null >/dev/null 2>&1
echo "supervisor started"
