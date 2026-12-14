"""Central config. No secrets here. Secrets live in secrets/demo.json (chmod 600, git-ignored)."""
import json, os
from pathlib import Path

ROOT = Path(os.environ.get("XMC", Path(__file__).resolve().parents[2]))
SECRETS = ROOT / "secrets" / "demo.json"      # {"login": 123, "server": "XMGlobal-MT5 5", "password": "optional"}
STATE_DIR = ROOT / "state"
LOG_DIR = ROOT / "logs"
TRADES_CSV = ROOT / "trades.csv"
RISK_STATE = STATE_DIR / "risk_state.json"
ALERT_FLAG = STATE_DIR / "ALERT.flag"          # daily routine / parent reads this and alerts dr eggbot
TRADES_HEADER = ["ts_local","mode","account","server","strategy","side","symbol","lot","entry","sl","tp",
                 "ticket","status","exit_ts","exit_price","pnl","equity","peak_equity","dd_pct","note"]

# Terminal path inside the Wine prefix (Windows path). Verified after install; see HANDOFF.md.
TERMINAL_PATH = os.environ.get("XMC_TERMINAL", r"C:\Program Files\XM Global MT5\terminal64.exe")

SYMBOL = os.environ.get("XMC_SYMBOL", "GOLD")   # XM names gold "GOLD" (some servers XAUUSD); resolved at runtime in broker.py
RISK_PCT_PER_TRADE = 1.0                         # % of equity risked at the SL (before any half-size)
SL_USD = 10.0                                    # SIW v4 exit: SL $10
TP_USD = 20.0                                    # TP $20
EXIT_MODE = os.environ.get("XMC_EXIT", "v4")           # v4 = fixed SL $10 (default per brief); v7 = structural SL L-1..L, skip if dist > $8
V7_CAP_USD = 8.0
TIME_EXIT_MIN = 15                               # close of L+2 == L open + 15 min
MAGIC = 26121401

# XM contest limits (xm.com T&C: Max Loss Level 20% from peak equity)
DD_HALF = 0.12
DD_STOP_DAY = 0.15
DD_DISQUALIFY = 0.20

def load_demo_secret():
    """Returns dict or None. Never print the password."""
    if not SECRETS.exists():
        return None
    mode = SECRETS.stat().st_mode & 0o777
    if os.name != "nt" and mode & 0o077:   # under Wine/Windows python the POSIX mode is not visible (shows 666); scripts/check_perms.sh enforces 600 from Linux
        raise PermissionError(f"{SECRETS} must be chmod 600 (is {oct(mode)})")
    return json.loads(SECRETS.read_text())

# Exact allowlist, git-ignored, local only: secrets/allowlist.json = [{"login": 123, "server": "Exact Server Name"}]
# An account is tradable only if trade_mode == DEMO AND (login, server) matches an entry EXACTLY. Missing file = nothing allowed.
ALLOWLIST = ROOT / "secrets" / "allowlist.json"
# Hard block: REAL accounts. Stored as sha256 of the login so the public repo does not carry the number; extra numbers may be
# added in secrets/blocked_logins.json (list of ints). Anything connected to a blocked login is refused, even if allowlisted.
import hashlib as _h
BLOCKED_LOGIN_SHA256 = {"b3f39fba8e378a1109c0b1dce5aa6f5d20fedd252b985aa16c33bae3ed660d4f"}
BLOCKED_FILE = ROOT / "secrets" / "blocked_logins.json"

def is_blocked(login):
    if _h.sha256(str(int(login)).encode()).hexdigest() in BLOCKED_LOGIN_SHA256:
        return True
    return BLOCKED_FILE.exists() and int(login) in [int(x) for x in json.loads(BLOCKED_FILE.read_text())]

def is_allowlisted(login, server):
    if not ALLOWLIST.exists():
        return False
    return any(int(e["login"]) == int(login) and e["server"] == server for e in json.loads(ALLOWLIST.read_text()))
