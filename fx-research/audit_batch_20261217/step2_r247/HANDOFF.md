# HANDOFF — Audit batch 2026-12-17, STEP 2: R247 engulfing-only (watch-only)

Verdict: NO EDGE on IC BID XAUUSD M5 2025-05-14..2026-10-09 (development data).
- Base 6-bar exit, ALL: n=5956, E +$0.055 at $0.25 (PF 1.02), -$0.345 at $0.65. IS -0.018, OOS +0.161. Worse than matched random (+0.719).
- Failed-follow-through exit on identical entries: paired difference -$0.004 (CI [-0.053, +0.042]). No improvement.

N_TRIALS 6996 -> 6998. All dates up to 2026-10-10 are DEVELOPMENT data.

Next: step 3, S2 Variance Concentration Switch (new_systems.md). It needs gold bid/ask ticks.
- Local: data/raw/XAUUSD has Dukascopy bid+ask tick parquet, monthly, 2019-01..2026-10.
- No parquet reader is installed (pyarrow, fastparquet, duckdb and polars are all missing), and numba is missing too. Reading the local ticks needs a pyarrow install, or decoding Dukascopy .bi5 tick files directly.
- S2 development period is Jan 2024..Nov 2026, so Nov 2026 ticks would need downloading. The batch rule says dates up to 2026-10-10 are development.
