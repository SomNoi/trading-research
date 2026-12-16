# HANDOFF — Step 3b S1 (watch-only)
**Verdict: INSUFFICIENT. In practice there is no edge.**
- **Base:** n=3351 (4.7/day), PF 0.867, E -$0.211. Negative in every year.
- **Vs random:** no better (diff +0.021, p 0.40).
- **Vs gold-continuation control:** not significantly better (bounds [-2.78, +7.94]).
- **Confirmation set:** data after 2026-10-10 was not touched.

N_TRIALS: 7000.

**Tick feed:** the Dukascopy tick feed is too slow and flaky for bulk download (3 files in 5 min). Any system that truly needs ticks must use a long, slow background download, or IC MT5 tick exports from Kai.

**S3 Two-Sided Quote Pressure** needs the best bid/ask sampled every second for 5 minutes before each decision, so raw ticks are required. Quote sizes are not needed.
- Dukascopy .bi5 ticks provide bid, ask, bid volume and ask volume.
- The local data has only M1 bid/ask OHLC plus one volume column per side, so it CANNOT compute S3.
- The minimum span is the gold 06:55–19:45 UTC window on ~717 days, about 9,300 hourly files.
