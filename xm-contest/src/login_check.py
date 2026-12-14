"""Read-only: connect using secrets/demo.json (or the terminal's logged-in session) and print account facts. No orders.
Run under Wine python:  scripts/wpy.sh src/login_check.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
from xmc import broker, guard
mt5 = broker.mt5_module()
ai = broker.connect(mt5)
print("login", ai.login, "server", ai.server, "trade_mode", ai.trade_mode, "(0=DEMO)", "equity", ai.equity, "balance", ai.balance, "currency", ai.currency, "leverage", ai.leverage)
try:
    guard.check_demo(mt5); print("GUARD OK: demo")
except guard.GuardRefusal as e:
    print("GUARD REFUSES:", e)
mt5.shutdown()
