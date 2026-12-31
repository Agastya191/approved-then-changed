# Study plan, fixed on 2026-12-30 before the full data was collected

The pilot (589 agent PRs) was seen before this was written. The comparison group was not.

## Data
- **Agent PRs.** Merged AIDev PRs with an APPROVED review by a human who isn't the author. One per repository, chosen at random (seed 7), all repositories.
- **Comparison PRs.** For each of those, the merged PR in the same repository created closest in time (at most 90 days apart) that also has such an approval, whose author is a person, and that isn't identified as agent-written: not in AIDev, no agent signature in its text or commits, no agent branch name. We call these "not identified as agent-written", since undisclosed AI use can't be seen.
- Reviews submitted after the merge are ignored.

## Outcomes
1. **Changed after approval (primary).** The commit of the last human approval isn't the merged head.
2. **Changed and unseen (strict).** As 1, and also: no human other than the author reviewed the merged head in any way, and at least one later non-merge commit was written by someone other than that approver, or by an unknown account.
3. **Share of new lines.** Lines of the PR's own diff (from its merge base) that weren't in its own diff at the approved commit, as a multiset of file, sign and text, divided by all lines of the merged diff.
4. **Kind of new lines.** By file: tests, documentation, generated or lock files, settings, other code. Sensitive paths are those naming auth, security, payment, crypto, permissions, migrations, CI or dependencies.

## Analysis
- Proportions with Wilson intervals, medians with bootstrap intervals.
- Agent against comparison: only repositories with both. Difference in outcome 1 with a bootstrap over repositories, and McNemar's exact test. Outcome 2 the same way, as secondary.
- Adjusted: conditional logistic regression by repository, with the logarithm of PR size and the number of commits before approval.
- By agent and by size: descriptive only.
- PRs whose diff GitHub cuts off are reported as unmeasurable, not dropped silently.
- 100 PRs with new lines are drawn at random (seed 11) and read by a person to check outcomes 2 to 4.

Any change to this plan is listed below with its date and reason.

## Changes
Both made on 2026-12-30, while the data was still being collected and before any outcome was looked at.

1. **Bots with ordinary accounts.** Some projects run bots from normal user accounts (`denobot`, `renovate-bot`). Accounts whose name says they are a bot no longer count as people, for authors and for reviewers, in both groups. The rule is in `full/common.py`.
2. **Renamed projects.** 305 projects have a new name since AIDev was made, and GitHub's search finds nothing under the old one. The comparison PR is now looked for under the new name. A project that is in AIDev under both names is counted once.
3. **Dependency lists (2026-12-30, after the results were seen).** `requirements.txt`, `constraints.txt` and `CMakeLists.txt` were labelled documentation because of their ending, which also kept them out of the sensitive count. They are now settings. Only the figures on kinds of files and sensitive paths changed.
4. **The 100 PRs have not been read by a person (2026-12-30).** Claude, an AI model, checked them instead: a recount with git (99 of 100 the same), all comments and reviews between approval and merge, and the file labels, judged from file names. About 8 labels were wrong or debatable, including the mistake in point 3. This does not replace the planned reading by a person.
