"""Recounts new lines for random PRs with git itself, without GitHub's compare API and without the study's own code for it."""
import csv, json, os, random, shutil, subprocess, sys, tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
rows = [r for r in csv.DictReader(open("full/rows.csv")) if r["changed"] == "True" and r["why"] == ""]; random.Random(5).shuffle(rows)
pr = {}
for n in ("agent", "human"):
    for l in open(f"data/full/{n}.jsonl"):
        x = json.loads(l)
        if x["pr"]: pr[x["pr"]["url"]] = x["pr"]
def one(r):
    p = pr[r["url"]]; repo = r["url"].split("github.com/")[1].split("/pull")[0]; head = p["headRefOid"]; d = tempfile.mkdtemp()
    ok = [v for v in p["reviews"]["nodes"] if v["state"] == "APPROVED" and v["author"] and v["author"]["login"] != (p["author"] or {}).get("login") and v["submittedAt"] <= p["mergedAt"]]
    last = max((v for v in ok if v["author"]["__typename"] == "User"), key=lambda v: v["submittedAt"])["commit"]["oid"]
    git = lambda *a: subprocess.run(["git", "-C", d, *a], capture_output=True, timeout=75, check=True).stdout.decode("utf8", "replace")
    try:
        git("init", "-q", "--bare"); git("remote", "add", "origin", f"https://github.com/{repo}"); git("fetch", "-q", "--filter=blob:none", "--no-tags", "origin", p["baseRefOid"], last, head)
        def lines(c):
            out, f, body = Counter(), None, False
            for l in git("diff", "-M", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/", git("merge-base", p["baseRefOid"], c).strip(), c).split("\n"):
                if l.startswith("diff --git "): f, body = l.split(" b/")[-1], False
                elif l.startswith("@@ "): body = True
                elif body and l[:1] in ("+", "-"): out[f, l[0], l[1:]] += 1
            return out
        a, b = lines(last), lines(head); return r["url"], (sum(b.values()), sum((b - a).values())), (int(float(r["full"])), int(float(r["new"])))
    except Exception as e: return r["url"], None, type(e).__name__
    finally: shutil.rmtree(d, ignore_errors=True)
if __name__ != "__main__": N = 0
with ThreadPoolExecutor(5) as ex: out = list(ex.map(one, rows[:N]))
done = [o for o in out if o[1]]; same = [o for o in done if o[1] == o[2]]
print(f"{N} drawn, {len(done)} could be fetched in time, {len(same)} give exactly the same counts")
for o in done:
    if o[1] != o[2]: print("  git (all, new)", o[1], "study", o[2], o[0])
