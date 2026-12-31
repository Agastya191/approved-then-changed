import pandas as pd, numpy as np
from math import sqrt
d = pd.read_csv("pilot/pilot.csv")
def w(k, n):
    p, z = k / n, 1.96; c = (p + z*z/2/n) / (1 + z*z/n); h = z * sqrt(p*(1-p)/n + z*z/4/n/n) / (1 + z*z/n)
    return f"{k}/{n} = {100*p:.1f}% [{100*(c-h):.1f}, {100*(c+h):.1f}]"
rng = np.random.default_rng(1)
def med(x):
    x = x.to_numpy(); b = np.median(rng.choice(x, (2000, len(x))), axis=1); return f"{np.median(x):.3f} [{np.quantile(b,.025):.3f}, {np.quantile(b,.975):.3f}]"
a = d[d.approved]
print("n", len(d), "| approved", len(a), "| agents", d.agent.value_counts().to_dict())
print("code pushed after last approval, merged:", w(int(a.pushed_after_approval.sum()), len(a)))
print("code pushed after first human review:  ", w(int(d.pushed_after_first.sum()), len(d)))
for k in ("approval", "first"):
    x = d[d["pushed_after_" + k] & d[k + "_full"].gt(0)]; al = int(d["pushed_after_" + k].sum()); r = x[k + "_new"] / x[k + "_full"]
    print(f"\n== after {k}: pushed {al}, measurable {len(x)}, status {d[k+'_status'].value_counts().to_dict()}")
    print("  new share of full diff, median:", med(r), "| pooled", round(x[k+'_new'].sum() / x[k+'_full'].sum(), 3), "| IQR", r.quantile([.25,.75]).round(3).tolist())
    print("  no new line at all:", w(int((x[k+'_new'] == 0).sum()), len(x)), "| nothing new or gone:", w(int((x[k+'_new'] + x[k+'_gone'] == 0).sum()), len(x)))
    print("  new share <=10%:", w(int((r <= .1).sum()), len(x)))
    y = x[x[k+"_raw"].notna()]; print("  raw reviewed..head diff bigger than what changed in the PR (2x+):", w(int((y[k+'_raw'] > 2 * (y[k+'_new'] + y[k+'_gone'])).sum()), len(y)), "| raw bigger than the whole PR:", w(int((y[k+'_raw'] > y[k+'_full']).sum()), len(y)))
    for lo, hi in ((0, 100), (100, 300), (300, 1e9)):
        q = x[(x[k+"_full"] >= lo) & (x[k+"_full"] < hi)]
        if len(q): print(f"  size {lo}-{hi:g}: n={len(q)} median new share {(q[k+'_new']/q[k+'_full']).median():.3f}, median new lines {q[k+'_new'].median():.0f}")
