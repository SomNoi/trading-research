import sys, os, csv, datetime as dt, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from xmc import strategies, risk, config, guard

def test_ema_basic():
    assert abs(strategies.ema([1,1,1], 21)[-1] - 1) < 1e-9

def test_risk_thresholds(tmp_path):
    config.STATE_DIR = tmp_path; config.RISK_STATE = tmp_path/"r.json"; config.ALERT_FLAG = tmp_path/"A.flag"
    st = risk.update(1000.0); assert st["size_mult"] == 1.0 and st["can_open"]
    st = risk.update(1250.0); assert st["peak_equity"] == 1250.0
    st = risk.update(1250*0.87); assert st["size_mult"] == 0.5 and st["can_open"]          # 13% DD
    st = risk.update(1250*0.84); assert not st["can_open"] and config.ALERT_FLAG.exists()  # 16% DD
    st = risk.update(1250*0.79); assert st["last_dd"] >= 0.20

def test_lot_size():
    # equity 1000, 1% risk = $10, SL $10 * 100oz = $1000/lot -> 0.01 lot
    assert risk.lot_size(1000, 3000, 2990, 100, 0.01, 0.01, 50) == 0.01
    assert risk.lot_size(100000, 3000, 2990, 100, 0.01, 0.01, 50) == 1.0

class FakeAI:  # minimal mt5 stand-in
    def __init__(s, mode, server): s.trade_mode, s.server, s.login, s.equity = mode, server, 1, 1000.0
class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0; ORDER_TYPE_BUY = 0; ORDER_TYPE_SELL = 1
    def __init__(s, mode, server, pos=()): s._ai, s._pos = FakeAI(mode, server), pos
    def account_info(s): return s._ai
    def positions_get(s, **k): return s._pos

def _setup(tmp_path):
    config.STATE_DIR = tmp_path; config.RISK_STATE = tmp_path/"r.json"; config.ALERT_FLAG = tmp_path/"A.flag"; config.TRADES_CSV = tmp_path/"t.csv"

def test_guard_refuses_real_and_bad_server(tmp_path):
    _setup(tmp_path)
    req = dict(symbol="GOLD", type=0, price=3000.0, sl=2990.0, tp=3020.0, volume=0.01)
    for m, s in [(2, "XMGlobal-Demo 1"), (1, "XMGlobal-Demo 1"), (0, "XMGlobal-Real 7")]:
        try: guard.safe_order_send(FakeMT5(m, s), req); assert False, "should refuse"
        except guard.GuardRefusal: pass
    r = guard.safe_order_send(FakeMT5(0, "XMGlobal-MT5 5 Demo"), req); assert r["dry_run"]
    r = guard.safe_order_send(FakeMT5(0, "XMGlobal-Contest 1"), req); assert r["dry_run"]

def test_guard_requires_sl_and_blocks_averaging(tmp_path):
    _setup(tmp_path)
    ok = FakeMT5(0, "XMGlobal-Demo 1")
    for bad in [dict(symbol="GOLD", type=0, price=3000.0, sl=0.0, volume=0.01), dict(symbol="GOLD", type=0, price=3000.0, sl=3001.0, volume=0.01)]:
        try: guard.safe_order_send(ok, bad); assert False
        except guard.GuardRefusal: pass
    try: guard.safe_order_send(FakeMT5(0, "XMGlobal-Demo 1", pos=[object()]), dict(symbol="GOLD", type=0, price=3000.0, sl=2990.0, volume=0.01)); assert False
    except guard.GuardRefusal: pass

def test_siw_rule_synthetic():
    # downtrend then up-trend, final bars build a BUY pin at a fresh low
    bars = []; p = 3000.0
    for i in range(80):
        o = p; c = p + 0.6; bars.append(dict(t=i*300, o=o, h=c+0.2, l=o-0.2, c=c)); p = c      # uptrend
    for k in range(2):    # last pullback: red bar then a pin at fresh low
        pass
    P = dict(t=80*300, o=p, h=p+0.1, l=p-8, c=p-7.5)            # red, makes a fresh low
    L = dict(t=81*300, o=p-7.5, h=p-7.0, l=p-12, c=p-7.1)       # long lower wick, small body
    bars += [P, L]
    s = strategies.siw_latest(bars)
    assert s and s["side"] == "BUY" and s["kind"] == "PIN" and s["k_tag"] == "K10", s

def test_allowlist(tmp_path):
    _setup(tmp_path)
    req = dict(symbol="GOLD", type=0, price=3000.0, sl=2990.0, volume=0.01)
    m = FakeMT5(0, "XMGlobal-MT5 5")
    config.ALLOWLIST = tmp_path/"al.json"
    try: guard.safe_order_send(m, req); assert False
    except guard.GuardRefusal: pass
    config.ALLOWLIST.write_text('[{"login": 1, "server": "XMGlobal-MT5 5"}]')
    assert guard.safe_order_send(m, req)["dry_run"]
    # allowlist never overrides REAL
    try: guard.safe_order_send(FakeMT5(2, "XMGlobal-MT5 5"), req); assert False
    except guard.GuardRefusal: pass
