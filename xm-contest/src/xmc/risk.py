"""Peak-equity tracker. State in JSON. Thresholds: 12% -> half size, 15% -> no new trades today + alert, 20% = XM disqualification.
XM measures (max_equity / current_equity) style loss vs max equity at frequent intervals; we use (peak-eq)/peak, which is the stricter-or-equal form for the same ratio test."""
import json, datetime as dt
from . import config

def _today():
    return dt.date.today().isoformat()

def load():
    p = config.RISK_STATE
    if p.exists():
        return json.loads(p.read_text())
    return {"peak_equity": 0.0, "day": _today(), "day_stopped": False, "alert": False, "last_equity": 0.0, "last_dd": 0.0}

def save(st):
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    config.RISK_STATE.write_text(json.dumps(st, indent=1))

def alert(msg):
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.ALERT_FLAG, "a") as f:
        f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {msg}\n")

def update(equity: float, st=None):
    """Call with current equity (include floating P/L). Returns state with dd, size_mult, can_open."""
    st = st or load()
    if st.get("day") != _today():
        st["day"] = _today(); st["day_stopped"] = False   # day_stopped resets daily; peak never resets within a competition
    if equity > st["peak_equity"]:
        st["peak_equity"] = equity
    dd = 0.0 if st["peak_equity"] <= 0 else (st["peak_equity"] - equity) / st["peak_equity"]
    st["last_equity"], st["last_dd"] = equity, dd
    if dd >= config.DD_STOP_DAY and not st["day_stopped"]:
        st["day_stopped"] = True; st["alert"] = True
        alert(f"DD {dd:.1%} >= {config.DD_STOP_DAY:.0%}: no new trades today. equity={equity:.2f} peak={st['peak_equity']:.2f}")
    if dd >= config.DD_DISQUALIFY:
        st["alert"] = True
        alert(f"DD {dd:.1%} >= 20%: XM DISQUALIFICATION LEVEL")
    st["size_mult"] = 0.5 if dd >= config.DD_HALF else 1.0
    st["can_open"] = not st["day_stopped"] and dd < config.DD_STOP_DAY
    save(st)
    return st

def reset_peak(equity: float):
    """Only for a NEW competition/account. Call manually."""
    save({"peak_equity": equity, "day": _today(), "day_stopped": False, "alert": False, "last_equity": equity, "last_dd": 0.0})

MIN_LOT_TOLERANCE = 1.10   # min lot may risk up to 1.10x the 1% budget (spread/rounding; equity just under 1000 would otherwise lock trading out)

def lot_size(equity, entry, sl, contract_size, vol_min, vol_step, vol_max, size_mult=1.0):
    """Lot so a stop-out loses <= RISK_PCT_PER_TRADE % of equity (x size_mult after a 12% DD). Floor to volume_step, min vol_min.
    Returns 0.0 (skip) if even the min lot risks > 1.10x the full 1% budget. At half-size the min lot is still used if allowed (cannot halve below min)."""
    base = equity * config.RISK_PCT_PER_TRADE / 100.0
    per_lot = abs(entry - sl) * contract_size
    if per_lot <= 0:
        return 0.0
    lot = int(base * size_mult / per_lot / vol_step + 1e-9) * vol_step
    if lot < vol_min:
        lot = vol_min if vol_min * per_lot <= base * MIN_LOT_TOLERANCE else 0.0
    return round(min(lot, vol_max), 8)
