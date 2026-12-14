"""MT5 plumbing (Windows Python under Wine, or Windows). Imports MetaTrader5 lazily."""
import time
from . import config

def mt5_module():
    import MetaTrader5 as mt5
    return mt5

def connect(mt5, use_secret=True):
    """initialize(): if secrets/demo.json has login+password(+server) -> logs in with them;
    else attaches to whatever account is already logged in inside the terminal (filled-in-terminal session)."""
    kw = {"path": config.TERMINAL_PATH}
    sec = config.load_demo_secret() if use_secret else None
    if sec:
        if sec.get("password"):                      # only log in from python when a password is on file; otherwise just attach
            kw["password"] = sec["password"]
            if sec.get("login"): kw["login"] = int(sec["login"])
            if sec.get("server"): kw["server"] = sec["server"]
    kw["timeout"] = 30000
    if not mt5.initialize(**kw):
        raise RuntimeError(f"mt5.initialize failed: {mt5.last_error()}")   # never print kw (password)
    ai = mt5.account_info()
    if ai is not None and config.is_blocked(ai.login):
        mt5.shutdown()
        raise RuntimeError("connected to a REAL (blocked) login - shut down, refusing")
    return ai

def resolve_symbol(mt5, want=None):
    want = want or config.SYMBOL
    for name in (want, "GOLD", "XAUUSD", "GOLD#", "XAUUSD#"):
        if mt5.symbol_select(name, True) and mt5.symbol_info(name) is not None:
            return name
    raise RuntimeError("no gold symbol found")

def closed_bars(mt5, symbol, n=120):
    """Last n CLOSED M5 bars (drops the forming bar). Times are broker SERVER time as epoch-style ints."""
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 0, n + 1)
    if rates is None or len(rates) < n // 2: raise RuntimeError(f"no rates: {mt5.last_error()}")
    return [dict(t=int(r["time"]), o=float(r["open"]), h=float(r["high"]), l=float(r["low"]), c=float(r["close"])) for r in rates[:-1]]

def server_now(mt5, symbol):
    tk = mt5.symbol_info_tick(symbol)
    return int(tk.time) if tk else int(time.time())

def pick_filling(mt5, symbol):
    """Filling mode supported by the symbol (bit1=FOK, bit2=IOC), prefer IOC, else FOK, else RETURN."""
    fm = mt5.symbol_info(symbol).filling_mode
    if fm & 2: return mt5.ORDER_FILLING_IOC
    if fm & 1: return mt5.ORDER_FILLING_FOK
    return mt5.ORDER_FILLING_RETURN
