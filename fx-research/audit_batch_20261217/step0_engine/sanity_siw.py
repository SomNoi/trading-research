#!/usr/bin/env python3
"""Step-0 sanity reruns through the fixed engine. Development data only (all dates <= 2026-10-10). Not new trials."""
import sys, json, importlib.util, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/engine")
import engine as E, bootstrap as B
OUT = "/workspace/fx-research/audit_batch_20261217/step0_engine"
def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
siw6 = load_mod("siw_causal", "/workspace/fx-research/engine/siw_causal.py")
siw2 = load_mod("siw_v2", "/workspace/fx-research/engine/siw_v2_r249.py")
cm = load_mod("cm_engine", "/workspace/fx-research/cm_pullback_20261216/engine.py")
COSTS = [0.25, 0.65, 0.28]
def prep2(df):
    f = frame(df); f['utc'] = pd.to_datetime(f.t, unit='ms')
    f['e21'] = f.c.ewm(span=21, adjust=False).mean(); f['e55'] = f.c.ewm(span=55, adjust=False).mean()
    f['srv'] = pd.NaT; f['ict'] = f.utc + pd.Timedelta(hours=7)
    return f.reset_index(drop=True)
def frame(df):
    return pd.DataFrame(dict(t=(pd.DatetimeIndex(df.t).asi8 // 10**6), o=df.o.values, h=df.h.values, l=df.l.values, c=df.c.values))

def matched_random_eval(df, tr, draws=200, cost=0.25, eligible=None):
    """same engine for baseline: random bars matched on UTC date+hour (+eligible mask), same side, same SL/TP/T per trade."""
    picks = E.matched_random(df, tr, draws=draws, eligible=eligible)
    Es, PFs, allt = [], [], []
    for p in picks:
        b = E.run(df, p, tr.side.values, tr.R.values, tr.TP.values, tr.hold.values, cost=cost, lock=True)
        if len(b) == 0: continue
        st = E.stats(b.net.values); Es.append(st["E"]); PFs.append(st["PF"]); allt.append(b)
    pooled = pd.concat(allt) if allt else pd.DataFrame()
    return dict(draws=len(Es), E_mean=round(float(np.mean(Es)), 4), E_p05=round(float(np.quantile(Es, .05)), 4), E_p95=round(float(np.quantile(Es, .95)), 4),
                PF_mean=round(float(np.mean(PFs)), 3), n_mean=round(float(np.mean([len(b) for b in allt])), 1)), pooled

def block(df, tr, label, mr=True, eligible=None):
    res = dict(label=label)
    for c in COSTS:
        res[f"c{c}"] = E.stats(tr.gross.values - c, tr.R.values)
    if len(tr) > 5:
        res["exit_mix"] = tr.exit_kind.value_counts().to_dict()
        if mr:
            m, pooled = matched_random_eval(df, tr, eligible=eligible)
            res["matched_random_c0.25"] = m
            res["bootstrap_c0.25"] = B.weekly_bootstrap(tr.t_entry.values, tr.gross.values - 0.25,
                                                        pooled.t_entry.values if len(pooled) else None, (pooled.gross.values - 0.25) if len(pooled) else None)
        else:
            res["bootstrap_c0.25"] = B.weekly_bootstrap(tr.t_entry.values, tr.gross.values - 0.25)
    return res

R = {}
# ======================= SIW v2 (R249-style), IC BID =======================
ic = E.load_ic_m5(with_server=True)
f2 = prep2(ic)
days = ic.srv.dt.date.values; ud = np.unique(days); cut = ud[int(len(ud) * .6)]
is_bar = days < cut
lab = f"IC Markets BID XAUUSD M5 2025-05-14..2026-10-09; 60/40 by server day, IS < {cut}"
for dd in (1, 3):
    s = siw2.detect(f2, dict(dedupe=dd))
    s = s[s.i + 2 < len(ic)]
    side = np.where(s.dir.values == "B", 1, -1)
    before = E.run(ic, s.i.values, side, 10.0, 20.0, 2, lock=False)          # R249: all signals independent
    after = E.run(ic, s.i.values, side, 10.0, 20.0, 2, lock=True)            # fixed engine: one position
    for sd, sv in (("SELL", -1), ("BUY", 1), ("ALL", 0)):
        for nm, T in (("before_R249_independent", before), ("after_fixed_one_position", after)):
            TT = T if sv == 0 else T[T.side == sv]
            for per, m in (("IS", is_bar[TT.i.values]), ("OOS", ~is_bar[TT.i.values]), ("FULL", np.ones(len(TT), bool))):
                X = TT[m]
                key = f"SIWv2|dd{dd}|{sd}|{nm}|{per}"
                R[key] = block(ic, X, lab + f"; {per}", mr=(per in ("OOS", "FULL") and sd != "ALL" and nm.startswith("after")))
print("SIW v2 done", flush=True)

# ======================= SIW v6 (current siw.py), IC + Dukascopy-like =======================
for dname, df in (("IC_BID", ic), ("DUKA_like_SUBSTITUTE", E.load_duka_m5())):
    f6 = siw6.prep(frame(df))
    raw = siw6.detect(f6, dict(dedupe=1))
    bug = siw6.detect(f6, dict(dedupe=1, dedupe_mode="later_BUGGY"))
    kf = siw6.detect(f6, dict(dedupe=1, dedupe_mode="keep_first"))
    variants = {
        "before_keep_later_BUGGY_independent": E.run(df, bug.i.values, np.where(bug.dir.values == "B", 1, -1), 10.0, 20.0, 2, lock=False),
        "after_causal_one_position": E.run(df, raw.i.values, np.where(raw.dir.values == "B", 1, -1), 10.0, 20.0, 2, lock=True),
        "desc_keep_first_independent": E.run(df, kf.i.values, np.where(kf.dir.values == "B", 1, -1), 10.0, 20.0, 2, lock=False),
    }
    t0 = pd.DatetimeIndex(df.t); l12 = t0[-1] - pd.DateOffset(months=12)
    for vn, T in variants.items():
        for sd, sv in (("ALL", 0), ("SELL", -1), ("BUY", 1)):
            TT = T if sv == 0 else T[T.side == sv]
            for per, m in (("FULL", np.ones(len(TT), bool)), ("LAST12M", pd.DatetimeIndex(TT.t_signal.values).tz_localize("UTC") >= l12)):
                X = TT[m]
                R[f"SIWv6|{dname}|{vn}|{sd}|{per}"] = block(df, X, f"{dname} XAUUSD M5 {t0[0]:%Y-%m-%d}..{t0[-1]:%Y-%m-%d}; {per}",
                                                          mr=(vn == "after_causal_one_position" and per == "FULL" and sd == "ALL"))
    print("SIW v6", dname, "done", flush=True)
json.dump(R, open(f"{OUT}/sanity_siw.json", "w"), indent=1, default=str)
print("written", flush=True)
