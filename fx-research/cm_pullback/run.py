import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/cm_pullback_20261216")
from engine import *
hb = Heartbeat("cm_pullback")
COSTS = {"c065": 0.65, "c025": 0.25, "c0375": 0.375, "c0975": 0.975}
ARMS = {"X5": ("usd", 5), "X8": ("usd", 8), "X10": ("usd", 10), "XATR2": ("atr", 2.0)}
TOUCH = ["all", "first", "later"]; TEX = [6, 12, 24]
HO_START = pd.Timestamp("2025-10-10", tz="UTC"); END = pd.Timestamp("2026-10-10", tz="UTC")

def prep(df):
    T, line, green, valid, atr = touches(df)
    T["t"] = df["t"].to_numpy()[T["i"]]
    fav, adv, cl, e = paths(df, T["i"].to_numpy(), T["side"].to_numpy())
    T["entry"] = e; T["year"] = pd.DatetimeIndex(T["t"]).year
    days = pd.DatetimeIndex(df["t"]).normalize()
    return T, fav, adv, cl, days

def armmask(T, a):
    k, v = ARMS[a]; return (T.maxdist >= (v * T.atr if k == "atr" else v)).to_numpy()
def touchmask(T, g):
    return np.ones(len(T), bool) if g == "all" else ((T.touch == 1) if g == "first" else (T.touch >= 2)).to_numpy()

def levels(T, fav, adv, m):
    ref = m & armmask(T, "X8")
    mae = adv[ref, :12].max(1) / T.atr.to_numpy()[ref]; mfe = fav[ref, :12].max(1) / T.atr.to_numpy()[ref]
    return [round(float(np.quantile(mae, q)), 3) for q in (.5, .65, .8)], [round(float(np.quantile(mfe, q)), 3) for q in (.4, .5, .6)]

def run_cell(T, fav, adv, cl, m, slk, tpk, tex):
    idx = np.where(m)[0]
    if len(idx) == 0: return idx, np.array([]), np.array([])
    at = T.atr.to_numpy()[idx]
    g, ex = sim(fav[idx], adv[idx], cl[idx], slk*at, tpk*at, tex)
    keep = nonoverlap(T.entry.to_numpy()[idx], ex)
    return idx[keep], g[keep], (slk*at)[keep]

def ndays(days, lo, hi):
    return int(((days >= lo) & (days < hi)).unique().sum()) if False else int(pd.Series(days[(days >= lo) & (days < hi)]).nunique())

fx("progress", "R253 loading Dukascopy M5", task="cm_pullback", pct=5)
duka = load_duka()
T, fav, adv, cl, days = prep(duka)
tt = pd.DatetimeIndex(T.t)
print("touches", len(T), "range", duka.t.iloc[0], duka.t.iloc[-1])

# ---------- descriptive MFE/MAE (full history, all arms/touch groups) ----------
rows = []
for a in ARMS:
    for g in TOUCH:
        for per, pm in [("ALL", np.ones(len(T), bool))] + [(str(y), (T.year == y).to_numpy()) for y in sorted(T.year.unique())]:
            m = armmask(T, a) & touchmask(T, g) & pm
            if m.sum() < 5: continue
            r = dict(arm=a, touch=g, period=per, n=int(m.sum()))
            for hz in (6, 12, 24):
                F = fav[m, :hz].max(1); A = adv[m, :hz].max(1); at = T.atr.to_numpy()[m]
                r.update({f"MFE{hz}_med": round(float(np.median(F)), 2), f"MAE{hz}_med": round(float(np.median(A)), 2),
                          f"MFE{hz}_p75": round(float(np.quantile(F, .75)), 2), f"MAE{hz}_p75": round(float(np.quantile(A, .75)), 2),
                          f"MFE{hz}_atr_med": round(float(np.median(F/at)), 2), f"MAE{hz}_atr_med": round(float(np.median(A/at)), 2),
                          f"MFEgtMAE{hz}_pct": round(float((F > A).mean()*100), 1), f"close{hz}_mean": round(float(cl[m, hz-1].mean()), 3)})
            rows.append(r)
pd.DataFrame(rows).to_csv(f"{D}/mfe_mae.csv", index=False)
fx("progress", "R253 MFE/MAE done; walk-forward", task="cm_pullback", pct=25)

# ---------- walk-forward ----------
folds = [(2021, pd.Timestamp("2021-01-01", tz="UTC"), pd.Timestamp("2022-01-01", tz="UTC")),
         (2022, pd.Timestamp("2022-01-01", tz="UTC"), pd.Timestamp("2023-01-01", tz="UTC")),
         (2023, pd.Timestamp("2023-01-01", tz="UTC"), pd.Timestamp("2024-01-01", tz="UTC")),
         (2024, pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2025-01-01", tz="UTC")),
         (2025, pd.Timestamp("2025-01-01", tz="UTC"), HO_START)]
START = pd.Timestamp("2019-01-01", tz="UTC")
def grid_eval(ism, slq, tpq, lo, hi):
    out = []
    d_is = ndays(days, lo, hi)
    for a in ARMS:
        for g in TOUCH:
            base = ism & armmask(T, a) & touchmask(T, g)
            for si, slk in enumerate(slq):
                for ti, tpk in enumerate(tpq):
                    for tex in TEX:
                        idx, gr, R = run_cell(T, fav, adv, cl, base, slk, tpk, tex)
                        st = stats(gr - 0.65, R, d_is)
                        out.append(dict(arm=a, touch=g, SLq=["q50","q65","q80"][si], TPq=["q40","q50","q60"][ti], SLk=slk, TPk=tpk, T=tex, **{f"IS_{k}": v for k, v in st.items()}))
                        hb.tick("R253 grid running")
    return pd.DataFrame(out)

def pick(G):
    G = G[G.IS_n >= 200]
    return G.sort_values("IS_t", ascending=False).iloc[0]

wf_rows = []; oos_trades = []; allcells = []
for y, lo, hi in folds:
    ism = (tt >= START) & (tt < lo)
    slq, tpq = levels(T, fav, adv, ism)
    G = grid_eval(ism, slq, tpq, START, lo); G["fold"] = y
    # also OOS for every cell (for counting / transparency, not for selection)
    om = (tt >= lo) & (tt < hi); d_o = ndays(days, lo, hi)
    oo = []
    for _, c in G.iterrows():
        idx, gr, R = run_cell(T, fav, adv, cl, om & armmask(T, c.arm) & touchmask(T, c.touch), c.SLk, c.TPk, int(c["T"]))
        st = stats(gr - 0.25, R, d_o); oo.append({f"OOS025_{k}": v for k, v in st.items()})
    G = pd.concat([G.reset_index(drop=True), pd.DataFrame(oo)], axis=1); allcells.append(G)
    b = pick(G)
    idx, gr, R = run_cell(T, fav, adv, cl, om & armmask(T, b.arm) & touchmask(T, b.touch), b.SLk, b.TPk, int(b["T"]))
    tr = T.iloc[idx][["t","side","touch","maxdist","atr"]].copy(); tr["gross"] = gr; tr["R"] = R; tr["fold"] = y; oos_trades.append(tr)
    r = dict(fold=y, arm=b.arm, touch=b.touch, SLk=b.SLk, TPk=b.TPk, T=int(b["T"]), IS_n=b.IS_n, IS_E065=b.IS_E, IS_t065=b.IS_t)
    for ck, cv in COSTS.items():
        st = stats(gr - cv, R, d_o); r.update({f"{ck}_{k}": v for k, v in st.items()})
    wf_rows.append(r); print("fold", y, b.arm, b.touch, b.SLk, b.TPk, int(b["T"]), "IS t", b.IS_t, "OOS E025", r["c025_E"], "n", r["c025_n"])
    fx("progress", f"R253 WF fold {y} done", task="cm_pullback", pct=25 + 10*(y-2020))
WF = pd.DataFrame(wf_rows); WF.to_csv(f"{D}/wf_folds.csv", index=False)
pd.concat(allcells).to_csv(f"{D}/wf_all_cells.csv", index=False)
OT = pd.concat(oos_trades); OT.to_csv(f"{D}/wf_oos_trades.csv", index=False)
d_wf = ndays(days, pd.Timestamp("2021-01-01", tz="UTC"), HO_START)
comb = {ck: stats(OT.gross.to_numpy() - cv, OT.R.to_numpy(), d_wf) for ck, cv in COSTS.items()}

# ---------- final selection on full pre-holdout, holdout once ----------
ism = (tt >= START) & (tt < HO_START)
slq, tpq = levels(T, fav, adv, ism)
GF = grid_eval(ism, slq, tpq, START, HO_START); GF.to_csv(f"{D}/final_is_grid.csv", index=False)
b = pick(GF)
cellm = armmask(T, b.arm) & touchmask(T, b.touch)
idx_pre, gr_pre, R_pre = run_cell(T, fav, adv, cl, ism & cellm, b.SLk, b.TPk, int(b["T"]))
pre025 = stats(gr_pre - 0.25, R_pre, ndays(days, START, HO_START))
hom = (tt >= HO_START) & (tt < END)
idx_ho, gr_ho, R_ho = run_cell(T, fav, adv, cl, hom & cellm, b.SLk, b.TPk, int(b["T"]))
d_ho = ndays(days, HO_START, END)
ho = {ck: stats(gr_ho - cv, R_ho, d_ho) for ck, cv in COSTS.items()}
final = dict(arm=b.arm, touch=b.touch, SLk=b.SLk, TPk=b.TPk, T=int(b["T"]), SLq=b.SLq, TPq=b.TPq, slq=slq, tpq=tpq,
             atr_med_pre=round(float(T.atr[ism].median()), 2), atr_med_ho=round(float(T.atr[hom].median()), 2))
print("FINAL", final); print("pre025", pre025); print("HO", ho["c025"])

# ---------- IC broker-like check (same params) ----------
ic = load_ic(); Ti, fi, ai, ci, di = prep(ic)
mi = armmask(Ti, b.arm) & touchmask(Ti, b.touch)
idx_ic, gr_ic, R_ic = run_cell(Ti, fi, ai, ci, mi, b.SLk, b.TPk, int(b["T"]))
d_ic = int(pd.Series(di).nunique())
icr = {ck: stats(gr_ic - cv, R_ic, d_ic) for ck, cv in COSTS.items()}
ti = pd.DatetimeIndex(Ti.t.to_numpy()[idx_ic])
ic_ho = stats(gr_ic[ti >= HO_START] - 0.25, R_ic[ti >= HO_START], ndays(di, HO_START, END))

# ---------- breakdowns for the final cell (pre-holdout + holdout, $0.25) ----------
idx_all = np.r_[idx_pre, idx_ho]; gr_all = np.r_[gr_pre, gr_ho]; R_all = np.r_[R_pre, R_ho]
B = T.iloc[idx_all][["t","side","touch","maxdist","atr","bsf"]].copy(); B["gross"] = gr_all; B["R"] = R_all; B["net025"] = gr_all - 0.25
B["t"] = pd.to_datetime(B.t, utc=True); B["year"] = B.t.dt.year; B["hour_utc"] = B.t.dt.hour; B["hour_ict"] = (B.t.dt.hour + 7) % 24
B["session_utc"] = pd.cut(B.hour_utc, [-1, 6, 11, 15, 20, 23], labels=["Asia00-07", "London07-12", "LdnNY12-16", "NYlate16-21", "Roll21-24"])
B["touchgrp"] = np.where(B.touch == 1, "1st", np.where(B.touch == 2, "2nd", "3rd+"))
B["sidename"] = np.where(B.side > 0, "BUY", "SELL")
B.to_csv(f"{D}/final_trades.csv", index=False)
def bd(col):
    o = []
    for k, s in B.groupby(col, observed=True):
        st = stats(s.net025.to_numpy(), s.R.to_numpy()); o.append(dict(group=col, key=str(k), **st))
    return o
br = []
for col in ["year", "sidename", "touchgrp", "session_utc", "hour_utc", "hour_ict"]: br += bd(col)
pd.DataFrame(br).to_csv(f"{D}/final_breakdowns.csv", index=False)
# arm comparison with the final exits (full history, each touch group) - descriptive
ac = []
for a in ARMS:
    for g in TOUCH:
        for nm, pm in [("pre", ism), ("ho", hom)]:
            ix, gg, RR = run_cell(T, fav, adv, cl, pm & armmask(T, a) & touchmask(T, g), b.SLk, b.TPk, int(b["T"]))
            ac.append(dict(arm=a, touch=g, period=nm, **stats(gg - 0.25, RR)))
pd.DataFrame(ac).to_csv(f"{D}/arm_touch_compare.csv", index=False)

# ---------- random-in-context baseline: every 3rd non-flip coloured bar, trend direction, same exit ----------
c_ = duka.c.to_numpy(); line = pd.Series(c_).rolling(30).mean().to_numpy(); prev = np.r_[np.nan, np.nan, line[:-2]]
grn = line >= prev; ok = ~np.isnan(prev); flip = np.r_[True, grn[1:] != grn[:-1]]
pr = pd.Series(c_).diff().abs().to_numpy(); tr_ = np.maximum(duka.h - duka.l, pr); atr_all = pd.Series(np.nan_to_num(tr_)).ewm(alpha=1/14, adjust=False).mean().to_numpy()
cand = np.where(ok & ~flip & (np.arange(len(c_)) + H < len(c_)))[0][::3]
sd = np.where(grn[cand], 1, -1)
fR, aR, cR, eR = paths(duka, cand, sd)
gR, _ = sim(fR, aR, cR, b.SLk*atr_all[cand], b.TPk*atr_all[cand], int(b["T"]))
tR = pd.DatetimeIndex(duka.t.to_numpy()[cand])
base = {nm: stats(gR[m] - 0.25) for nm, m in [("pre", tR < HO_START), ("ho", tR >= HO_START)]}

json.dump(dict(final=final, pre025=pre025, holdout=ho, wf_combined=comb, wf_days=d_wf, ic=icr, ic_holdout025=ic_ho, ic_range=[str(ic.t.iloc[0]), str(ic.t.iloc[-1])],
               random_ctx=base, n_touches=len(T)), open(f"{D}/summary.json", "w"), indent=1, default=str)
fx("progress", "R253 engine done", task="cm_pullback", pct=85)
print(json.dumps(dict(comb=comb, ic=icr["c025"], ic_ho=ic_ho, base=base), default=str))
