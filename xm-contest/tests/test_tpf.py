import sys, os, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from xmc import pbfade, strategies

MON_10 = 4 * 86400 + 10 * 3600 - 300   # epoch day 4 = Monday (1970-01-05); bar opening 09:55 -> entry bar 10:00

def _trend_bars(n, start_t, up=True, p=3000.0):
    bars = []
    for i in range(n):
        o = p; c = p + (0.3 if up else -0.3)
        bars.append(dict(t=start_t + i * 300, o=o, h=max(o, c) + 0.5, l=min(o, c) - 0.5, c=c)); p = c
    return bars

def _with_last(bars, body):
    p = bars[-1]["c"]; t = bars[-1]["t"] + 300
    return bars + [dict(t=t, o=p, h=max(p, p + body) + 0.1, l=min(p, p + body) - 0.1, c=p + body)]

def test_buy_on_sharp_down_bar_in_uptrend():
    base = _trend_bars(700, MON_10 - 700 * 300, up=True)
    s = pbfade.latest(_with_last(base, -4.0))
    assert s and s["side"] == "BUY" and s["strategy"] == "TPF_v1"
    assert abs(s["sl_dist"] - 2.0 * s["atr"]) < 1e-9 and abs(s["tp_dist"] - 3.0 * s["atr"]) < 1e-9 and s["hold_s"] == 3600

def test_sell_on_sharp_up_bar_in_downtrend():
    base = _trend_bars(700, MON_10 - 700 * 300, up=False)
    s = pbfade.latest(_with_last(base, +4.0))
    assert s and s["side"] == "SELL"

def test_no_signal_with_trend_or_small_body_or_off_session():
    base = _trend_bars(700, MON_10 - 700 * 300, up=True)
    assert pbfade.latest(_with_last(base, +4.0)) is None          # up bar in uptrend: no fade
    assert pbfade.latest(_with_last(base, -0.2)) is None          # body too small
    night = _trend_bars(700, MON_10 - 700 * 300 - 8 * 3600, up=True)   # entry bar 02:00 server
    assert pbfade.latest(_with_last(night, -4.0)) is None
    assert pbfade.latest(_with_last(base[-100:], -4.0)) is None   # not enough history for EMA252

def test_registry_and_hold():
    assert strategies.STRATEGIES["tpf"] is pbfade.latest
    assert strategies.hold_seconds("tpf") == 3600 and strategies.hold_seconds("siw") == 600
    assert strategies.bars_needed("tpf") >= pbfade.MIN_BARS

def test_live_window_matches_full_history_signals():
    """Live uses the last 1000 closed bars; signals must match the full-history backtest (EMA252 warm-up)."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "gold_M5.csv")
    if not os.path.exists(p): return
    rows = list(csv.DictReader(open(p)))[-6000:]
    bars = [dict(t=int(r["t"]), o=float(r["o"]), h=float(r["h"]), l=float(r["l"]), c=float(r["c"])) for r in rows]
    full = pbfade.all_signals(bars); checked = 0; mism = 0
    for i in range(1500, len(bars)):
        if full[i] is None and i % 7: continue
        live = pbfade.latest(bars[i - 999:i + 1]); checked += 1
        if (live is None) != (full[i] is None) or (live and live["side"] != full[i]["side"]): mism += 1
    assert checked > 50 and mism <= max(1, checked // 100)
