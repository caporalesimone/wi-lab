# API: `checks.checked_at` Is Never `null`, and `GET /status` Can Run the Checks (RV-11)

**Priority:** 4.4.0 (moved on 2026-12-16 from the cleanup release (4.6.0, now in 4.7.0): option B changes the API contract, and 4.4.0 has all the changes of the contract)  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~30 minutes  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `wilab/api/routes/status.py` (near line 82), `wilab/health.py` (`HealthChecks.current`, lines 170 to 176), `docs/api/4.2.0/api-4.2.0.md`

## What the review found

The schema and `docs/api/4.2.0/api-4.2.0.md` tell that `checked_at` is `null` before the first run of the
checks. `HealthChecks.current()` calls `refresh()` when there is no result, thus the field always
has a value.

The same `refresh()` also runs in the request when the background loop is late (a result older
than 20 s). The review already corrected the sentences that told "this call runs no command".

## Why it is important

A field that the schema calls nullable but is never `null` makes each API client write code for a case that does not exist.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Keep the type nullable. Change only the Meaning text: "The server always sends a value." | No change of the contract. |
| B | Make the field not nullable in the schema. | A change of the contract (a type gets narrower). Generated API clients become simpler. |

## Recommendation

Option A now; option B with the next change of the contract.
