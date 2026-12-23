# Known limitations

## Unproven
- No live model call. Request shapes follow documentation and are tested against mocks only.
- Migration and catalog import tested on synthetic data only; large real imports are untimed.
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
- Automated end-to-end browser tests.
- The optional Chromium side panel.
- Removal of the legacy Rails application and `leetcode-tracker-frontend`.
- Email-based password reset (recovery uses security questions, which is weaker).
