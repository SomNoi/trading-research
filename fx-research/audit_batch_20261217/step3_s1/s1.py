#!/usr/bin/env python3
"""Step 3b: S1 USD Consensus Lag (XAUUSD-PREREG-v1 S1) on Dukascopy M1 bid/ask (SUBSTITUTE, not IC). Watch-only research.
Frozen per step3_s1/PREREG.md. Resumable: per-symbol per-month mid cache + stage checkpoints in OUT/cache."""
import sys, os, json, glob, time, numpy as np, pandas as pd
from statistics import NormalDist
sys.path.insert(0, "/workspace/fx-research"); sys.path.insert(0, "/workspace/fx-research/engine"); sys.path.append("/workspace/fx-research/scripts")
import engine as E, bootstrap as B
try:
    from fleet import fx
except Exception:
    def fx(*a, **k): pass
OUT = "/workspace/fx-research/audit_batch_20261217/step3_s1"; CA = f"{OUT}/cache"; RAWR = "/workspace/fx-research/data/raw"
SYMS = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"]
DEV0, DEV1 = pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2026-10-10", tz="UTC")
LOAD0 = "2023-10"; HOLD = 15; SEED_RAND = 20261217; SEED_BS = 2532027; REPS = 50_000; FAM = 7; TASK = "audit_step3_s1"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def build_cache():
    os.makedirs(CA, exist_ok=True); inc = []
    for sym in SYMS:
        months = sorted(os.path.basename(p)[4:11] for p in glob.glob(f"{RAWR}/{sym}/bid_*.parquet"))
        for m in [m for m in months if m >= LOAD0]:
            fp = f"{CA}/{sym}_mid_{m}.parquet"
            if os.path.exists(fp): continue
            b = pd.read_parquet(f"{RAWR}/{sym}/bid_{m}.parquet"); a = pd.read_parquet(f"{RAWR}/{sym}/ask_{m}.parquet")
            j = b.join(a, how="inner", lsuffix="_b", rsuffix="_a")
            bad = j[["open_b", "close_b", "open_a", "close_a"]].isna().any(axis=1) | (j.close_a < j.close_b) | (j.open_a < j.open_b)
            if bad.sum() or len(j) != len(b) or len(j) != len(a):
                inc.append(dict(sym=sym, month=m, dropped_bad_rows=int(bad.sum()), unmatched=int(len(b) + len(a) - 2 * len(j))))
            j = j[~bad]
            d = pd.DataFrame({"o": (j.open_b + j.open_a) / 2, "h": (j.high_b + j.high_a) / 2, "l": (j.low_b + j.low_a) / 2,
                              "c": (j.close_b + j.close_a) / 2, "spo": j.open_a - j.open_b, "spc": j.close_a - j.close_b}, index=j.index)
            d.to_parquet(fp + ".tmp"); os.replace(fp + ".tmp", fp)
        log("cache ok", sym)
    if inc: pd.DataFrame(inc).to_csv(f"{CA}/clean_incidents.csv", index=False)

def load_mid(sym):
    d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CA}/{sym}_mid_*.parquet"))])
    d = d[~d.index.duplicated()].sort_index(); d.index = pd.DatetimeIndex(d.index).tz_convert("UTC"); return d

SLOTS = [pd.Timedelta(hours=h, minutes=m) for h in range(7, 20) for m in (0, 15, 30, 45)]
def _grid(c, T, k):
    offs = np.arange(-k, 0) * np.timedelta64(1, "m")
    g = pd.DatetimeIndex((T.values[:, None] + offs[None, :]).ravel()).tz_localize("UTC")
    return c.reindex(g).values.reshape(len(T), k)
def _ref(x, nd, ns):
    return pd.DataFrame(x.reshape(nd, ns)).shift(1).rolling(40, min_periods=30).median().values.ravel()

def signals(mids):
    """mids: dict sym -> DataFrame indexed by UTC minute with column c (mid close). One row per weekday x 52 slots.
    Uses only minutes < T (closes T-16..T-1) and reference values from weekdays strictly before date(T)."""
    g = mids["XAUUSD"]["c"]
    days = pd.bdate_range(g.index[0].normalize(), g.index[-1].normalize(), tz="UTC")
    T = pd.DatetimeIndex((days.values[:, None] + np.array([s.to_timedelta64() for s in SLOTS])[None, :]).ravel()).tz_localize("UTC")
    nd, ns = len(days), len(SLOTS)
    full = np.ones(len(T), bool); n = {}
    for s in ["EURUSD", "GBPUSD", "USDJPY"]:
        M = _grid(mids[s]["c"], T, 6); ok = ~np.isnan(M).any(1); full &= ok
        r5 = np.log(M[:, -1] / M[:, 0]); a5 = np.where(ok, np.abs(r5), np.nan)
        med = _ref(a5, nd, ns)
        with np.errstate(invalid="ignore", divide="ignore"):
            n[s] = np.where(med > 0, r5 / med, np.nan)
        n[s + "_med"] = med
    G = _grid(g, T, 16); gok = ~np.isnan(G).any(1); full &= gok
    gm5 = G[:, -1] - G[:, -6]; gm15 = G[:, -1] - G[:, 0]
    gmed5 = _ref(np.where(gok, np.abs(gm5), np.nan), nd, ns); gmed15 = _ref(np.where(gok, np.abs(gm15), np.nan), nd, ns)
    A = -n["EURUSD"]; Bv = -n["GBPUSD"]; Cv = n["USDJPY"]
    mag = np.median(np.abs(np.c_[A, Bv, Cv]), axis=1)
    allpos = (A > 0) & (Bv > 0) & (Cv > 0); allneg = (A < 0) & (Bv < 0) & (Cv < 0)
    gold_ok = (np.abs(gm5) > 0) & (np.abs(gm5) <= 0.75 * gmed5)
    has_T = pd.Series(True, index=g.index[g.index.isin(T)]).reindex(T, fill_value=False).values
    reason = np.full(len(T), "ok", dtype=object)
    reason[~gold_ok] = "gold_move"
    reason[~(mag >= 1.25)] = "weak_consensus"
    reason[~(allpos | allneg)] = "no_consensus"
    reason[np.isnan(gmed5) | np.isnan(gmed15) | np.isnan(n["EURUSD_med"]) | np.isnan(n["GBPUSD_med"]) | np.isnan(n["USDJPY_med"])] = "ref_short"
    reason[full & ~has_T] = "no_entry_bar"
    reason[~full] = "missing_minutes"
    side = np.where(reason == "ok", np.where(allpos, -1, 1), 0).astype(int)  # USD strength -> SELL gold
    return pd.DataFrame(dict(T=T, A=A, B=Bv, C=Cv, mag=mag, gm5=gm5, gmed5=gmed5, gmed15=gmed15, side=side, reason=reason,
                             sl=np.maximum(1.5 * gmed15, 1.0)))

def regimes(m1, T):
    h = m1[["o", "h", "l", "c"]].resample("1h", label="left", closed="left").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    pc = h.c.shift(1); tr = pd.concat([h.h - h.l, (h.h - pc).abs(), (h.l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean(); up = h.h.diff(); dn = -h.l.diff()
    pdi = 100 * pd.Series(np.where((up > dn) & (up > 0), up, 0.0), h.index).ewm(alpha=1 / 14, adjust=False).mean() / atr
    mdi = 100 * pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), h.index).ewm(alpha=1 / 14, adjust=False).mean() / atr
    adx = (100 * (pdi - mdi).abs() / (pdi + mdi)).ewm(alpha=1 / 14, adjust=False).mean()
    p80 = atr.rolling("365D", min_periods=1000).quantile(0.8)
    f = pd.DataFrame({"adx": adx.values, "atr": atr.values, "p80": p80.values}, index=h.index + pd.Timedelta(hours=1))
    gg = pd.merge_asof(pd.DataFrame({"T": T}), f.reset_index(names="avail"), left_on="T", right_on="avail")
    return (np.where(gg.adx > 25, "trend", np.where(gg.adx < 20, "range", "mid")),
            np.where(gg.p80.isna(), "na", np.where(gg.atr > gg.p80, "highvol", "normal")))

WEEKS = None; IDX = None
def weekly(t, x):
    return pd.Series(np.asarray(x, float)).groupby(B.week_ids(t)).sum().reindex(WEEKS, fill_value=0.0).values
def bounds(w):
    bm = w[IDX].mean(1)
    return dict(mean=round(float(w.mean()), 4), lower=round(float(np.quantile(bm, 0.05 / FAM)), 4), upper=round(float(np.quantile(bm, 1 - 0.05 / FAM)), 4))
def ledgers(df, tr):
    tr = tr.copy(); tr["base"] = tr.gross - 0.25; tr["stress"] = tr.gross - 0.65
    tr["execu"] = tr.gross - 0.5 * (df.spo.values[tr.entry.values] + df.spc.values[tr.exit_bar.values]) - 0.08 - 0.10
    return tr
def summarize(tr, col="base"):
    if len(tr) == 0: return dict(n=0)
    s = E.stats(tr[col].values, tr.R.values); s["E_R"] = round(float((tr[col] / tr.R).mean()), 4); return s

def main():
    global WEEKS, IDX
    fx("progress", "S1: building mid cache", task=TASK, pct=5, status="ok")
    build_cache(); mids = {s: load_mid(s) for s in SYMS}
    mids = {s: d[d.index < DEV1] for s, d in mids.items()}  # DEV only
    for s, d in mids.items(): log(s, len(d), d.index[0], d.index[-1])
    sp = f"{CA}/signals.parquet"
    sig = pd.read_parquet(sp) if os.path.exists(sp) else signals(mids)
    if not os.path.exists(sp): sig.to_parquet(sp)
    sig = sig[(sig['T'] >= DEV0) & (sig['T'] < DEV1)].reset_index(drop=True)
    m1 = mids["XAUUSD"]
    dd = m1.between_time("07:00", "19:59").index.normalize().unique()
    sched = sig[sig['T'].dt.normalize().isin(dd)]
    cov = float((sched.reason != "missing_minutes").mean()); reasons = sched.reason.value_counts().to_dict(); log("coverage", cov, reasons)
    inv = json.load(open(f"{OUT}/tests/invariance_result.json")); assert inv["pass"], "invariance failed"
    df = m1.reset_index(names="t"); df["t"] = df.t.dt.tz_localize(None)
    pos = pd.Series(np.arange(len(df)), index=pd.DatetimeIndex(df.t))
    q = sig[sig.reason == "ok"].copy()
    q["ent"] = pos.reindex(q['T'].dt.tz_localize(None)).values.astype(int); q["i"] = q.ent - 1
    adxr, vol = regimes(m1, q['T'].reset_index(drop=True)); q["adx_reg"] = adxr; q["vol_reg"] = vol
    ctl_side = np.sign(q.gm5.values).astype(int)  # gold continuation of own 5-min move (gm5 != 0 by rule)
    def go(side):
        return ledgers(df, E.run(df, q.i.values, side, q.sl.values, np.full(len(q), 1e9), HOLD, lock=True, gap_fill=True))
    S1 = go(q.side.values).join(q.set_index("i")[["adx_reg", "vol_reg", "mag", "gm5"]], on="i"); CTL = go(ctl_side)
    S1.to_parquet(f"{CA}/trades_s1.parquet"); CTL.to_parquet(f"{CA}/trades_ctl.parquet")
    fx("progress", "S1: trades done", task=TASK, pct=60, status="ok")
    WEEKS = B.week_ids(pd.date_range(DEV0 - pd.Timedelta(days=DEV0.weekday()), DEV1, freq="W-MON")); W = len(WEEKS)
    IDX = np.random.Generator(np.random.PCG64(SEED_BS)).integers(0, W, size=(REPS, W), dtype=np.int64)
    res = dict(data="Dukascopy M1 bid/ask XAUUSD+EURUSD+GBPUSD+USDJPY (SUBSTITUTE, not IC); execution on XAUUSD M1 mid bars (PREREG deviation)",
               dev=[str(DEV0.date()), "2026-10-09 (last local bar)"], coverage=round(cov, 4), skip_reasons=reasons, weeks=W,
               signals_by_side={"BUY": int((q.side > 0).sum()), "SELL": int((q.side < 0).sum())})
    led = {c: dict(stats=summarize(S1, c), bound=bounds(weekly(S1.t_entry, S1[c]))) for c in ["gross", "base", "stress", "execu"]}
    res["ledgers"] = led
    res["control_cont"] = summarize(CTL, "base")
    inc = bounds(weekly(S1.t_entry, S1.base) - weekly(CTL.t_entry, CTL.base)); res["incremental_vs_cont"] = inc
    res["active_weeks"] = int(len(np.unique(B.week_ids(S1.t_entry)))) if len(S1) else 0
    yr = pd.DatetimeIndex(S1.t_entry).year
    res["per_year"] = {str(y): summarize(S1[yr == y]) for y in sorted(set(yr))}
    res["per_adx"] = {k: summarize(g) for k, g in S1.groupby("adx_reg")}; res["per_vol"] = {k: summarize(g) for k, g in S1.groupby("vol_reg")}
    res["per_side"] = {("BUY" if k > 0 else "SELL"): summarize(g) for k, g in S1.groupby("side")}
    tdays = len(dd[(dd >= DEV0) & (dd < DEV1)]); res["trading_days"] = int(tdays); res["trades_per_day"] = round(len(S1) / tdays, 3)
    res["IS_2024"] = summarize(S1[yr == 2024]); res["WF_OOS_2025_2026"] = summarize(S1[yr >= 2025])
    res["exit_kinds"] = S1.exit_kind.value_counts().to_dict()
    json.dump(res, open(f"{CA}/res_partial.json", "w"), indent=1, default=str)
    t = pd.DatetimeIndex(df.t); hr = t.hour.values
    nxt = np.r_[df.t.values[HOLD:], np.repeat(df.t.values[-1:], HOLD)]
    elig = (hr >= 7) & (hr <= 19) & ((nxt - df.t.values) == np.timedelta64(HOLD, "m"))
    rnd = [ledgers(df, E.run(df, p, S1.side.values, S1.R.values, np.full(len(S1), 1e9), HOLD, lock=True))
           for p in E.matched_random(df, S1, draws=500, seed=SEED_RAND, eligible=elig)]
    RND = pd.concat(rnd, ignore_index=True)
    res["random"] = dict(draws=500, E_base=round(float(RND.base.mean()), 4),
                         bs=B.weekly_bootstrap(S1.t_entry, S1.base.values, RND.t_entry, RND.base.values, reps=2000))
    res["engine_bs_base"] = B.weekly_bootstrap(S1.t_entry, S1.base.values, reps=2000)
    mtp = "/workspace/fx-research/results/multiple_testing.json"; mt = json.load(open(mtp))
    if not mt.get("note_audit_step3_s1_20261217"):
        mt["N_TRIALS"] = int(mt["N_TRIALS"]) + 1; mt["Z_BONF"] = round(NormalDist().inv_cdf(1 - 0.05 / mt["N_TRIALS"]), 3)
        mt["note_audit_step3_s1_20261217"] = "+1 S1 USD Consensus Lag (audit batch step 3b, base cell only)"
        json.dump(mt, open(mtp, "w"), indent=1)
    res["N_TRIALS"] = mt["N_TRIALS"]; res["Z_BONF"] = mt["Z_BONF"]
    b = led["base"]; n = len(S1)
    if cov < 0.90 or not inv["pass"]: v = "DATA_REVIEW"
    elif n < 300 or res["active_weeks"] < 40: v = "INSUFFICIENT"
    elif inc["upper"] <= 0: v = "REJECT_MECHANISM"
    elif b["bound"]["upper"] < 0: v = "REJECT_NET"
    elif b["bound"]["lower"] > 0 and (led["stress"]["stats"]["E"] <= 0 or led["execu"]["stats"]["E"] <= 0): v = "FAIL_ROBUSTNESS"
    elif b["bound"]["lower"] <= 0: v = "INSUFFICIENT"
    elif b["stats"]["PF"] >= 1.10 and led["stress"]["stats"]["E"] > 0 and led["execu"]["stats"]["E"] > 0 and inc["lower"] > 0: v = "PASS"
    else: v = "INCONCLUSIVE"
    res["verdict"] = v; res["clean_incidents_file"] = os.path.exists(f"{CA}/clean_incidents.csv")
    json.dump(res, open(f"{OUT}/results.json", "w"), indent=1, default=str)
    sig.to_parquet(f"{OUT}/signals.parquet"); S1.to_parquet(f"{OUT}/trades.parquet")
    pd.DataFrame({"week": WEEKS, "s1_base": weekly(S1.t_entry, S1.base), "cont_base": weekly(CTL.t_entry, CTL.base)}).to_csv(f"{OUT}/weekly.csv", index=False)
    pd.DataFrame([dict(test=f"S1_{k}", **v["bound"]) for k, v in led.items()] + [dict(test="S1_minus_CONT", **inc)]).to_csv(f"{OUT}/bounds.csv", index=False)
    log("VERDICT", v); fx("progress", f"S1 done: {v}", task=TASK, pct=90, status="ok")

if __name__ == "__main__":
    main()
