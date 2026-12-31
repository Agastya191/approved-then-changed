"""Gathers evidence on the 100 PRs in check.html: a recount with git, all activity between approval and merge, and file labels."""
import csv, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.argv = ["x", "0"]
import verify
from common import approved, person
urls = re.findall(r'<section data-url="([^"]+)"', open("check.html").read())
rows = {r["url"]: r for r in csv.DictReader(open("full/rows.csv"))}
Q = """query($o:String!,$n:String!,$k:Int!){repository(owner:$o,name:$n){pullRequest(number:$k){
comments(last:100){totalCount nodes{createdAt author{login __typename} body}}
reviews(last:100){totalCount nodes{submittedAt state author{login __typename} body commit{oid} comments(first:20){nodes{createdAt body}}}}
mergedBy{login __typename}}}}"""
def talk(u):
    o, n, k = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", u).groups()
    for _ in range(3):
        r = subprocess.run(["gh", "api", "graphql", "-f", "query=" + Q, "-f", "o=" + o, "-f", "n=" + n, "-F", "k=" + k], capture_output=True, text=True)
        if r.returncode == 0: return json.loads(r.stdout)["data"]["repository"]["pullRequest"]
    return {"error": r.stderr[:200]}
def one(u):
    p = verify.pr[u]; at = approved(p)[-1]; t0, t1 = at["submittedAt"], p["mergedAt"]; t = talk(u); ev = []
    if "error" not in t:
        for c in t["comments"]["nodes"]:
            if t0 < c["createdAt"] <= t1: ev.append((c["createdAt"], "comment", c["author"], c["body"]))
        for v in t["reviews"]["nodes"]:
            if v["submittedAt"] and t0 < v["submittedAt"] <= t1: ev.append((v["submittedAt"], "review " + v["state"] + (" on merged version" if v["commit"] and v["commit"]["oid"] == p["headRefOid"] else ""), v["author"], v["body"] + " | ".join(c["body"] for c in v["comments"]["nodes"])))
    return dict(url=u, author=(p["author"] or {}).get("login"), approver=at["author"]["login"], approved=t0, merged=t1, merged_by=(t.get("mergedBy") or {}).get("login"), error=t.get("error"),
        git=verify.one(rows[u])[1:], study={k: rows[u][k] for k in rows[u] if k.startswith("new") or k in ("group", "unseen", "by_other", "merges_only", "head_reviewed", "sensitive")},
        events=[dict(at=a, what=w, who=(x or {}).get("login"), person=person(x), text=re.sub(r"\s+", " ", b)[:300]) for a, w, x, b in sorted(ev, key=lambda e: e[0])])
if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex: out = list(ex.map(one, urls))
    json.dump(out, open("data/check/evidence.json", "w"), indent=1)
