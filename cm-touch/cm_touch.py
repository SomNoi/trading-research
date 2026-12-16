#!/usr/bin/env python3
"""CM Touch Watch - watch-only. Alerts when an XAUUSD M5 candle wick touches the
CM_Ultimate_MA_MTF_V2 MA1 line. Never places orders, never touches any trading account.

Chart settings 'D 30 7 1 2 55 7 1' = status-line order of the non-boolean inputs in the V2 source
(reference/CM_Ultimate_MA_MTF_V2.pine.txt):
  resCustom=D (inactive: useCurrentRes bool = true/default, so res = chart period = M5)
  len=30, factorT3=7, atype=1 (SMA), smoothe=2, len2=55, sfactorT3=7, atype2=1 (SMA)
MA1 = sma(close, 30) on M5. Color: lime if out1 >= out1[2] else red.
"""
import argparse, hashlib, hmac, json, logging, os, sys, time
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone, timedelta

import requests
import tvfeed

BASE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE, "logs")
STATE = os.path.join(BASE, "state.json")
ALERTS = os.path.join(BASE, "alerts.jsonl")
ENV_FILE = os.path.join(BASE, ".env")
ICT = timezone(timedelta(hours=7))

SYMBOL = os.environ.get("CM_TOUCH_SYMBOL", "OANDA:XAUUSD")
INTERVAL = "5"
MA_LEN, MA_SMOOTHE, EMA_LEN = 30, 2, 21
N_BARS = 600
POLL_S = 60

log = logging.getLogger("cm_touch")


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    h = RotatingFileHandler(os.path.join(LOG_DIR, "cm_touch.log"), maxBytes=2_000_000, backupCount=3)
    h.setFormatter(logging.Formatter("%(asctime)s ICT %(levelname)s %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)


def load_env():
    """KEY=VALUE lines from .env, re-read on every send (new values need no restart)."""
    env = {}
    try:
        with open(ENV_FILE) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip().removeprefix("export ").strip()
                env[k] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    for k in ("CM_TOUCH_WEBHOOK_URL", "CM_TOUCH_SIGNING_SECRET", "CM_TOUCH_SIGNATURE_HEADER"):
        if os.environ.get(k):
            env.setdefault(k, os.environ[k])
    return env


def sign(secret, body):
    t = str(int(time.time()))
    v1 = hmac.new(secret.encode(), t.encode() + b"." + body, hashlib.sha256).hexdigest()
    return "t=%s,v1=%s" % (t, v1)


def post_webhook(payload):
    env = load_env()
    url = env.get("CM_TOUCH_WEBHOOK_URL")
    if not url:
        log.info("webhook: CM_TOUCH_WEBHOOK_URL not set, skip POST")
        return None
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    secret = env.get("CM_TOUCH_SIGNING_SECRET")
    if secret:
        headers[env.get("CM_TOUCH_SIGNATURE_HEADER") or "X-CM-Signature"] = sign(secret, body)
    try:
        r = requests.post(url, data=body, headers=headers, timeout=15)
        log.info("webhook: POST status=%s signed=%s", r.status_code, bool(secret))
        return r.status_code
    except Exception as e:  # never log url/secret
        log.warning("webhook: POST failed: %s", type(e).__name__)
        return None


def compute(df):
    df = df.copy()
    df["line"] = df["close"].rolling(MA_LEN).mean()                     # atype 1 = sma(close, len)
    prev = df["line"].shift(MA_SMOOTHE)
    df["color"] = ["green" if a >= b else "red" for a, b in zip(df["line"], prev)]  # ma_up = out1 >= out1[smoothe]
    df["ema21"] = df["close"].ewm(span=EMA_LEN, adjust=False).mean()
    df["prev_close"] = df["close"].shift(1)
    return df


def touch_of(row, state_label, fl):
    line = row["line"]
    if line != line or not (row["low"] <= line <= row["high"]):
        return None
    ref = row["open"] if row["open"] != line else row["prev_close"]
    side = "from above" if ref > line else "from below"
    wick = row["low"] if side == "from above" else row["high"]
    t_ict = row.name.tz_convert("Asia/Bangkok")
    return {
        "candle_open_ict": t_ict.strftime("%Y-%m-%d %H:%M ICT"),
        "candle_open_ts": int(row["ts"]),
        "candle_state": state_label,
        "side": side,
        "line": round(float(line), 2),
        "line_color": row["color"],
        "close": round(float(row["close"]), 3),
        "wick_extreme": round(float(wick), 3),
        "high": round(float(row["high"]), 3),
        "low": round(float(row["low"]), 3),
        "ema21": round(float(row["ema21"]), 2),
        "dist_ema21_usd": round(float(row["close"] - row["ema21"]), 2),
        "source": fl,
        "indicator": "CM_Ultimate_MA_MTF_V2 MA1 = SMA(close,30) on M5; color vs 2 bars back",
    }


def feed_label(quote, last_ts):
    now = time.time()
    mode = quote.get("update_mode", "unknown")
    live = mode == "streaming"
    qlag = int(now - quote["lp_time"]) if quote.get("lp_time") else None
    return {
        "label": "TradingView %s M5 | %s | last-trade lag %ss | bar-open age %ss" % (
            SYMBOL, "live" if live else "DELAYED (%s)" % mode, qlag, int(now - last_ts)),
        "symbol": SYMBOL, "timeframe": "M5", "update_mode": mode, "live": live,
        "quote_lag_s": qlag, "bar_age_s": int(now - last_ts),
    }


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {"alerted": {}}


def save_state(st):
    al = st.get("alerted", {})
    if len(al) > 300:
        st["alerted"] = dict(sorted(al.items())[-300:])
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, STATE)


def check_once(state, post=True):
    df, quote = tvfeed.fetch(SYMBOL, INTERVAL, N_BARS)
    df = compute(df)
    fl = feed_label(quote, int(df["ts"].iloc[-1]))
    last = df.iloc[-1]
    state["last_ok"] = datetime.now(ICT).isoformat(timespec="seconds")
    state["last_line"] = round(float(last["line"]), 2)
    state["last_color"] = last["color"]
    state["last_feed"] = fl["label"]
    log.info("ok bar %s line=%.2f color=%s close=%.3f | %s", last.name.tz_convert("Asia/Bangkok").strftime("%H:%M"),
             last["line"], last["color"], last["close"], fl["label"])
    new = []
    for idx, st_label in ((-2, "closed"), (-1, "forming")):   # last closed + forming candle
        row = df.iloc[idx]
        key = str(int(row["ts"]))  # de-dupe: one alert per candle (open time); state survives restarts
        if key in state["alerted"]:
            continue
        a = touch_of(row, st_label, fl)
        if not a:
            continue
        a["alert_time_ict"] = datetime.now(ICT).strftime("%Y-%m-%d %H:%M:%S ICT")
        a["watch_only"] = True
        state["alerted"][key] = {"line": a["line"], "at": a["alert_time_ict"], "state": st_label}
        save_state(state)  # record before POST so a crash can't double-send
        with open(ALERTS, "a") as f:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
        log.info("TOUCH %s %s line=%.2f wick=%.3f color=%s", a["candle_open_ict"], a["side"], a["line"], a["wick_extreme"], a["line_color"])
        if post:
            post_webhook(a)
        new.append(a)
    save_state(state)
    return new


def backfill(hours):
    df, quote = tvfeed.fetch(SYMBOL, INTERVAL, N_BARS)
    df = compute(df)
    fl = feed_label(quote, int(df["ts"].iloc[-1]))
    cutoff = df.index[-1] - timedelta(hours=hours)
    out = []
    for i in range(MA_LEN + MA_SMOOTHE, len(df)):
        row = df.iloc[i]
        if row.name <= cutoff:
            continue
        a = touch_of(row, "forming" if i == len(df) - 1 else "closed", fl)
        if a:
            a["backfill"] = True
            out.append(a)
    with open(os.path.join(LOG_DIR, "backfill.jsonl"), "w") as f:
        for a in out:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    return df, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="one cycle (alerts+POST if new touch)")
    ap.add_argument("--backfill-hours", type=float, help="list historical touches; never POSTs")
    ap.add_argument("--test-webhook", action="store_true", help="send one dummy test POST")
    args = ap.parse_args()
    setup_logging()
    if args.test_webhook:
        st = post_webhook({"test": True, "watch_only": True, "note": "CM Touch Watch test POST - dummy data, not a market signal",
                           "candle_open_ict": "2026-01-01 00:00 ICT", "candle_state": "closed", "side": "from above",
                           "line": 0.0, "line_color": "green", "close": 0.0, "wick_extreme": 0.0, "dist_ema21_usd": 0.0,
                           "source": {"label": "TEST"}})
        print("test webhook status:", st)
        return
    if args.backfill_hours:
        df, out = backfill(args.backfill_hours)
        for a in out:
            print(a["candle_open_ict"], a["side"], a["line"], a["line_color"], "wick", a["wick_extreme"],
                  "close", a["close"], "dEMA21", a["dist_ema21_usd"], a["candle_state"])
        print("touches:", len(out))
        return
    state = load_state()
    state.setdefault("alerted", {})
    if args.once:
        print(json.dumps(check_once(state), ensure_ascii=False))
        return
    log.info("start pid=%s symbol=%s", os.getpid(), SYMBOL)
    fails = 0
    while True:
        try:
            check_once(state)
            fails = 0
            sleep = POLL_S - (time.time() % POLL_S) + 3
        except Exception as e:
            fails += 1
            sleep = min(POLL_S * (2 ** (fails - 1)), 600)
            log.warning("cycle error #%d: %s: %s; retry in %ss", fails, type(e).__name__, str(e)[:200], sleep)
        time.sleep(sleep)


if __name__ == "__main__":
    main()
