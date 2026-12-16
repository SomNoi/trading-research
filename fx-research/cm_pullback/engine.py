"""R253 CM trend-colour pullback engine (watch-only research). Signal logic = /workspace/cm-touch/signal.py (ported to arrays, verified equal)."""
import sys, json, time, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/scripts"); sys.path.insert(0, "/workspace/cm-touch")
from fleet import fx, Heartbeat
D = "/workspace/fx-research/cm_pullback_20261216"
H = 24

def load_duka():
    d = pd.read_csv("/workspace/fx-research/data/from_parquet_m1/XAUUSD_M5.csv")
    d["t"] = pd.to_datetime(d["time_utc"], utc=True)
    return d.rename(columns={"open":"o","high":"h","low":"l","close":"c"})[["t","o","h","l","c"]].reset_index(drop=True)

def load_ic():
    d = pd.read_csv("/workspace/fx-research/data/ic-mt5-2026-10-10/csv/XAUUSD_M5.csv")
    lab = pd.to_datetime(d["time_utc"].str.replace("Z","")) + pd.Timedelta(hours=3)   # server time (naive)
    ny = (lab - pd.Timedelta(hours=7)).dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward")
    d["t"] = ny.dt.tz_convert("UTC")
    return d.rename(columns={"open":"o","high":"h","low":"l","close":"c"})[["t","o","h","l","c"]].reset_index(drop=True)

def touches(df):
    c = df["c"].to_numpy(); h = df["h"].to_numpy(); l = df["l"].to_numpy()
    line = pd.Series(c).rolling(30).mean().to_numpy()
    prev = np.r_[np.full(2, np.nan), line[:-2]]
    green = line >= prev; valid = ~np.isnan(prev)
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.c_[h-l, np.abs(h-pc), np.abs(l-pc)], axis=1)
    atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().to_numpy()
    out = []; col = None; tc = 0; md = 0.0; bsf = 0
    for i in range(len(c)):
        if not valid[i] or np.isnan(line[i]): continue
        g = bool(green[i])
        if col != g:
            col = g; tc = 0; md = 0.0; bsf = 0; continue
        bsf += 1; L = line[i]
        tt = (l[i] <= L and c[i] > L) if g else (h[i] >= L and c[i] < L)
        if tt:
            tc += 1
            out.append((i, 1 if g else -1, tc, md, atr[i], L, bsf))
            md = 0.0
        else:
            dd = (c[i]-L) if g else (L-c[i])
            if dd > md: md = dd
    T = pd.DataFrame(out, columns=["i","side","touch","maxdist","atr","line","bsf"])
    T = T[T["i"] + H < len(c)].reset_index(drop=True)
    return T, line, green, valid, atr

def paths(df, idx, side):
    """favourable/adverse excursion paths and close path relative to entry open, entry = idx+1, H bars"""
    o = df["o"].to_numpy(); h = df["h"].to_numpy(); l = df["l"].to_numpy(); c = df["c"].to_numpy()
    e = idx + 1; E = o[e]
    J = e[:, None] + np.arange(H)[None, :]
    s = side[:, None]
    fav = np.where(s > 0, h[J] - E[:, None], E[:, None] - l[J])
    adv = np.where(s > 0, E[:, None] - l[J], h[J] - E[:, None])
    cl = (c[J] - E[:, None]) * s
    return fav, adv, cl, e

def sim(fav, adv, cl, sl, tp, T):
    """per-trade gross $ and exit bar offset (0-based). SL first if same bar."""
    hs = adv[:, :T] >= sl[:, None]; ht = fav[:, :T] >= tp[:, None]
    fs = np.where(hs.any(1), hs.argmax(1), 10**6); ft = np.where(ht.any(1), ht.argmax(1), 10**6)
    g = cl[:, T-1].copy(); ex = np.full(len(g), T-1)
    m_s = (fs <= ft) & (fs < 10**6); m_t = (ft < fs)
    g[m_s] = -sl[m_s]; ex[m_s] = fs[m_s]
    g[m_t] = tp[m_t]; ex[m_t] = ft[m_t]
    return g, ex

def nonoverlap(entry, ex):
    keep = np.zeros(len(entry), bool); free = -1
    for k in range(len(entry)):
        if entry[k] > free:
            keep[k] = True; free = entry[k] + ex[k]
    return keep

def stats(net, R=None, days=None, t=None):
    n = len(net)
    if n == 0: return dict(n=0)
    w = net[net > 0].sum(); ls = -net[net < 0].sum()
    sd = net.std(ddof=1) if n > 1 else np.nan
    cum = np.cumsum(net); dd = (np.maximum.accumulate(np.r_[0, cum])[1:] - cum).max()
    lose = (net <= 0).astype(int); mcl = 0; cur = 0
    for x in lose:
        cur = cur + 1 if x else 0; mcl = max(mcl, cur)
    r = dict(n=n, win=round(float((net > 0).mean()*100), 1), PF=round(float(w/ls), 3) if ls > 0 else np.inf,
             E=round(float(net.mean()), 3), t=round(float(net.mean()/sd*np.sqrt(n)), 2) if n > 1 else np.nan,
             total=round(float(net.sum()), 1), maxDD=round(float(dd), 1), maxCL=int(mcl))
    if R is not None:
        rr = net / R; cr = np.cumsum(rr); r["E_R"] = round(float(rr.mean()), 3)
        r["maxDD_pct1"] = round(float((np.maximum.accumulate(np.r_[0, cr])[1:] - cr).max()), 1)
    if days is not None: r["tpd"] = round(n/days, 2)
    return r
