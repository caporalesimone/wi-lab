# API: One `503 / 1012` Path Does Not Set `stop_failed` (RV-08)

**Priority:** 4.1.1  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~2 hours  

**Severity:** Low · **Confidence:** Probable (read from the code) · **Files:** `wilab/api/routes/network.py` (`_release_leftovers`, near line 828), `wilab/wifi/manager.py` (near line 257)

## What the review found

The documents tell that each `503 / 1012` comes after 15 s of server repeats, sets
`state: stop_failed`, and makes a create answer `409 / 1012` (guide 8.7 and 10.6,
`error-codes.md`).

`_release_leftovers` (the stop of a cancelled start, or of what a start left) answers
`503 / 1012` immediately. It does not set `_stop_failed`. Then:

- `GET /access-point/{reservation_id}` shows `reserved`, and `GET /antennas` shows `cleaning_up`.
- A create answers `202`. If the leftovers are still there, the antenna goes to quarantine.

## Why it is important

The API client gets `1012` and then reads a state that tells "nothing is wrong".

## Options

| Option | Change | Effect |
|---|---|---|
| A | Set `stop_failed` on this path, and repeat the stop for 15 s as the other path does. | One behavior for `1012`. A change of behavior in a rare case. |
| B | Keep the code. Add one sentence to guide 10.6 and to the row of `1012`. | No change of the code. |

## Recommendation

Option A, after a unit test that shows the case.
