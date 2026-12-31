"""Rules the collector and the analysis share."""
import re
# Some projects run their bots from ordinary user accounts. A few people whose names end in "bot" are left out too.
BOT = re.compile(r"(^|[-_])bot([-_]|$)|bot$|robot|automation|^(renovate|dependabot|github-actions)", re.I)
person = lambda a: bool(a) and a["__typename"] == "User" and not BOT.search(a["login"])
def human(p):
    """Reviews by people other than the author, submitted before the merge, oldest first."""
    me = (p["author"] or {}).get("login")
    return sorted((v for v in p["reviews"]["nodes"] if person(v["author"]) and v["author"]["login"] != me and v["commit"] and v["submittedAt"] and p["mergedAt"] and v["submittedAt"] <= p["mergedAt"]), key=lambda v: v["submittedAt"])
approved = lambda p: [v for v in human(p) if v["state"] == "APPROVED"]
# Projects get renamed, and GitHub's search only knows the new name.
name = lambda p: re.search(r"github\.com/([^/]+/[^/]+)/pull", p["url"])[1]
