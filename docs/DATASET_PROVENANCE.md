# Company lists: where they come from and what may be done with them

**This repository contains no company data.** Tests and local verification use invented companies and problems.

## Sources and rights
The findings are in [DATASET_SOURCE_RECON](DATASET_SOURCE_RECON.md) and the counts in
[DATASET_COMPARISON](DATASET_COMPARISON.md). In short: no candidate states a licence, and public is not the same
as licensed. **Deciding whether to use any of them is the owner's call and is open.**

No source is approved by default, so nothing is downloaded. To approve one, record the permission held:

```
DATASET_SOURCES=[{"id":"liquidslr","permission":"<who allowed it, where it is written, on what date>"}]
```

The other built-in id is `snehasishroy`. A new GitHub source is added with a new `id`, its `repo` and `license`. An unreadable setting approves nothing.

Problem statements are fetched one at a time from LeetCode's public endpoint when a learner opens a problem,
and cached. Nothing Premium is fetched. `LEETCODE_CONTENT_FETCH=false` turns it off.

## Importing (Admin, Catalog tab, or `python -m scripts.catalog`)
1. Upload CSV or JSON with source name, licence and the date the data describes; or "Fetch for review" from an
   approved source.
2. Read the preview: new, changed, retired, renamed, unchanged, duplicate and rejected rows, and any warning.
   Nothing is live yet.
3. Approve or reject. Older data, or retiring more than a fifth of what it covers, needs a second confirmation.
4. Compare any two imports. The newest can be rolled back. Problems that learners have worked on are never deleted.

One import or rollback runs at a time. The same content cannot be staged twice by accident (checksum).

CSV columns: `company, timeframe, difficulty, title, frequency, acceptance rate, link, topics` (and optionally
`id`, the LeetCode number). Title and difficulty are required.
Timeframes: `30_days`, `60_days` (last 3 months), `90_days` (last 6 months), `more_than_six_months`, `all_time`.
The two middle keys predate their names; they are kept because existing data uses them.

## Freshness
The app shows the source and data date, says periods count back from that date, and says the figures are
community reports, not live interview data. An approved source is checked at most once a day, when an admin
opens the tab or asks; a check never imports.
