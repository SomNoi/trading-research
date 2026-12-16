# HANDOFF — Step 3a S2 (watch-only)
**Verdict: REJECT_NET.**
- **Base:** n=10098 (14/day), PF 0.905, E -$0.156 per 0.01 lot. The upper weekly bound is below 0.
- **Gross:** E only +$0.094, which is less than the $0.25 cost.
- **Mechanism:** the switch does not beat always-fade (incremental mean -2.03/week).
- **Confirmation set:** data after 2026-10-10 was not touched.

N_TRIALS: 6999.

**Reuse:** s2.py already has a resumable per-month mid cache, a weekday×slot 40-day reference grid, and the spec bootstrap (PCG64 2532027, 50k reps, alpha 0.05/7). Reuse them for S1.

**S1 USD Consensus Lag data:** it needs EURUSD, GBPUSD, USDJPY and XAUUSD. All four are LOCAL as Dukascopy M1 bid/ask, 2019-01 to 2026-10-09 (data/raw/<SYM>/). No download is needed for development. The confirmation set after 2026-10-10 would need a free Dukascopy download for all 4 symbols, and only if S1 passes.

**Execution gap:** tick replay is still not done. Execution uses M1 mid bars, because the Dukascopy tick endpoint returned 429.
