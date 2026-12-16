# HANDOFF — Audit batch 2026-12-17, STEP 0 (engine fix). Watch-only, no live trading.

DATA RULE: all dates up to 2026-10-10 are DEVELOPMENT data. The old 12-month holdout is contaminated. Confirm only on genuinely unseen dates (after 2026-10-10). Dukascopy has those dates for free (see data_availability.txt); IC data after 2026-10-10 is not on the box.

## Use for steps 1-3
- /workspace/fx-research/engine/engine.py: load_ic_m5(), load_duka_m5(), run() (shared execution + one-position), purge_mask(), matched_random(), stats().
- bootstrap.py: weekly_bootstrap().
- siw_causal.py: fixed SIW v6 detector (research copy). siw_v2_r249.py: SIW v2 detector from commit 888b080. siw_prefix.py: original v6/v7 file, for reference.
- tests/test_engine.py: rerun after any engine change.
- The live siw_v2_20261104/siw.py (used by xau-plan-watch --live) still contains the keep-later dedupe. It was left unchanged on purpose.

## Status
Step 0 done. SIW and R253 stay NO EDGE after the fix. N_TRIALS = 6994 (unchanged).
Next: step 1, R94 PDH/PWH breakout exact replication on IC BID through this engine (ETA ~60-90 min).
