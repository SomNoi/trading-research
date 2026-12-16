"""Weekly (ISO week) block bootstrap for the shared engine. Watch-only."""
import numpy as np, pandas as pd

def week_ids(t):
    t = pd.DatetimeIndex(pd.to_datetime(t, utc=True))
    iso = t.isocalendar()
    return (iso.year.astype(int) * 100 + iso.week.astype(int)).values

def _agg(net, wk, weeks):
    s = pd.Series(net).groupby(wk).sum().reindex(weeks, fill_value=0.0).values
    c = pd.Series(net).groupby(wk).size().reindex(weeks, fill_value=0).values
    pos = pd.Series(np.where(net > 0, net, 0.0)).groupby(wk).sum().reindex(weeks, fill_value=0.0).values
    neg = pd.Series(np.where(net < 0, -net, 0.0)).groupby(wk).sum().reindex(weeks, fill_value=0.0).values
    return s, c, pos, neg

def weekly_bootstrap(t, net, t_base=None, net_base=None, reps=2000, seed=20261217):
    """Resample ISO weeks with replacement. Returns CI of E and PF, one-sided p vs zero (share of reps mean<=0),
    and, if baseline trades given, p vs baseline (share of reps with E_treat <= E_base; weeks resampled jointly)."""
    net = np.asarray(net, float); wk = week_ids(t)
    weeks = np.unique(np.r_[wk, week_ids(t_base)]) if t_base is not None else np.unique(wk)
    s, c, pos, neg = _agg(net, wk, weeks)
    rng = np.random.default_rng(seed); W = len(weeks)
    idx = rng.integers(0, W, size=(reps, W))
    cnt = c[idx].sum(1); E = np.where(cnt > 0, s[idx].sum(1) / np.maximum(cnt, 1), np.nan)
    PF = np.where(neg[idx].sum(1) > 0, pos[idx].sum(1) / np.where(neg[idx].sum(1) > 0, neg[idx].sum(1), 1), np.inf)
    out = dict(weeks=int(W), reps=int(reps), E=round(float(net.mean()), 4),
               E_ci95=[round(float(np.nanquantile(E, .025)), 4), round(float(np.nanquantile(E, .975)), 4)],
               PF_ci95=[round(float(np.quantile(PF[np.isfinite(PF)], .025)), 3), round(float(np.quantile(PF[np.isfinite(PF)], .975)), 3)] if np.isfinite(PF).any() else None,
               p_vs_zero=round(float(np.nanmean(E <= 0)), 4))
    if t_base is not None:
        nb = np.asarray(net_base, float); sb, cb, _, _ = _agg(nb, week_ids(t_base), weeks)
        cntb = cb[idx].sum(1); Eb = np.where(cntb > 0, sb[idx].sum(1) / np.maximum(cntb, 1), np.nan)
        out["E_base"] = round(float(nb.mean()), 4)
        out["diff"] = round(float(net.mean() - nb.mean()), 4)
        out["diff_ci95"] = [round(float(np.nanquantile(E - Eb, .025)), 4), round(float(np.nanquantile(E - Eb, .975)), 4)]
        out["p_vs_base"] = round(float(np.nanmean(E <= Eb)), 4)
    return out
