# API: Timestamps Have Microseconds, the Documents Show Seconds (RV-09)

**Priority:** 4.1.0  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed (a probe answered `2026-12-01T23:00:49.062288Z`) · **Files:** `wilab/timestamps.py` (`format_utc_timestamp`), `wilab/api/routes/status.py` (line 215: `started_at` is truncated)

## What the review found

`POST /reservations` answered `"expires_at": "2026-12-01T23:00:49.062288Z"`. `started_at` is
truncated to seconds; `expires_at`, `checked_at`, `restarts.last_at`, `frees_at` and
`next_available_at` are not. The length also changes: `isoformat()` removes the fraction when it
is exactly 0.

Each example in Swagger, in the Swagger introduction and in `docs/api-4.1.0.md` shows
`2026-11-19T23:00:00Z`.

## Why it is important

An API client that reads the time with a fixed format (`%Y-%m-%dT%H:%M:%SZ`) fails on the real answers.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Truncate to seconds in `format_utc_timestamp`. | One format, as the documents show. The answers change (a visible change, not of type). |
| B | Keep the code. Write that a fraction of a second can be present, and show it in one example. | No change of the answers. |

## Recommendation

Option A.
