# Dataset validation results (2026-12-25)

## Run and passed
| Check | Result |
|---|---|
| Backend tests, including 16 for the dataset paths | 134 passed |
| `ruff --select F` on app, tests, scripts | Clean |
| Web app tests (`node --test`) | 12 passed |
| End-to-end journeys (`npm run e2e`), including the company page and admin catalog | 15 of 15, twice |
| Migration and import rehearsal, 36,000 rows | 15 of 15 checks ([file](evaluation/2026-12-25-dataset-rehearsal.json)) |
| Real public lists, parsed in memory only | 0 rejected rows, 0 duplicates, in every set compared |

The dataset tests cover: no fetch without recorded permission; upload needs a licence; provenance and no repeat
download; emptied periods and departed companies retired; a file with the wrong columns retires nothing; a
renamed problem keeps its history; admin corrections survive; older data and mass removal need confirmation;
learner records unchanged across refresh and rollback; comparison; retention; the command line tool and its
production guard. Network calls to GitHub are stubbed.

## Scale (invented data, local MongoDB)
37,363 entries: first load applied in 0.8 s, a refresh in 1.3 s, rollback in 0.9 s; 44 MB of data after two
imports; the largest company list (159 rows) read in 5 ms.

## Seen in a browser (local, invented data)
- Company page: data date and source, periods counted from that date, empty periods disabled, overlap counts,
  "New" mark and filter; no sideways scrolling at 375 px.
- Admin: provenance, unapproved sources, preview with both warnings, second confirmation, approve, roll back,
  compare two imports.
- This pass found two forms (admin paste import, security question) that reloaded the page on submit. Both are
  fixed and a test now rejects inline event handlers.

## Not verified
- Anything against production data or a copy of it.
- A real download from a source: none is approved, so none was made.
- Timings on a hosted database.
- Screen reader and full keyboard pass over the new controls.
