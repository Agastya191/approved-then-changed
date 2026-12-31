"""Full run. Safe to stop and start again: everything fetched is kept in data/full.
Reads public GitHub data only, through `gh`."""
import gzip, hashlib, json, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import pandas as pd
from common import approved, name, person
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10**9
D = os.environ.get("OUT", "data/full"); os.makedirs(D + "/cmp", exist_ok=True)
say = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)
lock = threading.Lock()

def wait(kind):
    p = subprocess.run(["gh", "api", "rate_limit"], capture_output=True, text=True)
    try: r = json.loads(p.stdout)["resources"][kind]
    except Exception: time.sleep(30); return
    s = max(5, r["reset"] - time.time() + 5) if r["remaining"] < 20 else 60
    say(f"{kind}: {r['remaining']} left, waiting {s:.0f}s"); time.sleep(s)
def gh(args, inp=None, kind="core"):
    """(answer, why not). Limits are waited out; they never count as a missing PR."""
    tries = 0
    while tries < 4:
        try: p = subprocess.run(["gh", "api", *args], input=inp, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired: tries += 1; continue
        if p.returncode == 0:
            try: return json.loads(p.stdout), None
            except ValueError: tries += 1; continue
        # Only what `gh` says itself: a pull request can be about rate limits too.
        if re.search(r"rate limit|HTTP 429", p.stderr, re.I) or re.search(r'"type":\s*"RATE_LIMIT', p.stdout[-2000:]): wait(kind); continue
        if kind == "graphql" and p.stdout.startswith('{"data"'):
            try: d = json.loads(p.stdout)
            except ValueError: d = {}
            if d.get("data") and all(e.get("type") in ("NOT_FOUND", "FORBIDDEN") for e in d.get("errors", [])): return d, None
        elif re.search(r"HTTP (404|422|451)|No common ancestor", p.stderr): return None, re.search(r"HTTP \d+|No common ancestor", p.stderr)[0]
        elif "HTTP 403" in p.stderr: return None, "HTTP 403"
        tries += 1; time.sleep(3 * tries)
    return None, "failed"

PR = "number title body url headRefName headRefOid baseRefOid createdAt mergedAt additions deletions author{login __typename} reviews(first:100){totalCount nodes{state submittedAt author{login __typename} commit{oid}}} commits(last:100){totalCount nodes{commit{oid committedDate message parents{totalCount} author{user{login}}}}}"
def ask(q, v=None):
    d, why = gh(["graphql", "--input", "-"], json.dumps({"query": q, "variables": v or {}}), "graphql"); return (d or {}).get("data"), why
def store(kind):
    path, have = f"{D}/{kind}.jsonl", {}
    if os.path.exists(path):
        for l in open(path):
            try: r = json.loads(l); have[r["repo"]] = r
            except ValueError: pass  # a line cut off when the run was stopped
        with open(path + ".new", "w") as f: f.writelines(json.dumps(r) + "\n" for r in have.values())
        os.replace(path + ".new", path)
    f = open(path, "a")
    def put(r):
        with lock: have[r["repo"]] = r; f.write(json.dumps(r) + "\n"); f.flush()
    return have, put

pr = pd.read_parquet("data/pull_request.parquet", columns=["id", "number", "agent", "user", "merged_at", "html_url"])
known = set(pr.html_url.str.lower()); pr = pr[pr.merged_at.notna()]
rv = pd.read_parquet("data/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "state"])
m = rv[(rv.user_type == "User") & (rv.state == "APPROVED")].merge(pr, left_on="pr_id", right_on="id", suffixes=("_r", "")); del rv, pr
m = m[m.user_r != m.user].drop_duplicates("pr_id"); m["repo"] = m.html_url.str.extract(r"github\.com/([^/]+/[^/]+)/pull")
picks = [(r.repo, int(r.number), r.agent) for r in m.sample(frac=1, random_state=7).drop_duplicates("repo").head(N).itertuples()]; del m
say("repositories", len(picks))

# 1. Agent PRs
agents, put = store("agent")
def fetch(rows):
    q = "query{" + " ".join(f'r{i}:repository(owner:{json.dumps(r[0].split("/")[0])},name:{json.dumps(r[0].split("/")[1])}){{pullRequest(number:{r[1]}){{{PR}}}}}' for i, r in enumerate(rows)) + "}"
    d, why = ask(q)
    if d is None and len(rows) > 1:
        for r in rows: fetch([r])
        return
    for i, r in enumerate(rows):
        p = ((d or {}).get(f"r{i}") or {}).get("pullRequest")
        put(dict(repo=r[0], number=r[1], agent=r[2], pr=p, why=None if p else (why or "gone")))
todo = [r for r in picks if r[0] not in agents or agents[r[0]]["why"] == "failed"]
with ThreadPoolExecutor(5) as ex: list(ex.map(fetch, [todo[i:i+8] for i in range(0, len(todo), 8)]))
say("agent PRs", len(agents), "found", sum(a["pr"] is not None for a in agents.values()))

# 2. The closest PR in the same repository that isn't identified as agent-written
SIGN = re.compile(r"(?:co-authored-by|generated (?:with|by)|assisted-by|created by|written by)[^\n]{0,60}\b(?:claude|copilot|cursor|codex|devin|gemini|aider|amp|windsurf|openhands|jules|chatgpt|openai)\b|noreply@anthropic\.com|cursoragent|devin-ai|app\.devin\.ai|chatgpt\.com/codex|jules\.google|claude\.ai/code|claude\.com/claude-code|<!-- ?cursor|copilot coding agent", re.I)
BRANCH = re.compile(r"^(?:codex|copilot|cursor|claude|devin|jules|gemini|openhands|sweep|aider)[/-]", re.I)
def agentic(p):
    if p["url"].lower() in known: return "in AIDev"
    if BRANCH.search(p["headRefName"] or ""): return "branch"
    if SIGN.search(p["body"] or "") or any(SIGN.search(c["commit"]["message"]) for c in p["commits"]["nodes"]): return "signature"
    return None
humans, puth = store("human")
Q = "query($a:String!,$b:String!){" + " ".join(f"{k}:search(type:ISSUE,first:25,query:${k}){{nodes{{... on PullRequest{{{PR}}}}}}}" for k in "ab") + "}"
t = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
def match(a):
    p, repo, now = a["pr"], a["repo"], name(a["pr"]); at = t(p["createdAt"]); far = timedelta(days=90)
    f = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    v = dict(a=f"repo:{now} is:pr is:merged created:{f(at-far)}..{f(at)} sort:created-desc", b=f"repo:{now} is:pr is:merged created:{f(at)}..{f(at+far)} sort:created-asc")
    d, why = ask(Q, v)
    if d is None: return puth(dict(repo=repo, pr=None, why=why))
    seen, skip, best = 0, {}, None
    for c in sorted((x for k in "ab" for x in (d[k] or {}).get("nodes", []) if x and x.get("author")), key=lambda x: abs(t(x["createdAt"]) - at)):
        seen += 1; no = "itself" if c["number"] == p["number"] else "bot" if not person(c["author"]) else agentic(c) or (None if approved(c) else "no approval")
        if no: skip[no] = skip.get(no, 0) + 1; continue
        best = c; break
    puth(dict(repo=repo, pr=best, why=None if best else "no match", seen=seen, skip=skip))
todo = [a for a in agents.values() if a["pr"] and approved(a["pr"]) and (a["repo"] not in humans or humans[a["repo"]]["why"] == "failed")]
with ThreadPoolExecutor(8) as ex: list(ex.map(match, todo))
say("comparison PRs", len(humans), "matched", sum(h["pr"] is not None for h in humans.values()))

# 3. The two diffs of every PR that changed after its last approval
def compare(repo, a, b):
    path = f"{D}/cmp/{hashlib.sha1(f'{repo} {a} {b}'.encode()).hexdigest()}.json.gz"
    if os.path.exists(path): return
    d, why = gh([f"repos/{repo}/compare/{a}...{b}"])
    if why == "failed": return
    out = dict(repo=repo, a=a, b=b, why=why) if d is None else dict(repo=repo, a=a, b=b, why=None, status=d["status"], files=[{k: f.get(k) for k in ("filename", "previous_filename", "status", "changes", "patch")} for f in d.get("files", [])])
    with gzip.open(path + ".new", "wt") as f: json.dump(out, f)
    os.replace(path + ".new", path)
jobs = []
for x in [*agents.values(), *humans.values()]:
    p = x["pr"]; ok = p and approved(p)
    if ok and ok[-1]["commit"]["oid"] != p["headRefOid"]: jobs += [(x["repo"], p["baseRefOid"], ok[-1]["commit"]["oid"]), (x["repo"], p["baseRefOid"], p["headRefOid"])]
say("diffs to fetch", len(jobs))
with ThreadPoolExecutor(6) as ex: list(ex.map(lambda j: compare(*j), jobs))
say("diffs", len(os.listdir(D + "/cmp")), "FINISHED")
