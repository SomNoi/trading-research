"""UNPROVEN STRATEGIES. FX-Research R252 (IC BID XAUUSD M5, 2025-05..2026-10): every SIW K tag and side had NEGATIVE
expectancy in-sample and out-of-sample (E -0.19..-0.99 USD per 0.01 lot trade). Engulfing/classic candles: no edge in R-series.
These are here for mechanics + the contest, NOT because they have an edge. Dry-run default.

Bar = dict(t=open_time_epoch_seconds, o,h,l,c). Bars passed in are CLOSED bars, oldest first; the last one is L.
"""
from typing import List, Optional, Dict

def ema(vals: List[float], n: int) -> List[float]:
    k = 2.0 / (n + 1); out = []; e = None
    for v in vals:
        e = v if e is None else v * k + e * (1 - k)
        out.append(e)
    return out

def _body(b): return abs(b["c"] - b["o"])
def _rng(b): return b["h"] - b["l"]
def _green(b): return b["c"] > b["o"]
def _red(b): return b["c"] < b["o"]

def siw_signal_at(bars: List[dict], i: int, e21: List[float], e55: List[float]) -> Optional[Dict]:
    """SIW star-in-wick rule v6 (per siw-star-in-wick skill; ENG uses non-strict <=/>= with $0 tolerance, matching siw.py), signal bar L = bars[i]. Returns dict(side, kind, k_tag) or None.
    Dedupe (keep later of consecutive same-side signals) is a backtest-only look-ahead; live we simply hold one position at a time."""
    if i < 56: return None
    L, P = bars[i], bars[i - 1]
    if e21[i] > e55[i]: side = "BUY"
    elif e21[i] < e55[i]: side = "SELL"
    else: return None
    buy = side == "BUY"
    if buy and not _red(P): return None
    if (not buy) and not _green(P): return None
    r = _rng(L)
    kind = None
    if r > 0:
        wick = (min(L["o"], L["c"]) - L["l"]) if buy else (L["h"] - max(L["o"], L["c"]))
        if wick >= 0.5 * r and _body(L) <= 0.4 * r:
            kind = "PIN"
    if kind is None:
        if buy and _green(L) and L["c"] >= P["o"] and L["o"] <= P["c"]:
            kind = "ENG"
        elif (not buy) and _red(L) and L["c"] <= P["o"] and L["o"] >= P["c"]:
            kind = "ENG"
    if kind is None: return None
    def fresh(k):
        prev = bars[i - 1 - k: i - 1]          # bars L-1-K .. L-2
        if len(prev) < k: return False
        if buy:  return min(P["l"], L["l"]) <= min(b["l"] for b in prev)
        return max(P["h"], L["h"]) >= max(b["h"] for b in prev)
    if fresh(10): tag = "K10"
    elif fresh(5): tag = "K5"
    else: return None
    return {"strategy": "SIW_v6_exit_v4", "side": side, "kind": kind, "k_tag": tag, "L_open_t": L["t"],
            "struct_sl": (min(P["l"], L["l"]) if buy else max(P["h"], L["h"]))}   # struct_sl only used by optional exit v7

def siw_latest(bars: List[dict]) -> Optional[Dict]:
    cl = [b["c"] for b in bars]
    return siw_signal_at(bars, len(bars) - 1, ema(cl, 21), ema(cl, 55))

def siw_all(bars: List[dict], dedupe_keep_later=True) -> List[Dict]:
    cl = [b["c"] for b in bars]; e21, e55 = ema(cl, 21), ema(cl, 55)
    sigs = []
    for i in range(len(bars)):
        s = siw_signal_at(bars, i, e21, e55)
        if s: s["i"] = i; sigs.append(s)
    if dedupe_keep_later:
        out = []
        for s in sigs:
            if out and out[-1]["side"] == s["side"] and out[-1]["i"] == s["i"] - 1: out[-1] = s
            else: out.append(s)
        sigs = out
    return sigs

def engulf_latest(bars: List[dict]) -> Optional[Dict]:
    """Plain engulfing variant (UNPROVEN, no edge in FX-Research tests): EMA21/55 trend filter, L engulfs L-1 body in trend direction
    after a counter-trend bar. No fresh-extreme filter. Same exit as SIW (SL 10 / TP 20 / time exit L+15min)."""
    if len(bars) < 57: return None
    cl = [b["c"] for b in bars]; e21, e55 = ema(cl, 21), ema(cl, 55); i = len(bars) - 1
    L, P = bars[i], bars[i - 1]
    if e21[i] > e55[i] and _red(P) and _green(L) and L["c"] >= P["o"] and L["o"] <= P["c"]:
        return {"strategy": "ENGULF_trend", "side": "BUY", "kind": "ENG", "k_tag": "", "L_open_t": L["t"]}
    if e21[i] < e55[i] and _green(P) and _red(L) and L["c"] <= P["o"] and L["o"] >= P["c"]:
        return {"strategy": "ENGULF_trend", "side": "SELL", "kind": "ENG", "k_tag": "", "L_open_t": L["t"]}
    return None

from . import pbfade, config as _cfg
STRATEGIES = {"tpf": pbfade.latest, "siw": siw_latest, "engulf": engulf_latest}   # tpf = default since 2026-12-15 (owner: SIW off)

def hold_seconds(name):
    """Time exit after entry, per strategy."""
    return pbfade.HOLD_S if name == "tpf" else (_cfg.TIME_EXIT_MIN - 5) * 60

def bars_needed(name):
    return 1000 if name == "tpf" else 120
