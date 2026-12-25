# Known limitations

## Unproven
- Live model checks cover Groq only, on a handful of problems, without human review. OpenAI and Anthropic are mocked.
- With `gpt-oss-20b` the interviewer often asks two things at once, and the changed-constraint challenge can be trivial.
- The migration and import have run once on the owner's hosted database. Rollback was rehearsed on synthetic data only.
- Company data is in the owner's local and hosted databases, at the owner's instruction; no source grants a licence.
- A whole-catalog import also retires migrated entries it lacks, including lists pasted before the upgrade.
- No load test. No independent security review. CI has never run on GitHub.

## By design or not yet done
- The level check cannot see a solution written in ordinary prose.
- The app never runs or judges code. Results are what the learner reports.
- The per-address rate limit is per process.
- Old `.json` route aliases and the `questions` collection remain for compatibility and rollback.
- Knowledge map topics depend on the topic labels in imported data; unlabelled problems count nowhere.
- Solves recorded before this change say nothing about help used, so they do not count toward independence.
- Offline work is kept in browser storage; clearing the browser before it syncs loses it.
- Changing `ENCRYPTION_KEY` makes saved provider keys unreadable.
- Rotation of the refresh token across several open tabs was not tested in a real browser.

## Not built
- Browser tests in CI, and any run in Safari, Firefox or on a real phone.
- A screen-reader and full keyboard audit.
- The optional Chromium side panel.
- Removal of the legacy Rails application and `leetcode-tracker-frontend`.
- Email-based password reset (recovery uses security questions, which is weaker).
