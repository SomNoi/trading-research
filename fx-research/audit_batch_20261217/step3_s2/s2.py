#!/usr/bin/env python3
"""Step 3a: S2 Variance Concentration Switch (XAUUSD-PREREG-v1 S2) on Dukascopy M1 bid/ask (SUBSTITUTE, not IC).
Watch-only research. Frozen per step3_s2/PREREG.md. Resumable: every stage checkpoints to OUT/cache."""
import sys, os, json, glob, time, numpy as np, pandas as pd
from statistics import NormalDist
sys.path.insert(0, "/workspace/fx-research"); sys.path.insert(0, "/workspace/fx-research/engine"); sys.path.append("/workspace/fx-research/scripts")
import engine as E, bootstrap as B
try:
    from fleet import fx
except Exception:
    def fx(*a, **k): pass
OUT = "/workspace/fx-research/audit_batch_20261217/step3_s2"; CA = f"{OUT}/cache"; RAW = "/workspace/fx-research/data/raw/XAUUSD"
DEV0, DEV1 = pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2026-10-10", tz="UTC")
LOAD0 = "2023-10"; HOLD = 15; SEED_RAND = 20261217; SEED_BS = 2532027; REPS = 50_000; FAM = 7
TASK = "audit_step3_s2"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

# ------------------------------------------------------------------ stage 1: per-month mid cache (resumable)
def build_cache():
    os.makedirs(CA, exist_ok=True); inc = []
    months = sorted(os.path.basename(p)[4:11] for p in glob.glob(f"{RAW}/bid_*.parquet"))
    months = [m for m in months if m >= LOAD0]
    for m in months:
        fp = f"{CA}/mid_{m}.parquet"
        if os.path.exists(fp): continue
        b = pd.read_parquet(f"{RAW}/bid_{m}.parquet"); a = pd.read_parquet(f"{RAW}/ask_{m}.parquet")
        j = b.join(a, how="inner", lsuffix="_b", rsuffix="_a")
        bad = j.isna().any(axis=1) | (j.close_a < j.close_b) | (j.open_a < j.open_b)
        if bad.sum(): inc.append(dict(month=m, dropped_bad_rows=int(bad.sum()), lost_unmatched=int(len(b) + len(a) - 2 * len(j))))
        j = j[~bad]
        d = pd.DataFrame({"o": (j.open_b + j.open_a) / 2, "h": (j.high_b + j.high_a) / 2, "l": (j.low_b + j.low_a) / 2,
                          "c": (j.close_b + j.close_a) / 2, "spo": j.open_a - j.open_b, "spc": j.close_a - j.close_b}, index=j.index)
        d.to_parquet(fp + ".tmp"); os.replace(fp + ".tmp", fp); log("cached", m, len(d))
    if inc: pd.DataFrame(inc).to_csv(f"{CA}/clean_incidents.csv", index=False)
    return months

def load_mid():
    fs = sorted(glob.glob(f"{CA}/mid_*.parquet"))
    d = pd.concat([pd.read_parquet(f) for f in fs]); d = d[~d.index.duplicated()].sort_index()
    d.index = pd.DatetimeIndex(d.index).tz_convert("UTC")
    return d

# ------------------------------------------------------------------ signal function (pure, causal)
SLOTS = [pd.Timedelta(hours=h, minutes=m) for h in range(7, 20) for m in (0, 15, 30, 45)]
def signals(m1):
    """m1: DataFrame indexed by UTC minute with column c (mid close). Returns one row per scheduled decision
    (weekday x 52 slots) with C, move, Q25, Q75, MED, side, branch, reason. Uses only minutes < T and days < date(T)."""
    c = m1["c"]
    first = c.index[0].normalize(); last = c.index[-1].normalize()
    days = pd.bdate_range(first, last, tz="UTC")
    T = (days.values[:, None] + np.array([s.to_timedelta64() for s in SLOTS])[None, :]).ravel()
    T = pd.DatetimeIndex(T).tz_localize("UTC")
    offs = np.arange(-16, 0) * np.timedelta64(1, "m")
    grid = pd.DatetimeIndex((T.values[:, None] + offs[None, :]).ravel()).tz_localize("UTC")
    M = c.reindex(grid).values.reshape(len(T), 16)
    full = ~np.isnan(M).any(1)
    r = np.diff(M, axis=1); r2 = r ** 2; ss = r2.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        C = np.where(full & (ss > 0), r2.max(1) / ss, np.nan)
    move = M[:, -1] - M[:, 0]; A = np.where(np.isfinite(C), np.abs(move), np.nan)
    nd, ns = len(days), len(SLOTS)
    Cp = pd.DataFrame(C.reshape(nd, ns)); Ap = pd.DataFrame(A.reshape(nd, ns))
    q25 = Cp.shift(1).rolling(40, min_periods=30).quantile(0.25).values.ravel()
    q75 = Cp.shift(1).rolling(40, min_periods=30).quantile(0.75).values.ravel()
    med = Ap.shift(1).rolling(40, min_periods=30).median().values.ravel()
    entry_ok = c.index.isin(T); has_T = pd.Series(True, index=c.index[entry_ok]).reindex(T, fill_value=False).values
    reason = np.full(len(T), "", dtype=object)
    reason[:] = "ok"
    sgn = np.sign(move)
    cont = (C <= q25); fade = (C >= q75)
    reason[~(cont | fade)] = "mid_C"
    reason[np.abs(move) < med] = "small_move"
    reason[(np.abs(move) == 0)] = "small_move"
    reason[np.isnan(q25) | np.isnan(med)] = "ref_short"
    reason[np.isfinite(C) & ~has_T] = "no_entry_bar"
    reason[full & ~(ss > 0)] = "zero_var"
    reason[~full] = "missing_minutes"
    side = np.where(reason == "ok", np.where(cont, sgn, -sgn), 0).astype(int)
    branch = np.where(reason == "ok", np.where(cont, "cont", "fade"), "")
    return pd.DataFrame(dict(T=T, C=C, move=move, A=A, Q25=q25, Q75=q75, MED=med, side=side, branch=branch, reason=reason,
                             sl=np.maximum(1.5 * med, 1.0)))

# ------------------------------------------------------------------ regimes (H1, last completed bar before T)
def regimes(m1, T):
    h = m1[["o", "h", "l", "c"]].resample("1h", label="left", closed="left").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    pc = h.c.shift(1); tr = pd.concat([h.h - h.l, (h.h - pc).abs(), (h.l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    up = h.h.diff(); dn = -h.l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    pdi = 100 * pd.Series(pdm, h.index).ewm(alpha=1 / 14, adjust=False).mean() / atr
    mdi = 100 * pd.Series(mdm, h.index).ewm(alpha=1 / 14, adjust=False).mean() / atr
    adx = (100 * (pdi - mdi).abs() / (pdi + mdi)).ewm(alpha=1 / 14, adjust=False).mean()
    p80 = atr.rolling("365D", min_periods=1000).quantile(0.8)
    f = pd.DataFrame({"adx": adx.values, "atr": atr.values, "p80": p80.values}, index=h.index + pd.Timedelta(hours=1))  # available at bar close
    g = pd.merge_asof(pd.DataFrame({"T": T}), f.reset_index(names="avail"), left_on="T", right_on="avail", allow_exact_matches=True)
    adxr = np.where(g.adx > 25, "trend", np.where(g.adx < 20, "range", "mid"))
    vol = np.where(g.p80.isna(), "na", np.where(g.atr > g.p80, "highvol", "normal"))
    return adxr, vol

# ------------------------------------------------------------------ bootstrap per spec
def week_index():
    mondays = pd.date_range(DEV0 - pd.Timedelta(days=DEV0.weekday()), DEV1, freq="W-MON")
    return B.week_ids(mondays)
WEEKS = None
def weekly(t, x):
    s = pd.Series(np.asarray(x, float)).groupby(B.week_ids(t)).sum()
    return s.reindex(WEEKS, fill_value=0.0).values
IDX = None
def bounds(w):
    bm = w[IDX].mean(1)
    return dict(mean=round(float(w.mean()), 4), lower=round(float(np.quantile(bm, 0.05 / FAM)), 4), upper=round(float(np.quantile(bm, 1 - 0.05 / FAM)), 4))

def ledgers(df, tr):
    spo = df.spo.values; spc = df.spc.values
    tr = tr.copy()
    tr["base"] = tr.gross - 0.25; tr["stress"] = tr.gross - 0.65
    tr["execu"] = tr.gross - 0.5 * (spo[tr.entry.values] + spc[tr.exit_bar.values]) - 0.08 - 0.10
    return tr

def summarize(tr, col="base"):
    if len(tr) == 0: return dict(n=0)
    s = E.stats(tr[col].values, tr.R.values); s["E_R"] = round(float((tr[col] / tr.R).mean()), 4)
    return s

def main():
    global WEEKS, IDX
    fx("progress", "S2: building per-month mid cache", task=TASK, pct=5, status="ok")
    build_cache(); m1 = load_mid(); log("m1 rows", len(m1), m1.index[0], m1.index[-1])
    m1 = m1[m1.index < DEV1]  # DEV only; confirmation set never loaded here
    sp = f"{CA}/signals.parquet"
    if os.path.exists(sp): sig = pd.read_parquet(sp)
    else:
        sig = signals(m1); sig.to_parquet(sp)
    sig = sig[(sig['T'] >= DEV0) & (sig['T'] < DEV1)].reset_index(drop=True)
    # coverage: scheduled slots on days with any 07:00-20:00 data
    dd = m1.between_time("07:00", "19:59").index.normalize().unique()
    sched = sig[sig['T'].dt.normalize().isin(dd)]
    cov = float((sched.reason != "missing_minutes").mean())
    reasons = sched.reason.value_counts().to_dict()
    log("coverage", cov, reasons)
    # ---- invariance test result must exist and pass before P&L
    inv = json.load(open(f"{OUT}/tests/invariance_result.json"))
    assert inv["pass"], "invariance test failed -> DATA_REVIEW, no P&L computed"
    df = m1.reset_index(names="t"); df["t"] = df.t.dt.tz_localize(None)
    pos = pd.Series(np.arange(len(df)), index=pd.DatetimeIndex(df.t))
    q = sig[sig.reason == "ok"].copy()
    q["ent"] = pos.reindex(q['T'].dt.tz_localize(None)).values.astype(int); q["i"] = q.ent - 1
    adxr, vol = regimes(m1, q['T'].reset_index(drop=True)); q["adx_reg"] = adxr; q["vol_reg"] = vol
    sgn = np.sign(q.move.values).astype(int)
    def go(side):
        tr = E.run(df, q.i.values, side, q.sl.values, np.full(len(q), 1e9), HOLD, cost=0.0, lock=True, gap_fill=True)
        return ledgers(df, tr)
    S2 = go(q.side.values); CONT = go(sgn); FADE = go(-sgn)
    meta = q.set_index("i")[["branch", "adx_reg", "vol_reg", "C", "move", "MED"]]
    S2 = S2.join(meta, on="i")
    S2.to_parquet(f"{OUT}/cache/trades_s2.parquet"); CONT.to_parquet(f"{CA}/trades_cont.parquet"); FADE.to_parquet(f"{CA}/trades_fade.parquet")
    fx("progress", "S2: trades done, running bootstrap/random", task=TASK, pct=60, status="ok")
    # ---- spec bootstrap
    WEEKS = week_index(); W = len(WEEKS)
    IDX = np.random.Generator(np.random.PCG64(SEED_BS)).integers(0, W, size=(REPS, W), dtype=np.int64)
    res = dict(data="Dukascopy XAUUSD M1 bid/ask (SUBSTITUTE, not IC); execution on M1 mid bars (PREREG deviation 2)",
               dev=[str(DEV0.date()), "2026-10-09 (last local bar)"], coverage=round(cov, 4), skip_reasons=reasons, weeks=W)
    led = {}
    for col in ["gross", "base", "stress", "execu"]:
        led[col] = dict(stats=summarize(S2, col), bound=bounds(weekly(S2.t_entry, S2[col])))
    res["ledgers"] = led
    inc = {}
    for nm, ctl in [("CONT", CONT), ("FADE", FADE)]:
        wd = weekly(S2.t_entry, S2.base) - weekly(ctl.t_entry, ctl.base)
        inc[nm] = dict(control=summarize(ctl, "base"), incremental=bounds(wd))
    res["incremental"] = inc
    res["active_weeks"] = int(len(np.unique(B.week_ids(S2.t_entry))))
    res["branch"] = {b: summarize(S2[S2.branch == b]) for b in ["cont", "fade"]}
    res["per_year"] = {str(y): summarize(g) for y, g in S2.groupby(pd.DatetimeIndex(S2.t_entry).year)}
    res["per_adx"] = {k: summarize(g) for k, g in S2.groupby("adx_reg")}
    res["per_vol"] = {k: summarize(g) for k, g in S2.groupby("vol_reg")}
    ndays = len(pd.DatetimeIndex(S2.t_entry).normalize().unique()); tdays = len(dd[(dd >= DEV0) & (dd < DEV1)])
    res["trades_per_day"] = round(len(S2) / tdays, 2); res["trading_days"] = int(tdays)
    yr = pd.DatetimeIndex(S2.t_entry).year
    res["IS_2024"] = summarize(S2[yr == 2024]); res["WF_OOS_2025_2026"] = summarize(S2[yr >= 2025])
    res["exit_kinds"] = S2.exit_kind.value_counts().to_dict()
    json.dump(res, open(f"{CA}/res_partial.json", "w"), indent=1, default=str)
    # ---- matched random (engine), 500 draws
    t = pd.DatetimeIndex(df.t); hr = t.hour.values
    nxt = np.r_[df.t.values[HOLD:], np.repeat(df.t.values[-1:], HOLD)]
    elig = (hr >= 7) & (hr <= 19) & ((nxt - df.t.values) == np.timedelta64(HOLD, "m"))
    picks = E.matched_random(df, S2, draws=500, seed=SEED_RAND, eligible=elig)
    rnd = []
    for k, p in enumerate(picks):
        rt = E.run(df, p, S2.side.values, S2.R.values, np.full(len(S2), 1e9), HOLD, lock=True); rnd.append(ledgers(df, rt))
    RND = pd.concat(rnd, ignore_index=True)
    res["random"] = dict(draws=500, stats=summarize(RND, "base"),
                         bs=B.weekly_bootstrap(S2.t_entry, S2.base.values, RND.t_entry, RND.base.values, reps=2000))
    res["engine_bs_base"] = B.weekly_bootstrap(S2.t_entry, S2.base.values, reps=2000)
    # ---- multiple testing
    mt = json.load(open("/workspace/fx-research/results/multiple_testing.json"))
    if not mt.get("note_audit_step3_s2_20261217"):
        mt["N_TRIALS"] = int(mt["N_TRIALS"]) + 1
        mt["Z_BONF"] = round(NormalDist().inv_cdf(1 - 0.05 / mt["N_TRIALS"]), 3)
        mt["note_audit_step3_s2_20261217"] = "+1 S2 Variance Concentration Switch (audit batch step 3a, base cell only)"
        json.dump(mt, open("/workspace/fx-research/results/multiple_testing.json", "w"), indent=1)
    res["N_TRIALS"] = mt["N_TRIALS"]; res["Z_BONF"] = mt["Z_BONF"]
    # ---- verdict (PREREG order)
    b = led["base"]; inc_c, inc_f = inc["CONT"]["incremental"], inc["FADE"]["incremental"]
    nb = {k: v.get("n", 0) for k, v in res["branch"].items()}
    clean_inc = os.path.exists(f"{CA}/clean_incidents.csv")
    if cov < 0.90 or not inv["pass"]: v = "DATA_REVIEW"
    elif inc_c["upper"] <= 0 or inc_f["upper"] <= 0: v = "REJECT_MECHANISM"
    elif b["bound"]["upper"] < 0: v = "REJECT_NET"
    elif b["bound"]["lower"] > 0 and (led["stress"]["stats"]["E"] <= 0 or led["execu"]["stats"]["E"] <= 0): v = "FAIL_ROBUSTNESS"
    elif len(S2) < 300 or res["active_weeks"] < 40 or min(nb.get("cont", 0), nb.get("fade", 0)) < 75 or b["bound"]["lower"] <= 0: v = "INSUFFICIENT"
    elif (b["stats"]["PF"] >= 1.10 and led["stress"]["stats"]["E"] > 0 and led["execu"]["stats"]["E"] > 0 and inc_c["lower"] > 0 and inc_f["lower"] > 0): v = "PASS"
    else: v = "INCONCLUSIVE"
    res["verdict"] = v; res["clean_incidents_file"] = clean_inc
    json.dump(res, open(f"{OUT}/results.json", "w"), indent=1, default=str)
    # required outputs
    sig.to_parquet(f"{OUT}/signals.parquet"); S2.to_parquet(f"{OUT}/trades.parquet")
    pd.DataFrame({"week": WEEKS, "s2_base": weekly(S2.t_entry, S2.base), "cont_base": weekly(CONT.t_entry, CONT.base),
                  "fade_base": weekly(FADE.t_entry, FADE.base)}).to_csv(f"{OUT}/weekly.csv", index=False)
    rows = [dict(test=f"S2_{k}", **v["bound"]) for k, v in led.items()] + [dict(test=f"S2_minus_{k}", **v["incremental"]) for k, v in inc.items()]
    pd.DataFrame(rows).to_csv(f"{OUT}/bounds.csv", index=False)
    log("VERDICT", v); fx("progress", f"S2 done: {v}", task=TASK, pct=90, status="ok")

if __name__ == "__main__":
    main()
