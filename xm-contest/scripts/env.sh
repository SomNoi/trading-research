# wine 11.23 (Kron4ek build, no root) + its own prefix. source this.
export XMC=/workspace/xm-contest
export PATH=$XMC/wine-bin/wine-11.23-amd64/bin:$PATH
export WINEPREFIX=$XMC/wine11
export WINEARCH=win64
export WINEDEBUG=-all
export WINEDLLOVERRIDES="mscoree,mshtml="
export DISPLAY=:99
if ! pgrep -f "Xvfb :99" >/dev/null; then nohup Xvfb :99 -screen 0 1280x800x24 >/dev/null 2>&1 & sleep 1; fi
