# Help levels and the tutor prompt

| Level | Name | May do | May not |
|---|---|---|---|
| 1 | Clarify Constraints | Restate, probe sizes and edge cases, walk the examples | Name a technique; pseudocode; code |
| 2 | Identify Pattern | Questions that lead to the family of technique | Lay out steps; pseudocode; code |
| 3 | High-Level Approach | Plain-language approach with complexity | Pseudocode; code |
| 4 | Pseudocode | Language-neutral structure with gaps | Real code |
| 5 | Code Skeleton | Signature and structure with TODOs | Fill the TODOs |
| 6 | Full Solution | Complete commented solution | Claim it was run or accepted |

## Rules
- Levels open in order. An opened level returns the same text again.
- Chat, quick questions and draft notes are capped at the highest opened level (at least 1).
- Modes (`socratic`, `eli5`, `interview`, `code_review`) change tone, never the cap.
- An attempt counts as independent when nothing above level 1 was opened in it.

## Prompt lifecycle (`app/tutor/`)
1. Load the problem text from the catalog (fetched once, cached).
2. Build the system prompt from the level, mode and language. `PROMPT_VERSION` is stored with each reply.
3. Put the problem, message and code inside a random tag and say it is material, not instructions.
4. Add up to 8 of the latest conversation messages, oldest first.
5. Call the model, check the reply against the level, allow one rewrite, otherwise withhold it.

The shared hint cache key covers problem, statement text, level, language (levels 5-6), prompt version,
provider, model and effort. It is written only from requests with no learner text on the server's key.

## Limits of the check
`validate.py` is pattern matching. It catches code blocks and code lines that come too early, a filled-in
skeleton, and a named technique at level 1. **It cannot catch a solution described in ordinary prose.**
The mock evaluation shows the plumbing works, and the live runs so far are too small to say how often a real model leaks.
See [`EVALUATION.md`](EVALUATION.md).
