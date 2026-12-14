"""Round 3: frequency push for the round-2 IS winner (FADE_body + H1 trend = buy a sharp down bar in an uptrend / sell a sharp up bar in a downtrend).
Also monthly breakdown + cost sensitivity for the chosen variants."""
import sys, json, datetime as dt, numpy as np
exec(open("/workspace/xm-contest/research/bt2/bt.py").read().split("grid = [")[0])
trend = np.sign(c - ema(c, 252))
def pbfade(k): s = np.where(body >= k * atr, -1, np.where(body <= -k * atr, 1, 0)); return np.where(s == trend, s, 0).astype(int)
out = []
for k in (0.5, 0.75):
    for slm, tpm, hold in ((2.0, 3.0, 12), (2.0, 3.0, 6)):
        tr_ = sim(pbfade(k), slm, tpm, hold); a, b = split(tr_); days = len(set(x[0] // 86400 for x in tr_))
        out.append((k, slm, tpm, hold, round(len(tr_) / days / 12, 2), stats(a), stats(b)))
        print("k", k, slm, tpm, hold, "tph", out[-1][4], "IS", out[-1][5], "OOS", out[-1][6])
def monthly(tr_):
    m = {}
    for t0, p in tr_: key = dt.datetime.fromtimestamp(t0, dt.timezone.utc).strftime("%Y-%m"); m.setdefault(key, []).append(p)
    return {k: (len(v), round(sum(v), 1)) for k, v in sorted(m.items())}
best = sim(pbfade(1.0), 2.0, 3.0, 12)
print("winner k1.0 SL2 TP3 hold12 monthly (n, net$):", monthly(best))
P = np.array([x[1] for x in best])
for mult in (1.0, 1.5, 2.0): print("cost x", mult, "exp", round(float((P - COST * (mult - 1)).mean()), 3))
hrs = {}
for t0, p in best: hrs.setdefault(int((t0 % 86400) // 3600), []).append(p)
print("by server hour:", {h: (len(v), round(sum(v), 1)) for h, v in sorted(hrs.items())})
