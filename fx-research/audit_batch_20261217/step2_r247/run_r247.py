#!/usr/bin/env python3
"""Step 2: R247 engulfing-only retest on IC BID via fixed engine. Watch-only."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/engine")
import engine as E, bootstrap as B
OUT = "/workspace/fx-research/audit_batch_20261217/step2_r247"
T6 = 6; BIG = 1e9; SEED = 20261217

def prep(df):
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values; n = len(c)
    ef = pd.Series(c).ewm(span=9, adjust=False).mean().values; es = pd.Series(c).ewm(span=21, adjust=False).mean().values
    pc = np.r_[np.nan, c[:-1]]; po = np.r_[np.nan, o[:-1]]
    engS = (c < o) & (pc > po) & (o >= pc) & (c <= po); engL = (c > o) & (pc < po) & (o <= pc) & (c >= po)
    lo = np.minimum(ef, es); hi = np.maximum(ef, es)
    valid = np.arange(n) < n - 24 - 2; valid[:60] = False
    ctxS = (ef < es) & (h >= lo - 1) & (c < lo) & valid; ctxL = (ef > es) & (l <= hi + 1) & (c > hi) & valid
    return dict(o=o, h=h, l=l, c=c, engS=engS, engL=engL, ctxS=ctxS, ctxL=ctxL)

def mk(mS, mL):
    i = np.r_[np.where(mS)[0], np.where(mL)[0]]; d = np.r_[-np.ones(mS.sum(), int), np.ones(mL.sum(), int)]
    o = np.argsort(i, kind="stable"); return i[o], d[o]

def sl_dist(P, i, d):
    en = P["o"][i + 1]
    return d * (en - np.where(d > 0, P["l"][i] - 0.3, P["h"][i] + 0.3))

def base_run(df, P, i, d, lock=True):
    R = sl_dist(P, i, d); ok = R > 0
    return E.run(df, i[ok], d[ok], R[ok], np.full(ok.sum(), BIG), T6, lock=lock, gap_fill=True)

def fft_exit(df, i, d, R):
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values; N = len(o)
    g = []; xb = []; kd = []
    for k in range(len(i)):
        e = i[k] + 1; s = d[k]; en = o[e]; stop = en - s * R[k]
        res = None
        for j in range(e, min(e + T6, N)):
            hit = (l[j] <= stop) if s > 0 else (h[j] >= stop)
            if hit:
                px = stop
                if j > e and ((o[j] < stop) if s > 0 else (o[j] > stop)): px = o[j]
                res = (s * (px - en), j, "SL"); break
            if j == e + 1:
                fav = (s * (c[e] - en) > 0) or (s * (c[e + 1] - en) > 0)
                if not fav and e + 2 < N:
                    res = (s * (o[e + 2] - en), e + 2, "FFT"); break
            if j == e + T6 - 1:
                res = (s * (c[j] - en), j, "TIME"); break
        if res is None:
            res = (s * (c[N - 1] - en), N - 1, "END")
        g.append(res[0]); xb.append(res[1]); kd.append(res[2])
    return np.array(g), np.array(xb), np.array(kd)

def streak(net):
    m = c = 0
    for x in net:
        c = c + 1 if x <= 0 else 0; m = max(m, c)
    return m

def summ(net, R, days):
    s = E.stats(net, R)
    if len(net): s["worst_losing_streak"] = streak(net); s["trades_per_day"] = round(len(net) / days, 3)
    return s

def mr_eval(df, tr, fft):
    picks = E.matched_random(df, tr, draws=500, seed=SEED)
    Es = []; allt = []
    for p in picks:
        side = tr.side.values; Rs = tr.R.values
        if not fft:
            b = E.run(df, p, side, Rs, np.full(len(p), BIG), T6, lock=True)
        else:
            ok = p + 1 + T6 <= len(df)
            b = pd.DataFrame(dict(i=p[ok], side=side[ok], R=Rs[ok])).sort_values("i", kind="stable")
            g, xb, kd = fft_exit(df, b.i.values, b.side.values, b.R.values)
            keep = E.one_position(b.i.values, xb)
            b = b[keep].copy(); b["gross"] = g[keep]; b["t_entry"] = df.t.values[b.i.values + 1]
        if len(b) == 0: continue
        Es.append(float((b.gross - 0.25).mean())); allt.append(b)
    return Es, pd.concat(allt)

def report(df, tr, label, days, srv_day, fft=False, ctrl=None):
    res = dict(label=label)
    for sd, sv in (("ALL", 0), ("LONG", 1), ("SHORT", -1)):
        X = tr if sv == 0 else tr[tr.side == sv]
        rr = {}
        for per, m in (("FULL", np.ones(len(X), bool)), ("IS", srv_day[X.i.values] <= "2026-03-18"), ("OOS", srv_day[X.i.values] >= "2026-03-19")):
            Y = X[m]
            rr[per] = {f"c{c}": summ(Y.gross.values - c, Y.R.values, days) for c in (0.25, 0.65, 0.28)}
            if len(Y) > 5:
                rr[per]["boot_c0.25"] = B.weekly_bootstrap(Y.t_entry.values, Y.gross.values - 0.25)
        q = pd.DatetimeIndex(pd.to_datetime(X.t_signal, utc=True)).tz_localize(None).to_period("Q")
        rr["per_quarter_c0.25"] = {str(k): E.stats(X.gross.values[q == k] - 0.25) for k in sorted(set(q))}
        rr["exit_mix"] = X.exit_kind.value_counts().to_dict()
        res[sd] = rr
    Es, pooled = mr_eval(df, tr, fft)
    res["matched_random_c0.25"] = dict(draws=len(Es), E_mean=round(float(np.mean(Es)), 4), E_p05=round(float(np.quantile(Es, .05)), 4), E_p95=round(float(np.quantile(Es, .95)), 4))
    res["boot_vs_random_c0.25"] = B.weekly_bootstrap(tr.t_entry.values, tr.gross.values - 0.25, pooled.t_entry.values, pooled.gross.values - 0.25)
    if ctrl is not None:
        res["context_control_c0.25"] = E.stats(ctrl.gross.values - 0.25, ctrl.R.values)
        res["boot_vs_context_c0.25"] = B.weekly_bootstrap(tr.t_entry.values, tr.gross.values - 0.25, ctrl.t_entry.values, ctrl.gross.values - 0.25)
    return res

if __name__ == "__main__":
    ic = E.load_ic_m5(with_server=True)
    P = prep(ic)
    srv_day = ic.srv.dt.strftime("%Y-%m-%d").values
    days = len(set(srv_day))
    si, sd = mk(P["ctxS"] & P["engS"], P["ctxL"] & P["engL"])
    A = base_run(ic, P, si, sd, lock=True)
    Bf = A.copy()
    g, xb, kd = fft_exit(ic, A.i.values, A.side.values, A.R.values)
    Bf["gross"] = g; Bf["exit_bar"] = xb; Bf["exit_kind"] = kd
    ci, cd = mk(P["ctxS"] & ~P["engS"], P["ctxL"] & ~P["engL"])
    C = base_run(ic, P, ci, cd, lock=True)
    Cf = C.copy(); g, xb, kd = fft_exit(ic, C.i.values, C.side.values, C.R.values)
    Cf["gross"] = g; Cf["exit_bar"] = xb; Cf["exit_kind"] = kd
    A.to_csv(f"{OUT}/trades_base_ic.csv", index=False); Bf.to_csv(f"{OUT}/trades_fft_ic.csv", index=False)
    print("trades", len(A), len(Bf), "ctrl", len(C), flush=True)
    R = dict(data=f"IC Markets BID XAUUSD M5 {ic.t.iloc[0]:%Y-%m-%d}..{ic.t.iloc[-1]:%Y-%m-%d}", bars=len(ic), server_days=days, n_signals_raw=len(si))
    R["A_base"] = report(ic, A, "arm A base 6-bar exit", days, srv_day, fft=False, ctrl=C)
    json.dump(R, open(f"{OUT}/results_r247.json", "w"), indent=1, default=str); print("A done", flush=True)
    R["B_fft"] = report(ic, Bf, "arm B failed-follow-through exit, identical entries", days, srv_day, fft=True, ctrl=Cf)
    # paired diff B - A
    diff = Bf.gross.values - A.gross.values
    R["paired_fft_minus_base"] = dict(mean_diff=round(float(diff.mean()), 4), share_changed=round(float((diff != 0).mean()), 4),
                                      boot=B.weekly_bootstrap(A.t_entry.values, diff))
    for sd_, sv in (("LONG", 1), ("SHORT", -1)):
        m = A.side.values == sv
        R["paired_fft_minus_base"][sd_] = dict(mean_diff=round(float(diff[m].mean()), 4), boot=B.weekly_bootstrap(A.t_entry.values[m], diff[m]))
    # reproduction of original descriptive engulfing numbers (no one-position, $0.28), original outcome
    NB = base_run(ic, P, si, sd, lock=False)
    isnb = srv_day[NB.i.values] <= "2026-03-18"
    R["descriptive_no_position_lock"] = dict(IS=E.stats(NB.gross.values[isnb] - 0.28), OOS=E.stats(NB.gross.values[~isnb] - 0.28))
    json.dump(R, open(f"{OUT}/results_r247.json", "w"), indent=1, default=str)
    print("written", flush=True)
