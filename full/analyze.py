"""Every number in the paper, from full/rows.csv. Follows plan.md."""
import os
from math import comb, sqrt
import numpy as np, pandas as pd
KINDS = ("code", "tests", "docs", "settings", "generated"); rng = np.random.default_rng(1)
d = pd.read_csv(os.environ.get("ROWS", "full/rows.csv")); d["why"] = d.why.fillna("")

def w(k, n):
    if not n: return "0/0"
    p, z = k / n, 1.96; c = (p + z*z/2/n) / (1 + z*z/n); h = z * sqrt(p*(1-p)/n + z*z/4/n/n) / (1 + z*z/n)
    return f"{k}/{n} = {100*p:.1f}% [{100*(c-h):.1f}, {100*(c+h):.1f}]"
def med(x, f=np.median):
    x = np.asarray(x, float)
    if not len(x): return "none"
    b = [f(rng.choice(x, len(x))) for _ in range(2000)]; return f"{f(x):.3f} [{np.quantile(b, .025):.3f}, {np.quantile(b, .975):.3f}]"
def describe(x):
    c = x[x.changed]; ms = c[c.why == ""]; r = ms.new / ms.full
    print("  changed after the last approval:", w(len(c), len(x))); print("  changed and unseen (strict):    ", w(int(x.unseen.sum()), len(x)))
    print("  of the changed: head reviewed later", w(int(c.head_reviewed.sum()), len(c)), "| only merges", w(int(c.merges_only.sum()), len(c)), "| history rewritten", w(int(c.rewritten.sum()), len(c)))
    print("  measurable", w(len(ms), len(c)), c[c.why != ""].why.value_counts().to_dict())
    print("  share of new lines, median", med(r), "| quarters", [round(q, 3) for q in r.quantile([.25, .75])], "| new lines, median", med(ms.new))
    print("  no new line", w(int((ms.new == 0).sum()), len(ms)), "| at most 10% new", w(int((r <= .1).sum()), len(ms)), "| over half new", w(int((r > .5).sum()), len(ms)))
    y = ms[ms.new > 0]; print("  PRs with new lines in:", {k: w(int((y["new_" + k] > 0).sum()), len(y)) for k in KINDS}); print("  touching a sensitive path:", w(int(y.sensitive.fillna(False).astype(bool).sum()), len(y)))
for g in ("agent", "other"): print(f"\n== {g}: {(d.group == g).sum()} PRs"); describe(d[d.group == g])
for title, x in (("agent, by tool", d[d.group == "agent"].groupby("agent")), ("agent, by size", d[d.group == "agent"].groupby(pd.cut(d[d.group == "agent"]["size"], [-1, 50, 200, 1000, 1e12]), observed=True)), ("other, by size", d[d.group == "other"].groupby(pd.cut(d[d.group == "other"]["size"], [-1, 50, 200, 1000, 1e12]), observed=True))):
    print("\n==", title)
    for k, v in x: print(f"  {k}: changed {w(int(v.changed.sum()), len(v))} | strict {w(int(v.unseen.sum()), len(v))}")

a, b = (d[d.group == g].set_index("repo") for g in ("agent", "other")); both = a.index.intersection(b.index); a, b = a.loc[both], b.loc[both]
print(f"\n== paired, {len(both)} repositories with both")
for k in ("changed", "unseen"):
    x, y = a[k].to_numpy(bool), b[k].to_numpy(bool); p, q = int((x & ~y).sum()), int((~x & y).sum()); n = p + q; lo = min(p, q)
    pv = min(1.0, 2 * sum(comb(n, i) for i in range(lo + 1)) / 2**n) if n else 1.0; diffs = 100 * (x.astype(float) - y)
    print(f"  {k}: agent {100*x.mean():.1f}% other {100*y.mean():.1f}% difference {med(diffs, np.mean)} points | only agent {p}, only other {q}, McNemar p={pv:.2g}")
    # With one of each per repository, conditional logistic regression is a plain one on the differences, without an intercept.
    keep = x != y; s = np.where(x[keep], 1.0, -1.0); cols = np.column_stack([np.ones(len(both)), np.log1p(a["size"].to_numpy(float)) - np.log1p(b["size"].to_numpy(float)), np.log1p(a.before.to_numpy(float)) - np.log1p(b.before.to_numpy(float))])[keep]; Z = cols * s[:, None]; t = np.zeros(3)
    for _ in range(50):
        m = 1 / (1 + np.exp(-Z @ t)); H = Z.T @ (Z * (m * (1 - m))[:, None]) + 1e-9 * np.eye(3); t = t + np.linalg.solve(H, Z.T @ (1 - m))
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    print("    adjusted odds ratios:", ", ".join(f"{nm} {np.exp(v):.2f} [{np.exp(v-1.96*e):.2f}, {np.exp(v+1.96*e):.2f}]" for nm, v, e in zip(("agent", "log size", "log commits before"), t, se)))
print("\nreviews over 100:", int(d.reviews_cut.sum()), "| commits over 100:", int(d.commits_cut.sum()))
print("\n== supporting figures")
for g in ("agent", "other"):
    x = d[d.group == g]; c = x[x.changed]; alone = c[~c.by_other & ~c.merges_only & ~c.head_reviewed]
    print(f"  {g}: median size {x['size'].median():.0f} lines | changed, and every later commit by the approver: {w(len(alone), len(c))} | at least one new line, of all PRs: {w(int((c.new > 0).sum()), len(x))}")
print("  paired sizes, median: agent", a["size"].median(), "other", b["size"].median())
print("\n== figure: share of new lines in changed PRs, percent of measured PRs")
m = d[d.changed & (d.why == "")]; share = m.new / m.full
bins = pd.cut(share, [-1, 0, .1, .25, .5, 1], labels=["none", "up to 10%", "10 to 25%", "25 to 50%", "over 50%"])
for g in ("agent", "other"):
    x = bins[m.group == g]
    for k in bins.cat.categories: print(f"  {g}, {k}: {w(int((x == k).sum()), len(x))}")
