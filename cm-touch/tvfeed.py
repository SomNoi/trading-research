"""Minimal TradingView websocket client (tvdatafeed-style, anonymous). Read-only market data.
Protocol same as rongardF/tvdatafeed: chart_create_session -> resolve_symbol -> create_series,
plus a quote session to read lp/lp_time/update_mode (live vs delayed)."""
import json, random, re, string, time
import pandas as pd
from websocket import create_connection

WS_URL = "wss://data.tradingview.com/socket.io/websocket"
HEADERS = [("Origin", "https://data.tradingview.com")]


def _sid(prefix):
    return prefix + "".join(random.choice(string.ascii_lowercase) for _ in range(12))


def _frame(func, params):
    m = json.dumps({"m": func, "p": params}, separators=(",", ":"))
    return "~m~%d~m~%s" % (len(m), m)


def _split(raw):
    return [p for p in re.split(r"~m~\d+~m~", raw) if p]


def fetch(symbol="OANDA:XAUUSD", interval="5", n_bars=500, timeout=25, with_quote=True):
    """Return (DataFrame[time(UTC),open,high,low,close,volume], quote_dict)."""
    ws = create_connection(WS_URL, header=["Origin: https://data.tradingview.com"], timeout=timeout)
    try:
        cs, qs = _sid("cs_"), _sid("qs_")
        ws.send(_frame("set_auth_token", ["unauthorized_user_token"]))
        ws.send(_frame("chart_create_session", [cs, ""]))
        if with_quote:
            ws.send(_frame("quote_create_session", [qs]))
            ws.send(_frame("quote_set_fields", [qs, "lp", "lp_time", "update_mode", "current_session", "status"]))
            ws.send(_frame("quote_add_symbols", [qs, symbol]))
        ws.send(_frame("resolve_symbol", [cs, "symbol_1", '={"symbol":"%s","adjustment":"splits"}' % symbol]))
        ws.send(_frame("create_series", [cs, "s1", "s1", "symbol_1", interval, n_bars]))
        bars, quote, err = {}, {}, None
        done_series, got_quote = False, not with_quote
        t0 = time.time()
        while time.time() - t0 < timeout and not (done_series and got_quote):
            raw = ws.recv()
            for part in _split(raw):
                if part.startswith("~h~"):
                    ws.send("~m~%d~m~%s" % (len(part), part))
                    continue
                try:
                    msg = json.loads(part)
                except Exception:
                    continue
                m = msg.get("m")
                if m in ("timescale_update", "du"):
                    s = msg["p"][1].get("s1", {}).get("s", [])
                    for b in s:
                        v = b["v"]
                        bars[int(v[0])] = v[:6] if len(v) >= 6 else v[:5] + [0.0]
                elif m == "series_completed":
                    done_series = True
                elif m in ("symbol_error", "series_error", "critical_error", "protocol_error"):
                    err = "%s: %s" % (m, msg.get("p"))
                    done_series = got_quote = True
                elif m == "qsd":
                    d = msg["p"][1]
                    if d.get("s") == "ok":
                        quote.update(d.get("v", {}))
                        if "lp_time" in quote or "update_mode" in quote:
                            got_quote = True
                    else:
                        got_quote = True
        if err:
            raise RuntimeError(err)
        if not bars:
            raise RuntimeError("no bars for %s %s" % (symbol, interval))
        df = pd.DataFrame(sorted(bars.values()), columns=["ts", "open", "high", "low", "close", "volume"])
        df["time"] = pd.to_datetime(df["ts"], unit="s", utc=True)
        return df.set_index("time"), quote
    finally:
        try:
            ws.close()
        except Exception:
            pass
