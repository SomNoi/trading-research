#!/bin/bash
# one-time install: wine prefix, XM MT5 (silent), Windows Python 3.11 + MetaTrader5
source /workspace/xm-contest/scripts/env.sh
cd $XMC/installers
echo "== wineboot"; wineboot -i; wineserver -w
echo "== MT5"; timeout 900 wine xmglobal5setup.exe /auto; echo "mt5 exit $?"; wineserver -w
echo "== python"; wine python-3.11.9-amd64.exe /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 TargetDir='C:\Python311'; echo "py exit $?"; wineserver -w
echo "== pip"; wine 'C:\Python311\python.exe' -m pip install --upgrade pip MetaTrader5 numpy pandas; echo "pip exit $?"
echo ALLDONE
