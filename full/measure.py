"""Turns the raw GitHub data into full/rows.csv: one line per PR, with links, commit ids and counts only."""
import gzip, hashlib, json, os, re
from collections import Counter
import pandas as pd
from common import human, name as current
D = os.environ.get("OUT", "data/full")

def diff(repo, a, b):
    path = f"{D}/cmp/{hashlib.sha1(f'{repo} {a} {b}'.encode()).hexdigest()}.json.gz"
    if not os.path.exists(path): return None, "not fetched"
    d = json.load(gzip.open(path, "rt"))
    if d["why"]: return None, d["why"]
    fs = d["files"]
    if len(fs) >= 300 or any(f["patch"] is None and f["changes"] for f in fs): return None, "cut off"
    return Counter((f["filename"], l[0], l[1:]) for f in fs for l in (f["patch"] or "").split("\n") if l[:1] in ("+", "-")), None

GEN = re.compile(r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|poetry\.lock|uv\.lock|Pipfile\.lock|Cargo\.lock|Gemfile\.lock|composer\.lock|go\.sum|packages\.lock\.json|flake\.lock)$|\.(snap|min\.js|min\.css|map|pb\.go|g\.dart)$|_pb2(_grpc)?\.pyi?$|(^|/)(dist|vendor|node_modules|generated|__generated__|__snapshots__)/", re.I)
TEST = re.compile(r"(^|/)(tests?|specs?|__tests__|e2e|testdata|fixtures)/|(^|/)test_[^/]+$|[._-](test|spec|tests)\.[^/]+$|(Test|Tests|Spec)\.(java|kt|cs|swift|scala|php)$")
DOC = re.compile(r"^(?!(.*/)?(requirements[^/]*|constraints[^/]*|CMakeLists)\.txt$).*(\.(md|mdx|rst|txt|adoc)$|(^|/)(docs?|changelog|\.changeset)/|(^|/)(LICENSE|CHANGELOG))", re.I)
CONF = re.compile(r"(^|/)(requirements[^/]*|constraints[^/]*|CMakeLists)\.txt$|\.(ya?ml|toml|json|jsonc|ini|cfg|conf|env|properties|xml|gradle|kts|csproj|props|lock)$|(^|/)(Dockerfile|Makefile|\.[^/]+)$", re.I)
SENS = re.compile(r"auth|login|passw|secret|token|crypt|secur|permission|payment|billing|migrat|(^|/)\.github/workflows/|(^|/)(package\.json|requirements[^/]*\.txt|pyproject\.toml|go\.mod|Cargo\.toml|Gemfile|pom\.xml)$", re.I)
kind = lambda f: "generated" if GEN.search(f) else "tests" if TEST.search(f) else "docs" if DOC.search(f) else "settings" if CONF.search(f) else "code"
KINDS = ("code", "tests", "docs", "settings", "generated")

def row(x, group):
    p = x["pr"]
    if not p: return None
    hs = human(p); ok = [v for v in hs if v["state"] == "APPROVED"]
    if not ok: return None
    last, head = ok[-1], p["headRefOid"]; at = last["commit"]["oid"]; cs = [c["commit"] for c in p["commits"]["nodes"]]; ids = [c["oid"] for c in cs]
    known = at in ids; later = cs[ids.index(at) + 1:] if known else [c for c in cs if c["committedDate"] > last["submittedAt"]]
    writers = [((c["author"] or {}).get("user") or {}).get("login") for c in later if c["parents"]["totalCount"] < 2]
    o = dict(group=group, repo=x["repo"], url=p["url"], base_commit=p["baseRefOid"], approved_commit=at, merged_commit=head, approved_at=last["submittedAt"], merged_at=p["mergedAt"], agent=x.get("agent", ""), size=p["additions"] + p["deletions"], reviews_cut=p["reviews"]["totalCount"] > 100, commits_cut=p["commits"]["totalCount"] > 100,
             before=sum(c["committedDate"] <= last["submittedAt"] for c in cs), changed=at != head, rewritten=at != head and not known,
             head_reviewed=any(v["commit"]["oid"] == head for v in hs), by_other=any(w != last["author"]["login"] for w in writers), merges_only=at != head and bool(later) and not writers)
    o["unseen"] = o["changed"] and not o["head_reviewed"] and o["by_other"]
    if o["changed"]:
        (old, w1), (new, w2) = diff(x["repo"], p["baseRefOid"], at), diff(x["repo"], p["baseRefOid"], head)
        o["why"] = w1 or w2 or ("empty diff" if not new else "")
        if not o["why"]:
            add = new - old; o |= dict(full=sum(new.values()), new=sum(add.values()), gone=sum((old - new).values()), sensitive=any(SENS.search(f) and not TEST.search(f) and not DOC.search(f) for f, _, _ in add))
            n = Counter()
            for (f, _, _), k in add.items(): n[kind(f)] += k
            o |= {"new_" + k: n[k] for k in KINDS}
    return o
def load(name):
    with open(f"{D}/{name}.jsonl") as f:
        have = {}
        for l in f: x = json.loads(l); have[x["repo"]] = x
    seen = set()
    for x in have.values():
        # One project can be in the dataset under an old and a new name.
        if x["pr"] and current(x["pr"]).lower() in seen: continue
        if x["pr"]: seen.add(current(x["pr"]).lower())
        yield x
rows = [r for r in (row(x, g) for g, name in (("agent", "agent"), ("other", "human")) for x in load(name)) if r]
d = pd.DataFrame(rows)
if __name__ == "__main__": d.to_csv(os.environ.get("ROWS", "full/rows.csv"), index=False); print(len(d), "PRs")
