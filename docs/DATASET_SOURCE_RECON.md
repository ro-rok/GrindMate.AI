# Dataset source recon (checked 2026-12-25)

## Conclusion
**No source states a licence or offers an authorised bulk export.** The import path was built and tested with
invented data. Later on 2026-12-25 the owner asked for the upstream repository to be loaded into a local
development database, and it was. The owner then had the existing hosted database upgraded and the same lists added
to it. No company data is in this repository or in the package.

## Companywise (companywise.in)
Pages read: the home page, `/about`, `/robots.txt` and part of `/sitemap.xml`. Terms or privacy pages are not
linked from those pages and were not guessed at.

| Question | Finding |
|---|---|
| Public dataset, CSV or JSON export | None offered |
| Documented API | None found |
| Licence, terms or reuse statement | None found |
| `robots.txt` | Allows crawling of all paths. That is not permission to copy or redistribute the data |
| Upstream it cites | `github.com/liquidslr/interview-company-wise-problems` (community lists of LeetCode company tags) |
| Data date it states | 20 December 2026. Its "build" date of 25 December is the site build, not the data |
| Time windows | Relative to the data date, not to today: 30 days, 3 months, all time |
| Counts it states | 422 companies, 3,393 problems, 16,337 company-problem pairs |
| Statements and solutions | Says it hosts neither, and that it is not affiliated with LeetCode |

No page was scraped for data.

## Upstream and fallback repositories
Contents were cloned outside this project, parsed in memory and counted. See [DATASET_COMPARISON](DATASET_COMPARISON.md).

| Repository | Newest commit | Data date | Licence file |
|---|---|---|---|
| `liquidslr/interview-company-wise-problems` | `fd80a9a` | 20 December 2026 (commit message and date) | None |
| `Kdmeenaa/leetcode-company-wise-problems` | `27d1159` | Files equal the upstream's 16 August 2026 commit | None |
| `snehasishroy/leetcode-companywise-interview-questions` | `e095c25` | 12 July 2026, as its README states | None |

- `liquidslr/leetcode-company-wise-problems` is the same repository under its earlier name (same GitHub id).
- The upstream and Kdmeenaa READMEs still say "1 June 2025". Do not trust a README date.
- Kdmeenaa's 27 August 2026 is when it was uploaded, not when the data was current.
- The snehasishroy repository includes a scraper that signs in with a LeetCode account, so its data comes from
  behind a login.

## Rights
- A public repository with no licence grants no right to copy or redistribute it.
- LeetCode's [terms](https://leetcode.com/terms/) (last modified 24 December 2026) say LeetCode owns or licenses its
  content unless stated otherwise, and forbid scraping. They do not mention company tags specifically.
- Whether a list of company tags is protected at all is a legal question this document does not answer.

So each source stays unapproved. Nothing is downloaded until an administrator records the permission held, in
`DATASET_SOURCES` (see [DATASET_PROVENANCE](DATASET_PROVENANCE.md)).

## Requests to send (drafts, **not sent**)
To the upstream maintainer, as a GitHub issue:

> I am building a non-commercial interview practice app and would like to use your company-wise lists. The
> repository has no licence. Would you add one, or tell me in writing that I may store and show this data with
> attribution? Please also say where the data comes from, so I can check that you may grant that.

To Companywise:

> I am building a non-commercial interview practice app. Can you provide, or allow, a CSV or JSON export of your
> dataset with its date, and tell me on what terms I may store and show it with attribution?

A yes from either does not by itself settle LeetCode's rights. That remains the owner's decision.
