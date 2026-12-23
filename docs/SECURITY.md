# Security

## Accounts and sessions
- Passwords and recovery answers are bcrypt hashes. A sign-in for an unknown email takes the same time as a wrong password.
- Access token: 15 minutes, `HttpOnly` cookie. Refresh token: 7 days, stored hashed, rotated on every use.
  Reusing a rotated token revokes the whole family.
- Changing the password raises `token_version`, which ends other sessions.
- Admin is only `role` in the database, set with `python set_admin.py <email>`. No email address is special.

## Requests
- **CSRF:** the `Origin` must be one of `FRONTEND_ORIGINS`, and with a session the `X-CSRF-Token` header must match the cookie.
- **Client address:** `X-Forwarded-For` is ignored unless `TRUSTED_PROXY_COUNT` says how many proxies add to it.
- **Ownership:** learner records are always looked up by the signed-in user's id; ids in a request body are not trusted.
- **Size:** bodies over 8 MB are refused. Text fields have their own limits.
- **Headers:** `nosniff`, frame denial, `no-store`, HSTS over HTTPS. The web app sets a content security policy.

## Rate limiting
| Layer | Limit | Where it is kept |
|---|---|---|
| Per address | 240 a minute; 10 a minute on sign-in and recovery | Process memory |
| Per account | Throttled sign-in and recovery attempts | MongoDB |
| Free tutor, per learner | 30 requests and 40,000 tokens a day | MongoDB |
| Free tutor, everyone, per model | 100 requests and 180,000 tokens a day | MongoDB |
| In flight | 2 model calls per learner, never the same one twice | MongoDB |

The first layer is per process: with several workers each counts separately.

## Secrets and keys
- Settings come from the environment. `APP_ENV` defaults to `production`, which refuses to start with a weak
  `SECRET_KEY`, an invalid `ENCRYPTION_KEY` or a wildcard origin.
- Learner provider keys are encrypted with Fernet, shown only masked, and never returned.
- A failed request on a learner's key is never retried on the server's key or another model.
- Provider and server error text is not sent to clients.

## Untrusted content
Learner messages, code, problem text and imported rows are data. Prompts wrap them in a random tag the
text cannot guess. Imports are typed and length-limited, and problem links are rebuilt from the slug.
The only outbound hosts are the three model providers, `leetcode.com` and the configured GitHub repository.

## Deletion and retention
Deleting an account removes every collection in `app/services/account.py`; admin audit entries are kept
without identity. "Reset progress" removes learning records and keeps the account.

| Data | Kept |
|---|---|
| Tutor conversation | 90 days (`TUTOR_RETENTION_DAYS`) |
| Code snapshots | 180 days (`SNAPSHOT_RETENTION_DAYS`) |
| Shared hint cache (no learner text) | 30 days |
| Refresh tokens, throttles, quota counters, model usage, evaluation runs | Expire by index |
| Everything else a learner wrote | Until they delete it or the account |

## Repository hygiene
`.gitignore` blocks dumps and `.env` files; CI refuses tracked database exports and runs gitleaks.
For a local check before each commit: `git config core.hooksPath .githooks`.

## Reporting
Contact the repository owner privately; do not open a public issue for a vulnerability.
