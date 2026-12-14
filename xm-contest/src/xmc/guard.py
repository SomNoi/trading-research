"""The ONLY path to order_send. Every order: account_info(): login not blocked, trade_mode == DEMO, and exact (login, server) in the local allowlist.
Also enforces: SL present and on the right side, one position per symbol (no averaging/grid), no size-up after a loss (no martingale), risk stop flags, dry-run default."""
import os
from . import config, risk, trade_log

class GuardRefusal(Exception):
    pass

def _refuse(why, request=None):
    risk.alert(f"ORDER REFUSED: {why}")
    trade_log.log_trade(mode="REFUSED", note=why, symbol=(request or {}).get("symbol", ""))
    raise GuardRefusal(why)

def check_demo(mt5):
    """Returns account_info if demo; else refuses. Call before EVERY order."""
    ai = mt5.account_info()
    if ai is None:
        _refuse("account_info() is None (not logged in)")
    if config.is_blocked(ai.login):
        _refuse(f"login {ai.login} is on the REAL-account block list - refusing everything")
    if ai.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        _refuse(f"trade_mode={ai.trade_mode} is not DEMO (login {ai.login}) - REAL/CONTEST-not-demo account, refusing")
    if not config.is_allowlisted(ai.login, ai.server):
        _refuse(f"(login {ai.login}, server '{ai.server}') is not in the exact allowlist secrets/allowlist.json")
    return ai

def live_enabled():
    return os.environ.get("XMC_LIVE") == "1"

_last_loss_lot = {"lot": 0.0}   # set by the runner after a losing close

def note_closed_trade(lot, pnl):
    _last_loss_lot["lot"] = lot if pnl < 0 else 0.0

def safe_order_send(mt5, request: dict, strategy="", dry_run=True):
    """request: standard mt5 TRADE_ACTION_DEAL dict. Must include sl. Returns result (or dict for dry-run)."""
    ai = check_demo(mt5)
    sym, side, sl, vol = request.get("symbol"), request.get("type"), request.get("sl", 0.0), request.get("volume", 0.0)
    if not sl:
        _refuse("order has no SL", request)
    price = request.get("price", 0.0)
    is_buy = side == mt5.ORDER_TYPE_BUY
    if (is_buy and sl >= price) or ((not is_buy) and sl <= price):
        _refuse("SL on wrong side of price", request)
    pos = mt5.positions_get(symbol=sym) or []
    if pos:
        _refuse(f"{len(pos)} open position(s) on {sym}: no averaging/grid/pyramiding", request)
    if _last_loss_lot["lot"] and vol > _last_loss_lot["lot"] + 1e-9:
        _refuse("lot larger than last losing trade: no martingale", request)
    st = risk.update(ai.equity)
    if not st["can_open"]:
        _refuse(f"risk stop: dd={st['last_dd']:.1%} day_stopped={st['day_stopped']}", request)
    row = dict(account=ai.login, server=ai.server, strategy=strategy, side="BUY" if is_buy else "SELL", symbol=sym,
               lot=vol, entry=price, sl=sl, tp=request.get("tp", ""), equity=ai.equity,
               peak_equity=st["peak_equity"], dd_pct=round(st["last_dd"] * 100, 2))
    if dry_run or not live_enabled():
        trade_log.log_trade(mode="DRY", status="NOT_SENT", **row)
        return {"dry_run": True, **row}
    res = mt5.order_send(request)
    ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    trade_log.log_trade(mode="LIVE_DEMO", status="OPEN" if ok else f"FAIL_{getattr(res,'retcode',None)}",
                        ticket=getattr(res, "order", ""), **row)
    return res

def safe_close(mt5, request: dict):
    """Closing orders are allowed but still demo-checked."""
    check_demo(mt5)
    return mt5.order_send(request)
