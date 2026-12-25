# Explaining GrindMate in an interview

Say only what you understand and can show. The upgrade was built with an AI coding agent; say so if asked,
and read the code behind each answer below before using it.

## 30 seconds
GrindMate is a companion to LeetCode. You pick a question a company is reported to ask, try it, and ask for
help one level at a time, from clarifying the constraints up to a full solution. It remembers how much help
you needed and brings the question back for revision. It is a FastAPI service, MongoDB and a dependency-free
web app, and it never pretends to run your code.

## 2 minutes
Add: the levels are enforced on the server, not by the prompt alone (order, a cap for chat, a check on the
reply, one rewrite, then withhold). Models sit behind one adapter layer, free Groq on a shared key with
daily limits, or the learner's own OpenAI or Anthropic key, never switched silently. Company data is imported
through a staged pipeline with preview, approval and rollback. Drafts sync with a version number, so two
devices cannot overwrite each other. I started from a security review that found real problems, and fixed
them with regression tests.

## System design
Draw the diagrams in `ARCHITECTURE.md`. Be ready for:

| Question | Short answer | Code |
|---|---|---|
| Why a monolith? | One developer, one database, no scaling evidence. Modules give the seams. | `app/` |
| Why MongoDB? | Existing data; document-shaped learner records. Unique indexes and atomic updates carry the invariants. | `init_db.py` |
| How do quotas survive a race? | One conditional `find_one_and_update` reserves before the call; settle or release after. | `llm/quota.py` |
| How can a retry not count twice? | Client key with a partial unique index. | `learning/progress.py`, `init_db.py` |
| How do two tabs not overwrite? | Optimistic versioning; 409 returns the server copy. | `learning/workspace.py`, `sync.js` |
| Import half fails? | Changes are journalled; one import at a time behind a lock; latest can be undone. | `catalog/imports.py` |
| New data without losing progress? | Problems have a stable id; imports change only company links, retire instead of delete, and lock admin corrections. A rehearsal compares every learner record. | `catalog/imports.py`, `scripts/rehearse_dataset.py` |
| Refresh token stolen? | Rotation; reuse revokes the family. | `services/auth_service.py` |
| Prompt injection? | Learner text in random tags, server-side cap, output check. It reduces risk, it does not remove it. | `tutor/` |
| What breaks at 100x? | In-memory address limit, per-process; shared free quota; company comparison done in the app. | |

## Stories worth telling
- **The cache that served everyone the same hint.** The key was ignored, so one hint answered every user,
  question and level for a day. Lesson: a cache key is a correctness and privacy boundary. Fix and test in
  `tutor/pipeline.py`, `test_reported_bugs.py`.
- **History in the wrong order.** Long chats sent the oldest messages. Sort newest first, limit, reverse.
- **A fake admin check.** A hard-coded email granted admin to whoever registered it first.

## Trade-offs to own
- Pattern-matching the level check is cheap and predictable and misses prose. A second model call would cost
  quota and still not be proof.
- Fixed revision rules instead of a memory model: explainable, not optimised.
- No framework on the web side: nothing to update, more code written by hand.
- Security questions for recovery are weak; email reset needs a mail service.

## CV bullets
Each is backed by code and tests on the branch. Use them only after you have reviewed it, and do not add
users, traffic or accuracy figures: there are none.

- Hardened a FastAPI/MongoDB study app: removed an admin-takeover path and a cross-user cache leak, added
  refresh-token reuse detection, CSRF and rate limiting, with regression tests.
- Built a server-enforced six-level hint system over Groq, OpenAI and Anthropic adapters with atomic quota
  reservation and encrypted user keys (Groq checked live on a small
  sample; OpenAI and Anthropic tested with mocks).
- Designed a staged data import with preview, approval and rollback, and a reversible migration to one
  canonical record per problem.
- Added offline-friendly draft sync with optimistic concurrency and explicit conflict resolution.
