"""Shared research engine (audit batch 2026-12-17, step 0). Watch-only; never sends orders.

One execution path for treatment AND matched-random baseline:
  entry = open of bar i+1 (i = signal bar), SL checked BEFORE TP inside a bar (conservative),
  a later bar that OPENS beyond SL/TP fills at that open (gap), time exit = close of bar entry+T-1,
  flat round-trip cost in $ per 0.01 lot (1 oz XAUUSD), one position at a time (causal).
Also: causal keep-first dedupe, walk-forward purge, matched-random draws, trade statistics.
Bars: DataFrame with columns t (tz-aware UTC), o, h, l, c (positional index 0..n-1).
"""
import numpy as np, pandas as pd

# ---------------------------------------------------------------- data loaders
def load_duka_m5():
    """Dukascopy-like XAUUSD M5 (raw bid rows per SOURCE.md; SUBSTITUTE, not IC). True UTC."""
    d = pd.read_csv("/workspace/fx-research/data/from_parquet_m1/XAUUSD_M5.csv")
    d["t"] = pd.to_datetime(d["time_utc"], utc=True)
    return d.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c"})[["t", "o", "h", "l", "c"]].reset_index(drop=True)

def load_ic_m5(with_server=False):
    """IC Markets MT5 BID XAUUSD M5. CSV time_utc label = server-3h. True UTC = label (US DST) / label+1h (winter)."""
    d = pd.read_csv("/workspace/fx-research/data/ic-mt5-2026-10-10/csv/XAUUSD_M5.csv")
    lab = pd.to_datetime(d["time_utc"].str[:19])
    srv = lab + pd.Timedelta(hours=3)
    dst = srv.dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").map(lambda x: x.dst() != pd.Timedelta(0)).values
    utc = (lab + pd.to_timedelta(np.where(dst, 0, 1), unit="h")).dt.tz_localize("UTC")
    out = d.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c"})[["o", "h", "l", "c"]].copy()
    out.insert(0, "t", utc)
    if with_server:
        out["srv"] = srv
    return out.reset_index(drop=True)

# ---------------------------------------------------------------- execution
def simulate(o, h, l, c, entry, side, sl_dist, tp_dist, T, gap_fill=True):
    """Simulate trades independently (no position lock). entry = entry bar index array, side=+1/-1.
    sl_dist/tp_dist: $ distances (arrays or scalars). Returns dict of arrays: exit_bar, exit_kind, gross, exit_px."""
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    entry = np.asarray(entry, int); side = np.asarray(side, int); n = len(entry); N = len(o)
    sl_dist = np.broadcast_to(np.asarray(sl_dist, float), (n,)).copy()
    tp_dist = np.broadcast_to(np.asarray(tp_dist, float), (n,)).copy()
    T = np.broadcast_to(np.asarray(T, int), (n,)).copy()
    E = o[entry]
    stop = E - side * sl_dist; targ = E + side * tp_dist
    exit_bar = np.full(n, -1); kind = np.array(["OPEN"] * n, dtype=object); xp = np.full(n, np.nan)
    live = np.ones(n, bool)
    maxt = int(T.max()) if n else 0
    for k in range(maxt):
        idx = np.where(live & (k < T))[0]
        if not len(idx): break
        j = entry[idx] + k
        ok = j < N
        # trades that run past the end of data: close at last bar (flag END)
        end_ = idx[~ok]
        if len(end_):
            exit_bar[end_] = N - 1; kind[end_] = "END"; xp[end_] = c[N - 1]; live[end_] = False
        idx = idx[ok]; j = j[ok]
        if not len(idx): continue
        s = side[idx]
        adverse_ext = np.where(s > 0, l[j], h[j]); fav_ext = np.where(s > 0, h[j], l[j])
        hit_sl = np.where(s > 0, adverse_ext <= stop[idx], adverse_ext >= stop[idx])
        hit_tp = np.where(s > 0, fav_ext >= targ[idx], fav_ext <= targ[idx])
        # SL first if both
        m = hit_sl
        if m.any():
            ii = idx[m]; jj = j[m]; ss = s[m]
            px = stop[ii].copy()
            if gap_fill and k > 0:
                gp = np.where(ss > 0, o[jj] < stop[ii], o[jj] > stop[ii])
                px[gp] = o[jj][gp]
            exit_bar[ii] = jj; kind[ii] = "SL"; xp[ii] = px; live[ii] = False
        m = hit_tp & ~hit_sl
        if m.any():
            ii = idx[m]; jj = j[m]; ss = s[m]
            px = targ[ii].copy()
            if gap_fill and k > 0:
                gp = np.where(ss > 0, o[jj] > targ[ii], o[jj] < targ[ii])
                px[gp] = o[jj][gp]
            exit_bar[ii] = jj; kind[ii] = "TP"; xp[ii] = px; live[ii] = False
        # time exit at close of last bar
        m = ~(hit_sl | hit_tp) & (k == T[idx] - 1)
        if m.any():
            ii = idx[m]; jj = j[m]
            exit_bar[ii] = jj; kind[ii] = "TIME"; xp[ii] = c[jj]; live[ii] = False
    gross = side * (xp - E)
    return dict(exit_bar=exit_bar, exit_kind=kind, gross=gross, exit_px=xp, entry_px=E)

def one_position(sig_i, exit_bar):
    """Causal one-position-until-close. Signals must be sorted by sig_i (stable).
    A signal at bar L is taken iff no previously TAKEN trade is still open at the close of L,
    i.e. L >= exit_bar of the last taken trade (intrabar exit on bar j or time exit at close of j -> known at close of j)."""
    sig_i = np.asarray(sig_i, int); exit_bar = np.asarray(exit_bar, int)
    keep = np.zeros(len(sig_i), bool); free = -1
    for k in range(len(sig_i)):
        if sig_i[k] >= free:
            keep[k] = True; free = exit_bar[k]
    return keep

def dedupe_keep_first(sig_i, side):
    """Causal: drop a signal if the previous bar had a same-side signal (uses only bar L-1)."""
    sig_i = np.asarray(sig_i, int); side = np.asarray(side)
    prev_same = np.zeros(len(sig_i), bool)
    prev_same[1:] = (sig_i[1:] == sig_i[:-1] + 1) & (side[1:] == side[:-1])
    return ~prev_same

def dedupe_keep_later_BUGGY(sig_i, side):
    """LEGACY lookahead (siw.py L137-139 before fix). Only for reproducing old numbers."""
    sig_i = np.asarray(sig_i, int); side = np.asarray(side)
    nxt_same = np.zeros(len(sig_i), bool)
    nxt_same[:-1] = (sig_i[:-1] == sig_i[1:] - 1) & (side[:-1] == side[1:])
    return ~nxt_same

def run(df, sig_i, side, sl_dist, tp_dist, T, cost=0.0, lock=True, gap_fill=True, max_hold=None):
    """Full pipeline on one engine: independent simulation -> optional one-position lock -> net = gross - cost.
    Signals with i+1 >= len(df) are dropped. Returns DataFrame of executed trades (plus 'skipped' info via attrs)."""
    sig_i = np.asarray(sig_i, int); side = np.asarray(side, int)
    order = np.argsort(sig_i, kind="stable"); sig_i = sig_i[order]; side = side[order]
    sl_dist = np.broadcast_to(np.asarray(sl_dist, float), (len(order),))[order]
    tp_dist = np.broadcast_to(np.asarray(tp_dist, float), (len(order),))[order]
    Ta = np.broadcast_to(np.asarray(T, int), (len(order),))[order]
    ok = sig_i + 1 < len(df)
    sig_i, side, sl_dist, tp_dist, Ta = sig_i[ok], side[ok], sl_dist[ok], tp_dist[ok], Ta[ok]
    if len(sig_i) == 0:
        return pd.DataFrame(columns=["i", "side", "entry", "exit_bar", "exit_kind", "gross", "net", "R", "t_entry"])
    S = simulate(df.o.values, df.h.values, df.l.values, df.c.values, sig_i + 1, side, sl_dist, tp_dist, Ta, gap_fill)
    keep = one_position(sig_i, S["exit_bar"]) if lock else np.ones(len(sig_i), bool)
    tr = pd.DataFrame(dict(i=sig_i[keep], side=side[keep], entry=sig_i[keep] + 1, exit_bar=S["exit_bar"][keep],
                           exit_kind=S["exit_kind"][keep], entry_px=S["entry_px"][keep], exit_px=S["exit_px"][keep],
                           gross=S["gross"][keep], R=sl_dist[keep], TP=tp_dist[keep], hold=Ta[keep]))
    tr["net"] = tr.gross - cost
    tr["t_signal"] = df.t.values[tr.i.values]
    tr["t_entry"] = df.t.values[tr.entry.values]
    return tr

# ---------------------------------------------------------------- purge
def purge_mask(sig_i, cutoff_idx, max_hold):
    """Keep training signals whose FULL outcome window ends strictly before the cutoff bar.
    entry = i+1, last bar the trade can touch = i + max_hold. Keep iff i + max_hold < cutoff_idx."""
    sig_i = np.asarray(sig_i, int)
    return sig_i + int(max_hold) < int(cutoff_idx)

def first_bar_at_or_after(t, cutoff):
    t = pd.DatetimeIndex(t)
    return int(np.searchsorted(t.values, np.datetime64(pd.Timestamp(cutoff).tz_convert("UTC").tz_localize(None)), side="left"))

# ---------------------------------------------------------------- matched random
def matched_random(df, trades, draws=200, seed=20261217, eligible=None):
    """For each executed treatment trade draw a random bar with same UTC date, same UTC hour (eligible bars only).
    Returns list of arrays of signal-bar indices (one per draw), same side/exit params as the matched trade (caller keeps them aligned)."""
    rng = np.random.default_rng(seed)
    t = pd.DatetimeIndex(df.t)
    key = (t.normalize().asi8 // 10**9) * 24 + t.hour
    elig = np.ones(len(df), bool) if eligible is None else np.asarray(eligible, bool)
    pools = pd.Series(np.where(elig)[0]).groupby(key[elig]).apply(np.asarray).to_dict()
    tk = key[trades.i.values]
    out = []
    for d in range(draws):
        pick = np.empty(len(trades), int)
        for k, kk in enumerate(tk):
            p = pools.get(kk)
            pick[k] = p[rng.integers(len(p))] if p is not None and len(p) else trades.i.values[k]
        out.append(pick)
    return out

# ---------------------------------------------------------------- stats
def stats(net, R=None):
    net = np.asarray(net, float); n = len(net)
    if n == 0: return dict(n=0)
    w = net[net > 0].sum(); ls = -net[net < 0].sum()
    cum = np.cumsum(net); dd = float((np.maximum.accumulate(np.r_[0, cum])[1:] - cum).max())
    lose = net <= 0; mcl = cur = 0
    for x in lose:
        cur = cur + 1 if x else 0; mcl = max(mcl, cur)
    sd = net.std(ddof=1) if n > 1 else np.nan
    r = dict(n=int(n), win=round(float((net > 0).mean() * 100), 1), PF=round(float(w / ls), 3) if ls > 0 else float("inf"),
             E=round(float(net.mean()), 3), t=round(float(net.mean() / sd * np.sqrt(n)), 2) if n > 1 and sd > 0 else np.nan,
             total=round(float(net.sum()), 1), maxDD=round(dd, 1), maxCL=int(mcl))
    if R is not None:
        rr = net / np.asarray(R, float); cr = np.cumsum(rr)
        r["E_R"] = round(float(rr.mean()), 3)
        r["maxDD_pct1"] = round(float((np.maximum.accumulate(np.r_[0, cr])[1:] - cr).max()), 1)
    return r
