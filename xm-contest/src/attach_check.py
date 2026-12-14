import MetaTrader5 as mt5, sys
ok = mt5.initialize(path=r"C:\Program Files\XM Global MT5\terminal64.exe", timeout=60000)
print("initialize", ok, mt5.last_error())
if ok:
    print("terminal", mt5.terminal_info().name, mt5.terminal_info().build, "connected", mt5.terminal_info().connected)
    print("account_info", mt5.account_info())
    mt5.shutdown()
