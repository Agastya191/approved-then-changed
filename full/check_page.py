"""Makes check.html: 100 PRs with new lines, drawn at random, for a person to check. Holds source code, so it stays on this computer."""
import html, json, os, random
from common import approved
from measure import D, diff, d as rows, load
random.seed(11)
pr = {x["pr"]["url"]: x for n in ("agent", "human") for x in load(n) if x["pr"]}
pool = sorted(rows[(rows.changed) & (rows.why == "") & (rows.new > 0)].url); take = random.sample(pool, min(100, len(pool))); info = rows.set_index("url")
esc = html.escape; cards = []
for i, u in enumerate(take, 1):
    x = pr[u]; p = x["pr"]; at = approved(p)[-1]; a, h = at["commit"]["oid"], p["headRefOid"]; repo = u.split("github.com/")[1].split("/pull")[0]
    new = diff(x["repo"], p["baseRefOid"], h)[0] - diff(x["repo"], p["baseRefOid"], a)[0]; files = {}
    for (f, s, t), k in new.items(): files.setdefault(f, []).extend([s + t] * k)
    body = "".join(f"<details {'open' if n < 3 else ''}><summary>{esc(f)} <small>{len(ls)} new</small></summary><pre>" + "\n".join(f'<span class="{"p" if l[0] == "+" else "m"}">{esc(l[:300])}</span>' for l in ls[:60]) + (f"\n… {len(ls) - 60} more" if len(ls) > 60 else "") + "</pre></details>" for n, (f, ls) in enumerate(files.items()))
    kinds = ", ".join(k for k in ("code", "tests", "docs", "settings", "generated") if info.loc[u, "new_" + k] > 0)
    ask = lambda k, q: f'<fieldset data-k="{k}"><legend>{q}</legend>' + "".join(f'<label><input type="radio" name="{i}{k}" value="{v}"> {v}</label>' for v in ("yes", "no", "unsure")) + "</fieldset>"
    cards.append(f'<section data-url="{esc(u)}"><h2>{i}. <a href="{esc(u)}" target="_blank">{esc(p["title"][:140])}</a></h2><p>Last approval: {at["submittedAt"][:16].replace("T", " ")}, by {esc(at["author"]["login"])}. Merged: {p["mergedAt"][:16].replace("T", " ")}. <a href="https://github.com/{esc(repo)}/compare/{a}..{h}" target="_blank">What changed in between, on GitHub</a></p>{body}'
      + ask("new", "1. Were these lines added after the last approval?") + ask("kind", f"2. We say the new lines are: <b>{kinds}</b>. Is that right?") + ask("seen", "3. On the PR page, did another person look at the PR again after that approval and before the merge?") + '<input class="note" placeholder="Anything odd? (optional)"></section>')
open("check.html", "w").write('''<!doctype html><meta charset="utf-8"><title>Check 100 PRs</title><style>body{font:16px/1.5 system-ui;max-width:900px;margin:0 auto;padding:16px;color:#1b1b1b;background:#fafafa}header{position:sticky;top:0;background:#fafafa;padding:10px 0;border-bottom:1px solid #ccc;display:flex;gap:16px;align-items:center}section{background:#fff;border:1px solid #ddd;border-radius:8px;padding:16px;margin:20px 0}section.done{border-color:#2a7d4f}h2{font-size:18px;margin:0}pre{overflow:auto;background:#f4f4f4;padding:8px;font-size:13px;max-height:320px}pre span{display:block}.p{background:#e3f6e8}.m{background:#fbe6e6}fieldset{border:0;padding:6px 0;margin:0}legend{font-weight:500}label{margin-right:18px}.note{width:100%;padding:6px;box-sizing:border-box}button{font:inherit;padding:6px 12px}</style>
<header><strong id="n"></strong><button id="s">Save answers</button><span>Answers are kept in this browser. You can stop and come back.</span></header>''' + "".join(cards) + '''<script>const K="check100",A=JSON.parse(localStorage[K]||"{}"),S=[...document.querySelectorAll("section")];
const show=()=>{let n=0;for(const s of S){const a=A[s.dataset.url]||{},d=a.new&&a.kind&&a.seen;s.classList.toggle("done",!!d);n+=!!d}document.getElementById("n").textContent=n+" of "+S.length+" done"};
for(const s of S){const u=s.dataset.url,a=A[u]||{};for(const f of s.querySelectorAll("fieldset"))for(const r of f.querySelectorAll("input")){r.checked=a[f.dataset.k]===r.value;r.onchange=()=>{(A[u]??={})[f.dataset.k]=r.value;localStorage[K]=JSON.stringify(A);show()}}const t=s.querySelector(".note");t.value=a.note||"";t.oninput=()=>{(A[u]??={}).note=t.value;localStorage[K]=JSON.stringify(A)}}show();
document.getElementById("s").onclick=()=>{const q=x=>'"'+String(x||"").replace(/"/g,'""')+'"',b=new Blob([["url,new,kind,seen,note",...S.map(s=>{const a=A[s.dataset.url]||{};return[s.dataset.url,a.new,a.kind,a.seen,a.note].map(q).join(",")})].join("\\n")],{type:"text/csv"}),l=document.createElement("a");l.href=URL.createObjectURL(b);l.download="check.csv";l.click()}</script>''')
print("\ncheck.html:", len(take), "PRs from", len(pool))
