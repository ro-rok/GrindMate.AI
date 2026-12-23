# Decision log

| # | Decision | Why |
|---|---|---|
| 1 | No dataset rows are committed or packaged. An importer, synthetic fixtures and an owner procedure are provided instead. | Neither candidate source states a licence. |
| 2 | Stored timeframe keys (`60_days`, `90_days`) are kept; only their labels change to "3 months" and "6 months". | The keys are in existing data; the old labels were wrong. |
| 3 | A canonical problem keeps the `_id` of one of its old `questions` rows; other old ids are aliases. The `questions` collection is left in place. | Saved links keep working and the migration can be undone. |
| 4 | Admin is granted only by `role` in the database (`set_admin.py`). | An email address written in public source is not proof of identity. |
| 5 | A failed request on a learner's own key is never retried on the shared key or another model. Anthropic server-side fallbacks are not enabled; a refusal is shown as a refusal. | Requirement: no silent switch of model or payer. |
| 6 | A hint level may be used only after the one below it; chat replies are capped at the highest opened level (at least level 1). | The levels are the product. |
| 7 | An attempt counts as independent when no hint above level 1 was opened in it. | Level 1 clarifies the problem and gives no solution help. |
| 8 | Removed unused routes (`/analytics/user/stats`, `/analytics/user/time-spent`, `simple-random.json`, `/patterns/info`, public company refresh) and unused services. | Neither web client calls them; the refresh and info routes were unsafe. |
| 9 | Data from the outside source now waits for admin approval before going live. | Imports were applied immediately, with no preview or way back. |
