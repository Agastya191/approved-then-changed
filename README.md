# Approved, Then Changed: data and code

Data and code for the paper "Approved, Then Changed: Code Added to AI Agent Pull Requests After Human Review" by Agastya Munnangi.

## Get the numbers in the paper

This needs only the files in this folder and takes a few seconds.

```
pip install -r requirements.txt
python3 full/analyze.py
```

The output should match `full/results.txt`. The versions in `requirements.txt` were used with Python 3.14.

## Files

- `plan.md`: the study plan, with every later change and its reason
- `full/rows.csv`: one line per pull request (PR), 14,552 in all
- `full/analyze.py`: prints every number
- `full/results.txt`: the numbers used in the paper
- `full/collect.py`: collects the raw data from GitHub
- `full/measure.py`: turns the raw data into `rows.csv`
- `full/common.py`: who counts as a person
- `full/verify.py`: counts the lines of random PRs again with Git
- `full/check_page.py` and `full/check_evidence.py`: tools for checking 100 random PRs
- `check/checked_100.csv`: the second line count for those 100 PRs
- `pilot/`: the earlier pilot of 589 PRs

## Columns of `rows.csv`

| Column | Meaning |
|---|---|
| `group` | `agent` or `other` (not identified as agent-written) |
| `repo`, `url`, `agent` | repository as named in AIDev, link to the PR, and the agent |
| `base_commit`, `approved_commit`, `merged_commit` | the commits that were compared |
| `approved_at`, `merged_at` | time of the last human approval and of the merge |
| `size` | lines added and deleted by the PR |
| `before` | commits dated before the approval |
| `changed` | the PR changed after its last human approval |
| `unseen` | the strict count |
| `rewritten` | the approved commit is no longer in the PR |
| `head_reviewed` | another person reviewed the merged version |
| `by_other` | someone other than the approver, or an unknown account, wrote a later commit |
| `merges_only` | all later commits are merges |
| `why` | why the lines could not be counted, if they could not |
| `full`, `new`, `gone` | lines in the merged diff, new lines, and lines that were removed since approval |
| `new_code` to `new_generated` | new lines by kind of file |
| `sensitive` | a new line is in a file with a sensitive name |
| `reviews_cut`, `commits_cut` | the PR has more than 100 reviews or commits |

## Collect the data again

This takes about two hours and needs the GitHub command line tool `gh`, signed in. Download `pull_request.parquet` and `pr_reviews.parquet` from [AIDev](https://huggingface.co/datasets/hao-li/AIDev) into `data/`, then run:

```
python3 full/collect.py
python3 full/measure.py
python3 full/analyze.py
```

PRs and repositories can be deleted or renamed, so a new run can give slightly different numbers.

## What is left out

The raw GitHub answers hold source code, comments and account names that belong to other people, so they are not included. `collect.py` fetches them again.
