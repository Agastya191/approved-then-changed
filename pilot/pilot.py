"""Pilot: after a human reviews an agent PR and more code is pushed, how much of the PR's own diff is new?
One merged PR per repository, seeded sample. Reads public GitHub data only."""
import json, subprocess, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
N = int(sys.argv[1]) if len(sys.argv) > 1 else 500
def gh(args, inp=None):
    for t in range(3):
        p = subprocess.run(["gh", "api", *args], input=inp, capture_output=True, text=True)
        if p.returncode == 0 or (p.stdout.startswith('{"data"') and '"r0"' in p.stdout): return json.loads(p.stdout)
        if "404" in p.stderr or "Not Found" in p.stderr or "No common ancestor" in p.stderr: return None
        time.sleep(2 * (t + 1))
    return None
pr = pd.read_parquet("data/pull_request.parquet", columns=["id", "number", "agent", "user", "merged_at", "html_url"])
rv = pd.read_parquet("data/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "state"])
pr = pr[pr.merged_at.notna()]
m = rv[(rv.user_type == "User") & (rv.state == "APPROVED")].merge(pr, left_on="pr_id", right_on="id", suffixes=("_r", ""))
m = m[m.user_r != m.user].drop_duplicates("pr_id")
m["repo"] = m.html_url.str.extract(r"github\.com/([^/]+/[^/]+)/pull")
print("merged agent PRs", len(pr), "| with a human approval by a non-author", len(m), "in repos", m.repo.nunique(), flush=True)
s = m.sample(frac=1, random_state=7).drop_duplicates("repo").head(N)
def batch(rows):
    q = "query{" + " ".join(f'r{i}: repository(owner:"{r.repo.split("/")[0]}",name:"{r.repo.split("/")[1]}"){{pullRequest(number:{r.number}){{headRefOid baseRefOid additions deletions author{{login}} reviews(first:100){{nodes{{state submittedAt author{{login __typename}} commit{{oid}}}}}}}}}}' for i, r in enumerate(rows)) + "}"
    d = (gh(["graphql", "--input", "-"], json.dumps({"query": q})) or {}).get("data") or {}
    return [(r, (d.get(f"r{i}") or {}).get("pullRequest")) for i, r in enumerate(rows)]
rows = list(s.itertuples()); T = time.time()
with ThreadPoolExecutor(6) as ex: got = [x for b in ex.map(batch, [rows[i:i+20] for i in range(0, len(rows), 20)]) for x in b]
print("found", sum(p is not None for _, p in got), "of", len(got), f"{time.time()-T:.0f}s", flush=True)
def lines(repo, a, b):
    """Changed lines of merge-base(a,b)..b as a multiset of (path, sign, text). None if unavailable or cut off."""
    d = gh([f"repos/{repo}/compare/{a}...{b}"])
    if not d: return None, None
    fs = d.get("files", [])
    if len(fs) >= 300 or any("patch" not in f and f["changes"] for f in fs): return None, d["status"]
    return Counter((f["filename"], l[0], l[1:]) for f in fs for l in f.get("patch", "").split("\n") if l[:1] in "+-" and l), d["status"]
def one(x):
    r, p = x
    if not p: return None
    human = [v for v in p["reviews"]["nodes"] if v["author"] and v["author"]["__typename"] == "User" and v["author"]["login"] != (p["author"] or {}).get("login") and v["commit"]]
    if not human: return None
    app = [v for v in human if v["state"] == "APPROVED"]
    o = dict(url=r.html_url, agent=r.agent, size=p["additions"] + p["deletions"], reviewed_versions=len({v["commit"]["oid"] for v in human}), n_human=len(human), approved=bool(app))
    base, head = p["baseRefOid"], p["headRefOid"]
    o["pushed_after_approval"] = bool(app) and app[-1]["commit"]["oid"] != head
    first = human[0]["commit"]["oid"]
    o["pushed_after_first"] = first != head
    memo = {}
    def L(a, b):
        if (a, b) not in memo: memo[a, b] = lines(r.repo, a, b)
        return memo[a, b]
    for key, at in (("approval", app[-1]["commit"]["oid"] if app else head), ("first", first)):
        if at == head: continue
        (old, _), (new, _), (raw, st) = L(base, at), L(base, head), L(at, head)
        o[key + "_status"] = st
        if old is None or new is None: continue
        o |= {key + "_full": sum(new.values()), key + "_new": sum((new - old).values()), key + "_gone": sum((old - new).values()), key + "_raw": None if raw is None else sum(raw.values())}
    return o
with ThreadPoolExecutor(10) as ex: out = [o for o in ex.map(one, got) if o]
d = pd.DataFrame(out); d.to_csv("pilot/pilot.csv", index=False)
print("analysed", len(d), f"{time.time()-T:.0f}s")
