"""Read-only: dump GOLD M1/M5 rates + recent ticks spread stats from the XM terminal to data/*.csv. No orders."""
import sys, csv, datetime as dt
sys.path.insert(0, "src")
import MetaTrader5 as mt5
from xmc import config
if not mt5.initialize(path=config.TERMINAL_PATH, timeout=30000):
    print("init fail", mt5.last_error()); sys.exit(1)
sym = "GOLD"; mt5.symbol_select(sym, True)
si = mt5.symbol_info(sym); print("spread_pts", si.spread, "point", si.point, "digits", si.digits, "contract", si.trade_contract_size, "stops_level", si.trade_stops_level)
for tfn, tf in (("M1", mt5.TIMEFRAME_M1), ("M5", mt5.TIMEFRAME_M5)):
    best = None
    for n in (500000, 200000, 100000, 50000):
        r = mt5.copy_rates_from_pos(sym, tf, 0, n)
        if r is not None and len(r) > 0: best = r; break
    if best is None: print(tfn, "none", mt5.last_error()); continue
    with open(f"data/gold_{tfn}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["t","o","h","l","c","tv","spread"])
        for x in best: w.writerow([int(x["time"]), x["open"], x["high"], x["low"], x["close"], int(x["tick_volume"]), int(x["spread"])])
    print(tfn, len(best), dt.datetime.utcfromtimestamp(int(best[0]["time"])), dt.datetime.utcfromtimestamp(int(best[-1]["time"])))
# ticks: last ~5 days
t1 = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3); t0 = t1 - dt.timedelta(days=7)
tk = mt5.copy_ticks_range(sym, t0, t1, mt5.COPY_TICKS_INFO)
if tk is not None and len(tk):
    import numpy as np
    sp = tk["ask"] - tk["bid"]; hrs = ((tk["time"] % 86400)//3600)
    print("ticks", len(tk), "spread mean %.3f med %.3f p90 %.3f" % (sp.mean(), np.median(sp), np.percentile(sp,90)))
    with open("data/gold_tick_spread_by_hour.csv","w") as f:
        f.write("server_hour,n,mean,median,p90\n")
        for h in range(24):
            s = sp[hrs==h]
            if len(s): f.write("%d,%d,%.3f,%.3f,%.3f\n" % (h, len(s), s.mean(), np.median(s), np.percentile(s,90)))
else: print("ticks none", mt5.last_error())
mt5.shutdown()
