#!/usr/bin/env python3
"""R253 CM pullback headline rerun: BEFORE (original engine) vs AFTER (fixed engine: purge, gap fills, shared engine, matched random, weekly bootstrap).
Development data only. Not new trials (same 324-cell grid, same selection rule)."""
import sys, json, importlib.util, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/engine")
import engine as E, bootstrap as B
OUT = "/workspace/fx-research/audit_batch_20261217/step0_engine"
def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
cm = load_mod("cm_engine", "/workspace/fx-research/cm_pullback_20261216/engine.py")
COSTS = [0.25, 0.65, 0.28]
ARMS = {"X5": ("usd", 5), "X8": ("usd", 8), "X10": ("usd", 10), "XATR2": ("atr", 2.0)}
TOUCH = ["all", "first", "later"]; TEX = [6, 12, 24]
HO_START = pd.Timestamp("2025-10-10", tz="UTC"); END = pd.Timestamp("2026-10-10", tz="UTC"); START = pd.Timestamp("2019-01-01", tz="UTC")
MAXHOLD = 24

def prep(df):
    T, line, green, valid, atr = cm.touches(df)
    T["t"] = df["t"].to_numpy()[T["i"]]
    fav, adv, cl, e = cm.paths(df, T["i"].to_numpy(), T["side"].to_numpy())
    T["entry"] = e
    return T, fav, adv, cl
def armmask(T, a):
    k, v = ARMS[a]; return (T.maxdist >= (v * T.atr if k == "atr" else v)).to_numpy()
def touchmask(T, g):
    return np.ones(len(T), bool) if g == "all" else ((T.touch == 1) if g == "first" else (T.touch >= 2)).to_numpy()

def levels(T, fav, adv, m):
    ref = m & armmask(T, "X8")
    mae = adv[ref, :12].max(1) / T.atr.to_numpy()[ref]; mfe = fav[ref, :12].max(1) / T.atr.to_numpy()[ref]
    return [round(float(np.quantile(mae, q)), 3) for q in (.5, .65, .8)], [round(float(np.quantile(mfe, q)), 3) for q in (.4, .5, .6)]

def cell_before(df, T, fav, adv, cl, m, slk, tpk, tex):
    idx = np.where(m)[0]
    if len(idx) == 0: return pd.DataFrame()
    at = T.atr.to_numpy()[idx]
    g, ex = cm.sim(fav[idx], adv[idx], cl[idx], slk * at, tpk * at, tex)
    keep = cm.nonoverlap(T.entry.to_numpy()[idx], ex)
    ii = idx[keep]
    return pd.DataFrame(dict(i=T.i.to_numpy()[ii], side=T.side.to_numpy()[ii], entry=T.entry.to_numpy()[ii], exit_bar=T.entry.to_numpy()[ii] + ex[keep],
                             gross=g[keep], R=(slk * at)[keep], TP=(tpk * at)[keep], hold=tex, t_signal=T.t.to_numpy()[ii],
                             t_entry=df.t.to_numpy()[T.entry.to_numpy()[ii]]))

def cell_after(df, T, m, slk, tpk, tex):
    idx = np.where(m)[0]
    if len(idx) == 0: return pd.DataFrame()
    at = T.atr.to_numpy()[idx]
    return E.run(df, T.i.to_numpy()[idx], T.side.to_numpy()[idx], slk * at, tpk * at, tex, lock=True, gap_fill=True)

def run_mode(df, mode, purge):
    T, fav, adv, cl = prep(df)
    tt = pd.DatetimeIndex(T.t)
    folds = [(2021, pd.Timestamp("2021-01-01", tz="UTC"), pd.Timestamp("2022-01-01", tz="UTC")),
             (2022, pd.Timestamp("2022-01-01", tz="UTC"), pd.Timestamp("2023-01-01", tz="UTC")),
             (2023, pd.Timestamp("2023-01-01", tz="UTC"), pd.Timestamp("2024-01-01", tz="UTC")),
             (2024, pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2025-01-01", tz="UTC")),
             (2025, pd.Timestamp("2025-01-01", tz="UTC"), HO_START)]
    def cell(m, slk, tpk, tex):
        return cell_before(df, T, fav, adv, cl, m, slk, tpk, tex) if mode == "before" else cell_after(df, T, m, slk, tpk, tex)
    def is_mask(lo):
        m = (tt >= START) & (tt < lo)
        if purge:
            ci = E.first_bar_at_or_after(df.t, lo)
            m = m & E.purge_mask(T.i.to_numpy(), ci, MAXHOLD)
        return np.asarray(m)
    def grid(ism):
        slq, tpq = levels(T, fav, adv, ism); rows = []
        for a in ARMS:
            for g in TOUCH:
                base = ism & armmask(T, a) & touchmask(T, g)
                for slk in slq:
                    for tpk in tpq:
                        for tex in TEX:
                            tr = cell(base, slk, tpk, tex)
                            st = E.stats(tr.gross.values - 0.65) if len(tr) else dict(n=0)
                            rows.append(dict(arm=a, touch=g, SLk=slk, TPk=tpk, T=tex, IS_n=st["n"], IS_t=st.get("t", np.nan)))
        return pd.DataFrame(rows), slq, tpq
    def pick(G):
        G = G[G.IS_n >= 200]; return G.sort_values("IS_t", ascending=False).iloc[0]
    oos = []; fold_info = []; purged_counts = []
    for y, lo, hi in folds:
        ism_np = np.asarray((tt >= START) & (tt < lo)); ism = is_mask(lo)
        ci = E.first_bar_at_or_after(df.t, lo)
        cross = ism_np & ~(T.i.to_numpy() + T.entry.to_numpy() * 0 + MAXHOLD < ci)
        purged_counts.append(dict(fold=y, IS_signals=int(ism_np.sum()), purged_maxhold24=int(cross.sum())))
        G, _, _ = grid(ism); b = pick(G)
        om = np.asarray((tt >= lo) & (tt < hi))
        tr = cell(om & armmask(T, b.arm) & touchmask(T, b.touch), b.SLk, b.TPk, int(b["T"]))
        tr = tr.copy(); tr["fold"] = y; oos.append(tr)
        fold_info.append(dict(fold=y, arm=b.arm, touch=b.touch, SLk=b.SLk, TPk=b.TPk, T=int(b["T"]), IS_n=int(b.IS_n), n_oos=len(tr),
                              E025=round(float((tr.gross - 0.25).mean()), 3) if len(tr) else None))
        print(mode, purge, "fold", y, fold_info[-1], flush=True)
    OT = pd.concat(oos)
    # final selection on full pre-holdout (old design), old holdout window evaluated (development data now)
    ism = is_mask(HO_START); G, slq, tpq = grid(ism); b = pick(G)
    cellm = armmask(T, b.arm) & touchmask(T, b.touch)
    hom = np.asarray((tt >= HO_START) & (tt < END))
    HO = cell(hom & cellm, b.SLk, b.TPk, int(b["T"]))
    final = dict(arm=b.arm, touch=b.touch, SLk=float(b.SLk), TPk=float(b.TPk), T=int(b["T"]))
    return dict(OT=OT, HO=HO, folds=fold_info, final=final, purged=purged_counts, T=T)

def summarize(df, trades, label, mr=True):
    r = dict(label=label)
    for c in COSTS: r[f"c{c}"] = E.stats(trades.gross.values - c, trades.R.values)
    if mr and len(trades) > 5:
        picks = E.matched_random(df, trades, draws=200)
        Es, allb = [], []
        for p in picks:
            bb = E.run(df, p, trades.side.values, trades.R.values, trades.TP.values, trades.hold.values, lock=True)
            if len(bb): Es.append(float((bb.gross - 0.25).mean())); allb.append(bb)
        pooled = pd.concat(allb)
        r["matched_random_c0.25"] = dict(draws=len(Es), E_mean=round(float(np.mean(Es)), 4), E_p05=round(float(np.quantile(Es, .05)), 4),
                                         E_p95=round(float(np.quantile(Es, .95)), 4), n_mean=round(float(np.mean([len(x) for x in allb])), 1))
        r["bootstrap_c0.25"] = B.weekly_bootstrap(trades.t_entry.values, trades.gross.values - 0.25, pooled.t_entry.values, pooled.gross.values - 0.25)
    by_year = {}
    yy = pd.DatetimeIndex(pd.to_datetime(trades.t_signal, utc=True)).year
    for y in sorted(set(yy)):
        by_year[int(y)] = E.stats(trades.gross.values[yy == y] - 0.25)
    r["per_fold_year_c0.25"] = by_year
    return r

if __name__ == "__main__":
    dk = E.load_duka_m5(); ic = E.load_ic_m5()
    RES = {}
    runs = {}
    for mode, purge in (("before", False), ("after", True)):
        runs[mode] = run_mode(dk, mode, purge)
    for mode in runs:
        X = runs[mode]
        RES[f"{mode}|WF_OOS_2021..2025-10-09"] = summarize(dk, X["OT"], "Dukascopy-like M5 (substitute) walk-forward OOS 2021-01..2025-10-09")
        RES[f"{mode}|old_holdout_2025-10-10..2026-10-09"] = summarize(dk, X["HO"], "Dukascopy-like M5 (substitute) old holdout window (now DEVELOPMENT)")
        RES[f"{mode}|folds"] = X["folds"]; RES[f"{mode}|final_cell"] = X["final"]; RES[f"{mode}|purge"] = X["purged"]
        # IC check with the final cell
        f = X["final"]; Ti = prep(ic)[0]
        mi = armmask(Ti, f["arm"]) & touchmask(Ti, f["touch"])
        tri = cell_before(ic, Ti, *prep(ic)[1:], mi, f["SLk"], f["TPk"], f["T"]) if mode == "before" else cell_after(ic, Ti, mi, f["SLk"], f["TPk"], f["T"])
        RES[f"{mode}|IC_BID"] = summarize(ic, tri, f"IC Markets BID XAUUSD M5 {ic.t.iloc[0]:%Y-%m-%d}..{ic.t.iloc[-1]:%Y-%m-%d}, final cell")
        print(mode, "summaries done", flush=True)
    json.dump(RES, open(f"{OUT}/sanity_r253.json", "w"), indent=1, default=str)
    print("written", flush=True)
