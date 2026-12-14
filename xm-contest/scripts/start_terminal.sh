#!/bin/bash
# start MT5 terminal headless under Xvfb (portable mode off; data dir in the wine prefix)
source /workspace/xm-contest/scripts/env.sh
T="$WINEPREFIX/drive_c/Program Files/XM Global MT5/terminal64.exe"
[ -z "$T" ] && { echo "terminal64.exe not found"; exit 1; }
nohup wine "$T" >> $XMC/logs/terminal_stdout.log 2>&1 &
echo "started $T"
