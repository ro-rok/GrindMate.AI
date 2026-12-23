# Company lists: where they come from and what may be done with them

**This repository contains no company data.** Tests and local verification use invented companies and problems.

## Candidate sources (checked 2026-12-24)
| Repository | Commit examined | Licence | Note |
|---|---|---|---|
| `snehasishroy/leetcode-companywise-interview-questions` | `e095c259cfd036e3ddb6886e84d7075c2faac477` | none stated | Snapshot of 12 July 2026: 660 companies, 3,399 problems, 39,904 rows |
| `liquidslr/leetcode-company-wise-problems` | `fd80a9a26b93f2a1cf9dd45253dc12c0bec20b10` | none stated | Newer |

Public is not the same as licensed: with no licence, redistribution is not granted. The lists also appear to
derive from a paid LeetCode feature. **Deciding whether to use them is the owner's call and is open.**
Ask the maintainer for a licence, or use data you have the right to use.

`DATASET_SOURCE_REPO` defaults to the second repository, which this project credited before. Nothing is
downloaded unless an admin asks. Set it empty to turn this off.

Problem statements are fetched one at a time from LeetCode's public endpoint when a learner opens a problem,
and cached. Nothing Premium is fetched. `LEETCODE_CONTENT_FETCH=false` turns it off.

## Importing (Admin, Catalog tab)
1. Upload CSV or JSON with source name, licence and the date the data describes; or choose "Fetch it for review".
2. Read the preview: new, changed, removed, unchanged, duplicate and rejected rows. Nothing is live yet.
3. Approve or reject.
4. The newest approved import can be rolled back. Problems that learners have worked on are never deleted.

One import or rollback runs at a time. The same content cannot be staged twice by accident (checksum).

CSV columns: `company, timeframe, difficulty, title, frequency, acceptance rate, link, topics`.
Timeframes: `30_days`, `60_days` (last 3 months), `90_days` (last 6 months), `more_than_six_months`, `all_time`.
The two middle keys predate their names; they are kept because existing data uses them.

## Freshness
The app shows the snapshot date and says the figures are community reports, not live interview data.
"Check the source for a newer version" compares commit ids; it does not import.
