# Dataset comparison

Parsed with the app's own parser on 2026-12-24 and 25. Only counts are recorded here; no rows are copied.
"Pair" means a company and a problem. "Entry" means a company, a period and a problem.

## Each set
None had a rejected row, a duplicate entry, or one problem with two titles or difficulties.

| Set | Companies | Problems | Pairs | Entries | 30 days | 3 months | 6 months | Over 6 months | All time |
|---|---|---|---|---|---|---|---|---|---|
| Upstream, 2026-12-20 | 424 | 3,393 | 16,359 | 34,192 | 284 | 1,325 | 3,392 | 12,866 | 16,325 |
| Upstream, 2026-10-20 | 423 | 3,396 | 16,922 | 36,347 | 469 | 1,952 | 3,750 | 13,278 | 16,898 |
| Upstream, 2026-08-16 | 429 | 3,392 | 17,340 | 37,714 | 711 | 2,095 | 3,858 | 13,734 | 17,316 |
| Upstream, 2026-06-25 | 443 | 3,257 | 14,748 | 32,922 | 654 | 1,662 | 3,315 | 12,872 | 14,419 |
| Upstream, 2025-06-20 | 469 | 1,923 | 8,957 | 18,668 | 573 | 1,375 | 2,317 | 6,688 | 7,715 |
| Upstream, 2025-06-01 | 470 | 1,921 | 8,941 | 18,677 | 586 | 1,398 | 2,377 | 6,584 | 7,732 |
| Kdmeenaa | 429 | 3,392 | 17,340 | 37,714 | 711 | 2,095 | 3,858 | 13,734 | 17,316 |
| snehasishroy (2026-07-12) | 659 | 3,399 | 17,826 | 39,904 | 623 | 1,808 | 3,848 | 15,842 | 17,783 |

**Kdmeenaa is the upstream's 16 August snapshot:** all 2,350 CSV files are byte-identical to that commit.

**Companywise against upstream 2026-12-20:** the problem count matches exactly (3,393). It reports 2 fewer
companies and 22 fewer pairs. Merged company names would explain that, but this was not verified.

## What changes on moving to the 20 December data
| From | Companies new / gone | Problems new / gone | Entries added / removed | Pairs added / removed | Frequency changed, of entries kept |
|---|---|---|---|---|---|
| 2026-10-20 | 1 / 0 | 25 / 28 | 2,186 / 4,341 | 449 / 1,012 | 29,842 of 32,006 |
| 2026-08-16 (= Kdmeenaa) | 2 / 7 | 72 / 71 | 4,342 / 7,864 | 1,103 / 2,084 | 27,923 of 29,850 |
| 2026-06-25 | 4 / 23 | 214 / 78 | 11,645 / 10,375 | 4,357 / 2,746 | 21,306 of 22,547 |
| 2025-06-01 | 0 / 46 | 1,508 / 36 | 26,354 / 10,839 | 11,028 / 3,610 | 7,364 of 7,838 |
| snehasishroy | 20 / 255 | 92 / 98 | 5,954 / 11,666 | 1,783 / 3,250 | 27,366 of 28,238 |

Removed entries are expected: the periods are windows that move, so an entry leaves "30 days" without the
company having dropped the problem.

## Conflicts between sources (problems both list)
| Against upstream 2026-12-20 | Shared | Different title | Different difficulty |
|---|---|---|---|
| 2026-10-20 | 3,368 | 0 | 1 |
| 2026-08-16 (= Kdmeenaa) | 3,321 | 0 | 2 |
| snehasishroy | 3,301 | 1 | 2 |

No problem appeared under a new address with the same title. An import takes the newer title and difficulty,
except where an administrator has corrected them.

## Format differences
- Upstream: `Difficulty, Title, Frequency, Acceptance Rate, Link, Topics`. No problem numbers. Its acceptance
  rates are stored divided by 100 twice; the parser corrects this.
- snehasishroy: `ID, URL, Title, Difficulty, Acceptance %, Frequency %`. No topics.

## Against the data GrindMate holds today
**Not compared: there is no access to the production database, and the repository holds no data.** The old code
imported from the upstream's main branch, but which day's copy production holds is unknown. To compare, run
these against a restored copy (both only read):

```bash
cd fastapi_backend && python -m scripts.catalog report
```

```bash
cd fastapi_backend && python -m scripts.catalog diff /path/to/approved/lists --complete
```

`report` gives companies, problems, pairs, periods, duplicates, orphaned entries and admin corrections. `diff`
gives what an import would add, change, rename and retire.
