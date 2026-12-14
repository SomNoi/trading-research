"""TPF = Trend-Pullback Fade (GOLD M5). UNPROVEN: picked from 98 backtest variants on ~8.5 months of XM GOLD M5;
out-of-sample PF ~1.05, t ~0.4 = statistically indistinguishable from zero. See research/bt2/REPORT.md.

Rules (signal on CLOSED bar L, entry at market right after L closes = open of L+1):
  trend  = sign(close_L - EMA252(close))            # EMA252 on M5 ~ EMA21 on H1
  ATR    = EMA14 of true range (M5)
  BUY  if close_L > EMA252 and (close_L - open_L) <= -0.75*ATR_L   (sharp down bar inside an uptrend)
  SELL if close_L < EMA252 and (close_L - open_L) >= +0.75*ATR_L   (sharp up bar inside a downtrend)
  session: entry bar (L+1) opens Mon-Fri, server hour 10..21 (XM server UTC+2/+3 ~ London open .. NY afternoon)
  SL = entry -/+ 2.0*ATR_L, TP = entry +/- 3.0*ATR_L, time exit at close of L+12 (60 min after entry). Max 1 position.
Live: min lot 0.01 must risk <= 1.1% equity (risk.lot_size) -> signals with SL > ~$11 are skipped by the unchanged risk guard."""
from typing import List, Optional, Dict

NAME = "TPF_v1"
K_BODY = 0.75
SL_ATR = 2.0
TP_ATR = 3.0
HOLD_BARS = 12
HOLD_S = HOLD_BARS * 300
EMA_TREND = 252
ATR_N = 14
SESSION = (10, 22)          # server hours [10, 22) of the ENTRY bar
MIN_BARS = 600              # live needs this much history for the EMA252 to settle

def _ema(vals, n):
    k = 2.0 / (n + 1); out = []; e = None
    for v in vals:
        e = v if e is None else v * k + e * (1 - k)
        out.append(e)
    return out

def indicators(bars: List[dict]):
    cl = [b["c"] for b in bars]
    tr = [bars[0]["h"] - bars[0]["l"]] + [max(b["h"] - b["l"], abs(b["h"] - p["c"]), abs(b["l"] - p["c"])) for p, b in zip(bars, bars[1:])]
    return _ema(cl, EMA_TREND), _ema(tr, ATR_N)

def in_session(entry_t: int) -> bool:
    hour = (entry_t % 86400) // 3600; wd = ((entry_t // 86400) + 4) % 7    # 0 = Monday (server-time epoch)
    return wd < 5 and SESSION[0] <= hour < SESSION[1]

def signal_at(bars, i, ema_t, atr) -> Optional[Dict]:
    L = bars[i]; a = atr[i]; body = L["c"] - L["o"]
    if a <= 0 or not in_session(L["t"] + 300): return None
    if L["c"] > ema_t[i] and body <= -K_BODY * a: side = "BUY"
    elif L["c"] < ema_t[i] and body >= K_BODY * a: side = "SELL"
    else: return None
    return {"strategy": NAME, "side": side, "kind": "PBFADE", "k_tag": "", "L_open_t": L["t"],
            "sl_dist": SL_ATR * a, "tp_dist": TP_ATR * a, "hold_s": HOLD_S, "atr": a}

def latest(bars: List[dict]) -> Optional[Dict]:
    if len(bars) < MIN_BARS: return None
    e, a = indicators(bars)
    return signal_at(bars, len(bars) - 1, e, a)

def all_signals(bars: List[dict]) -> List[Optional[Dict]]:
    e, a = indicators(bars)
    return [signal_at(bars, i, e, a) if i >= 1 else None for i in range(len(bars))]
