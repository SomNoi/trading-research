#!/bin/bash
pgrep -f watchdog_loop.sh >/dev/null && { echo "supervisor already running"; exit 0; }
nohup /workspace/xm-contest/scripts/watchdog_loop.sh >/dev/null 2>&1 &
echo "supervisor started"
