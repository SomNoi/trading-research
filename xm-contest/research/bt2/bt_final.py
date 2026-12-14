"""Final check of the chosen variant using the LIVE module src/xmc/pbfade.py (parity), incl. the live min-lot risk skip (SL > $11 -> skip)
and an SL-capped alternative. Same simulator rules as bt.py."""
import sys, csv, json, datetime as dt, math
sys.path.insert(0, "/workspace/xm-contest/src")
from xmc import pbfade
rows = list(csv.DictReader(open("/workspace/xm-contest/data/gold_M5.csv")))
bars = [dict(t=int(r["t"]), o=float(r["o"]), h=float(r["h"]), l=float(r["l"]), c=float(r["c"])) for r in rows]
SPREAD, SLIP = 0.55, 0.10; COST = SPREAD + SLIP
OOS_T = int(dt.datetime(2026, 9, 1, tzinfo=dt.timezone.utc).timestamp())
sigs = pbfade.all_signals(bars); N = len(bars)
def sim(max_sl=None, cap=None):
    out = []; i = 0
    while i < N - 2:
        s = sigs[i]
        if not s or bars[i + 1]["t"] - bars[i]["t"] > 600: i += 1; continue
        sl_d, tp_d = s["sl_dist"], s["tp_dist"]
        if cap and sl_d > cap: sl_d, tp_d = cap, cap * 1.5
        if max_sl and sl_d > max_sl: i += 1; continue
        d = 1 if s["side"] == "BUY" else -1; e = bars[i + 1]["o"]; sl = e - d * sl_d; tp = e + d * tp_d; j = i + 1
        while True:
            b = bars[j]
            if d > 0:
                if b["l"] <= sl: px = min(sl, b["o"]) if j > i + 1 else sl; break
                if b["h"] >= tp: px = tp; break
            else:
                if b["h"] + SPREAD >= sl: px = max(sl, b["o"] + SPREAD) if j > i + 1 else sl; break   # shorts stop on ASK
                if b["l"] <= tp: px = tp; break
            if j - i >= pbfade.HOLD_BARS or j >= N - 1 or bars[j + 1]["t"] - b["t"] > 600: px = b["c"]; break
            j += 1
        out.append((bars[i + 1]["t"], d * (px - e) - COST, sl_d)); i = j + 1
    return out
def st(tr):
    p = [x[1] for x in tr]; n = len(p)
    if not n: return {}
    eq = 0; pk = 0; dd = 0
    for v in p: eq += v; pk = max(pk, eq); dd = max(dd, pk - eq)
    m = sum(p) / n; sd = (sum((v - m) ** 2 for v in p) / (n - 1)) ** .5
    gw = sum(v for v in p if v > 0); gl = -sum(v for v in p if v < 0)
    return dict(n=n, win=round(100 * sum(v > 0 for v in p) / n, 1), pf=round(gw / gl, 3), exp=round(m, 3), net=round(sum(p), 1), maxdd=round(dd, 1),
                t=round(m / (sd / math.sqrt(n)), 2), avg_sl=round(sum(x[2] for x in tr) / n, 2))
res = {}
for label, kw in (("raw", {}), ("live_skip_sl_gt_11", dict(max_sl=11.0)), ("sl_cap_10", dict(cap=10.0))):
    tr = sim(**kw); a = [x for x in tr if x[0] < OOS_T]; b = [x for x in tr if x[0] >= OOS_T]
    days = len(set(x[0] // 86400 for x in tr))
    res[label] = dict(ALL=st(tr), IS=st(a), OOS=st(b), trades_per_active_hour=round(len(tr) / days / 12, 2), days=days)
    print(label, json.dumps(res[label]))
res["meta"] = dict(bars=N, first=dt.datetime.fromtimestamp(bars[0]["t"], dt.timezone.utc).isoformat(), last=dt.datetime.fromtimestamp(bars[-1]["t"], dt.timezone.utc).isoformat(),
                   cost_per_trade_usd_at_001=COST, oos_start="2026-09-01 (server time)")
json.dump(res, open("/workspace/xm-contest/research/bt2/final_tpf.json", "w"), indent=1)
