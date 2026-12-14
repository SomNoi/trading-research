"""ONE test trade on the DEMO account: 0.01 lot GOLD market BUY with SL/TP, confirm ticket, close. Needs XMC_LIVE=1 and --yes. All checks via guard."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmc import broker, guard, config, risk, trade_log
if "--yes" not in sys.argv or os.environ.get("XMC_LIVE") != "1":
    sys.exit("refusing: needs --yes and XMC_LIVE=1")
mt5 = broker.mt5_module(); ai = broker.connect(mt5)
ai = guard.check_demo(mt5)                    # raises on blocked/real/not-allowlisted
print("account", ai.login, ai.server, "equity", ai.equity)
sym = broker.resolve_symbol(mt5); info = mt5.symbol_info(sym); tk = mt5.symbol_info_tick(sym)
print("symbol", sym, "contract", info.trade_contract_size, "vol_min", info.volume_min, "step", info.volume_step, "digits", info.digits, "spread", info.spread, "tick", tk.bid, tk.ask, "stops_level", info.trade_stops_level)
lot = risk.lot_size(ai.equity, tk.ask, tk.ask - config.SL_USD, info.trade_contract_size, info.volume_min, info.volume_step, info.volume_max)
print("lot", lot)
assert lot == 0.01, "expected 0.01 test lot"
req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sym, volume=0.01, type=mt5.ORDER_TYPE_BUY, price=tk.ask,
           sl=round(tk.ask - config.SL_USD, info.digits), tp=round(tk.ask + config.TP_USD, info.digits), deviation=30, magic=config.MAGIC,
           comment="xmc test", type_time=mt5.ORDER_TIME_GTC, type_filling=broker.pick_filling(mt5, sym))
res = guard.safe_order_send(mt5, req, strategy="TEST_TRADE", dry_run=False)
print("order_send retcode", res.retcode, "order", res.order, "deal", res.deal, "price", res.price, res.comment)
if res.retcode != mt5.TRADE_RETCODE_DONE: sys.exit(1)
time.sleep(3)
pos = [p for p in (mt5.positions_get(symbol=sym) or []) if p.magic == config.MAGIC]
print("open positions", [(p.ticket, p.volume, p.price_open, p.sl, p.tp) for p in pos])
for p in pos:
    tk = mt5.symbol_info_tick(sym)
    cres = guard.safe_close(mt5, dict(action=mt5.TRADE_ACTION_DEAL, symbol=sym, volume=p.volume, type=mt5.ORDER_TYPE_SELL, position=p.ticket,
                                      price=tk.bid, deviation=30, magic=config.MAGIC, comment="xmc test close", type_filling=broker.pick_filling(mt5, sym)))
    print("close retcode", cres.retcode, "price", cres.price)
    time.sleep(2)
    deals = mt5.history_deals_get(position=p.ticket) or []
    pnl = sum(d.profit + d.commission + d.swap for d in deals)
    print("position", p.ticket, "pnl", round(pnl, 2))
    trade_log.log_trade(mode="LIVE_DEMO", status="TEST_CLOSED", ticket=p.ticket, symbol=sym, lot=p.volume, pnl=round(pnl, 2), strategy="TEST_TRADE")
mt5.shutdown()
