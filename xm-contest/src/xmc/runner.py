"""One pass (cron/loop friendly). Default DRY-RUN. Live-demo sending needs BOTH --live and env XMC_LIVE=1.
Flow: connect -> demo guard -> risk update -> manage time exit of our position -> if new closed bar has signal and no position: size + order."""
import argparse, time, sys
from . import config, broker, guard, risk, strategies, trade_log

def run_once(mt5, strat_name, dry_run):
    ai = guard.check_demo(mt5)
    st = risk.update(ai.equity)
    sym = broker.resolve_symbol(mt5)
    info = mt5.symbol_info(sym)
    now = broker.server_now(mt5, sym)
    # 1) time exit: close our magic positions older than TIME_EXIT_MIN
    for p in (mt5.positions_get(symbol=sym) or []):
        if p.magic == config.MAGIC and now - p.time >= config.TIME_EXIT_MIN * 60 - 5:
            is_buy = p.type == mt5.POSITION_TYPE_BUY
            tk = mt5.symbol_info_tick(sym)
            req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sym, volume=p.volume, type=mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
                       position=p.ticket, price=tk.bid if is_buy else tk.ask, deviation=30, magic=config.MAGIC, comment="xmc time exit")
            if dry_run or not guard.live_enabled():
                trade_log.log_trade(mode="DRY", status="WOULD_TIME_EXIT", ticket=p.ticket, symbol=sym)
            else:
                guard.safe_close(mt5, req); trade_log.log_trade(mode="LIVE_DEMO", status="TIME_EXIT", ticket=p.ticket, symbol=sym)
    # 2) signal on the last closed bar, only within first 30s of the new bar (entry ~ open of L+1)
    bars = broker.closed_bars(mt5, sym)
    last_open = bars[-1]["t"]
    if now - (last_open + 300) > 30:
        return {"action": "none", "why": "last closed bar older than 30s (late), skipping"}
    sig = strategies.STRATEGIES[strat_name](bars)
    if not sig:
        return {"action": "none", "why": "no signal"}
    tk = mt5.symbol_info_tick(sym)
    buy = sig["side"] == "BUY"
    price = tk.ask if buy else tk.bid
    sl = price - config.SL_USD if buy else price + config.SL_USD
    tp = price + config.TP_USD if buy else price - config.TP_USD
    if config.EXIT_MODE == "v7" and sig.get("struct_sl"):
        d = abs(price - sig["struct_sl"])
        if d > config.V7_CAP_USD or d <= 0.01:
            return {"action": "none", "why": f"v7 skip: struct SL dist {d:.2f}"}
        sl = sig["struct_sl"]
    lot = risk.lot_size(ai.equity, price, sl, info.trade_contract_size, info.volume_min, info.volume_step, info.volume_max, st["size_mult"])
    if lot <= 0:
        return {"action": "none", "why": "lot sizing returned 0 (min lot too risky)"}
    req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sym, volume=lot, type=mt5.ORDER_TYPE_BUY if buy else mt5.ORDER_TYPE_SELL,
               price=price, sl=sl, tp=tp, deviation=30, magic=config.MAGIC, comment=f"xmc {sig['strategy']} {sig['k_tag']}",
               type_time=mt5.ORDER_TIME_GTC, type_filling=mt5.ORDER_FILLING_IOC)
    res = guard.safe_order_send(mt5, req, strategy=f"{sig['strategy']}/{sig['kind']}/{sig['k_tag']}", dry_run=dry_run)
    return {"action": "order", "signal": sig, "result": str(res)[:200]}

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", choices=list(strategies.STRATEGIES), default="siw")
    ap.add_argument("--live", action="store_true", help="really send orders to the DEMO account (also needs XMC_LIVE=1)")
    ap.add_argument("--loop", action="store_true")
    a = ap.parse_args(argv)
    mt5 = broker.mt5_module(); broker.connect(mt5)
    try:
        while True:
            try: print(run_once(mt5, a.strategy, dry_run=not a.live), flush=True)
            except guard.GuardRefusal as e: print("REFUSED:", e, flush=True)
            if not a.loop: break
            time.sleep(10)
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    main()
