#!/usr/bin/env python3
"""CM Touch Watch - watch-only. Alerts on PULLBACK signals to the CM_Ultimate_MA_MTF_V2 MA1 line
on CLOSED XAUUSD M5 candles (see signal.py for the rule). Never places orders, never touches any
trading account.

Chart settings 'D 30 7 1 2 55 7 1' (reference/CM_Ultimate_MA_MTF_V2.pine.txt):
  resCustom=D (inactive, useCurrentRes=true), len=30, factorT3=7, atype=1 (SMA), smoothe=2,
  len2=55, sfactorT3=7, atype2=1.  MA1 = sma(close, 30) on M5; green if line >= line[2] else red.
"""
import argparse, hashlib, hmac, json, logging, os, sys, time
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone, timedelta

import pandas as pd
import requests
import tvfeed
import signal as sig

BASE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE, "logs")
STATE = os.path.join(BASE, "state.json")
ALERTS = os.path.join(BASE, "alerts.jsonl")
ENV_FILE = os.path.join(BASE, ".env")
ICT = timezone(timedelta(hours=7))

SYMBOL = os.environ.get("CM_TOUCH_SYMBOL", "OANDA:XAUUSD")
INTERVAL = "5"
N_BARS = 1500
POLL_S = 60
RULE = ("usd", 8.0)          # X = $8 fixed (see HANDOFF.md for the comparison)
LOGIC = "pullback_closed_v2"
MAX_ALERT_AGE_S = 15 * 60    # signals on candles closed longer ago than this are recorded, not sent
INDICATOR = "CM_Ultimate_MA_MTF_V2 MA1 = SMA(close,30) on M5; color vs 2 bars back"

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


def feed_label(quote, last_closed_ts):
    now = time.time()
    mode = quote.get("update_mode", "unknown")
    live = mode == "streaming"
    qlag = int(now - quote["lp_time"]) if quote.get("lp_time") else None
    return {
        "label": "TradingView %s M5 | %s | last-trade lag %ss | last closed bar closed %ss ago" % (
            SYMBOL, "live" if live else "DELAYED (%s)" % mode, qlag, int(now - last_closed_ts - 300)),
        "symbol": SYMBOL, "timeframe": "M5", "update_mode": mode, "live": live,
        "quote_lag_s": qlag, "last_closed_age_s": int(now - last_closed_ts - 300),
    }


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {"alerted": {}}


def save_state(st):
    al = st.get("alerted", {})
    if len(al) > 500:
        st["alerted"] = dict(sorted(al.items())[-500:])
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, STATE)


def closed_only(df):
    """Drop the forming candle: a bar is closed only when open + 5 min <= now."""
    now = time.time()
    return df[df["ts"] + 300 <= now]


def replay(df_closed):
    """Deterministic warm start: replay the signal engine over all closed history."""
    d = sig.compute(df_closed)
    signals, tr = sig.run(d, RULE)
    return d, signals, tr


def check_once(state, post=True):
    df, quote = tvfeed.fetch(SYMBOL, INTERVAL, N_BARS)
    dfc = closed_only(df)
    d, signals, tr = replay(dfc)
    fl = feed_label(quote, int(dfc["ts"].iloc[-1]))
    last = d.iloc[-1]
    state["last_ok"] = datetime.now(ICT).isoformat(timespec="seconds")
    state["last_line"] = round(float(last["line"]), 2)
    state["last_color"] = last["color"]
    state["last_feed"] = fl["label"]
    state["tracker"] = tr                      # persisted for inspection; recomputed by replay each cycle
    state["logic"] = LOGIC
    log.info("ok last closed %s line=%.2f %s close=%.3f | flip %s bars=%s touches=%s maxdist=%.2f | %s",
             last.name.tz_convert("Asia/Bangkok").strftime("%m-%d %H:%M"), last["line"], last["color"], last["close"],
             tr["flip_ict"], tr["bars_since_flip"], tr["touch_count"], tr["max_dist"], fl["label"])
    seeding = not state.get("seeded_v2")
    new = []
    now = time.time()
    for s in signals:
        key = str(s["candle_open_ts"])          # de-dupe: one alert per candle
        if key in state["alerted"]:
            continue
        s = {k: v for k, v in s.items() if k != "_i"}
        closed_age = now - s["candle_open_ts"] - 300
        if seeding or closed_age > MAX_ALERT_AGE_S:
            state["alerted"][key] = {"at": "seeded/stale, not sent", "dir": s["direction"]}
            continue
        s["alert_time_ict"] = datetime.now(ICT).strftime("%Y-%m-%d %H:%M:%S ICT")
        s["source"] = fl
        s["indicator"] = INDICATOR
        s["watch_only"] = True
        state["alerted"][key] = {"at": s["alert_time_ict"], "dir": s["direction"]}
        save_state(state)                        # record before POST so a crash can't double-send
        with open(ALERTS, "a") as f:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
        log.info("SIGNAL %s %s line=%.2f close=%.3f touch#%s bars_since_flip=%s maxdist=%.2f",
                 s["candle_open_ict"], s["direction"], s["line"], s["close"], s["touch_number"],
                 s["bars_since_flip"], s["max_dist_before_pullback_usd"])
        if post:
            post_webhook(s)
        new.append(s)
    if seeding:
        state["seeded_v2"] = True
        log.info("seeded %d historical signals as already-seen (not sent)", len(signals))
    save_state(state)
    return new


def backfill(days):
    df, quote = tvfeed.fetch(SYMBOL, INTERVAL, 20000)
    dfc = closed_only(df)
    d, signals, tr = replay(dfc)
    ict = d.index.tz_convert("Asia/Bangkok")
    cnt = pd.Series(ict.date).value_counts()
    dates = sorted(d for d in cnt.index if cnt[d] >= 150)   # full trading days (>=150 M5 bars; keeps today while it is in progress); skips Sat/Sun session fragments
    want = dates[-days:]
    H, Lw, C = d["high"].values, d["low"].values, d["close"].values
    rows = []
    for s in signals:
        day = pd.Timestamp(s["candle_open_ts"], unit="s", tz="UTC").tz_convert("Asia/Bangkok").date()
        if day not in want:
            continue
        i = s["_i"]
        s = {k: v for k, v in s.items() if k != "_i"}
        s["date_ict"] = str(day)
        if i + 12 < len(d):
            c = C[i]; hi = H[i + 1:i + 13].max(); lo = Lw[i + 1:i + 13].min()
            mfe, mae = (hi - c, c - lo) if s["direction"].startswith("BUY") else (c - lo, hi - c)
            s["mfe_12_usd"], s["mae_12_usd"] = round(max(mfe, 0), 2), round(max(mae, 0), 2)
        else:
            s["mfe_12_usd"] = s["mae_12_usd"] = None
        rows.append(s)
    return d, rows, want


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--backfill-days", type=int, help="list signals for last N trading days; never POSTs")
    ap.add_argument("--csv", help="write backfill rows to this CSV")
    ap.add_argument("--test-webhook", action="store_true")
    args = ap.parse_args()
    setup_logging()
    if args.test_webhook:
        print("test webhook status:", post_webhook({"test": True, "watch_only": True, "note": "dummy"}))
        return
    if args.backfill_days:
        d, rows, want = backfill(args.backfill_days)
        for s in rows:
            print(s["candle_open_ict"], s["direction"], "line", s["line"], "close", s["close"], "touch#", s["touch_number"],
                  "bars", s["bars_since_flip"], "maxdist", s["max_dist_before_pullback_usd"], "mfe", s["mfe_12_usd"], "mae", s["mae_12_usd"])
        print("days:", [str(x) for x in want], "signals:", len(rows))
        if args.csv:
            pd.DataFrame(rows).to_csv(args.csv, index=False)
        return
    state = load_state()
    state.setdefault("alerted", {})
    if args.once:
        print(json.dumps(check_once(state), ensure_ascii=False))
        return
    log.info("start pid=%s symbol=%s logic=%s X=%s", os.getpid(), SYMBOL, LOGIC, RULE)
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
