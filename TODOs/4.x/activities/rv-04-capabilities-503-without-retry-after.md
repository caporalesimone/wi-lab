# API: The `503` of the Capabilities Has No `Retry-After`, Against the Retry Rule (RV-04)

**Priority:** 4.3.0 (moved on 2026-12-16 from the release that is now 4.2.0: 4.3.0 is the only release of the series 4 that changes operations that exist)  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Medium · **Confidence:** Confirmed · **Files:** `wilab/api/routes/antennas.py` (near line 437), `docs/api/4.2.0/api-client-guide-4.2.0.md` (Conventions, 10.3, 14), `docs/error-codes.md`, `wilab/api/__init__.py` (`API_DESCRIPTION`)

## What the review found

The retry rule of the guide, of `error-codes.md` and of the Swagger introduction is: "Repeat
automatically only an answer with a `Retry-After` header."

The `503` of `GET /antennas/{interface}/capabilities` (the antenna cannot be read now) has no
header. The table of 10.3 gives it the action REPEAT (5 s, 3 times). The reference client
`send()` obeys the rule, thus it does not repeat this answer.

## Why it is important

The API client has one rule and one hidden exception. A generic retry function does the wrong thing for this answer.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Add `Retry-After: 5` to this `503`. | One rule without exception. A small addition to the contract (a new header). |
| B | Keep the code. Write the exception in the three texts of the rule, as for `409 / 1005`. | No change of the contract. The rule has two exceptions. |

## Recommendation

Option A.

## After the decision

Add the header to the `responses` of the operation, to `docs/api/4.2.0/api-4.2.0.md` if it lists headers of answers, and update the contract snapshot.
