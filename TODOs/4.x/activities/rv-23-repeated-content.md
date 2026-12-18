# Documents: The Same Fact in More Than One Document (RV-23)

**Priority:** 4.8.0  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01). Done in 4.2.0 (2026-12-17), without a decision: the test of option C for `error.stage` and the antenna `state` (`tests/unit-tests/test_docs_lists_match_code.py`), and the activity file `api-11-idempotency-key.md` reduced to links (a rule of the project).  
**Estimated Effort:** ~3 hours  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `wilab/api/__init__.py` (`API_DESCRIPTION`), `docs/architecture.md`, `docs/qos.md`, `docs/networking.md`, `docs/readme-dev.md`, `docs/api/4.2.0/api-4.2.0.md`

## What the review found

The rule of the project: each fact has one home document, and the other documents link to it.
The review replaced the clear copies with links. These cases need a decision:

| Copy | Home | Note |
|---|---|---|
| Swagger introduction (`API_DESCRIPTION` lines 120 to 145): the retry rules, the table of the lost answers, the times | API client guide (Conventions, 12, 14) | The rules of the project ask only for the error table in the Swagger introduction. Three sentences of this copy were wrong (corrected by the review). Keep: Swagger alone is sufficient for a reader. Reduce: one place to maintain. |
| `docs/architecture.md` lines 523 to 550: the answers of the reserve, the table of the idempotency key | `error-codes.md`, guide 7.2 | It is the view from the server. Keep, or reduce to the mechanism (`_key_done`, `_pending_keys`) with links. |
| `docs/qos.md` lines 385 to 396 (error table) and lines 152 to 193 (fields) | `error-codes.md`, `api-4.2.0.md` | QoS is experimental. The series 4 does not change it; it changes in the series 5. |
| `docs/networking.md` lines 188 to 191, 233 to 238, 403 to 414 | `architecture.md` chapter 6, the guide, `error-codes.md` | Clear replacements exist; the review did not apply them because they remove full paragraphs. |
| `docs/readme-dev.md` lines 370 to 381: the documentation rules | `CLAUDE.md` | — |
| The table of the antenna `state` | 3 places: the guide, the docstring of `GET /antennas`, `api-4.2.0.md` | — |
| The list of `error.stage` | 5 places | The review updated all of them for `subnet`. |
| "5 s, 15 s, 60 s, then every 5 minutes" (cleanup backoff) | 5 places | — |
| `docs/4.x/activities/api-11-idempotency-key.md` lines 8 to 17 | guide 7.2, `error-codes.md` | An activity file must link, not repeat. |

## Why it is important

Each copy can become different from the code. This review found three that already were.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Reduce each copy to one sentence and a link, except the Swagger introduction (keep it complete). | One home for each fact; Swagger still works alone. |
| B | Reduce also the Swagger introduction to 5 short rules and a link to the guide. | The smallest maintenance. Swagger needs the guide. |
| C | Keep all, and add a test that compares the lists (for example `error.stage`) with the code. | The copies stay, but a test finds a difference. |

## Recommendation

Option A, with the test of option C for `error.stage` and the antenna states.
