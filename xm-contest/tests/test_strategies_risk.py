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
    def __init__(s, mode, server, login=1): s.trade_mode, s.server, s.login, s.equity = mode, server, login, 1000.0
class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0; ORDER_TYPE_BUY = 0; ORDER_TYPE_SELL = 1
    def __init__(s, mode, server, pos=(), login=1): s._ai, s._pos = FakeAI(mode, server, login), pos
    def account_info(s): return s._ai
    def positions_get(s, **k): return s._pos

SRV = "XMGlobal-MT5 5"
REQ = dict(symbol="GOLD", type=0, price=3000.0, sl=2990.0, tp=3020.0, volume=0.01)

def _setup(tmp_path, allow=True):
    config.STATE_DIR = tmp_path; config.RISK_STATE = tmp_path/"r.json"; config.ALERT_FLAG = tmp_path/"A.flag"; config.TRADES_CSV = tmp_path/"t.csv"
    config.ALLOWLIST = tmp_path/"allow.json"; config.BLOCKED_FILE = tmp_path/"blocked.json"
    if allow: config.ALLOWLIST.write_text(json.dumps([{"login": 1, "server": SRV}]))

def _refused(m, req=REQ):
    try: guard.safe_order_send(m, req)
    except guard.GuardRefusal: return True
    return False

def test_all_three_required(tmp_path):
    _setup(tmp_path)
    assert guard.safe_order_send(FakeMT5(0, SRV), REQ)["dry_run"]          # login+server+DEMO -> ok
    assert _refused(FakeMT5(2, SRV))                                       # REAL mode
    assert _refused(FakeMT5(1, SRV))                                       # CONTEST mode (not DEMO) 
    assert _refused(FakeMT5(0, SRV, login=2))                              # wrong login
    assert _refused(FakeMT5(0, "XMGlobal-Demo 1"))                         # wrong server, even with 'Demo' in the name
    assert _refused(FakeMT5(0, SRV.lower()))                               # not exact

def test_no_allowlist_file_refuses(tmp_path):
    _setup(tmp_path, allow=False)
    assert _refused(FakeMT5(0, SRV))

def test_real_login_hard_blocked_even_if_allowlisted(tmp_path):
    _setup(tmp_path)
    import hashlib; config.BLOCKED_LOGIN_SHA256 = set(config.BLOCKED_LOGIN_SHA256) | {hashlib.sha256(b"777000111").hexdigest()}   # stand-in for the real login, whose number is not stored in the repo
    config.ALLOWLIST.write_text(json.dumps([{"login": 777000111, "server": SRV}]))
    assert _refused(FakeMT5(0, SRV, login=777000111))
    assert _refused(FakeMT5(2, SRV, login=777000111))
    assert config.is_blocked(777000111) and not config.is_blocked(108966080)
    config.BLOCKED_FILE.write_text("[999]"); assert config.is_blocked(999)
    try: guard.safe_close(FakeMT5(0, SRV, login=777000111), {}); assert False
    except guard.GuardRefusal: pass

def test_guard_requires_sl_and_blocks_averaging(tmp_path):
    _setup(tmp_path)
    ok = FakeMT5(0, SRV)
    for bad in [dict(symbol="GOLD", type=0, price=3000.0, sl=0.0, volume=0.01), dict(symbol="GOLD", type=0, price=3000.0, sl=3001.0, volume=0.01)]:
        assert _refused(ok, bad)
    assert _refused(FakeMT5(0, SRV, pos=[object()]))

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

def test_lot_size_min_lot_rules():
    assert risk.lot_size(1000, 3000, 2990, 100, 0.01, 0.01, 50) == 0.01
    assert risk.lot_size(985, 3000, 2990, 100, 0.01, 0.01, 50) == 0.01      # 1.015% -> within tolerance
    assert risk.lot_size(800, 3000, 2990, 100, 0.01, 0.01, 50) == 0.0       # 1.25% -> skip
    assert risk.lot_size(1000, 3000, 2990, 100, 0.01, 0.01, 50, size_mult=0.5) == 0.01   # cannot halve below min lot
    assert risk.lot_size(5000, 3000, 2990, 100, 0.01, 0.01, 50) == 0.05
    assert risk.lot_size(5000, 3000, 2990, 100, 0.01, 0.01, 50, size_mult=0.5) == 0.02

def test_runner_dry_run_on_known_signal(tmp_path):
    """Feed duka_v6_verify bars up to the 14:10 BUY (server time); runner must log a DRY BUY 0.01 lot with SL-10/TP+20, send nothing."""
    import csv, datetime as dt
    from xmc import runner, broker
    _setup(tmp_path); runner.HEARTBEAT = tmp_path/"hb.json"; runner.OPEN_STATE = tmp_path/"open.json"
    config.ALLOWLIST.write_text(json.dumps([{"login": 1, "server": SRV}]))
    rows = list(csv.DictReader(open("/workspace/fx-research/siw_v2_20261104/duka_v6_verify.csv")))
    bars = [dict(t=int(r["t"])//1000, o=float(r["o"]), h=float(r["h"]), l=float(r["l"]), c=float(r["c"])) for r in rows]
    target = [i for i, b in enumerate(bars) if (dt.datetime.fromtimestamp(b["t"], dt.timezone.utc) + dt.timedelta(hours=2)).strftime("%m-%d %H:%M") == "11-04 14:10"][0]
    use = bars[:target + 1]
    class Info: trade_contract_size=100.0; volume_min=0.01; volume_step=0.01; volume_max=50.0; digits=2; filling_mode=2
    class Tick: 
        def __init__(s, t): s.time, s.bid, s.ask = t, use[-1]["c"], use[-1]["c"] + 0.3
    class M(FakeMT5):
        ORDER_FILLING_IOC=1; ORDER_FILLING_FOK=0; ORDER_FILLING_RETURN=2; TRADE_ACTION_DEAL=1; ORDER_TIME_GTC=0; TIMEFRAME_M5=5
        orders=[]
        def symbol_select(s,*a): return True
        def symbol_info(s,n): return Info()
        def symbol_info_tick(s,n): return Tick(use[-1]["t"] + 300 + 2)
        def copy_rates_from_pos(s, sym, tf, pos, n):
            return [dict(time=b["t"], open=b["o"], high=b["h"], low=b["l"], close=b["c"]) for b in use[-n:]] + [dict(time=use[-1]["t"]+300, open=0, high=0, low=0, close=0)]
        def order_send(s, req): M.orders.append(req)
    m = M(0, SRV)
    out = runner.run_once(m, "siw", dry_run=True)
    assert out["action"] == "order", out
    assert M.orders == []
    rows = list(csv.DictReader(open(config.TRADES_CSV)))
    r = rows[-1]; assert r["mode"] == "DRY" and r["side"] == "BUY" and r["lot"] == "0.01"
    assert abs(float(r["entry"]) - float(r["sl"]) - 10) < 0.01 and abs(float(r["tp"]) - float(r["entry"]) - 20) < 0.01
