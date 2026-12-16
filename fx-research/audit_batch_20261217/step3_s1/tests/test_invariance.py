#!/usr/bin/env python3
"""Append-future-bars / prefix invariance test for s1.signals(). Must pass before any P&L."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/audit_batch_20261217/step3_s1")
import s1
s1.build_cache(); mids = {s: s1.load_mid(s) for s in s1.SYMS}; mids = {s: d[d.index < s1.DEV1] for s, d in mids.items()}
full = s1.signals(mids).set_index("T")
xi = mids["XAUUSD"].index; rng = np.random.default_rng(7)
cuts = list(pd.to_datetime(["2024-03-05 13:07", "2025-06-18 07:31", "2026-09-30 19:46"], utc=True)) + list(xi[rng.integers(len(xi) // 3, len(xi), 3)])
num = ["A", "B", "C", "mag", "gm5", "gmed5", "gmed15"]; out = []
for cut in cuts:
    p = s1.signals({s: d[d.index < cut] for s, d in mids.items()}); a = p[p['T'] < cut].set_index("T"); b = full.loc[a.index]
    en = np.allclose(a[num].values.astype(float), b[num].values.astype(float), equal_nan=True, rtol=0, atol=1e-12)
    ec = bool((a.side.values == b.side.values).all() and (a.reason.values == b.reason.values).all())
    out.append(dict(cut=str(cut), decisions=int(len(a)), signals=int((a.side != 0).sum()), num_equal=bool(en), cat_equal=ec)); print(out[-1], flush=True)
cut = cuts[1]; m2 = {s: d.copy() for s, d in mids.items()}
for s, d in m2.items():
    f = d.index >= cut; d.loc[f, "c"] = d.loc[f, "c"] * 1.07
p2 = s1.signals(m2); a = p2[p2['T'] < cut].set_index("T"); b = full.loc[a.index]
pert = bool((a.side.values == b.side.values).all() and np.allclose(a.mag.values, b.mag.values, equal_nan=True))
res = dict(cuts=out, future_perturbation_equal=pert); res["pass"] = all(o["num_equal"] and o["cat_equal"] for o in out) and pert
json.dump(res, open("/workspace/fx-research/audit_batch_20261217/step3_s1/tests/invariance_result.json", "w"), indent=1)
print("PASS" if res["pass"] else "FAIL", flush=True)
