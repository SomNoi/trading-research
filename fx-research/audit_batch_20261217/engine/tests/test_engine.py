#!/usr/bin/env python3
"""Step-0 engine tests (no pytest on the box; plain runner). Watch-only.
1) Lookahead test: appending future bars never changes past signals/trades -- SIW v6 (fixed), SIW v2 (R249), R253 CM touches, generic engine trades.
   Also shows the OLD keep-later dedupe FAILS this test (expected failure, documents the bug).
2) Purge unit tests. 3) One-position unit tests. 4) Execution unit tests (SL-first, gap fill, time exit)."""
import sys, importlib.util, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/engine")
import engine as E
def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
siw6 = load_mod("siw_causal", "/workspace/fx-research/engine/siw_causal.py")
siw2 = load_mod("siw_v2", "/workspace/fx-research/engine/siw_v2_r249.py")
cm = load_mod("cm_engine", "/workspace/fx-research/cm_pullback_20261216/engine.py")

RESULTS = []
import functools
print = functools.partial(print, flush=True)
def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail)); print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))

def siw_frame(df):
    return siw6.prep(pd.DataFrame(dict(t=(pd.DatetimeIndex(df.t).asi8 // 10**6), o=df.o.values, h=df.h.values, l=df.l.values, c=df.c.values)))

def past_equal(a, b, cols):
    if len(a) != len(b): return False
    for c in cols:
        if not np.array_equal(np.asarray(a[c]), np.asarray(b[c])): return False
    return True

def lookahead(df, cuts, label):
    """cuts: list of bar indices; data truncated AFTER bar cut (bars 0..cut kept) vs full data; compare signals with i <= cut - margin."""
    full6 = siw_frame(df)
    raw_full = siw6.detect(full6, dict(dedupe=1))                      # fixed default = raw causal
    bug_full = siw6.detect(full6, dict(dedupe=1, dedupe_mode="later_BUGGY"))
    f2 = siw_frame(df); v2_full = siw2.detect(f2, dict(dedupe=1))
    T_full = cm.touches(df)[0]
    # generic engine trades from fixed SIW signals, v4 exits, one position
    side_full = np.where(raw_full.dir.values == "B", 1, -1)
    tr_full = E.run(df, raw_full.i.values, side_full, 10.0, 20.0, 2, lock=True)
    # R253-style trades: touches, ATR exits, T=24, one position
    atr = T_full.atr.values
    cm_full = E.run(df, T_full.i.values, T_full.side.values, 1.625 * atr, 1.515 * atr, 24, lock=True)
    fails = dict(siw6_fixed=0, siw2=0, cm_touches=0, engine_siw_trades=0, engine_cm_trades=0); bug_detected = 0
    for cut in cuts:
        sub = df.iloc[:cut + 1].reset_index(drop=True)
        s6 = siw_frame(sub)
        r_sub = siw6.detect(s6, dict(dedupe=1)); b_sub = siw6.detect(s6, dict(dedupe=1, dedupe_mode="later_BUGGY"))
        v2_sub = siw2.detect(siw_frame(sub), dict(dedupe=1))
        T_sub = cm.touches(sub)[0]
        # signals: compare those with i <= cut-1 (a signal at i needs bar i closed; entry bar i+1 may be absent -> entry cols differ, so compare i/dir only)
        # signals decided at the close of bar i need only bars <= i, so compare every signal with i <= cut (cut = last bar present)
        lim = cut
        a = raw_full[raw_full.i <= lim]; b = r_sub[r_sub.i <= lim]
        if not past_equal(a, b, ["i", "dir", "kind", "k_tag"]): fails["siw6_fixed"] += 1
        # SIW v2 detect() never evaluates the last bar of its input (loop stops at len-1), so compare i <= cut-1
        a = v2_full[v2_full.i <= cut - 1]; b = v2_sub[v2_sub.i <= cut - 1]
        if not past_equal(a, b, ["i", "dir", "kind"]): fails["siw2"] += 1
        # R253 touches(): the stored list drops touches with i + 24 >= len (needs its future outcome window), so compare i <= cut - 24
        a = T_full[T_full.i <= cut - 24]; b = T_sub[T_sub.i <= cut - 24]
        if not past_equal(a, b, ["i", "side", "touch"]) or not np.allclose(a.maxdist.values, b.maxdist.values): fails["cm_touches"] += 1
        ab = bug_full[bug_full.i <= lim]; bb = b_sub[b_sub.i <= lim]
        if not past_equal(ab, bb, ["i", "dir"]): bug_detected += 1
        # trades: compare trades whose exit bar <= cut (fully resolved inside the truncated data) and whose signal <= lim
        sd = np.where(r_sub.dir.values == "B", 1, -1)
        tr_sub = E.run(sub, r_sub.i.values, sd, 10.0, 20.0, 2, lock=True)
        a = tr_full[tr_full.exit_bar <= cut - 1]; b = tr_sub[tr_sub.exit_bar <= cut - 1]
        if not past_equal(a, b, ["i", "side", "exit_bar", "exit_kind"]) or not np.allclose(a.gross.values, b.gross.values): fails["engine_siw_trades"] += 1
        cm_sub = E.run(sub, T_sub.i.values, T_sub.side.values, 1.625 * T_sub.atr.values, 1.515 * T_sub.atr.values, 24, lock=True)
        # trades: exit_bar <= cut-1 so the lock state at the next decision is resolved; signals limited to i <= cut-24 because R253 touches()
        # drops its last 24 bars (future-window filter in the stored list, not in the signal itself)
        a = cm_full[(cm_full.exit_bar <= cut - 1) & (cm_full.i <= cut - 24)]; b = cm_sub[(cm_sub.exit_bar <= cut - 1) & (cm_sub.i <= cut - 24)]
        if not past_equal(a, b, ["i", "side", "exit_bar", "exit_kind"]) or not np.allclose(a.gross.values, b.gross.values): fails["engine_cm_trades"] += 1
    n = len(cuts)
    for k, v in fails.items():
        check(f"lookahead[{label}] {k}: {n - v}/{n} cuts unchanged", v == 0)
    # targeted cuts: end the data exactly at a raw signal L whose NEXT bar L+1 is a same-side signal.
    # live=True keeps the last bar as a candidate signal (as a bar-close watcher sees it).
    ri = raw_full.i.values; rd = raw_full.dir.values
    pairs = [int(ri[k]) for k in range(len(ri) - 1) if ri[k + 1] == ri[k] + 1 and rd[k + 1] == rd[k]]
    tgt = pairs[:: max(1, len(pairs) // 15)][:15]
    bug_chg = fix_chg = 0
    for L in tgt:
        sub = df.iloc[:L + 1].reset_index(drop=True); s6 = siw_frame(sub)
        b_sub = siw6.detect(s6, dict(dedupe=1, dedupe_mode="later_BUGGY", live=True))
        f_sub = siw6.detect(s6, dict(dedupe=1, live=True))
        if (b_sub.i == L).any() and not (bug_full.i == L).any(): bug_chg += 1
        if (f_sub.i == L).any() != (raw_full.i == L).any(): fix_chg += 1
    check(f"lookahead[{label}] fixed SIW unchanged at targeted pair boundaries", fix_chg == 0, f"changed {fix_chg}/{len(tgt)}")
    check(f"lookahead[{label}] OLD keep-later dedupe detected as lookahead (expected)", bug_chg > 0,
          f"random cuts changed {bug_detected}/{n}; targeted boundary cuts changed {bug_chg}/{len(tgt)}")

def unit_purge():
    i = np.arange(90, 110)
    m = E.purge_mask(i, 120, 24)          # keep i+24 < 120 -> i < 96
    check("purge: max_hold=24 keeps i<96 only", np.array_equal(i[m], np.arange(90, 96)), str(i[m].tolist()))
    m2 = E.purge_mask(i, 120, 2)
    check("purge: max_hold=2 keeps i<118", np.array_equal(i[m2], np.arange(90, 110)))
    t = pd.date_range("2020-12-31 23:00", periods=30, freq="5min", tz="UTC")
    ci = E.first_bar_at_or_after(t, pd.Timestamp("2021-01-01", tz="UTC"))
    check("purge: first_bar_at_or_after finds cutoff bar", ci == 12, f"ci={ci}")
    # boundary: outcome window ending exactly at cutoff bar is purged
    check("purge: window ending exactly on cutoff bar is dropped", not E.purge_mask([95], 120, 25)[0] and E.purge_mask([94], 120, 25)[0])

def unit_one_position():
    sig = np.array([10, 11, 12, 13, 20, 21]); ex = np.array([12, 12, 13, 14, 20, 22])
    k = E.one_position(sig, ex)
    # take 10 (exit 12) -> 11,12 blocked (12>=12 allowed!) ; rule: L >= exit_bar -> 12 allowed
    # take 10 (exits bar 12) -> 11 blocked (still open at close 11); 12 allowed (closed at close 12); 12 exits 13 -> 13 allowed;
    # 13 exits 14 -> 20 allowed; 20 exits intrabar on 20 -> 21 allowed (closed before close of 21)
    check("one_position: signal at exit-bar close allowed, earlier blocked", k.tolist() == [True, False, True, True, True, True], str(k.tolist()))
    sig2 = np.array([10, 11, 12, 14, 15]); ex2 = np.array([13, 12, 13, 16, 16])
    k2 = E.one_position(sig2, ex2)
    check("one_position: hand case 2", k2.tolist() == [True, False, False, True, False], str(k2.tolist()))
    # overlapping never happens: entries after previous exit
    rnd = np.random.default_rng(1); s = np.sort(rnd.choice(5000, 800, replace=False)); e = s + 1 + rnd.integers(0, 24, len(s))
    kk = E.one_position(s, e); ts = s[kk]; te = e[kk]
    check("one_position: no two kept trades overlap", np.all(ts[1:] >= te[:-1]))
    # causal: decision for signal k does not depend on later signals
    kk2 = E.one_position(s[:300], e[:300])
    check("one_position: prefix-invariant (causal)", np.array_equal(kk[:300], kk2))

def unit_exec():
    # bars: entry bar hits both SL and TP -> SL first
    o = np.array([100, 100, 100, 100.0]); h = np.array([100, 103, 100, 100.0]); l = np.array([100, 97, 100, 100.0]); c = np.array([100, 100, 100, 100.0])
    S = E.simulate(o, h, l, c, [1], [1], 2.0, 2.0, 2)
    check("exec: SL first when SL and TP in same bar", S["exit_kind"][0] == "SL" and S["gross"][0] == -2.0)
    # gap through SL at next bar open -> fill at open
    o = np.array([100, 100, 95, 95.0]); h = np.array([100, 100.5, 96, 95.0]); l = np.array([100, 99.5, 94, 95.0]); c = np.array([100, 100, 95, 95.0])
    S = E.simulate(o, h, l, c, [1], [1], 2.0, 5.0, 3)
    check("exec: gap through SL fills at bar open", S["exit_kind"][0] == "SL" and S["gross"][0] == -5.0, str(S["gross"][0]))
    S = E.simulate(o, h, l, c, [1], [1], 2.0, 5.0, 3, gap_fill=False)
    check("exec: legacy no-gap fills at threshold", S["gross"][0] == -2.0)
    # time exit at close of entry+T-1; short side
    o = np.array([100, 100, 100, 100.0]); h = np.array([100, 100.5, 100.5, 100.0]); l = np.array([100, 99.5, 99.0, 100.0]); c = np.array([100, 100, 99.2, 100.0])
    S = E.simulate(o, h, l, c, [1], [-1], 10.0, 20.0, 2)
    check("exec: time exit at close of L+2, short", S["exit_kind"][0] == "TIME" and abs(S["gross"][0] - 0.8) < 1e-9 and S["exit_bar"][0] == 2)

def unit_bootstrap():
    sys.path.insert(0, "/workspace/fx-research/engine"); import bootstrap as B
    t = pd.date_range("2024-01-01", periods=2000, freq="3h", tz="UTC")
    rng = np.random.default_rng(0); x = rng.normal(0, 1, 2000)
    r = B.weekly_bootstrap(t, x, reps=500)
    check("bootstrap: null mean -> p vs zero not extreme", 0.05 < r["p_vs_zero"] < 0.95, str(r))
    r2 = B.weekly_bootstrap(t, x + 1.0, reps=500)
    check("bootstrap: strong positive mean -> p vs zero ~0", r2["p_vs_zero"] < 0.01, str(r2["p_vs_zero"]))

if __name__ == "__main__":
    ic = E.load_ic_m5(); dk = E.load_duka_m5().iloc[-120000:].reset_index(drop=True)  # last ~1.7y of substitute data (runtime)
    rng = np.random.default_rng(7)
    lookahead(ic, sorted(rng.integers(2000, len(ic) - 50, 10).tolist()), "IC BID XAUUSD M5 2025-05-14..2026-10-09")
    lookahead(dk, sorted(rng.integers(5000, len(dk) - 50, 10).tolist()), "Dukascopy-like XAUUSD M5 last 120000 bars to 2026-10-09")
    unit_purge(); unit_one_position(); unit_exec(); unit_bootstrap()
    npass = sum(r[1] for r in RESULTS); print(f"SUMMARY: {npass}/{len(RESULTS)} passed")
    sys.exit(0 if npass == len(RESULTS) else 1)
