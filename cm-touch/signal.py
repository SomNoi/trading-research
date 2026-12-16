"""Signal engine (shared by live runner and backfill). Closed M5 candles only.

Trend = CM line colour (green: line >= line[2], red: otherwise).
Per colour segment (since last flip):
  - touch_count: trend-side touch candles since the flip
      GREEN touch: low <= line and close > line ; RED touch: high >= line and close < line
  - max_dist: max trend-side close distance from the line since the later of (flip, previous signal)
  - armed: max_dist >= X
Signal = armed trend-side touch. Any trend-side touch resets max_dist (and disarms). A colour flip resets everything.
"""
import numpy as np  # noqa: F401  (pandas dependency)
import pandas as pd

MA_LEN, MA_SMOOTHE, EMA_LEN, ATR_LEN = 30, 2, 21, 14


def compute(df):
    df = df.copy()
    df["line"] = df["close"].rolling(MA_LEN).mean()
    prev = df["line"].shift(MA_SMOOTHE)
    df["color"] = np.where(df["line"] >= prev, "green", "red")
    df.loc[prev.isna(), "color"] = None
    df["ema21"] = df["close"].ewm(span=EMA_LEN, adjust=False).mean()
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = tr.ewm(alpha=1.0 / ATR_LEN, adjust=False).mean()   # Wilder ATR
    return df


def fresh_tracker():
    return {"color": None, "flip_ts": None, "flip_ict": None, "bars_since_flip": 0, "touch_count": 0, "max_dist": 0.0,
            "last_signal_ts": None, "last_processed_ts": None}


def x_of(rule, atr):
    kind, v = rule
    return v * atr if kind == "atr" else v


def step(tr, row, rule):
    """Advance tracker by one CLOSED candle. Returns a signal dict or None."""
    ts = int(row["ts"])
    color = row["color"]
    L = float(row["line"])
    ict = row.name.tz_convert("Asia/Bangkok").strftime("%Y-%m-%d %H:%M ICT")
    if tr["color"] != color:
        tr.update(color=color, flip_ts=ts, flip_ict=ict, touch_count=0, max_dist=0.0, bars_since_flip=0)
        tr["last_processed_ts"] = ts
        return None   # flip bar itself is not evaluated
    tr["bars_since_flip"] = tr.get("bars_since_flip", 0) + 1
    green = color == "green"
    trend_touch = (row["low"] <= L and row["close"] > L) if green else (row["high"] >= L and row["close"] < L)
    sig = None
    if trend_touch:
        tr["touch_count"] += 1
        X = x_of(rule, float(row["atr14"]))
        if tr["max_dist"] >= X:
            wick = (L - row["low"]) if green else (row["high"] - L)
            sig = {
                "candle_open_ict": ict, "candle_open_ts": ts, "candle_state": "closed",
                "direction": "BUY setup" if green else "SELL setup",
                "line_color": color,
                "bars_since_flip": tr["bars_since_flip"],
                "flip_ict": tr["flip_ict"],
                "touch_number": tr["touch_count"],
                "line": round(L, 2),
                "close": round(float(row["close"]), 3),
                "wick_through_usd": round(float(wick), 3),
                "dist_ema21_usd": round(float(row["close"] - row["ema21"]), 2),
                "max_dist_before_pullback_usd": round(float(tr["max_dist"]), 2),
                "x_usd": round(float(X), 2),
                "atr14": round(float(row["atr14"]), 2),
                "ema21": round(float(row["ema21"]), 2),
                "high": round(float(row["high"]), 3), "low": round(float(row["low"]), 3),
            }
            tr["last_signal_ts"] = ts
        tr["max_dist"] = 0.0   # any trend-side touch resets the distance tracker
    else:
        d = (row["close"] - L) if green else (L - row["close"])
        if d > tr["max_dist"]:
            tr["max_dist"] = float(d)
    tr["last_processed_ts"] = ts
    return sig


def run(df, rule, tracker=None, start_after_ts=None):
    """Run over closed candles of df (df already compute()d). Returns (signals, tracker)."""
    tr = tracker or fresh_tracker()
    out = []
    for t, row in df.iterrows():
        if row["color"] is None or row["line"] != row["line"]:
            continue
        ts = int(row["ts"])
        if start_after_ts is not None and ts <= start_after_ts:
            continue
        s = step(tr, row, rule)
        if s:
            s["_i"] = df.index.get_loc(t)
            out.append(s)
    return out, tr
