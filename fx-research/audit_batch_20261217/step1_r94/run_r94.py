#!/usr/bin/env python3
"""Step 1: R94 PDH/PWH breakout replication on IC BID via fixed engine. Watch-only."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/engine")
import engine as E, bootstrap as B
OUT = "/workspace/fx-research/audit_batch_20261217/step1_r94"
SL, TP, H = 3.5, 5.25, 24
SEED = 20261217

def signals(df, arm):
    t = pd.DatetimeIndex(df.t)
    C = df.c.values
    pc = np.r_[np.nan, C[:-1]]
    day = t.strftime("%Y%m%d").astype(int).values
    iso = t.isocalendar(); wk = (iso.year.astype(int) * 100 + iso.week.astype(int)).values
    dh = pd.Series(df.h.values).groupby(day).max(); days = dh.index.values; pdh = dict(zip(days[1:], dh.values[:-1]))
    wh = pd.Series(df.h.values).groupby(wk).max(); wks = wh.index.values; pwh = dict(zip(wks[1:], wh.values[:-1]))
    PDH = np.array([pdh.get(d, np.nan) for d in day]); PWH = np.array([pwh.get(w, np.nan) for w in wk])
    bd = (C > PDH) & (pc <= PDH); bw = (C > PWH) & (pc <= PWH)
    brk = bd if arm == "PDH" else (bd | bw)
    wd = t.weekday.values
    sig = []; seen = set()
    for i in np.where(brk)[0]:
        if day[i] in seen: continue
        seen.add(day[i])
        if wd[i] in (0, 1): sig.append((i, "BOTH" if bd[i] and bw[i] else ("PDH" if bd[i] else "PWH")))
    S = pd.DataFrame(sig, columns=["i", "tag"])
    S = S[S.i + 1 + H <= len(df)].reset_index(drop=True)   # original drops trades without full horizon
    return S

def features(df):
    H_, L_, C = df.h.values, df.l.values, df.c.values
    pc = np.r_[np.nan, C[:-1]]; tr = np.nanmax([H_ - L_, abs(H_ - pc), abs(L_ - pc)], axis=0)
    atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean()
    apct = atr.rolling(2880, min_periods=2880).rank(pct=True).values
    trend = np.sign(C - np.r_[np.full(24, np.nan), C[:-24]])
    return apct, trend

def run_arm(df, S):
    return E.run(df, S.i.values, np.ones(len(S), int), SL, TP, H, lock=True, gap_fill=True)

def mr_primary(df, tr, draws=500):
    t = pd.DatetimeIndex(df.t); wd = t.weekday.values
    elig = np.isin(wd, [0, 1]) & (np.arange(len(df)) + 1 + H <= len(df))
    picks = E.matched_random(df, tr, draws=draws, seed=SEED, eligible=elig)
    return picks

def mr_secondary(df, tr, draws=500):
    rng = np.random.default_rng(SEED + 1)
    t = pd.DatetimeIndex(df.t); wd = t.weekday.values; hr = t.hour.values
    apct, trend = features(df)
    vt = np.digitize(np.nan_to_num(apct, nan=-1), [1/3, 2/3])
    elig = np.isin(wd, [0, 1]) & (np.arange(len(df)) + 1 + H <= len(df)) & ~np.isnan(apct)
    key = lambda idx: [(wd[k], hr[k], vt[k], trend[k]) for k in idx]
    pools = {}
    for k in np.where(elig)[0]: pools.setdefault((wd[k], hr[k], vt[k], trend[k]), []).append(k)
    pools = {k: np.array(v) for k, v in pools.items()}
    loose = {}
    for k in np.where(elig)[0]: loose.setdefault((wd[k], hr[k]), []).append(k)
    loose = {k: np.array(v) for k, v in loose.items()}
    tk = key(tr.i.values); fallback = 0
    out = []
    for d in range(draws):
        pick = np.empty(len(tr), int)
        for n, kk in enumerate(tk):
            p = pools.get(kk)
            if p is None or len(p) == 0:
                p = loose[(kk[0], kk[1])]; fallback += d == 0
            pick[n] = p[rng.integers(len(p))]
        out.append(pick)
    return out, fallback

def eval_picks(df, picks, cost):
    Es, ns, allt = [], [], []
    for p in picks:
        b = E.run(df, p, np.ones(len(p), int), SL, TP, H, lock=True, gap_fill=True)
        if len(b) == 0: continue
        Es.append(float((b.gross - cost).mean())); allt.append(b)
    return Es, pd.concat(allt)

def streak(net):
    m = c = 0
    for x in net:
        c = c + 1 if x <= 0 else 0; m = max(m, c)
    return m

def arm_report(df, tr, label, ndays_mt):
    res = dict(label=label)
    for cost in (0.25, 0.65, 0.28, 0.42):
        net = tr.gross.values - cost
        s = E.stats(net, np.full(len(net), SL))
        s["worst_losing_streak"] = streak(net)
        s["trades_per_montue_day"] = round(len(net) / ndays_mt, 3)
        res[f"c{cost}"] = s
    pp = mr_primary(df, tr)
    ps, fb = mr_secondary(df, tr)
    for nm, picks in (("primary_date_hour", pp), ("secondary_wd_hour_vol_trend", ps)):
        Es, pooled = eval_picks(df, picks, 0.25)
        res["mr_" + nm] = dict(draws=len(Es), E_mean=round(float(np.mean(Es)), 4), E_p05=round(float(np.quantile(Es, .05)), 4),
                               E_p95=round(float(np.quantile(Es, .95)), 4), n_mean=round(float(np.mean([len(x) for x in allt_dummy])) if False else np.nan, 1))
        bs = B.weekly_bootstrap(tr.t_entry.values, tr.gross.values - 0.25, pooled.t_entry.values, pooled.gross.values - 0.25)
        res["boot_" + nm] = bs
    res["secondary_fallback_trades"] = fb
    q = pd.DatetimeIndex(pd.to_datetime(tr.t_signal, utc=True)).tz_localize(None).to_period("Q")
    res["per_quarter_c0.25"] = {str(k): E.stats(tr.gross.values[q == k] - 0.25) for k in sorted(set(q))}
    m = pd.DatetimeIndex(pd.to_datetime(tr.t_signal, utc=True)).strftime("%Y-%m")
    res["per_month_c0.25"] = {str(k): E.stats(tr.gross.values[m == k] - 0.25) for k in sorted(set(m))}
    res["exit_mix"] = tr.exit_kind.value_counts().to_dict()
    res["tags"] = None
    return res

if __name__ == "__main__":
    ic = E.load_ic_m5()
    t = pd.DatetimeIndex(ic.t)
    days = pd.Series(t.strftime("%Y%m%d")).values
    mt_days = len(set(days[np.isin(t.weekday.values, [0, 1])]))
    R = dict(data=f"IC Markets BID XAUUSD M5 {t[0]:%Y-%m-%d}..{t[-1]:%Y-%m-%d}", bars=len(ic), montue_days=mt_days)
    ud = np.unique(days); cut = ud[int(len(ud) * 0.6)]; R["cut_day_60_40"] = str(cut)
    for arm in ("UNION", "PDH"):
        S = signals(ic, arm)
        tr = run_arm(ic, S)
        tagmap = dict(zip(S.i.values, S.tag.values))
        tr["tag"] = [tagmap[i] for i in tr.i.values]
        tr.to_csv(f"{OUT}/trades_{arm}_ic.csv", index=False)
        rep = arm_report(ic, tr, R["data"] + f"; arm {arm}", mt_days)
        rep["n_signals"] = len(S); rep["tag_counts"] = tr.tag.value_counts().to_dict()
        sd = pd.DatetimeIndex(pd.to_datetime(tr.t_signal, utc=True)).strftime("%Y%m%d").values
        rep["split_60_40"] = {k: {f"c{c}": E.stats(tr.gross.values[m] - c) for c in (0.25, 0.28, 0.42)} for k, m in (("IS", sd < cut), ("OOS", sd >= cut))}
        rep["by_tag_c0.25"] = {k: E.stats(tr.gross.values[tr.tag.values == k] - 0.25) for k in sorted(set(tr.tag))}
        R[arm] = rep
        json.dump(R, open(f"{OUT}/results_r94.json", "w"), indent=1, default=str)
        print(arm, "done", flush=True)
    print("written", flush=True)
