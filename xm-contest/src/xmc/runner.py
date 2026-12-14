"""Long-running loop (Windows Python under Wine). Default DRY-RUN. Orders are sent only if --live AND env XMC_LIVE=1.
Per pass: connect/attach -> guard (blocked login / DEMO / exact allowlist) -> risk update -> time-exit -> new-bar signal -> size -> guard.safe_order_send.
Heartbeat in state/heartbeat.json for the watchdog. Max 1 open position (guard enforces)."""
import argparse, json, time, datetime as dt, traceback
from . import config, broker, guard, risk, strategies, trade_log, pbfade

HEARTBEAT = config.STATE_DIR / "heartbeat.json"
OPEN_STATE = config.STATE_DIR / "open_tickets.json"

def beat(**kw):
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    kw["ts"] = dt.datetime.now().isoformat(timespec="seconds"); kw["epoch"] = time.time()
    HEARTBEAT.write_text(json.dumps(kw))

def track_closes(mt5, sym):
    """Log closed positions (pnl) and feed the no-martingale lock."""
    cur = {p.ticket: p for p in (mt5.positions_get(symbol=sym) or []) if p.magic == config.MAGIC}
    prev = json.loads(OPEN_STATE.read_text()) if OPEN_STATE.exists() else {}
    for t, info in prev.items():
        if int(t) not in cur:
            deals = mt5.history_deals_get(position=int(t)) or []
            pnl = sum(d.profit + d.commission + d.swap for d in deals)
            out = [d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT]
            trade_log.log_trade(mode="LIVE_DEMO", status="CLOSED", ticket=t, symbol=sym, lot=info["volume"], pnl=round(pnl, 2),
                                exit_price=out[-1].price if out else "", exit_ts=dt.datetime.now().isoformat(timespec="seconds"))
            guard.note_closed_trade(info["volume"], pnl)
    OPEN_STATE.write_text(json.dumps({str(t): {"volume": p.volume} for t, p in cur.items()}))

def run_once(mt5, strat_name, dry_run):
    ai = mt5.account_info()
    if ai is None:
        return {"action": "none", "why": "not logged in (account_info None)"}      # no alert spam while waiting for GUI login
    ai = guard.check_demo(mt5)
    st = risk.update(ai.equity)
    sym = broker.resolve_symbol(mt5)
    info = mt5.symbol_info(sym)
    now = broker.server_now(mt5, sym)
    if not dry_run and guard.live_enabled():
        track_closes(mt5, sym)
    # 1) time exit: strategies.hold_seconds (SIW: close of L+2 = entry+10 min; TPF: close of L+12 = entry+60 min)
    for p in (mt5.positions_get(symbol=sym) or []):
        if p.magic == config.MAGIC and now - p.time >= strategies.hold_seconds(strat_name) - 3:
            is_buy = p.type == mt5.POSITION_TYPE_BUY
            tk = mt5.symbol_info_tick(sym)
            req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sym, volume=p.volume, type=mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
                       position=p.ticket, price=tk.bid if is_buy else tk.ask, deviation=30, magic=config.MAGIC, comment="xmc time exit",
                       type_filling=broker.pick_filling(mt5, sym))
            if dry_run or not guard.live_enabled():
                trade_log.log_trade(mode="DRY", status="WOULD_TIME_EXIT", ticket=p.ticket, symbol=sym)
            else:
                res = guard.safe_close(mt5, req)
                trade_log.log_trade(mode="LIVE_DEMO", status=f"TIME_EXIT_{getattr(res,'retcode','')}", ticket=p.ticket, symbol=sym)
    # 2) signal on the last closed bar, only within 30 s of its close (entry ~ open of L+1)
    bars = broker.closed_bars(mt5, sym, n=strategies.bars_needed(strat_name))
    if now - (bars[-1]["t"] + 300) > 30:
        return {"action": "none", "why": "waiting for next bar"}
    sig = strategies.STRATEGIES[strat_name](bars)
    if not sig:
        return {"action": "none", "why": "no signal", "bar": bars[-1]["t"]}
    key = f"{strat_name}:{sig['L_open_t']}"
    if getattr(run_once, "_last", None) == key:
        return {"action": "none", "why": "signal already handled"}
    run_once._last = key
    tk = mt5.symbol_info_tick(sym)
    buy = sig["side"] == "BUY"
    price = tk.ask if buy else tk.bid
    sl_d = sig.get("sl_dist", config.SL_USD); tp_d = sig.get("tp_dist", config.TP_USD)   # TPF: ATR-based; SIW: fixed $10/$20
    sl = price - sl_d if buy else price + sl_d
    tp = price + tp_d if buy else price - tp_d
    if config.EXIT_MODE == "v7" and sig.get("struct_sl"):
        d = abs(price - sig["struct_sl"])
        if d > config.V7_CAP_USD or d <= 0.01:
            return {"action": "none", "why": f"v7 skip: struct SL dist {d:.2f}"}
        sl = sig["struct_sl"]
    lot = risk.lot_size(ai.equity, price, sl, info.trade_contract_size, info.volume_min, info.volume_step, info.volume_max, st["size_mult"])
    if lot <= 0:
        trade_log.log_trade(mode="SKIP", status="MIN_LOT_TOO_RISKY", symbol=sym, equity=ai.equity, note=str(sig))
        return {"action": "none", "why": "min lot risks >1% of equity"}
    req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sym, volume=lot, type=mt5.ORDER_TYPE_BUY if buy else mt5.ORDER_TYPE_SELL,
               price=price, sl=round(sl, info.digits), tp=round(tp, info.digits), deviation=30, magic=config.MAGIC,
               comment=f"xmc {sig['k_tag'] or sig['kind']}", type_time=mt5.ORDER_TIME_GTC, type_filling=broker.pick_filling(mt5, sym))
    res = guard.safe_order_send(mt5, req, strategy=f"{sig['strategy']}/{sig['kind']}/{sig['k_tag']}", dry_run=dry_run)
    return {"action": "order", "signal": sig, "result": str(res)[:200]}

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", choices=list(strategies.STRATEGIES), default="tpf")
    ap.add_argument("--live", action="store_true", help="send orders to the DEMO account (also needs XMC_LIVE=1)")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=float, default=5.0)
    a = ap.parse_args(argv)
    mt5 = broker.mt5_module()
    connected = False
    while True:
        try:
            if not connected:
                broker.connect(mt5); connected = True
            out = run_once(mt5, a.strategy, dry_run=not a.live)
            beat(status="ok", mode="LIVE" if (a.live and guard.live_enabled()) else "DRY", strategy=a.strategy, last=out)
            if out.get("action") == "order" or out.get("why", "").startswith(("min lot", "v7")):
                print(dt.datetime.now().isoformat(timespec="seconds"), out, flush=True)
        except guard.GuardRefusal as e:
            beat(status="refused", err=str(e)); print("REFUSED:", e, flush=True); time.sleep(30)
        except Exception as e:
            connected = False
            try: mt5.shutdown()
            except Exception: pass
            beat(status="error", err=repr(e)[:200]); print("ERR", repr(e)[:200], flush=True); time.sleep(20)
        if not a.loop: break
        time.sleep(a.interval)
    try: mt5.shutdown()
    except Exception: pass

if __name__ == "__main__":
    main()
