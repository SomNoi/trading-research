#!/usr/bin/env python3
"""Append-future-bars / prefix invariance test for s2.signals(). Must pass before any P&L."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/workspace/fx-research/audit_batch_20261217/step3_s2")
import s2
s2.build_cache(); m1 = s2.load_mid(); m1 = m1[m1.index < s2.DEV1]
full = s2.signals(m1)
rng = np.random.default_rng(7); cuts = list(pd.to_datetime(["2024-03-05 13:07", "2025-06-18 07:31", "2026-09-30 19:46"], utc=True))
cuts += list(m1.index[rng.integers(len(m1) // 3, len(m1), 3)])
cols = ["C", "move", "Q25", "Q75", "MED", "side", "reason"]
out = []
for cut in cuts:
    part = s2.signals(m1[m1.index < cut])
    a = part[part['T'] < cut].set_index("T")[cols]; b = full.set_index("T").loc[a.index, cols]
    # decisions at T < cut have every needed minute (T-16..T) < cut
    num = ["C", "move", "Q25", "Q75", "MED"]
    eq_num = np.allclose(a[num].values.astype(float), b[num].values.astype(float), equal_nan=True, rtol=0, atol=1e-12)
    eq_cat = bool((a.side.values == b.side.values).all() and (a.reason.values == b.reason.values).all())
    out.append(dict(cut=str(cut), decisions=int(len(a)), signals=int((a.side != 0).sum()), num_equal=bool(eq_num), cat_equal=eq_cat))
    print(out[-1], flush=True)
# also: perturbing future prices must not change past decisions
cut = cuts[1]; m2 = m1.copy(); fut = m2.index >= cut; m2.loc[fut, "c"] = m2.loc[fut, "c"] * 1.07 + 3.0
p2 = s2.signals(m2); a = p2[p2['T'] < cut].set_index("T"); b = full.set_index("T").loc[a.index]
pert = bool((a.side.values == b.side.values).all() and np.allclose(a.C.values, b.C.values, equal_nan=True))
res = dict(pass_=all(o["num_equal"] and o["cat_equal"] for o in out) and pert, cuts=out, future_perturbation_equal=pert)
res["pass"] = res.pop("pass_")
json.dump(res, open("/workspace/fx-research/audit_batch_20261217/step3_s2/tests/invariance_result.json", "w"), indent=1)
print("PASS" if res["pass"] else "FAIL", flush=True)
