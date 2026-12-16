#!/usr/bin/env python3
"""Descriptive: original R94 logic (xau_m5_pdh_pwh_or_20261031/run.py trade(), no gap fill) on Dukascopy-like substitute and on IC BID;
compare with fixed-engine results. Not counted."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/engine")
import engine as E
OUT = "/workspace/fx-research/audit_batch_20261217/step1_r94"
sys.path.insert(0, OUT)
from run_r94 import signals
def orig_trade(df, i, h=24):
    O, Hh, L, C = df.o.values, df.h.values, df.l.values, df.c.values
    e = i + 1; en = O[e]; sl, tp = en - 3.5, en + 5.25
    for j in range(e, e + h):
        if L[j] <= sl: return -3.5
        if Hh[j] >= tp: return 5.25
    return C[e + h - 1] - en
def st(x):
    x = np.asarray(x, float)
    if len(x) == 0: return dict(n=0)
    g = x[x > 0].sum(); l = -x[x < 0].sum()
    return dict(n=len(x), PF=round(g / l, 3) if l > 0 else None, E=round(float(x.mean()), 3), t=round(float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), 2) if len(x) > 1 else None)
res = {}
dk = E.load_duka_m5(); ic = E.load_ic_m5()
for nm, df in (("DUKA_like_substitute", dk), ("IC_BID", ic)):
    S = signals(df, "UNION")
    t = pd.DatetimeIndex(df.t)
    day = t.strftime("%Y%m%d").astype(int).values
    ud = np.unique(day); cut = ud[int(len(ud) * 0.6)]
    p = np.array([orig_trade(df, i) for i in S.i.values]); sd = day[S.i.values]
    tt = t[S.i.values]
    r = dict(range=f"{t[0]:%Y-%m-%d}..{t[-1]:%Y-%m-%d}", cut_day=int(cut), n_signals=len(S))
    for c in (0.28, 0.25, 0.42, 0.65):
        r[f"full_c{c}"] = st(p - c); r[f"IS_c{c}"] = st(p[sd < cut] - c); r[f"OOS_c{c}"] = st(p[sd >= cut] - c)
    m = (tt >= pd.Timestamp("2025-05-14", tz="UTC"))
    r["overlap_2025-05-14..end_c0.28"] = st(p[m] - 0.28); r["overlap_2025-05-14..end_c0.25"] = st(p[m] - 0.25)
    # engine trades gross vs original gross
    tr = E.run(df, S.i.values, np.ones(len(S), int), 3.5, 5.25, 24, lock=True)
    r["engine_n"] = len(tr); r["engine_gross_sum"] = round(float(tr.gross.sum()), 2); r["orig_gross_sum"] = round(float(p.sum()), 2)
    res[nm] = r
json.dump(res, open(f"{OUT}/compare_original.json", "w"), indent=1)
print(json.dumps(res, indent=1))
