"""Sanity backtest of simple intraday families on XM GOLD M5 (BID bars from the XM terminal).
Costs: per-trade round trip = SPREAD + SLIP (USD per oz = per 0.01 lot). SL/TP checked on bid with ask = bid + spread for shorts;
if SL and TP both inside one bar -> SL (pessimistic). Entry at next bar open. One position at a time. Session filter on entry bar (server hour).
IS = 2026-04-01..2026-08-31, OOS = 2026-09-01..end. No param chosen on OOS."""
import csv, math, sys, json, datetime as dt
import numpy as np
SPREAD = 0.55; SLIP = 0.10; COST = SPREAD + SLIP
rows = list(csv.DictReader(open("/workspace/xm-contest/data/gold_M5.csv")))
t = np.array([int(r["t"]) for r in rows]); o = np.array([float(r["o"]) for r in rows]); h = np.array([float(r["h"]) for r in rows])
l = np.array([float(r["l"]) for r in rows]); c = np.array([float(r["c"]) for r in rows])
N = len(t); hour = (t % 86400) // 3600; wd = ((t // 86400) + 4) % 7  # 0=Mon
def ema(x, n):
    k = 2 / (n + 1); out = np.empty_like(x); e = x[0]
    for i in range(len(x)): e = x[i] * k + e * (1 - k); out[i] = e
    return out
tr = np.maximum(h - l, np.maximum(abs(h - np.roll(c, 1)), abs(l - np.roll(c, 1)))); tr[0] = h[0] - l[0]
atr = ema(tr, 14)   # EMA-ATR(14)
OOS_T = int(dt.datetime(2026, 9, 1, tzinfo=dt.timezone.utc).timestamp())
def in_sess(i, s0, s1): return s0 <= hour[i] < s1 and wd[i] < 5

def sim(dirv, slm, tpm, hold, s0=10, s1=22):
    """dirv[i] = +1/-1 signal at close of bar i; enter open[i+1]. SL/TP in ATR(i) multiples. returns list of (entry_t, pnl_usd_net)."""
    tr_ = []; i = 0
    while i < N - 2:
        d = dirv[i]
        if d == 0 or not in_sess(i + 1, s0, s1) or (t[i + 1] - t[i]) > 600: i += 1; continue
        a = atr[i]; e = o[i + 1]
        sl = e - d * slm * a; tp = e + d * tpm * a if tpm > 0 else None
        j = i + 1; px = None
        while True:
            # bar j: check SL first (pessimistic). For shorts ask = bid + SPREAD.
            if d > 0:
                if l[j] <= sl: px = min(sl, o[j]) if j > i + 1 else sl; break
                if tp is not None and h[j] >= tp: px = tp; break
            else:
                if h[j] + SPREAD >= sl + SPREAD * 0 and h[j] >= sl: px = max(sl, o[j]) if j > i + 1 else sl; break
                if tp is not None and l[j] <= tp: px = tp; break
            if j - i >= hold or j >= N - 1 or (t[j + 1] - t[j]) > 600: px = c[j]; break
            j += 1
        tr_.append((t[i + 1], d * (px - e) - COST)); i = j + 1   # next signal evaluated after exit bar
    return tr_

def stats(tr_):
    if not tr_: return dict(n=0)
    p = np.array([x[1] for x in tr_]); eq = np.cumsum(p); dd = (np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max()
    gw = p[p > 0].sum(); gl = -p[p < 0].sum()
    return dict(n=len(p), win=round((p > 0).mean() * 100, 1), pf=round(gw / gl, 3) if gl else 9.9, exp=round(p.mean(), 3),
                net=round(p.sum(), 1), maxdd=round(dd, 1), t=round(p.mean() / (p.std(ddof=1) / math.sqrt(len(p))), 2) if len(p) > 2 else 0)

def split(tr_): return [x for x in tr_ if x[0] < OOS_T], [x for x in tr_ if x[0] >= OOS_T]

body = c - o
e21 = ema(c, 21); e55 = ema(c, 55); e8 = ema(c, 8)
def hh(n): return np.array([h[max(0, i - n):i].max() if i >= n else np.inf for i in range(N)])
def ll(n): return np.array([l[max(0, i - n):i].min() if i >= n else -np.inf for i in range(N)])
fam = {}
for k in (1.0, 1.5):
    s = np.where(body >= k * atr, 1, np.where(body <= -k * atr, -1, 0)); fam[f"MOM_body{k}"] = s; fam[f"FADE_body{k}"] = -s
for n in (6, 12, 24):
    H, Lw = hh(n), ll(n); s = np.where(c > H, 1, np.where(c < Lw, -1, 0)); fam[f"DON{n}"] = s; fam[f"DONFADE{n}"] = -s
s = np.zeros(N, int)
for i in range(1, N):
    if e21[i] > e55[i] and l[i] <= e21[i] < c[i] and c[i] > o[i]: s[i] = 1
    elif e21[i] < e55[i] and h[i] >= e21[i] > c[i] and c[i] < o[i]: s[i] = -1
fam["EMA21_55_PB"] = s
x = np.sign(e8 - e21); s = np.zeros(N, int); s[1:] = np.where(x[1:] != x[:-1], x[1:], 0); fam["EMA8_21_X"] = s.astype(int)
m20 = np.array([c[max(0, i - 19):i + 1].mean() for i in range(N)]); sd20 = np.array([c[max(0, i - 19):i + 1].std() for i in range(N)])
s = np.where(c < m20 - 2 * sd20, 1, np.where(c > m20 + 2 * sd20, -1, 0)); fam["BB_FADE"] = s; fam["BB_BRK"] = -s
# 3 same-colour bars -> continuation / fade
g = np.sign(body); s = np.zeros(N, int); s[2:] = np.where((g[2:] == g[1:-1]) & (g[1:-1] == g[:-2]), g[2:], 0); fam["RUN3"] = s.astype(int); fam["RUN3_FADE"] = -s.astype(int)
grid = [(1.0, 1.0, 6), (1.0, 2.0, 6), (1.0, 1.0, 12), (1.5, 1.5, 12)]
res = []
for name, sv in fam.items():
    for slm, tpm, hold in grid:
        tr_ = sim(sv, slm, tpm, hold); a, b = split(tr_)
        days = len(set((x[0] // 86400) for x in tr_)) or 1
        res.append(dict(name=name, sl=slm, tp=tpm, hold=hold, tph=round(len(tr_) / days / 12, 2), IS=stats(a), OOS=stats(b)))
json.dump(res, open("/workspace/xm-contest/research/bt2/results_m5.json", "w"), indent=0)
print("variants", len(res), "bars", N, dt.datetime.utcfromtimestamp(t[0]), dt.datetime.utcfromtimestamp(t[-1]), "atr_med", round(float(np.median(atr[hour >= 10])), 2))
res.sort(key=lambda r: -r["IS"].get("exp", -9))
for r in res[:15]: print(r["name"], r["sl"], r["tp"], r["hold"], "tph", r["tph"], "IS", r["IS"], "OOS", r["OOS"])
