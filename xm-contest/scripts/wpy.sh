#!/bin/bash
# run Windows Python 3.11 (under Wine) on a repo script:  scripts/wpy.sh src/login_check.py
source /workspace/xm-contest/scripts/env.sh
cd $XMC
exec wine 'C:\Python311\python.exe' "$@"
