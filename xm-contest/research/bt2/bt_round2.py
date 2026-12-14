"""Round 2: H1-trend-filtered versions (trend = sign(close - EMA252 on M5 ~ EMA21 on H1)), wider SL/TP. Imports round-1 machinery."""
import sys, json, numpy as np
sys.argv = ["x"]
exec(open("/workspace/xm-contest/research/bt2/bt.py").read().split("grid = [")[0])
trend = np.sign(c - ema(c, 252))
fam2 = {}
for name in ("MOM_body1.0", "DON12", "DON24", "RUN3", "EMA21_55_PB", "BB_FADE", "FADE_body1.0"):
    sv = fam[name]; fam2[name + "+H1trend"] = np.where(sv == trend, sv, 0).astype(int)
grid2 = [(1.5, 2.0, 12), (2.0, 3.0, 12), (2.0, 2.0, 24), (1.0, 1.5, 12)]
res = []
for name, sv in fam2.items():
    for slm, tpm, hold in grid2:
        tr_ = sim(sv, slm, tpm, hold); a, b = split(tr_)
        days = len(set((x[0] // 86400) for x in tr_)) or 1
        res.append(dict(name=name, sl=slm, tp=tpm, hold=hold, tph=round(len(tr_) / days / 12, 2), IS=stats(a), OOS=stats(b),
                        gross_all=round(float(np.mean([x[1] for x in tr_])) + COST, 3)))
json.dump(res, open("/workspace/xm-contest/research/bt2/results_m5_round2.json", "w"), indent=0, default=float)
res.sort(key=lambda r: -r["IS"].get("exp", -9))
print("variants", len(res))
for r in res: print(r["name"], r["sl"], r["tp"], r["hold"], "tph", r["tph"], "gross", r["gross_all"], "| IS", r["IS"]["n"], r["IS"]["exp"], r["IS"]["pf"], "| OOS", r["OOS"]["n"], r["OOS"]["exp"], r["OOS"]["pf"], r["OOS"]["t"])
