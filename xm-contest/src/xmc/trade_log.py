import csv, datetime as dt
from . import config

def _ensure():
    if not config.TRADES_CSV.exists():
        config.TRADES_CSV.parent.mkdir(parents=True, exist_ok=True)
        with open(config.TRADES_CSV, "w", newline="") as f:
            csv.writer(f).writerow(config.TRADES_HEADER)

def log_trade(**kw):
    _ensure()
    kw.setdefault("ts_local", dt.datetime.now().isoformat(timespec="seconds"))
    row = [kw.get(k, "") for k in config.TRADES_HEADER]
    with open(config.TRADES_CSV, "a", newline="") as f:
        csv.writer(f).writerow(row)
