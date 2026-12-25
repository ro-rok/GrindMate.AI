# Dataset migration report

**Status: built and rehearsed on invented data. Not run on production or on a copy of it.**

## Local load of the real lists (2026-12-25)
At the owner's instruction, commit `fd80a9a` of the upstream (data of 20 December 2026) was imported into the local
database `leetcode_tracker_development`, which was empty: 424 companies, 3,393 problems, 34,192 entries, no
errors or duplicates. Read back against the CSV files: none missing, none extra, no frequency differs. 46 company
folders hold only headers and create no company. This was a first load, not a migration of existing records.

## Hosted database (2026-12-25)
At the owner's instruction the existing hosted database was backed up, the upgrade was rehearsed on a local copy of
that backup, and then run on the hosted database. The lists were imported with `--partial`, so no existing entry was
hidden: 1,472 problems and 26,160 entries added, 8,032 updated, none retired. Afterwards users, question rows and
companies were unchanged, every learner record was still reachable, and solved marks and time spent were kept.
The rehearsal found an entry that could be hidden when an older duplicate row was marked removed; this is fixed.

The app deployed before this upgrade still reads the old question rows. It does not show the new lists, and a solved
mark that was merged onto another row no longer shows on the row it was made on. When deploying the upgraded app,
run `python -m app.catalog.migrate --apply` once more to pick up anything the old app has written since.

## What moves
1. **Layout** (once): one question document per company and period becomes one `problems` document per problem,
   with `associations` for company and period. `python -m app.catalog.migrate` (`--apply`, `--rollback`).
2. **Data** (each refresh): an import is staged, previewed, then approved. `python -m scripts.catalog`, or Admin,
   Catalog.

## What is preserved
| Record | How |
|---|---|
| Accounts | Not touched by either step |
| Solved marks, hint unlocks | Re-pointed to the one problem; rows for the same problem are merged; originals archived |
| Tutor and chat history | Re-pointed; originals archived |
| Notes, drafts, snapshots, attempts | Keyed by problem id, which an import never changes |
| Question references | A problem keeps one of its old ids; other old ids still resolve |
| Administrator corrections | Corrected fields are locked against imports |
| Historical associations | Retired entries are marked inactive, never deleted |

A problem is identified by its address (slug), earlier addresses, or LeetCode number.

## Rehearsal (2026-12-25)
`python -m scripts.rehearse_dataset` on local MongoDB 8.0:
[result file](evaluation/2026-12-25-dataset-rehearsal.json). 36,000 old-style rows, 424 companies and 50 learners
became 3,000 problems. A newer dataset of 32,550 entries then added 150, changed 32,055 and retired 3,600.

All 15 checks passed, among them: learner records unchanged by import and by rollback; solved marks, hints and
chats identical per learner and problem after the migration; no problem deleted or re-keyed; administrator
corrections kept; both rollbacks restored the records exactly.

| Step | Seconds |
|---|---|
| Layout migration | 11.0 |
| Stage / preview / apply | 0.1 / 0.7 / 2.0 |
| Roll back import / migration | 1.2 / 0.3 |

These are local timings. A shared free-tier cluster over a network will be slower and was not measured.

## Running it
On a **copy** of production first. The commands write to whatever `MONGODB_URI` names; `scripts.catalog` refuses
to write when `APP_ENV=production` unless given `--production`.

```bash
cd fastapi_backend && python -m app.catalog.migrate
```

```bash
cd fastapi_backend && python -m app.catalog.migrate --apply
```

```bash
cd fastapi_backend && python -m scripts.catalog import /path/to/lists --licence "what allows this use" --date 2026-12-20 --complete
```

That last command only stages and prints the preview. Run it again with `--apply` to make it live, and add
`--confirm` if it warned. To undo:

```bash
cd fastapi_backend && python -m scripts.catalog history
```

```bash
cd fastapi_backend && python -m scripts.catalog rollback IMPORT_ID
```

Then `python -m app.catalog.migrate --rollback` undoes the layout change, once no later import is live.

## Limits
- A `--complete` import retires **every** entry it does not contain, including migrated ones that an
  administrator pasted before the upgrade. The preview counts them and more than 20% needs confirmation. Use
  `--partial` to remove nothing.
- Undo is kept for the last 3 imports, staged rows for the last 6.
- Learner work recorded after the layout migration under new ids is not moved back by its rollback.
- Back up and test the restore before any of this.
